import asyncio
from unittest.mock import AsyncMock, Mock

import pytest
from fastapi import BackgroundTasks

from Src.config.bd import SessionLocal
from Src.config.security import crear_token_de_acceso
from Src.endpoints import liga_endpoints
from Src.models.club import Club
from Src.models.ligas import ClubesEnLiga, Liga
from Src.models.partido import Partido
from Src.models.usuario import Usuario
from Src.services import liga_services


def headers(usuario_id=1):
    token = crear_token_de_acceso(
        usuario_id,
        f"usuario{usuario_id}@prueba.com",
    )
    return {"Authorization": f"Bearer {token}"}


def preparar_liga(cantidad=3, estado="ABIERTA"):
    with SessionLocal() as db:
        for numero in range(1, cantidad + 1):
            db.add(
                Usuario(
                    id=numero,
                    nombre=f"Usuario {numero}",
                    email=f"usuario{numero}@prueba.com",
                    hash_contrasena="hash",
                )
            )
            db.add(
                Club(
                    id=numero + 10,
                    nombre_club=f"Club {numero}",
                    id_usuario=numero,
                )
            )

        db.flush()

        liga = Liga(
            nombre_liga="torneo apertura",
            duracion_partido=10,
            min_equipos=3,
            max_equipos=4,
            estado=estado,
            creador_club_id=11,
        )
        db.add(liga)
        db.flush()

        for numero in range(1, cantidad + 1):
            db.add(
                ClubesEnLiga(
                    liga_id=liga.id,
                    club_id=numero + 10,
                    es_creador=numero == 1,
                )
            )

        db.commit()
        return liga.id


@pytest.fixture
def avisos(monkeypatch):
    lobby = AsyncMock()
    listado = AsyncMock()

    # Estos tests cubren el inicio y la generación del fixture.
    # La ejecución completa tiene sus propias pruebas de integración.
    monkeypatch.setattr(liga_services, "ejecutar_liga", AsyncMock())

    monkeypatch.setattr(
        liga_endpoints.websocket_manager,
        "broadcast_a_liga",
        lobby,
    )
    monkeypatch.setattr(
        liga_endpoints.websocket_manager,
        "broadcast",
        listado,
    )

    return lobby, listado


@pytest.mark.parametrize(
    "estado,cantidad",
    [
        ("ABIERTA", 3),
        ("ABIERTA", 4),
        ("LLENA", 4),
    ],
)
def test_iniciar_genera_fixture_automaticamente(
    cliente, avisos, estado, cantidad,
):
    liga_id = preparar_liga(cantidad, estado)

    # Única petición: no se llama al POST del fixture.
    respuesta = cliente.put(
        f"/ligas/{liga_id}/iniciar",
        headers=headers(),
    )

    assert respuesta.status_code == 200
    assert respuesta.json() == {
        "mensaje": "Liga iniciada exitosamente",
        "liga_id": liga_id,
        "estado": "INICIADA",
    }

    with SessionLocal() as db:
        assert db.get(Liga, liga_id).estado == "INICIADA"

        partidos = (
            db.query(Partido)
            .filter_by(liga_id=liga_id)
            .all()
        )

        assert len(partidos) == cantidad * (cantidad - 1) // 2
        assert all(p.tipo == "LIGA" for p in partidos)
        assert all(p.estado == "PENDIENTE" for p in partidos)
        assert {p.numero_fecha for p in partidos} == {1, 2, 3}

    lobby, listado = avisos

    lobby.assert_awaited_once_with(
        liga_id,
        {"evento": "liga_iniciada"},
    )
    listado.assert_awaited_once_with(
        {"evento": "liga_iniciada", "liga_id": liga_id},
    )


@pytest.mark.parametrize(
    "usuario,cantidad,codigo,mensaje",
    [
        (
            2, 3, 403,
            "Solo el creador de la liga puede iniciarla",
        ),
        (
            1, 2, 400,
            "La liga no cuenta con el mínimo de equipos "
            "requeridos para iniciar",
        ),
    ],
)

def test_rechaza_inicio_invalido(
    cliente, avisos, usuario, cantidad, codigo, mensaje,
):
    liga_id = preparar_liga(cantidad)

    respuesta = cliente.put(
        f"/ligas/{liga_id}/iniciar",
        headers=headers(usuario),
    )

    assert respuesta.status_code == codigo
    assert respuesta.json() == {"error": mensaje}

    with SessionLocal() as db:
        assert db.get(Liga, liga_id).estado == "ABIERTA"
        assert db.query(Partido).filter_by(
            liga_id=liga_id
        ).count() == 0

    for aviso in avisos:
        aviso.assert_not_awaited()


@pytest.mark.parametrize(
    "estado",
    ["INICIADA", "FINALIZADA"],
)

def test_rechaza_estado_no_permitido(cliente, avisos, estado):
    liga_id = preparar_liga(estado=estado)

    respuesta = cliente.put(
        f"/ligas/{liga_id}/iniciar",
        headers=headers(),
    )

    assert respuesta.status_code == 409
    assert respuesta.json() == {
        "error": (
            "La liga ya ha sido iniciada previamente "
            "o se encuentra finalizada"
        )
    }

    with SessionLocal() as db:
        assert db.get(Liga, liga_id).estado == estado
        assert db.query(Partido).filter_by(
            liga_id=liga_id
        ).count() == 0

    for aviso in avisos:
        aviso.assert_not_awaited()


def test_liga_inexistente(cliente, avisos):
    respuesta = cliente.put(
        "/ligas/99999/iniciar",
        headers=headers(),
    )

    assert respuesta.status_code == 404
    assert respuesta.json() == {"error": "La liga no existe"}

    for aviso in avisos:
        aviso.assert_not_awaited()


def test_requiere_autenticacion(cliente, avisos):
    liga_id = preparar_liga()

    respuesta = cliente.put(f"/ligas/{liga_id}/iniciar")

    assert respuesta.status_code == 401

    with SessionLocal() as db:
        assert db.get(Liga, liga_id).estado == "ABIERTA"
        assert db.query(Partido).filter_by(
            liga_id=liga_id
        ).count() == 0

    for aviso in avisos:
        aviso.assert_not_awaited()


def test_fixture_se_programa_despues_de_guardar_inicio(avisos):
    liga_id = preparar_liga()
    tareas = BackgroundTasks()

    with SessionLocal() as db:
        respuesta = asyncio.run(
            liga_endpoints.iniciar_liga_endpoint(
                liga_id=liga_id,
                background_tasks=tareas,
                usuario_id=1,
                db=db,
            )
        )

    assert respuesta["estado"] == "INICIADA"

    with SessionLocal() as db:
        assert db.get(Liga, liga_id).estado == "INICIADA"
        assert db.query(Partido).filter_by(
            liga_id=liga_id
        ).count() == 0

    asyncio.run(tareas())

    with SessionLocal() as db:
        assert db.query(Partido).filter_by(
            liga_id=liga_id
        ).count() == 3


def test_fallo_del_fixture_queda_registrado(
    cliente, avisos, monkeypatch, caplog,
):
    liga_id = preparar_liga()

    monkeypatch.setattr(
        liga_services,
        "generar_fixture",
        Mock(side_effect=RuntimeError("Error de fixture")),
    )

    respuesta = cliente.put(
        f"/ligas/{liga_id}/iniciar",
        headers=headers(),
    )

    assert respuesta.status_code == 200

    with SessionLocal() as db:
        assert db.get(Liga, liga_id).estado == "INICIADA"
        assert db.query(Partido).filter_by(
            liga_id=liga_id
        ).count() == 0

    assert "Error de fixture" in caplog.text

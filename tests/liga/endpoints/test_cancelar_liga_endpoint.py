import asyncio
from unittest.mock import AsyncMock, MagicMock, call, patch

import pytest
from fastapi.testclient import TestClient

from Src.app import app
from Src.endpoints.liga_endpoints import cancelar_liga_endpoint
from Src.config.bd import SessionLocal
from Src.config.security import crear_token_de_acceso
from Src.models.club import Club
from Src.models.comportamiento import Comportamiento
from Src.models.jugador import Jugador
from Src.models.ligas import (
    ClubesEnLiga,
    EstadisticasClub,
    Liga,
    SeleccionLiga,
)
from Src.models.partido import Partido


@pytest.fixture
def cliente():
    return TestClient(app)


def _headers_con_token(usuario_id: int) -> dict[str, str]:
    token = crear_token_de_acceso(
        usuario_id,
        f"usuario{usuario_id}@prueba.com",
    )
    return {"Authorization": f"Bearer {token}"}


def test_endpoint_emite_eventos_por_los_canales_de_club_y_de_liga():
    resultado = {
        "clubes_inscriptos": [10, 20],
        "club_creador_id": 10,
    }
    with (
        patch("Src.endpoints.liga_endpoints.cancelar_liga", return_value=resultado),
        patch(
            "Src.endpoints.liga_endpoints.websocket_manager.broadcast_a_club",
            new_callable=AsyncMock,
        ) as broadcast_mock,
        patch(
            "Src.endpoints.liga_endpoints.websocket_manager.broadcast_a_liga",
            new_callable=AsyncMock,
        ) as broadcast_liga_mock,
    ):
        respuesta = asyncio.run(
            cancelar_liga_endpoint(7, usuario_id=1, db=MagicMock())
        )

    assert respuesta == {"liga_id": 7, "estado": "CANCELADA"}
    broadcast_liga_mock.assert_awaited_once_with(
        7,
        {"event": "liga_cancelada", "liga_id": 7},
    )
    broadcast_mock.assert_has_awaits(
        [
            call(10, {"event": "liga_cancelada", "liga_id": 7}),
            call(
                20,
                {
                    "evento": "liga.cancelada",
                    "liga_id": 7,
                    "mensaje": "La liga fue cancelada por su creador y tu club fue retirado.",
                },
            ),
            call(20, {"event": "liga_cancelada", "liga_id": 7}),
        ],
        any_order=True,
    )


def _preparar_liga(cliente: TestClient, estado: str = "ABIERTA"):
    db = SessionLocal()
    try:
        db.add_all(
            [
                Club(
                    nombre_club=f"Club cancelacion {usuario_id}",
                    avatar=f"club-{usuario_id}.png",
                    id_usuario=usuario_id,
                )
                for usuario_id in (1, 2)
            ]
        )
        db.flush()
        clubes = (
            db.query(Club)
            .filter(Club.id_usuario.in_((1, 2)))
            .order_by(Club.id_usuario)
            .all()
        )
        jugadores_por_club = {}
        for club in clubes:
            jugadores = [
                Jugador(
                    nombre_jugador=f"Jugador {club.id} {dorsal}",
                    dorsal=dorsal,
                    power=60,
                    agility=60,
                    control=60,
                    speed=60,
                    strength=60,
                    id_club=club.id,
                )
                for dorsal in range(1, 7)
            ]
            db.add_all(jugadores)
            jugadores_por_club[club.id] = jugadores
        comportamiento = (
            db.query(Comportamiento)
            .filter(Comportamiento.id_usuario == 0)
            .first()
        )
        db.commit()
        comportamiento_id = comportamiento.id
        club_creador_id, club_inscripto_id = (
            club.id for club in clubes
        )
        ids_jugadores_por_club = {
            club_id: [jugador.id for jugador in jugadores]
            for club_id, jugadores in jugadores_por_club.items()
        }
    finally:
        db.close()

    respuesta = cliente.post(
        "/Ligas",
        headers=_headers_con_token(1),
        json={
            "nombre_liga": "Liga para cancelar",
            "duracion_partido": 90,
            "min_equipos": 3,
            "max_equipos": 8,
            "privada": False,
            "club_id": club_creador_id,
            "seleccion": {
                "titulares": [
                    {
                        "id_jugador": jugador_id,
                        "id_comportamiento": comportamiento_id,
                    }
                    for jugador_id in ids_jugadores_por_club[
                        club_creador_id
                    ][:3]
                ],
                "suplentes": [
                    {"id_jugador": jugador_id}
                    for jugador_id in ids_jugadores_por_club[
                        club_creador_id
                    ][3:]
                ],
            },
        },
    )
    assert respuesta.status_code == 201
    liga_id = respuesta.json()["liga_id"]

    db = SessionLocal()
    try:
        liga = db.get(Liga, liga_id)
        liga.estado = estado
        db.add(
            ClubesEnLiga(
                liga_id=liga_id,
                club_id=club_inscripto_id,
            )
        )
        for indice, jugador_id in enumerate(
            ids_jugadores_por_club[club_inscripto_id]
        ):
            db.add(
                SeleccionLiga(
                    liga_id=liga_id,
                    club_id=club_inscripto_id,
                    jugador_id=jugador_id,
                    es_titular=indice < 3,
                    id_comportamiento=(
                        comportamiento_id if indice < 3 else None
                    ),
                )
            )
        db.commit()
        ids_jugadores = [
            jugador_id
            for club_ids in ids_jugadores_por_club.values()
            for jugador_id in club_ids
        ]
    finally:
        db.close()

    return liga_id, club_creador_id, club_inscripto_id, ids_jugadores


@pytest.mark.parametrize("estado", ["ABIERTA", "LLENA"])
def test_cancelar_liga_elimina_inscripciones_y_notifica_a_todos_los_clubes(
    cliente,
    estado,
):
    liga_id, club_creador_id, club_inscripto_id, ids_jugadores = (
        _preparar_liga(cliente, estado)
    )
    db = SessionLocal()
    try:
        partido_fixture = Partido(
            tipo="LIGA",
            estado="PENDIENTE",
            club_creador_id=club_creador_id,
            club_invitado_id=club_inscripto_id,
            liga_id=liga_id,
            numero_fecha=1,
        )
        partido_amistoso = Partido(
            tipo="AMISTOSO",
            estado="PENDIENTE",
            club_creador_id=club_creador_id,
            club_invitado_id=club_inscripto_id,
        )
        db.add_all(
            [
                partido_fixture,
                partido_amistoso,
                EstadisticasClub(liga_id=liga_id, club_id=club_creador_id),
                EstadisticasClub(liga_id=liga_id, club_id=club_inscripto_id),
            ]
        )
        db.flush()
        partido_amistoso_id = partido_amistoso.id
        partido_fixture_id = partido_fixture.id
        db.commit()
    finally:
        db.close()

    mensaje_lista = {
        "event": "liga_cancelada",
        "liga_id": liga_id,
    }
    mensaje_retiro = {
        "evento": "liga.cancelada",
        "liga_id": liga_id,
        "mensaje": "La liga fue cancelada por su creador y tu club fue retirado.",
    }
    with patch(
        "Src.endpoints.liga_endpoints.websocket_manager.broadcast_a_club",
        new_callable=AsyncMock,
    ) as broadcast_mock:
        respuesta = cliente.post(
            f"/ligas/{liga_id}/cancelar",
            headers=_headers_con_token(1),
        )

    assert respuesta.status_code == 200
    assert respuesta.json() == {
        "liga_id": liga_id,
        "estado": "CANCELADA",
    }
    broadcast_mock.assert_has_awaits(
        [
            call(club_creador_id, mensaje_lista),
            call(club_inscripto_id, mensaje_retiro),
            call(club_inscripto_id, mensaje_lista),
        ],
        any_order=True,
    )
    assert broadcast_mock.await_count == 3

    db = SessionLocal()
    try:
        assert db.get(Liga, liga_id) is None
        assert db.query(ClubesEnLiga).filter_by(liga_id=liga_id).count() == 0
        assert db.query(SeleccionLiga).filter_by(liga_id=liga_id).count() == 0
        assert db.query(EstadisticasClub).filter_by(liga_id=liga_id).count() == 0
        assert db.get(Partido, partido_fixture_id) is None
        partido_amistoso_persistido = db.get(Partido, partido_amistoso_id)
        assert partido_amistoso_persistido is not None
        assert partido_amistoso_persistido.tipo == "AMISTOSO"
        assert partido_amistoso_persistido.liga_id is None
        assert db.query(Club).filter(
            Club.id.in_([club_creador_id, club_inscripto_id])
        ).count() == 2
        assert db.query(Jugador).filter(
            Jugador.id.in_(ids_jugadores)
        ).count() == len(ids_jugadores)
    finally:
        db.close()


def test_cancelar_liga_devuelve_404_si_no_existe(cliente):
    respuesta = cliente.post(
        "/ligas/999999/cancelar",
        headers=_headers_con_token(1),
    )

    assert respuesta.status_code == 404


def test_cancelar_liga_se_persiste_sin_conexiones_websocket(cliente):
    liga_id, _, _, _ = _preparar_liga(cliente)

    respuesta = cliente.post(
        f"/ligas/{liga_id}/cancelar",
        headers=_headers_con_token(1),
    )

    assert respuesta.status_code == 200
    db = SessionLocal()
    try:
        assert db.get(Liga, liga_id) is None
    finally:
        db.close()


def test_cancelar_liga_devuelve_403_si_no_es_el_creador(cliente):
    liga_id, _, _, _ = _preparar_liga(cliente)

    respuesta = cliente.post(
        f"/ligas/{liga_id}/cancelar",
        headers=_headers_con_token(2),
    )

    assert respuesta.status_code == 403
    db = SessionLocal()
    try:
        assert db.get(Liga, liga_id) is not None
    finally:
        db.close()


@pytest.mark.parametrize("estado", ["INICIADA", "FINALIZADA"])
def test_cancelar_liga_devuelve_409_si_ya_comenzo_o_finalizo(
    cliente,
    estado,
):
    liga_id, _, _, _ = _preparar_liga(cliente, estado)

    respuesta = cliente.post(
        f"/ligas/{liga_id}/cancelar",
        headers=_headers_con_token(1),
    )

    assert respuesta.status_code == 409
    db = SessionLocal()
    try:
        assert db.get(Liga, liga_id).estado == estado
    finally:
        db.close()

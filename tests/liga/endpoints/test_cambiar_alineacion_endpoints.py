# tests/liga/endpoints/test_cambiar_alineacion_endpoints.py
import pytest
from fastapi.testclient import TestClient

from Src.app import app
from Src.config.bd import SessionLocal
from Src.config.security import crear_token_de_acceso
from Src.models.club import Club
from Src.models.comportamiento import Comportamiento
from Src.models.jugador import Jugador
from Src.models.ligas import ClubesEnLiga, Liga, SeleccionLiga
from Src.models.usuario import Usuario


@pytest.fixture(autouse=True)
def limpiar_datos():
    db = SessionLocal()
    try:
        db.query(SeleccionLiga).delete()
        db.query(ClubesEnLiga).delete()
        db.query(Liga).delete()
        db.query(Jugador).delete()
        db.query(Comportamiento).filter(Comportamiento.id_usuario != 0).delete()
        db.query(Club).delete()
        db.query(Usuario).filter(Usuario.id != 0).delete()
        db.commit()
    finally:
        db.close()

    yield

    db = SessionLocal()
    try:
        db.query(SeleccionLiga).delete()
        db.query(ClubesEnLiga).delete()
        db.query(Liga).delete()
        db.query(Jugador).delete()
        db.query(Comportamiento).filter(Comportamiento.id_usuario != 0).delete()
        db.query(Club).delete()
        db.query(Usuario).filter(Usuario.id != 0).delete()
        db.commit()
    finally:
        db.close()


@pytest.fixture
def cliente():
    return TestClient(app)


def headers_con_token(usuario_id: int = 1):
    token = crear_token_de_acceso(usuario_id, f"usuario{usuario_id}@prueba.com")
    return {"Authorization": f"Bearer {token}"}


def preparar_club_con_seleccion(usuario_id=1):
    db = SessionLocal()
    try:
        db.add(
            Usuario(
                id=usuario_id,
                nombre=f"Usuario {usuario_id}",
                email=f"usuario{usuario_id}@prueba.com",
                hash_contrasena="hash",
            )
        )
        club = Club(
            nombre_club=f"Club {usuario_id}",
            avatar="club.png",
            id_usuario=usuario_id,
        )
        db.add(club)
        db.flush()

        jugadores = [
            Jugador(
                nombre_jugador=f"Jugador {dorsal}",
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
        db.commit()
        db.refresh(club)

        comportamiento = db.query(Comportamiento).filter(
            Comportamiento.id_usuario == 0
        ).first()

        return club.id, [jugador.id for jugador in jugadores], comportamiento.id
    finally:
        db.close()


def datos_liga(club_id, ids_jugadores, comportamiento_id):
    return {
        "nombre_liga": "Liga Apertura",
        "duracion_partido": 90,
        "min_equipos": 3,
        "max_equipos": 8,
        "privada": False,
        "club_id": club_id,
        "seleccion": {
            "titulares": [
                {
                    "id_jugador": jugador_id,
                    "id_comportamiento": comportamiento_id,
                }
                for jugador_id in ids_jugadores[:3]
            ],
            "suplentes": [
                {"id_jugador": jugador_id}
                for jugador_id in ids_jugadores[3:]
            ],
        },
    }


def datos_cambio(ids_jugadores, comportamiento_id, titulares_idx=(3, 1, 2), suplentes_idx=(0, 4, 5)):
    """Construye el body de cambio de alineación enviando la selección completa.

    Por defecto intercambia el primer titular (índice 0) con el primer suplente (índice 3).
    """
    return {
        "titulares": [
            {"id_jugador": ids_jugadores[i], "id_comportamiento": comportamiento_id}
            for i in titulares_idx
        ],
        "suplentes": [
            {"id_jugador": ids_jugadores[i]}
            for i in suplentes_idx
        ],
    }


def test_cambiar_alineacion_exitosa(cliente):
    club_id, ids_jugadores, comportamiento_id = preparar_club_con_seleccion(1)
    respuesta = cliente.post(
        "/Ligas",
        json=datos_liga(club_id, ids_jugadores, comportamiento_id),
        headers=headers_con_token(1),
    )
    assert respuesta.status_code == 201
    liga_id = respuesta.json()["liga_id"]

    respuesta = cliente.put(
        f"/liga/{liga_id}/{club_id}/alineacion",
        json=datos_cambio(ids_jugadores, comportamiento_id),
        headers=headers_con_token(1),
    )

    assert respuesta.status_code == 200
    cuerpo = respuesta.json()
    assert cuerpo["liga_id"] == liga_id
    assert cuerpo["club_id"] == club_id
    assert len(cuerpo["titulares"]) == 3
    assert len(cuerpo["suplentes"]) == 3
    assert any(j["jugador_id"] == ids_jugadores[3] for j in cuerpo["titulares"])
    assert any(j["jugador_id"] == ids_jugadores[0] for j in cuerpo["suplentes"])
    assert any(
        j["jugador_id"] == ids_jugadores[3] and j["id_comportamiento"] == comportamiento_id
        for j in cuerpo["titulares"]
    )
    assert any(
        j["jugador_id"] == ids_jugadores[0] and j["id_comportamiento"] is None
        for j in cuerpo["suplentes"]
    )

    db = SessionLocal()
    try:
        titulares = db.query(SeleccionLiga).filter(
            SeleccionLiga.liga_id == liga_id,
            SeleccionLiga.club_id == club_id,
            SeleccionLiga.es_titular == True,
        ).all()
        suplentes = db.query(SeleccionLiga).filter(
            SeleccionLiga.liga_id == liga_id,
            SeleccionLiga.club_id == club_id,
            SeleccionLiga.es_titular == False,
        ).all()
        assert len(titulares) == 3
        assert len(suplentes) == 3
        assert ids_jugadores[3] in [s.jugador_id for s in titulares]
        assert ids_jugadores[0] in [s.jugador_id for s in suplentes]

        seleccion_titular_nuevo = next(s for s in titulares if s.jugador_id == ids_jugadores[3])
        seleccion_suplente_nuevo = next(s for s in suplentes if s.jugador_id == ids_jugadores[0])
        assert seleccion_titular_nuevo.id_comportamiento == comportamiento_id
        assert seleccion_suplente_nuevo.id_comportamiento is None
    finally:
        db.close()


def test_cambiar_alineacion_sin_token(cliente):
    club_id, ids_jugadores, comportamiento_id = preparar_club_con_seleccion(1)
    respuesta = cliente.post(
        "/Ligas",
        json=datos_liga(club_id, ids_jugadores, comportamiento_id),
        headers=headers_con_token(1),
    )
    assert respuesta.status_code == 201
    liga_id = respuesta.json()["liga_id"]

    respuesta = cliente.put(
        f"/liga/{liga_id}/{club_id}/alineacion",
        json=datos_cambio(ids_jugadores, comportamiento_id),
    )

    assert respuesta.status_code == 401


def test_cambiar_alineacion_usuario_no_propietario(cliente):
    club_id, ids_jugadores, comportamiento_id = preparar_club_con_seleccion(1)
    respuesta = cliente.post(
        "/Ligas",
        json=datos_liga(club_id, ids_jugadores, comportamiento_id),
        headers=headers_con_token(1),
    )
    assert respuesta.status_code == 201
    liga_id = respuesta.json()["liga_id"]

    respuesta = cliente.put(
        f"/liga/{liga_id}/{club_id}/alineacion",
        json=datos_cambio(ids_jugadores, comportamiento_id),
        headers=headers_con_token(2),
    )

    assert respuesta.status_code == 403


def test_cambiar_alineacion_liga_inexistente(cliente):
    club_id, ids_jugadores, _ = preparar_club_con_seleccion(1)

    respuesta = cliente.put(
        f"/liga/9999/{club_id}/alineacion",
        json=datos_cambio(ids_jugadores, 1),
        headers=headers_con_token(1),
    )

    assert respuesta.status_code == 404


def test_cambiar_alineacion_club_inexistente(cliente):
    club_id, ids_jugadores, comportamiento_id = preparar_club_con_seleccion(1)
    respuesta = cliente.post(
        "/Ligas",
        json=datos_liga(club_id, ids_jugadores, comportamiento_id),
        headers=headers_con_token(1),
    )
    assert respuesta.status_code == 201
    liga_id = respuesta.json()["liga_id"]

    respuesta = cliente.put(
        f"/liga/{liga_id}/9999/alineacion",
        json=datos_cambio(ids_jugadores, comportamiento_id),
        headers=headers_con_token(1),
    )

    assert respuesta.status_code == 404


def test_cambiar_alineacion_club_no_pertenece_a_liga(cliente):
    club_creador, ids_creador, comportamiento_id = preparar_club_con_seleccion(1)
    club_otro, ids_otro, _ = preparar_club_con_seleccion(2)
    respuesta = cliente.post(
        "/Ligas",
        json=datos_liga(club_creador, ids_creador, comportamiento_id),
        headers=headers_con_token(1),
    )
    assert respuesta.status_code == 201
    liga_id = respuesta.json()["liga_id"]

    respuesta = cliente.put(
        f"/liga/{liga_id}/{club_otro}/alineacion",
        json=datos_cambio(ids_otro, comportamiento_id),
        headers=headers_con_token(2),
    )

    assert respuesta.status_code == 409


def test_cambiar_alineacion_jugador_inexistente(cliente):
    club_id, ids_jugadores, comportamiento_id = preparar_club_con_seleccion(1)
    respuesta = cliente.post(
        "/Ligas",
        json=datos_liga(club_id, ids_jugadores, comportamiento_id),
        headers=headers_con_token(1),
    )
    assert respuesta.status_code == 201
    liga_id = respuesta.json()["liga_id"]

    body = datos_cambio(ids_jugadores, comportamiento_id)
    body["titulares"][0]["id_jugador"] = 9999

    respuesta = cliente.put(
        f"/liga/{liga_id}/{club_id}/alineacion",
        json=body,
        headers=headers_con_token(1),
    )

    assert respuesta.status_code == 422


def test_cambiar_alineacion_jugadores_repetidos(cliente):
    club_id, ids_jugadores, comportamiento_id = preparar_club_con_seleccion(1)
    respuesta = cliente.post(
        "/Ligas",
        json=datos_liga(club_id, ids_jugadores, comportamiento_id),
        headers=headers_con_token(1),
    )
    assert respuesta.status_code == 201
    liga_id = respuesta.json()["liga_id"]

    body = datos_cambio(ids_jugadores, comportamiento_id, titulares_idx=(0, 0, 1), suplentes_idx=(2, 3, 4))

    respuesta = cliente.put(
        f"/liga/{liga_id}/{club_id}/alineacion",
        json=body,
        headers=headers_con_token(1),
    )

    assert respuesta.status_code == 422


def test_cambiar_alineacion_titular_sin_comportamiento(cliente):
    club_id, ids_jugadores, comportamiento_id = preparar_club_con_seleccion(1)
    respuesta = cliente.post(
        "/Ligas",
        json=datos_liga(club_id, ids_jugadores, comportamiento_id),
        headers=headers_con_token(1),
    )
    assert respuesta.status_code == 201
    liga_id = respuesta.json()["liga_id"]

    body = datos_cambio(ids_jugadores, comportamiento_id)
    body["titulares"][0]["id_comportamiento"] = None

    respuesta = cliente.put(
        f"/liga/{liga_id}/{club_id}/alineacion",
        json=body,
        headers=headers_con_token(1),
    )

    assert respuesta.status_code == 422


def test_cambiar_alineacion_suplente_con_comportamiento_permitido(cliente):
    club_id, ids_jugadores, comportamiento_id = preparar_club_con_seleccion(1)
    respuesta = cliente.post(
        "/Ligas",
        json=datos_liga(club_id, ids_jugadores, comportamiento_id),
        headers=headers_con_token(1),
    )
    assert respuesta.status_code == 201
    liga_id = respuesta.json()["liga_id"]

    body = datos_cambio(ids_jugadores, comportamiento_id)
    body["suplentes"][0]["id_comportamiento"] = comportamiento_id

    respuesta = cliente.put(
        f"/liga/{liga_id}/{club_id}/alineacion",
        json=body,
        headers=headers_con_token(1),
    )

    assert respuesta.status_code == 200
    cuerpo = respuesta.json()
    assert any(
        j["jugador_id"] == ids_jugadores[0] and j["id_comportamiento"] == comportamiento_id
        for j in cuerpo["suplentes"]
    )


def test_cambiar_alineacion_no_modifica_nada_si_la_solicitud_es_invalida(cliente):
    club_id, ids_jugadores, comportamiento_id = preparar_club_con_seleccion(1)
    respuesta = cliente.post(
        "/Ligas",
        json=datos_liga(club_id, ids_jugadores, comportamiento_id),
        headers=headers_con_token(1),
    )
    assert respuesta.status_code == 201
    liga_id = respuesta.json()["liga_id"]

    body = datos_cambio(ids_jugadores, comportamiento_id, titulares_idx=(0, 0, 1), suplentes_idx=(2, 3, 4))

    respuesta = cliente.put(
        f"/liga/{liga_id}/{club_id}/alineacion",
        json=body,
        headers=headers_con_token(1),
    )
    assert respuesta.status_code == 422

    db = SessionLocal()
    try:
        titulares_antes = db.query(SeleccionLiga).filter(
            SeleccionLiga.liga_id == liga_id,
            SeleccionLiga.club_id == club_id,
            SeleccionLiga.es_titular == True,
        ).all()
        assert sorted(s.jugador_id for s in titulares_antes) == sorted(ids_jugadores[:3])
    finally:
        db.close()

import pytest
from fastapi.testclient import TestClient

from Src.app import app
from Src.config.bd import SessionLocal
from Src.config.security import crear_token_de_acceso
from Src.models.club import Club
from Src.models.jugador import Jugador


@pytest.fixture(autouse=True)
def limpiar_datos():
    db = SessionLocal()
    try:
        db.query(Jugador).delete()
        db.query(Club).delete()
        db.commit()
    finally:
        db.close()

    yield

    db = SessionLocal()
    try:
        db.query(Jugador).delete()
        db.query(Club).delete()
        db.commit()
    finally:
        db.close()


@pytest.fixture
def cliente():
    token = crear_token_de_acceso(1, "usuario@test.com")
    return TestClient(app,headers={"Authorization": f"Bearer {token}"})


@pytest.fixture
def club():
    db = SessionLocal()
    nuevo_club = Club(
        nombre_club="Barcelona",
        avatar="barcelona.png",
        id_usuario=1,
    )
    db.add(nuevo_club)
    db.commit()
    db.refresh(nuevo_club)
    db.close()

    return nuevo_club


def datos_jugador():
    return {
        "nombre_jugador": "Lionel Messi",
        "dorsal": 10,
        "power": 50,
        "agility": 50,
        "control": 60,
        "speed": 60,
        "strength": 80,
    }


def test_crear_jugador_persiste_el_jugador_y_devuelve_201(cliente, club):
    datos = datos_jugador()

    respuesta = cliente.post(f"/club/{club.id}/jugadores", json=datos)

    assert respuesta.status_code == 201
    respuesta_json = respuesta.json()
    assert respuesta_json["nombre_jugador"] == datos["nombre_jugador"]
    assert respuesta_json["dorsal"] == datos["dorsal"]
    assert respuesta_json["id_club"] == club.id
    assert isinstance(respuesta_json["id"], int)

    db = SessionLocal()
    try:
        jugador = db.query(Jugador).filter(Jugador.id == respuesta_json["id"]).one()
        assert jugador.nombre_jugador == datos["nombre_jugador"]
        assert jugador.id_club == club.id
    finally:
        db.close()


def test_crear_jugador_devuelve_403_si_el_club_no_pertenece_al_usuario(cliente, club):
    cliente.headers["Authorization"] = (
        f"Bearer {crear_token_de_acceso(2, 'otro-usuario@test.com')}"
    )

    respuesta = cliente.post(f"/club/{club.id}/jugadores", json=datos_jugador())

    assert respuesta.status_code == 403
    assert respuesta.json() == {"detail": "No tienes acceso a este club"}


def test_crear_jugador_devuelve_400_si_el_nombre_esta_vacio(cliente, club):
    datos = datos_jugador()
    datos["nombre_jugador"] = ""

    respuesta = cliente.post(f"/club/{club.id}/jugadores", json=datos)

    assert respuesta.status_code == 400
    assert respuesta.json() == {"detail": "datos invalidos"}


def test_crear_jugador_devuelve_422_si_hay_skills_negativas(cliente, club):
    datos = datos_jugador()
    datos["power"] = -1

    respuesta = cliente.post(f"/club/{club.id}/jugadores", json=datos)

    assert respuesta.status_code == 422
    assert respuesta.json() == {"detail": "skills negativas"}


def test_crear_jugador_devuelve_422_si_supera_los_limites(cliente, club):
    datos = datos_jugador()
    datos["power"] = 101

    respuesta = cliente.post(f"/club/{club.id}/jugadores", json=datos)

    assert respuesta.status_code == 422
    assert respuesta.json() == {
        "detail": "Suma de Atributos != 300 o Atributo no entre [20-100]"
    }


def test_crear_jugador_devuelve_422_si_faltan_datos(cliente, club):
    datos = datos_jugador()
    del datos["strength"]

    respuesta = cliente.post(f"/club/{club.id}/jugadores", json=datos)

    assert respuesta.status_code == 422
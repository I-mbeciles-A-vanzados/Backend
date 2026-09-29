import pytest
from fastapi.testclient import TestClient

from Src.app import app
from Src.config.bd import SessionLocal
from Src.models.usuario import Usuario
from Src.models.club import Club


@pytest.fixture(autouse=True)
def limpiar_datos():
    db = SessionLocal()
    try:
        db.query(Club).delete()
        db.query(Usuario).delete()
        db.commit()
    finally:
        db.close()

    yield

    db = SessionLocal()
    try:
        db.query(Club).delete()
        db.query(Usuario).delete()
        db.commit()
    finally:
        db.close()

@pytest.fixture
def cliente():
    return TestClient(app)

@pytest.fixture
def usuario_y_token(cliente):
    datos_usuario = {
        "nombre": "ks",
        "contrasena": "ks123",
        "email": "ks@prueba.com"
    }

    cliente.post("/usuario/registrar", json=datos_usuario)

    respuesta_login = cliente.post(
        "/usuario/iniciar-sesion",
        json={
            "email": datos_usuario["email"],
            "contrasena": datos_usuario["contrasena"],
        },
    )

    print("LOGIN:", respuesta_login.status_code, respuesta_login.json())

    token = respuesta_login.json()["token"]

    return token

def test_crear_club_y_devuelve_201(cliente, usuario_y_token):
    datos = {
        "nombre_club": "cabj",
        "avatar": "boca.png"
    }

    respuesta = cliente.post(
        "/club",
        json=datos,
        headers={"Authorization": f"Bearer {usuario_y_token}"},
    )

    assert respuesta.status_code == 201
    assert respuesta.json()["nombre_club"] == datos["nombre_club"]
    assert respuesta.json()["avatar"] == datos["avatar"]
    assert isinstance(respuesta.json()["id"], int)
    assert isinstance(respuesta.json()["id_usuario"], int)

    db = SessionLocal()

    try:
        club = db.query(Club).filter(
            Club.nombre_club == datos["nombre_club"]
        ).one()

        assert club.avatar == datos["avatar"]
        assert club.id_usuario == respuesta.json()["id_usuario"]
    finally:
        db.close()


def test_crear_club_devuelve_409_si_el_club_ya_existe(cliente, usuario_y_token):
    datos = {
        "nombre_club": "Barcelona",
        "avatar": "barcelona.png",
    }

    primera_respuesta = cliente.post(
        "/club",
        json=datos,
        headers={"Authorization": f"Bearer {usuario_y_token}"},
    )

    segunda_respuesta = cliente.post(
        "/club",
        json=datos,
        headers={"Authorization": f"Bearer {usuario_y_token}"},
    )

    assert primera_respuesta.status_code == 201
    assert segunda_respuesta.status_code == 409

    assert segunda_respuesta.json() == {
        "detail": "El club ingresado ya existe en el sistema"
    }


def test_crear_club_devuelve_400_si_faltan_datos(
    cliente,
    usuario_y_token
):
    datos = {
        "nombre_club": "",
        "avatar": "barcelona.png",
    }

    respuesta = cliente.post(
        "/club",
        json=datos,
        headers={"Authorization": f"Bearer {usuario_y_token}"},
    )

    assert respuesta.status_code == 400
    assert respuesta.json() == {
        "detail": "Datos invalidos"
    }
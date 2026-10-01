from datetime import datetime, timedelta, timezone

import jwt
import pytest
from fastapi.testclient import TestClient


from Src.app import app
from Src.config.bd import SessionLocal
from Src.config.security import ALGORITHM, SECRET_KEY
from Src.models.usuario import Usuario
from Src.models.club import Club
from Src.models.jugador import Jugador
from Src.models.comportamiento import Comportamiento


@pytest.fixture(autouse=True)
def limpiar_datos():
    db = SessionLocal()
    try:
        db.query(Jugador).delete()
        db.query(Comportamiento).delete()
        db.query(Club).delete()
        db.query(Usuario).delete()
        db.commit()
    finally:
        db.close()

    yield

    db = SessionLocal()
    try:
        db.query(Jugador).delete()
        db.query(Comportamiento).delete()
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

    token = respuesta_login.json()["token"]

    return token

def headers_con_token(token):
    return {"Authorization": f"Bearer {token}"}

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

def test_crear_club_sin_token_devuelve_401(cliente):
    respuesta = cliente.post(
        "/club",
        json={
            "nombre_club": "Independiente",
            "avatar": "independiente.png",
        },
    )

    assert respuesta.status_code == 401

def test_crear_club_con_token_invalido_devuelve_401(cliente):
    respuesta = cliente.post(
        "/club",
        json={
            "nombre_club": "Racingente",
            "avatar": "racing.png",
        },
        headers=headers_con_token("token-invalido"),
    )

    assert respuesta.status_code == 401
    assert respuesta.json() == {"detail": "Token inválido"}

def test_crear_club_con_token_expirado_devuelve_401(cliente):
    token_expirado = jwt.encode(
        {
            "sub": "1",
            "email": "ks@prueba.com",
            "exp": datetime.now(timezone.utc) - timedelta(minutes=1),
        },
        SECRET_KEY,
        algorithm=ALGORITHM,
    )

    respuesta = cliente.post(
        "/club",
        json={
            "nombre_club": "San Lamento",
            "avatar": "san-lorenzo.png",
        },
        headers=headers_con_token(token_expirado),
    )

    assert respuesta.status_code == 401
    assert respuesta.json() == {"detail": "Token expirado"}

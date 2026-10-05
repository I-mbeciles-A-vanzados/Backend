from datetime import datetime, timedelta, timezone
from unittest.mock import MagicMock

import jwt
import pytest
from fastapi.testclient import TestClient


from Src.app import app
from Src.config.bd import SessionLocal
from Src.config.security import ALGORITHM, SECRET_KEY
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
    assert isinstance(respuesta.json()["id"], int)

    db = SessionLocal()

    try:
        club = db.query(Club).filter(
            Club.nombre_club == datos["nombre_club"]
        ).one()
        assert club.avatar == datos["avatar"]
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

def crear_usuario_y_obtener_token(cliente, nombre, email):
    respuesta_registro = cliente.post(
        "/usuario/registrar",
        json={
            "nombre": nombre,
            "contrasena": "contra123",
            "email": email,
        },
    )

    assert respuesta_registro.status_code == 201

    respuesta_login = cliente.post(
        "/usuario/iniciar-sesion",
        json={
            "email": email,
            "contrasena": "contra123",
        },
    )

    assert respuesta_login.status_code == 200

    return respuesta_login.json()["token"]

def test_obtener_mis_clubes_devuelve_los_clubes_del_usuario_autenticado(cliente):
    token_usuario_a = crear_usuario_y_obtener_token(
        cliente,
        "User a",
        "usuario_a@prueba.com",
    )
    token_usuario_b = crear_usuario_y_obtener_token(
        cliente,
        "User b",
        "usuario_b@prueba.com",
    )

    respuesta_crear_a = cliente.post(
        "/club",
        json={
            "nombre_club": "Club User a",
            "avatar": "cluba.png",
        },
        headers=headers_con_token(token_usuario_a),
    )

    respuesta_crear_b = cliente.post(
        "/club",
        json={
            "nombre_club": "Club User b",
            "avatar": "clubb.png",
        },
        headers=headers_con_token(token_usuario_b),
    )

    assert respuesta_crear_a.status_code == 201
    assert respuesta_crear_b.status_code == 201

    respuesta = cliente.get(
        "/mis_clubes",
        headers=headers_con_token(token_usuario_a),
    )

    assert respuesta.status_code == 200
    assert respuesta.json() == {
        "clubs": [
            {
                "club_id": respuesta_crear_a.json()["id"],
                "nombre": "Club User a",
                "avatar": "cluba.png",
            }
        ]
    }


def test_obtener_mis_clubes_devuelve_lista_vacia_si_no_posee_clubes(
    cliente,
    usuario_y_token,
):
    respuesta = cliente.get(
        "/mis_clubes",
        headers=headers_con_token(usuario_y_token),
    )

    assert respuesta.status_code == 200
    assert respuesta.json() == {"clubs": []}


def test_obtener_mis_clubes_ignora_usuario_id_enviado_en_body(cliente):
    token_usuario_a = crear_usuario_y_obtener_token(
        cliente,
        "User a",
        "usuario_a@prueba.com",
    )
    token_usuario_b = crear_usuario_y_obtener_token(
        cliente,
        "User b",
        "usuario_b@prueba.com",
    )

    cliente.post(
        "/club",
        json={
            "nombre_club": "Club User a",
            "avatar": "cluba.png",
        },
        headers=headers_con_token(token_usuario_a),
    )

    respuesta = cliente.request(
        "GET",
        "/mis_clubes",
        headers=headers_con_token(token_usuario_b),
        json={"usuario_id": 1},
    )

    assert respuesta.status_code == 200
    assert respuesta.json() == {"clubs": []}


def test_obtener_mis_clubes_con_token_invalido_devuelve_401(cliente):
    respuesta = cliente.get(
        "/mis_clubes",
        headers=headers_con_token("token-invalido"),
    )

    assert respuesta.status_code == 401
    assert respuesta.json() == {
        "detail": "Token inválido"
    }


def test_obtener_mis_clubes_con_token_expirado_devuelve_401(cliente):
    token_expirado = jwt.encode(
        {
            "sub": "1",
            "email": "usuario@prueba.com",
            "exp": datetime.now(timezone.utc) - timedelta(minutes=1),
        },
        SECRET_KEY,
        algorithm=ALGORITHM,
    )

    respuesta = cliente.get(
        "/mis_clubes",
        headers=headers_con_token(token_expirado),
    )

    assert respuesta.status_code == 401
    assert respuesta.json() == {
        "detail": "Token expirado"
    }


def test_obtener_todos_los_clubes_devuelve_clubes_de_distintos_usuarios(
    cliente,
):
    db = SessionLocal()

    try:
        club_usuario_a = Club(
            nombre_club="Club Usuario A",
            avatar="club-a.png",
            id_usuario=1,
        )
        club_usuario_b = Club(
            nombre_club="Club Usuario B",
            avatar="club-b.png",
            id_usuario=2,
        )

        db.add_all([club_usuario_a, club_usuario_b])
        db.commit()
        db.refresh(club_usuario_a)
        db.refresh(club_usuario_b)
    finally:
        db.close()

    respuesta = cliente.get("/clubes")

    assert respuesta.status_code == 200
    assert {
        (
            club["club_id"],
            club["nombre"],
            club["avatar"],
        )
        for club in respuesta.json()["clubs"]
    } == {
        (
            club_usuario_a.id,
            "Club Usuario A",
            "club-a.png",
        ),
        (
            club_usuario_b.id,
            "Club Usuario B",
            "club-b.png",
        ),
    }


def test_obtener_todos_los_clubes_devuelve_lista_vacia_si_no_existen(
    cliente,
):
    respuesta = cliente.get("/clubes")

    assert respuesta.status_code == 200
    assert respuesta.json() == {"clubs": []}
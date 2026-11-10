from collections.abc import Callable

import pytest
from fastapi.testclient import TestClient

from Src.app import app
from Src.config.bd import SessionLocal
from Src.models.club import Club
from Src.models.usuario import Usuario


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
def headers_con_token() -> Callable[[str], dict[str, str]]:
    def crear_headers(token: str) -> dict[str, str]:
        return {"Authorization": f"Bearer {token}"}

    return crear_headers


@pytest.fixture
def crear_usuario_y_obtener_token(cliente):
    def crear_usuario(nombre: str, email: str) -> str:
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

    return crear_usuario


@pytest.fixture
def usuario_y_token(crear_usuario_y_obtener_token):
    return crear_usuario_y_obtener_token("ks", "ks@prueba.com")

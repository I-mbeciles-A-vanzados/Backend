import pytest
from fastapi.testclient import TestClient

from Src.app import app
from Src.config.bd import SessionLocal
from Src.models.comportamiento import Comportamiento
from Src.models.usuario import Usuario


@pytest.fixture(autouse=True)
def limpiar_usuarios():
    db = SessionLocal()
    try:
        db.query(Comportamiento).delete()
        db.query(Usuario).delete()
        db.commit()
    finally:
        db.close()

    yield

    db = SessionLocal()
    try:
        db.query(Comportamiento).delete()
        db.query(Usuario).delete()
        db.commit()
    finally:
        db.close()


@pytest.fixture
def cliente():
    return TestClient(app)


def test_registrarse_crea_un_usuario_y_devuelve_201(cliente):
    datos = {
        "nombre": "Martina Correa",
        "contrasena": "contrasenia",
        "email": "marticrack@email.com",
    }

    respuesta = cliente.post("/usuario/registrar", json=datos)

    assert respuesta.status_code == 201
    assert respuesta.json()["nombre"] == datos["nombre"]
    assert isinstance(respuesta.json()["id"], int)

    db = SessionLocal()
    try:
        usuario = db.query(Usuario).filter(Usuario.email == datos["email"]).one()
        assert usuario.nombre == datos["nombre"]
        assert usuario.hash_contrasena != datos["contrasena"]
    finally:
        db.close()


def test_registrarse_devuelve_400_si_faltan_datos(cliente):
    respuesta = cliente.post(
        "/usuario/registrar",
        json={
            "nombre": "",
            "contrasena": "contrasenia",
            "email": "correo@email.com",
        },
    )

    assert respuesta.status_code == 400
    assert respuesta.json() == {"detail": "Datos invalidos"}


def test_registrarse_devuelve_409_si_el_email_ya_existe(cliente):
    datos = {
        "nombre": "Martina Correa",
        "contrasena": "contrasenia",
        "email": "marticrack@email.com",
    }

    primera_respuesta = cliente.post("/usuario/registrar", json=datos)
    segunda_respuesta = cliente.post("/usuario/registrar", json=datos)

    assert primera_respuesta.status_code == 201
    assert segunda_respuesta.status_code == 409
    assert segunda_respuesta.json() == {
        "detail": "El mail ingresado ya existe en el sistema"
    }

def test_login_devuelve_200_y_token_si_las_credenciales_son_validas(cliente):
    datos = {
        "nombre": "Ana",
        "contrasena": "123456",
        "email": "ana@test.com",
    }

    registro = cliente.post("/usuario/registrar", json=datos)
    assert registro.status_code == 201

    login = cliente.post(
        "/usuario/iniciar-sesion",
        json={
            "email": "ana@test.com",
            "contrasena": "123456",
        },
    )

    assert login.status_code == 200
    assert "token" in login.json()
    assert isinstance(login.json()["token"], str)

def test_login_devuelve_400_si_la_contrasena_es_incorrecta(cliente):
    datos = {
        "nombre": "Ana",
        "contrasena": "123456",
        "email": "ana@test.com",
    }

    cliente.post("/usuario/registrar", json=datos)

    respuesta = cliente.post(
        "/usuario/iniciar-sesion",
        json={
            "email": "ana@test.com",
            "contrasena": "equivocada",
        },
    )

    assert respuesta.status_code == 400
    assert respuesta.json() == {"detail": "Email o contraseña incorrecta."}
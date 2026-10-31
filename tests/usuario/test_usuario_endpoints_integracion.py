import pytest
from fastapi.testclient import TestClient

from Src.app import app
from Src.config.bd import SessionLocal
from Src.config.security import crear_token_de_acceso
from Src.models.usuario import Usuario
from Src.config.comportamientos_default import COMPORTAMIENTOS_DEFAULT
from Src.models.comportamiento import Comportamiento
from Src.config.seed import cargar_comportamientos_default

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


@pytest.fixture
def cliente_autenticado():
    token = crear_token_de_acceso(1, "usuario1@prueba.com")

    return TestClient(
        app,
        headers={
            "Authorization": f"Bearer {token}",
        },
    )


def test_registrarse_crea_un_usuario_y_devuelve_201(cliente):
    datos = {
        "nombre": "Martina Correa",
        "contrasena": "contrasenia",
        "email": "marticrack@email.com",
    }

    respuesta = cliente.post("/usuario/registrar", json=datos)

    assert respuesta.status_code == 201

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


def test_obtener_comportamientos_devuelve_los_tres_defaults_si_el_usuario_no_tiene_propios(
    cliente_autenticado,
):
    db = SessionLocal()

    try:
        cargar_comportamientos_default(db)
    finally:
        db.close()

    respuesta = cliente_autenticado.get("/usuario/comportamientos")

    assert respuesta.status_code == 200

    comportamientos = respuesta.json()["comportamientos"]

    assert len(comportamientos) == 3

    assert [
        comportamiento["nombre"]
        for comportamiento in comportamientos
    ] == [
        nombre
        for nombre, _ in COMPORTAMIENTOS_DEFAULT
    ]

    for comportamiento in comportamientos:
        assert set(comportamiento) == {
            "comportamiento_id",
            "nombre",
            "codigo",
            "es_default",
        }
        assert isinstance(comportamiento["comportamiento_id"], int)
        assert isinstance(comportamiento["nombre"], str)
        assert isinstance(comportamiento["codigo"], str)
        assert comportamiento["es_default"] is True


def test_obtener_comportamientos_devuelve_propios_y_defaults(cliente_autenticado):
    db = SessionLocal()

    try:
        cargar_comportamientos_default(db)

        propio = Comportamiento(
            id_usuario=1,
            nombre="Comportamiento propio",
            codigo="def comportamiento(): pass",
        )

        db.add(propio)
        db.commit()
        db.refresh(propio)

        propio_id = propio.id
    finally:
        db.close()

    respuesta = cliente_autenticado.get("/usuario/comportamientos")

    assert respuesta.status_code == 200

    comportamientos = respuesta.json()["comportamientos"]

    assert len(comportamientos) == 4

    defaults = [
        c for c in comportamientos if c["es_default"] is True
    ]
    propios = [
        c for c in comportamientos if c["es_default"] is False
    ]

    assert len(defaults) == 3
    assert len(propios) == 1

    assert propios[0] == {
        "comportamiento_id": propio_id,
        "nombre": "Comportamiento propio",
        "codigo": "def comportamiento(): pass",
        "es_default": False,
    }

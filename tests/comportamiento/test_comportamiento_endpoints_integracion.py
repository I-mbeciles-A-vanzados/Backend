import pytest
from fastapi.testclient import TestClient

from Src.app import app
from Src.config.bd import SessionLocal
from Src.config.security import crear_token_de_acceso
from Src.models.comportamiento import Comportamiento
from Src.models.usuario import Usuario


USUARIO_ID = 9001
EMAIL = "test.comportamiento@example.com"


@pytest.fixture
def cliente():
    return TestClient(app)


@pytest.fixture
def usuario_prueba():
    db = SessionLocal()

    try:
        # Limpiar posibles datos anteriores de este usuario.
        db.query(Comportamiento).filter(
            Comportamiento.id_usuario == USUARIO_ID
        ).delete(synchronize_session=False)

        usuario_anterior = db.query(Usuario).filter(
            Usuario.id == USUARIO_ID
        ).first()

        if usuario_anterior:
            db.delete(usuario_anterior)
            db.commit()

        usuario = Usuario(
            id=USUARIO_ID,
            nombre="Usuario de prueba",
            email=EMAIL,
            hash_contrasena="hash_de_prueba",
        )
        db.add(usuario)
        db.commit()

        yield usuario

    finally:
        db.query(Comportamiento).filter(
            Comportamiento.id_usuario == USUARIO_ID
        ).delete(synchronize_session=False)

        usuario = db.query(Usuario).filter(
            Usuario.id == USUARIO_ID
        ).first()

        if usuario:
            db.delete(usuario)

        db.commit()
        db.close()


@pytest.fixture
def headers(usuario_prueba):
    token = crear_token_de_acceso(USUARIO_ID, EMAIL)

    return {"Authorization": f"Bearer {token}"}


def datos_request(nombre="Buscar pelota", codigo=None):
    if codigo is None:
        codigo = "def comportamiento():\n    return 1"

    return {
        "nombre_comportamiento": nombre,
        "codigo_python": codigo,
    }


def test_crear_comportamiento_persiste_en_bd(cliente, headers):
    response = cliente.post(
        "/usuario/comportamientos",
        json=datos_request(),
        headers=headers,
    )

    assert response.status_code == 201

    body = response.json()
    assert body["id_usuario"] == USUARIO_ID
    assert body["nombre_comportamiento"] == "Buscar pelota"
    assert body["codigo_python"] == (
        "def comportamiento():\n    return 1"
    )
    assert "comportamiento_id" in body

    db = SessionLocal()
    try:
        guardado = db.query(Comportamiento).filter(
            Comportamiento.id == body["comportamiento_id"]
        ).first()

        assert guardado is not None
        assert guardado.id_usuario == USUARIO_ID
        assert guardado.nombre == "Buscar pelota"
        assert guardado.codigo == "def comportamiento():\n    return 1"
    finally:
        db.close()


def test_crear_comportamiento_duplicado_devuelve_409(
    cliente, headers
):
    primera = cliente.post(
        "/usuario/comportamientos",
        json=datos_request(),
        headers=headers,
    )

    assert primera.status_code == 201

    segunda = cliente.post(
        "/usuario/comportamientos",
        json=datos_request(),
        headers=headers,
    )

    assert segunda.status_code == 409


def test_crear_comportamiento_con_codigo_invalido_devuelve_400(
    cliente, headers
):
    response = cliente.post(
        "/usuario/comportamientos",
        json=datos_request(
            codigo="def comportamiento(:",
        ),
        headers=headers,
    )

    assert response.status_code == 400
    assert "detail" in response.json()


def test_crear_comportamiento_sin_token_devuelve_401(cliente):
    response = cliente.post(
        "/usuario/comportamientos",
        json=datos_request(),
    )

    assert response.status_code == 401
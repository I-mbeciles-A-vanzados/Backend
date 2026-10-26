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
        db.query(Usuario).delete()
        db.commit()
    finally:
        db.close()

    yield

    db = SessionLocal()
    try:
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

    cuerpo = respuesta.json()

    assert "comportamientos" in cuerpo
    assert len(cuerpo["comportamientos"]) == 3

    assert [
        comportamiento["nombre"]
        for comportamiento in cuerpo["comportamientos"]
    ] == [
        nombre
        for nombre, _ in COMPORTAMIENTOS_DEFAULT
    ]

    for comportamiento in cuerpo["comportamientos"]:
        assert set(comportamiento) == {
            "comportamiento_id",
            "nombre",
            "codigo",
        }
        assert isinstance(comportamiento["comportamiento_id"], int)
        assert isinstance(comportamiento["nombre"], str)
        assert isinstance(comportamiento["codigo"], str)


def test_obtener_comportamientos_devuelve_los_propios_si_el_usuario_tiene(
    cliente_autenticado,
):
    db = SessionLocal()

    propio = Comportamiento(
        id_usuario=1,
        nombre="Comportamiento propio",
        codigo="def comportamiento(): pass",
    )

    db.add(propio)
    db.commit()
    db.refresh(propio)
    propio_id = propio.id
    db.close()

    respuesta = cliente_autenticado.get("/usuario/comportamientos")

    assert respuesta.status_code == 200
    assert respuesta.json() == {
        "comportamientos": [
            {
                "comportamiento_id": propio_id,
                "nombre": "Comportamiento propio",
                "codigo": "def comportamiento(): pass",
            }
        ]
    }
import textwrap

import pytest

from Src.config.bd import SessionLocal
from Src.models.comportamiento import Comportamiento

# Código válido según el validador de comportamientos.
CODIGO_VALIDO = "def comportamiento():\n    obtener_mi_posicion()"

# Código sintácticamente válido, pero rechazado por el validador.
CODIGO_INVALIDO = "def comportamiento(): pass"

@pytest.fixture
def comportamiento_propio_db():
    db = SessionLocal()

    try:
        db.query(Comportamiento).filter(
            Comportamiento.id_usuario == 1,
            Comportamiento.nombre.like("test_put_%"),
        ).delete(synchronize_session=False)
        db.commit()

        comportamiento = Comportamiento(
            id_usuario=1,
            nombre="test_put_original",
            codigo=CODIGO_VALIDO,
        )

        db.add(comportamiento)
        db.commit()
        db.refresh(comportamiento)

        yield comportamiento.id

    finally:
        db.query(Comportamiento).filter(
            Comportamiento.id_usuario == 1,
            Comportamiento.nombre.like("test_put_%"),
        ).delete(synchronize_session=False)
        db.commit()
        db.close()


def test_actualizar_comportamiento_devuelve_200_y_conserva_identificadores(
    cliente_autenticado,
    comportamiento_propio_db,
):
    db = SessionLocal()

    try:
        original = db.get(Comportamiento, comportamiento_propio_db)
        assert original is not None

        id_original = original.id
        id_usuario_original = original.id_usuario
    finally:
        db.close()

    codigo_nuevo = CODIGO_VALIDO

    respuesta = cliente_autenticado.put(
        f"/usuario/comportamientos/{comportamiento_propio_db}",
        json={
            "nombre": "test_put_actualizado",
            "codigo": codigo_nuevo,
        },
    )

    assert respuesta.status_code == 200, respuesta.text

    cuerpo = respuesta.json()

    assert cuerpo["comportamiento_id"] == id_original
    assert cuerpo["nombre"] == "test_put_actualizado"
    assert cuerpo["codigo"] == codigo_nuevo

    db = SessionLocal()

    try:
        actualizado = db.get(Comportamiento, id_original)

        assert actualizado is not None
        assert actualizado.id == id_original
        assert actualizado.id_usuario == id_usuario_original
        assert actualizado.nombre == "test_put_actualizado"
        assert actualizado.codigo == codigo_nuevo
    finally:
        db.close()


def test_actualizar_comportamiento_devuelve_403_si_es_de_otro_usuario(
    cliente_autenticado,
):
    db = SessionLocal()

    try:
        otro = Comportamiento(
            id_usuario=2,
            nombre="test_put_otro_usuario",
            codigo=CODIGO_VALIDO,
        )

        db.add(otro)
        db.commit()
        db.refresh(otro)

        otro_id = otro.id
    finally:
        db.close()

    respuesta = cliente_autenticado.put(
        f"/usuario/comportamientos/{otro_id}",
        json={
            "nombre": "test_put_no_autorizado",
            "codigo": CODIGO_VALIDO,
        },
    )

    assert respuesta.status_code == 403, respuesta.text

    db = SessionLocal()

    try:
        sin_modificar = db.get(Comportamiento, otro_id)

        assert sin_modificar is not None
        assert sin_modificar.id_usuario == 2
        assert sin_modificar.nombre == "test_put_otro_usuario"
        assert sin_modificar.codigo == CODIGO_VALIDO
    finally:
        db.query(Comportamiento).filter(
            Comportamiento.id == otro_id
        ).delete(synchronize_session=False)
        db.commit()
        db.close()


def test_actualizar_comportamiento_devuelve_403_si_es_default(
    cliente_autenticado,
):
    db = SessionLocal()

    try:
        cargar_comportamientos_default(db)

        comportamiento_default = (
            db.query(Comportamiento)
            .filter(Comportamiento.id_usuario == 0)
            .first()
        )

        assert comportamiento_default is not None

        comportamiento_id = comportamiento_default.id
        nombre_original = comportamiento_default.nombre
        codigo_original = comportamiento_default.codigo
    finally:
        db.close()

    respuesta = cliente_autenticado.put(
        f"/usuario/comportamientos/{comportamiento_id}",
        json={
            "nombre": "test_put_default_modificado",
            "codigo": CODIGO_VALIDO,
        },
    )

    assert respuesta.status_code == 403, respuesta.text

    db = SessionLocal()

    try:
        comportamiento = db.get(Comportamiento, comportamiento_id)

        assert comportamiento is not None
        assert comportamiento.nombre == nombre_original
        assert comportamiento.codigo == codigo_original
        assert comportamiento.id_usuario == 0
    finally:
        db.close()


def test_actualizar_comportamiento_devuelve_409_si_nombre_duplicado(
    cliente_autenticado,
    comportamiento_propio_db,
):
    db = SessionLocal()

    try:
        duplicado = Comportamiento(
            id_usuario=1,
            nombre="test_put_duplicado",
            codigo=CODIGO_VALIDO,
        )

        db.add(duplicado)
        db.commit()
    finally:
        db.close()

    respuesta = cliente_autenticado.put(
        f"/usuario/comportamientos/{comportamiento_propio_db}",
        json={
            "nombre": "test_put_duplicado",
            "codigo": CODIGO_VALIDO,
        },
    )

    assert respuesta.status_code == 409, respuesta.text

    db = SessionLocal()

    try:
        original = db.get(Comportamiento, comportamiento_propio_db)

        assert original is not None
        assert original.nombre == "test_put_original"
        assert original.codigo == CODIGO_VALIDO
    finally:
        db.query(Comportamiento).filter(
            Comportamiento.id_usuario == 1,
            Comportamiento.nombre == "test_put_duplicado",
        ).delete(synchronize_session=False)
        db.commit()
        db.close()


def test_actualizar_comportamiento_permite_mismo_nombre_en_otro_usuario(
    cliente_autenticado,
    comportamiento_propio_db,
):
    db = SessionLocal()

    try:
        otro = Comportamiento(
            id_usuario=2,
            nombre="test_put_nombre_compartido",
            codigo=CODIGO_VALIDO,
        )

        db.add(otro)
        db.commit()
    finally:
        db.close()

    respuesta = cliente_autenticado.put(
        f"/usuario/comportamientos/{comportamiento_propio_db}",
        json={
            "nombre": "test_put_nombre_compartido",
            "codigo": CODIGO_VALIDO,
        },
    )

    assert respuesta.status_code == 200, respuesta.text

    db = SessionLocal()

    try:
        propio = db.get(Comportamiento, comportamiento_propio_db)

        assert propio is not None
        assert propio.nombre == "test_put_nombre_compartido"

        otro = db.query(Comportamiento).filter(
            Comportamiento.id_usuario == 2,
            Comportamiento.nombre == "test_put_nombre_compartido",
        ).one()

        assert otro.id_usuario == 2
    finally:
        db.query(Comportamiento).filter(
            Comportamiento.id_usuario == 2,
            Comportamiento.nombre == "test_put_nombre_compartido",
        ).delete(synchronize_session=False)
        db.commit()
        db.close()


def test_actualizar_comportamiento_rechaza_codigo_python_invalido(
    cliente_autenticado,
    comportamiento_propio_db,
):
    respuesta = cliente_autenticado.put(
        f"/usuario/comportamientos/{comportamiento_propio_db}",
        json={
            "nombre": "test_put_codigo_invalido",
            "codigo": "def comportamiento(:",
        },
    )

    assert respuesta.status_code == 400, respuesta.text

    db = SessionLocal()

    try:
        original = db.get(Comportamiento, comportamiento_propio_db)

        assert original is not None
        assert original.nombre == "test_put_original"
        assert original.codigo == CODIGO_VALIDO
    finally:
        db.close()
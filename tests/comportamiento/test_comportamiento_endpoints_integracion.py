import pytest
from fastapi.testclient import TestClient

from Src.app import app
from Src.config.bd import SessionLocal
from Src.config.security import crear_token_de_acceso
from Src.models.comportamiento import Comportamiento
from Src.models.usuario import Usuario
from Src.config.seed import cargar_comportamientos_default

USUARIO_ID = 9001
EMAIL = "test.comportamiento@example.com"
# Código válido según el validador de comportamientos.
CODIGO_VALIDO = "def comportamiento():\n    obtener_mi_posicion()"

# Código sintácticamente válido, pero rechazado por el validador.
CODIGO_INVALIDO = "def comportamiento(): pass"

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

@pytest.fixture(autouse=True)
def limpiar_usuarios():
    db = SessionLocal()
    try:
        db.query(Comportamiento).filter(Comportamiento.id_usuario != 0).delete()
        db.query(Usuario).delete()
        db.commit()
    finally:
        db.close()

    yield

    db = SessionLocal()
    try:
        db.query(Comportamiento).filter(Comportamiento.id_usuario != 0).delete()
        db.query(Usuario).delete()
        db.commit()
    finally:
        db.close()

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
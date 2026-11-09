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

OTRO_USUARIO_ID = 9002

CODIGO_VALIDO = "def comportamiento():\n    obtener_mi_posicion()"

CODIGO_INVALIDO = "def comportamiento(): pass"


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
def otro_usuario():
    db = SessionLocal()

    try:
        usuario = db.query(Usuario).filter(
            Usuario.id == OTRO_USUARIO_ID
        ).first()

        if usuario is None:
            usuario = Usuario(
                id=OTRO_USUARIO_ID,
                nombre="Otro usuario",
                email="otro.usuario@example.com",
                hash_contrasena="hash_de_prueba",
            )
            db.add(usuario)
            db.commit()

        yield usuario

    finally:
        db.query(Comportamiento).filter(
            Comportamiento.id_usuario == OTRO_USUARIO_ID
        ).delete(synchronize_session=False)

        usuario = db.query(Usuario).filter(
            Usuario.id == OTRO_USUARIO_ID
        ).first()

        if usuario:
            db.delete(usuario)

        db.commit()
        db.close()


@pytest.fixture
def headers(usuario_prueba):
    token = crear_token_de_acceso(USUARIO_ID, EMAIL)

    return {"Authorization": f"Bearer {token}"}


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

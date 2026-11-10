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

def test_eliminar_comportamiento_persiste_en_bd(cliente, headers, usuario_prueba):
    db = SessionLocal()

    try:
        comportamiento = Comportamiento(
            id_usuario=USUARIO_ID,
            nombre="Buscar pelota",
            codigo="def comportamiento():\n    return 1",
        )
        db.add(comportamiento)
        db.commit()

        comportamiento_id = comportamiento.id
    finally:
        db.close()

    response = cliente.delete(
        f"/usuario/comportamientos/{comportamiento_id}",
        headers=headers,
    )

    assert response.status_code == 200
    assert response.json() == {
        "mensaje": "Comportamiento eliminado exitosamente"
    }

    db = SessionLocal()
    try:
        eliminado = db.query(Comportamiento).filter(
            Comportamiento.id == comportamiento_id
        ).first()

        assert eliminado is None
    finally:
        db.close()


def test_eliminar_comportamiento_inexistente_devuelve_404(
    cliente, headers, usuario_prueba
):
    response = cliente.delete(
        "/usuario/comportamientos/999999",
        headers=headers,
    )

    assert response.status_code == 404


def test_eliminar_comportamiento_de_otro_usuario_devuelve_403(
    cliente, headers, usuario_prueba, otro_usuario
):
    db = SessionLocal()

    try:
        comportamiento = Comportamiento(
            id_usuario=OTRO_USUARIO_ID,
            nombre="Comportamiento ajeno",
            codigo="def comportamiento():\n    return 1",
        )
        db.add(comportamiento)
        db.commit()

        comportamiento_id = comportamiento.id
    finally:
        db.close()

    response = cliente.delete(
        f"/usuario/comportamientos/{comportamiento_id}",
        headers=headers,
    )

    assert response.status_code == 403

    db = SessionLocal()
    try:
        existente = db.query(Comportamiento).filter(
            Comportamiento.id == comportamiento_id
        ).first()

        assert existente is not None
    finally:
        db.close()


def test_eliminar_comportamiento_sin_token_devuelve_401(
    cliente, usuario_prueba
):
    response = cliente.delete(
        "/usuario/comportamientos/10",
    )

    assert response.status_code == 401

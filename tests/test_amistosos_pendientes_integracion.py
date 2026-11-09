import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from Src.app import app
from Src.config.bd import Base, get_db
from Src.config.security import crear_token_de_acceso
from Src.models.club import Club
from Src.models.partido import Partido


@pytest.fixture
def entorno(monkeypatch):
    motor = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )

    def obtener_db_de_prueba():
        with Session(motor) as db:
            yield db

    try:
        Base.metadata.create_all(motor)
        with monkeypatch.context() as cambios:
            cambios.setitem(app.dependency_overrides, get_db, obtener_db_de_prueba)
            with TestClient(app) as cliente, Session(motor) as db:
                yield cliente, db
    finally:
        motor.dispose()


def headers_con_token(id_usuario):
    token = crear_token_de_acceso(id_usuario, f"usuario{id_usuario}@prueba.com")
    return {"Authorization": f"Bearer {token}"}


def crear_club_consultado(db):
    db.add(Club(id=10, id_usuario=1, nombre_club="Local", avatar="local.png"))
    db.commit()


def test_lista_amistosos_pendientes_enviados_y_recibidos(entorno):
    cliente, db = entorno
    crear_club_consultado(db)
    db.add_all([
        Club(id=20, id_usuario=2, nombre_club="Visitante"),
        Club(id=30, id_usuario=3, nombre_club="Tercero", avatar="tercero.png"),
    ])
    db.flush()
    db.add_all([
        Partido(
            id=40, tipo="AMISTOSO", estado="PENDIENTE",
            club_creador_id=10, club_invitado_id=30,
        ),
        Partido(
            id=20, tipo="AMISTOSO", estado="PENDIENTE",
            club_creador_id=20, club_invitado_id=10,
        ),
        Partido(
            id=10, tipo="AMISTOSO", estado="PENDIENTE",
            club_creador_id=10, club_invitado_id=20,
        ),
        Partido(
            id=30, tipo="AMISTOSO", estado="RECHAZADO",
            club_creador_id=10, club_invitado_id=20,
        ),
        Partido(
            id=50, tipo="LIGA", estado="PENDIENTE",
            club_creador_id=20, club_invitado_id=10,
        ),
        Partido(
            id=60, tipo="AMISTOSO", estado="PENDIENTE",
            club_creador_id=20, club_invitado_id=30,
        ),
    ])
    db.commit()

    respuesta = cliente.get("/amistosos/10/pendientes", headers=headers_con_token(1))

    local = {"club_id": 10, "nombre": "Local", "avatar": "local.png"}
    visitante = {"club_id": 20, "nombre": "Visitante", "avatar": ""}
    tercero = {"club_id": 30, "nombre": "Tercero", "avatar": "tercero.png"}
    assert respuesta.status_code == 200
    assert respuesta.json() == {
        "enviadas": [
            {
                "amistoso_id": 10,
                "tipo": "AMISTOSO",
                "estado": "PENDIENTE",
                "club_creador": local,
                "club_invitado": visitante,
            },
            {
                "amistoso_id": 40,
                "tipo": "AMISTOSO",
                "estado": "PENDIENTE",
                "club_creador": local,
                "club_invitado": tercero,
            },
        ],
        "recibidas": [
            {
                "amistoso_id": 20,
                "tipo": "AMISTOSO",
                "estado": "PENDIENTE",
                "club_creador": visitante,
                "club_invitado": local,
            },
        ],
    }


def test_devuelve_listas_vacias_si_no_hay_pendientes(entorno):
    cliente, db = entorno
    crear_club_consultado(db)

    respuesta = cliente.get("/amistosos/10/pendientes", headers=headers_con_token(1))

    assert respuesta.status_code == 200
    assert respuesta.json() == {"enviadas": [], "recibidas": []}


def test_rechaza_otro_usuario_aunque_envie_el_id_del_dueno(entorno):
    cliente, db = entorno
    crear_club_consultado(db)

    respuesta = cliente.get(
        "/amistosos/10/pendientes",
        params={"usuario_id": 1},
        headers=headers_con_token(2),
    )

    assert respuesta.status_code == 403
    assert respuesta.json() == {"detail": "No tienes acceso a este club"}


def test_devuelve_404_si_el_club_no_existe(entorno):
    cliente, _ = entorno

    respuesta = cliente.get("/amistosos/10/pendientes", headers=headers_con_token(1))

    assert respuesta.status_code == 404
    assert respuesta.json() == {"detail": "El club no existe"}


@pytest.mark.parametrize(
    "headers",
    [
        pytest.param({}, id="sin-token"),
        pytest.param({"Authorization": "Bearer token-invalido"}, id="token-invalido"),
    ],
)
def test_rechaza_peticiones_sin_autenticacion_valida(entorno, headers):
    cliente, db = entorno
    crear_club_consultado(db)

    respuesta = cliente.get("/amistosos/10/pendientes", headers=headers)

    assert respuesta.status_code == 401

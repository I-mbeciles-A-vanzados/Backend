from datetime import datetime, timedelta, timezone
from unittest.mock import MagicMock

import jwt
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool


from Src.app import app
from Src.config.bd import Base, SessionLocal, get_db
from Src.config.security import ALGORITHM, SECRET_KEY
from Src.models.usuario import Usuario
from Src.models.club import Club
from Src.models.ligas import EstadisticasClub, Liga
from Src.models.partido import Partido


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


@pytest.fixture
def cliente_con_db_en_memoria():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(bind=engine)
    test_session = sessionmaker(bind=engine)
    override_previo = app.dependency_overrides.get(get_db)

    def obtener_sesion_de_prueba():
        db = test_session()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = obtener_sesion_de_prueba

    try:
        with TestClient(app) as cliente:
            yield cliente, test_session
    finally:
        if override_previo is None:
            app.dependency_overrides.pop(get_db, None)
        else:
            app.dependency_overrides[get_db] = override_previo
        engine.dispose()


def test_ranking_global_usa_ligas_publicas_y_ordena_clubes(
    cliente_con_db_en_memoria,
):
    cliente, test_session = cliente_con_db_en_memoria
    with test_session() as db:
        clubes = [
            Club(nombre_club=nombre, avatar=f"{nombre}.png", id_usuario=1)
            for nombre in (
                "Campeon",
                "Defensa",
                "Mas Goles",
                "Alfa",
                "Zulu",
                "Privado",
                "Sin Partidos",
            )
        ]
        db.add_all(clubes)
        db.flush()

        liga_publica = Liga(
            nombre_liga="Publica",
            duracion_partido=10,
            min_equipos=2,
            max_equipos=8,
            privada=False,
            creador_club_id=clubes[0].id,
        )
        segunda_liga_publica = Liga(
            nombre_liga="Segunda publica",
            duracion_partido=10,
            min_equipos=2,
            max_equipos=8,
            privada=False,
            creador_club_id=clubes[0].id,
        )
        liga_privada = Liga(
            nombre_liga="Privada",
            duracion_partido=10,
            min_equipos=2,
            max_equipos=8,
            privada=True,
            creador_club_id=clubes[5].id,
        )
        db.add_all([liga_publica, segunda_liga_publica, liga_privada])
        db.flush()

        estadisticas = [
            (liga_publica, clubes[0], 7, 6, 3),
            (segunda_liga_publica, clubes[0], 5, 4, 1),
            (liga_publica, clubes[1], 10, 10, 3),
            (liga_publica, clubes[2], 10, 9, 7),
            (liga_publica, clubes[3], 10, 8, 6),
            (liga_publica, clubes[4], 10, 8, 6),
            (liga_privada, clubes[5], 99, 20, 0),
        ]
        db.add_all(
            [
                EstadisticasClub(
                    liga_id=liga.id,
                    club_id=club.id,
                    partidos_jugados=1,
                    puntos=puntos,
                    goles_a_favor=goles_a_favor,
                    goles_en_contra=goles_en_contra,
                )
                for liga, club, puntos, goles_a_favor, goles_en_contra
                in estadisticas
            ]
        )
        db.add(
            Partido(
                tipo="AMISTOSO",
                estado="FINALIZADO",
                club_creador_id=clubes[5].id,
                club_invitado_id=clubes[6].id,
                goles_club_creador=50,
                goles_club_invitado=0,
            )
        )
        db.commit()

    respuesta = cliente.get("/ranking")

    assert respuesta.status_code == 200
    ranking = respuesta.json()["clubs"]
    assert [
        (
            club["nombre"],
            club["puntos"],
            club["goles_a_favor"],
            club["goles_en_contra"],
            club["diferencia_de_goles"],
        )
        for club in ranking
    ] == [
        ("Campeon", 12, 10, 4, 6),
        ("Defensa", 10, 10, 3, 7),
        ("Mas Goles", 10, 9, 7, 2),
        ("Alfa", 10, 8, 6, 2),
        ("Zulu", 10, 8, 6, 2),
        ("Privado", 0, 0, 0, 0),
        ("Sin Partidos", 0, 0, 0, 0),
    ]
    assert all(
        set(club) == {
            "club_id",
            "nombre",
            "avatar",
            "puntos",
            "goles_a_favor",
            "goles_en_contra",
            "diferencia_de_goles",
        }
        for club in ranking
    )
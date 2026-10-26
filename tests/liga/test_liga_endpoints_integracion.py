import pytest
from fastapi.testclient import TestClient

from Src.app import app
from Src.config.bd import SessionLocal
from Src.config.security import crear_token_de_acceso
from Src.models.club import Club
from Src.models.comportamiento import Comportamiento
from Src.models.jugador import Jugador
from Src.models.ligas import ClubesEnLiga, Liga, SeleccionLiga
from Src.models.usuario import Usuario


@pytest.fixture(autouse=True)
def limpiar_datos():
    db = SessionLocal()
    try:
        db.query(SeleccionLiga).delete()
        db.query(ClubesEnLiga).delete()
        db.query(Liga).delete()
        db.query(Jugador).delete()
        db.query(Comportamiento).filter(Comportamiento.id_usuario != 0).delete()
        db.query(Club).delete()
        db.query(Usuario).filter(Usuario.id != 0).delete()
        db.commit()
    finally:
        db.close()

    yield

    db = SessionLocal()
    try:
        db.query(SeleccionLiga).delete()
        db.query(ClubesEnLiga).delete()
        db.query(Liga).delete()
        db.query(Jugador).delete()
        db.query(Comportamiento).filter(Comportamiento.id_usuario != 0).delete()
        db.query(Club).delete()
        db.query(Usuario).filter(Usuario.id != 0).delete()
        db.commit()
    finally:
        db.close()


@pytest.fixture
def cliente():
    return TestClient(app)


def headers_con_token(usuario_id):
    token = crear_token_de_acceso(
        usuario_id,
        f"usuario{usuario_id}@prueba.com",
    )
    return {"Authorization": f"Bearer {token}"}


def preparar_club_con_seleccion(usuario_id=1):
    db = SessionLocal()
    try:
        db.add(
            Usuario(
                id=usuario_id,
                nombre=f"Usuario {usuario_id}",
                email=f"usuario{usuario_id}@prueba.com",
                hash_contrasena="hash",
            )
        )
        club = Club(
            nombre_club=f"Club {usuario_id}",
            avatar="club.png",
            id_usuario=usuario_id,
        )
        db.add(club)
        db.flush()

        jugadores = [
            Jugador(
                nombre_jugador=f"Jugador {dorsal}",
                dorsal=dorsal,
                power=60,
                agility=60,
                control=60,
                speed=60,
                strength=60,
                id_club=club.id,
            )
            for dorsal in range(1, 7)
        ]
        db.add_all(jugadores)
        db.commit()
        db.refresh(club)

        comportamiento = db.query(Comportamiento).filter(
            Comportamiento.id_usuario == 0
        ).first()

        return club.id, [jugador.id for jugador in jugadores], comportamiento.id
    finally:
        db.close()


def datos_liga(club_id, ids_jugadores, comportamiento_id):
    return {
        "nombre_liga": "Liga Apertura",
        "duracion_partido": 90,
        "min_equipos": 3,
        "max_equipos": 8,
        "privada": False,
        "club_id": club_id,
        "seleccion": {
            "titulares": [
                {
                    "id_jugador": jugador_id,
                    "id_comportamiento": comportamiento_id,
                }
                for jugador_id in ids_jugadores[:3]
            ],
            "suplentes": [
                {"id_jugador": jugador_id}
                for jugador_id in ids_jugadores[3:]
            ],
        },
    }


def test_crear_liga_devuelve_201_y_persiste_la_seleccion(cliente):
    club_id, ids_jugadores, comportamiento_id = preparar_club_con_seleccion()

    respuesta = cliente.post(
        "/Ligas",
        json=datos_liga(club_id, ids_jugadores, comportamiento_id),
        headers=headers_con_token(1),
    )

    assert respuesta.status_code == 201
    cuerpo = respuesta.json()
    assert cuerpo["nombre_liga"] == "Liga Apertura"
    assert cuerpo["estado"] == "ABIERTA"
    assert isinstance(cuerpo["liga_id"], int)

    db = SessionLocal()
    try:
        liga = db.query(Liga).filter(Liga.id == cuerpo["liga_id"]).one()
        assert liga.creador_club_id == club_id
        assert db.query(ClubesEnLiga).filter(
            ClubesEnLiga.liga_id == liga.id
        ).count() == 1
        selecciones = db.query(SeleccionLiga).filter(
            SeleccionLiga.liga_id == liga.id
        ).all()
        assert len(selecciones) == 6
        assert sum(seleccion.es_titular for seleccion in selecciones) == 3
        assert {
            seleccion.id_comportamiento
            for seleccion in selecciones
            if seleccion.es_titular
        } == {comportamiento_id}
    finally:
        db.close()


def test_crear_liga_devuelve_400_si_los_datos_de_negocio_son_invalidos(cliente):
    club_id, ids_jugadores, comportamiento_id = preparar_club_con_seleccion()
    datos = datos_liga(club_id, ids_jugadores, comportamiento_id)
    datos["min_equipos"] = 2

    respuesta = cliente.post(
        "/Ligas",
        json=datos,
        headers=headers_con_token(1),
    )

    assert respuesta.status_code == 400
    assert respuesta.json() == {"detail": "datos inválidos"}


def test_crear_liga_devuelve_409_si_el_nombre_ya_existe(cliente):
    club_id, ids_jugadores, comportamiento_id = preparar_club_con_seleccion()
    datos = datos_liga(club_id, ids_jugadores, comportamiento_id)

    primera_respuesta = cliente.post(
        "/Ligas",
        json=datos,
        headers=headers_con_token(1),
    )
    segunda_respuesta = cliente.post(
        "/Ligas",
        json=datos,
        headers=headers_con_token(1),
    )

    assert primera_respuesta.status_code == 201
    assert segunda_respuesta.status_code == 409
    assert segunda_respuesta.json() == {
        "detail": "El nombre de la liga ya existe"
    }


def test_crear_liga_devuelve_400_si_el_club_no_pertenece_al_usuario(cliente):
    club_id, ids_jugadores, comportamiento_id = preparar_club_con_seleccion(2)

    respuesta = cliente.post(
        "/Ligas",
        json=datos_liga(club_id, ids_jugadores, comportamiento_id),
        headers=headers_con_token(1),
    )

    assert respuesta.status_code == 400
    assert respuesta.json() == {"detail": "datos inválidos"}


def test_crear_liga_sin_token_devuelve_401(cliente):
    respuesta = cliente.post("/Ligas", json={})

    assert respuesta.status_code == 401


def test_crear_liga_con_token_invalido_devuelve_401(cliente):
    respuesta = cliente.post(
        "/Ligas",
        json={},
        headers={"Authorization": "Bearer token-invalido"},
    )

    assert respuesta.status_code == 401
    assert respuesta.json() == {"detail": "Token inválido"}


def test_crear_liga_sin_seleccion_devuelve_422(cliente):
    club_id, _, _ = preparar_club_con_seleccion()

    respuesta = cliente.post(
        "/Ligas",
        json={
            "nombre_liga": "Liga Apertura",
            "duracion_partido": 90,
            "min_equipos": 3,
            "max_equipos": 8,
            "club_id": club_id,
        },
        headers=headers_con_token(1),
    )

    assert respuesta.status_code == 422
    assert respuesta.json()["detail"][0]["loc"] == ["body", "seleccion"]


# helper que luego paso a confest.py cuando se mergee
def preparar_liga_para_abandono(
    cliente,
    agregar_club_secundario=True,
):
    # usuario 1 crea la liga
    club_creador_id, ids_jugadores, comportamiento_id = (
        preparar_club_con_seleccion(1)
    )

    # El usuario 2 tendrá otro club que podra abandonar la liga
    club_secundario_id, _, _ = preparar_club_con_seleccion(2)

    respuesta = cliente.post(
        "/Ligas",
        json=datos_liga(
            club_creador_id,
            ids_jugadores,
            comportamiento_id,
        ),
        headers=headers_con_token(1),
    )

    assert respuesta.status_code == 201
    liga_id = respuesta.json()["liga_id"]

    db = SessionLocal()
    try:
        if agregar_club_secundario:
            db.add(
                ClubesEnLiga(
                    liga_id=liga_id,
                    club_id=club_secundario_id,
                )
            )
            db.commit()
    finally:
        db.close()

    return liga_id, club_creador_id, club_secundario_id



def test_abandonar_liga_devuelve_200_y_elimina_la_relacion(cliente):
    liga_id, _, club_id = preparar_liga_para_abandono(cliente)

    respuesta = cliente.delete(
        f"/ligas/{liga_id}/{club_id}",
        headers=headers_con_token(2),
    )

    assert respuesta.status_code == 200
    assert respuesta.json() == {
        "message": "Abandonaste la liga exitosamente"
    }

    db = SessionLocal()
    try:
        relacion = db.query(ClubesEnLiga).filter(
            ClubesEnLiga.liga_id == liga_id,
            ClubesEnLiga.club_id == club_id,
        ).first()

        assert relacion is None
    finally:
        db.close()


def test_abandonar_liga_devuelve_404_si_no_existe(cliente):
    _, _, club_id = preparar_liga_para_abandono(cliente)

    respuesta = cliente.delete(
        f"/ligas/999999/{club_id}",
        headers=headers_con_token(2),
    )

    assert respuesta.status_code == 404
    assert respuesta.json() == {
        "detail": "Liga no encontrada"
    }



def test_abandonar_liga_devuelve_409_si_es_el_creador(cliente):
    liga_id, club_creador_id, _ = preparar_liga_para_abandono(cliente)

    respuesta = cliente.delete(
        f"/ligas/{liga_id}/{club_creador_id}",
        headers=headers_con_token(1),
    )

    assert respuesta.status_code == 409
    assert respuesta.json() == {
        "detail": "El creador de la liga no puede abandonarla"
    }


def test_abandonar_liga_devuelve_409_si_no_se_puede_abandonar(
    cliente,
):
    liga_id, _, club_id = preparar_liga_para_abandono(cliente)

    db = SessionLocal()
    try:
        liga = db.get(Liga, liga_id)
        liga.estado = "EN_JUEGO"
        db.commit()
    finally:
        db.close()

    respuesta = cliente.delete(
        f"/ligas/{liga_id}/{club_id}",
        headers=headers_con_token(2),
    )

    assert respuesta.status_code == 409
    assert "estado" in respuesta.json()["detail"]


def test_abandonar_liga_reabre_una_liga_llena_si_queda_lugar(cliente):
    liga_id, _, club_id = preparar_liga_para_abandono(cliente)

    db = SessionLocal()
    try:
        liga = db.get(Liga, liga_id)
        liga.estado = "LLENA"
        db.commit()
    finally:
        db.close()

    respuesta = cliente.delete(
        f"/ligas/{liga_id}/{club_id}",
        headers=headers_con_token(2),
    )

    assert respuesta.status_code == 200

    db = SessionLocal()
    try:
        liga = db.get(Liga, liga_id)
        assert liga.estado == "ABIERTA"
    finally:
        db.close()

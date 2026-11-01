import pytest

from Src.config.bd import SessionLocal
from Src.models.club import Club
from Src.models.jugador import Jugador
from Src.models.ligas import ClubesEnLiga, Liga, SeleccionLiga
from Src.models.partido import Partido
from Src.models.usuario import Usuario
from Src.services.liga_services import (
    LigaNoExisteError,
    obtener_clubes_de_liga,
)


@pytest.fixture(autouse=True)
def limpiar_datos():
    db = SessionLocal()
    try:
        db.query(Partido).delete()
        db.query(SeleccionLiga).delete()
        db.query(ClubesEnLiga).delete()
        db.query(Liga).delete()
        db.query(Jugador).delete()
        db.query(Club).delete()
        db.query(Usuario).filter(Usuario.id != 0).delete()
        db.commit()
    finally:
        db.close()

    yield

    db = SessionLocal()
    try:
        db.query(Partido).delete()
        db.query(SeleccionLiga).delete()
        db.query(ClubesEnLiga).delete()
        db.query(Liga).delete()
        db.query(Jugador).delete()
        db.query(Club).delete()
        db.query(Usuario).filter(Usuario.id != 0).delete()
        db.commit()
    finally:
        db.close()


@pytest.fixture
def db():
    sesion = SessionLocal()
    try:
        yield sesion
    finally:
        sesion.close()


def crear_club(db, usuario_id, nombre, avatar):
    usuario = Usuario(
        id=usuario_id,
        nombre=f"Usuario {usuario_id}",
        email=f"usuario{usuario_id}@prueba.com",
        hash_contrasena="hash",
    )
    db.add(usuario)
    db.flush()

    club = Club(
        nombre_club=nombre,
        avatar=avatar,
        id_usuario=usuario_id,
    )
    db.add(club)
    db.flush()

    return club


def crear_liga(db, nombre, club_creador, clubes_inscriptos):
    liga = Liga(
        nombre_liga=nombre,
        duracion_partido=90,
        min_equipos=3,
        max_equipos=8,
        privada=False,
        estado="ABIERTA",
        creador_club_id=club_creador.id,
    )
    db.add(liga)
    db.flush()

    for club in clubes_inscriptos:
        db.add(
            ClubesEnLiga(
                liga_id=liga.id,
                club_id=club.id,
                es_creador=(club.id == club_creador.id),
            )
        )

    db.commit()
    return liga


def test_obtener_clubes_de_liga_devuelve_todos_los_clubes_inscriptos(db):
    club_1 = crear_club(db, 1, "Club 1", "club1.png")
    club_2 = crear_club(db, 2, "Club 2", "club2.png")
    club_3 = crear_club(db, 3, "Club 3", "club3.png")

    liga = crear_liga(
        db,
        "Liga de prueba",
        club_1,
        [club_1, club_2, club_3],
    )

    resultado = obtener_clubes_de_liga(liga.id, db)

    assert resultado == {
        "clubes_liga": [
            {
                "nuevo_club_id": club_1.id,
                "nuevo_club_nombre": "Club 1",
                "avatar": "club1.png",
            },
            {
                "nuevo_club_id": club_2.id,
                "nuevo_club_nombre": "Club 2",
                "avatar": "club2.png",
            },
            {
                "nuevo_club_id": club_3.id,
                "nuevo_club_nombre": "Club 3",
                "avatar": "club3.png",
            },
        ]
    }


def test_obtener_clubes_de_liga_devuelve_solo_clubes_de_la_liga_solicitada(db):
    club_1 = crear_club(db, 1, "Club 1", "club1.png")
    club_2 = crear_club(db, 2, "Club 2", "club2.png")
    club_3 = crear_club(db, 3, "Club 3", "club3.png")
    club_4 = crear_club(db, 4, "Club 4", "club4.png")

    liga_1 = crear_liga(
        db,
        "Liga 1",
        club_1,
        [club_1, club_2],
    )
    crear_liga(
        db,
        "Liga 2",
        club_3,
        [club_3, club_4],
    )

    resultado = obtener_clubes_de_liga(liga_1.id, db)

    ids_obtenidos = [
        club["nuevo_club_id"]
        for club in resultado["clubes_liga"]
    ]

    assert ids_obtenidos == [club_1.id, club_2.id]
    assert club_3.id not in ids_obtenidos
    assert club_4.id not in ids_obtenidos


def test_obtener_clubes_de_liga_devuelve_lista_vacia_si_no_hay_clubes(db):
    club_creador = crear_club(db, 1, "Club creador", "creador.png")

    liga = crear_liga(
        db,
        "Liga vacía",
        club_creador,
        [],
    )

    resultado = obtener_clubes_de_liga(liga.id, db)

    assert resultado == {"clubes_liga": []}


def test_obtener_clubes_de_liga_lanza_error_si_la_liga_no_existe(db):
    with pytest.raises(LigaNoExisteError):
        obtener_clubes_de_liga(999, db)
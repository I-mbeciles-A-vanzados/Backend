from fastapi.testclient import TestClient

from Src.config.bd import SessionLocal
from Src.config.security import crear_token_de_acceso
from Src.models.club import Club
from Src.models.ligas import ClubesEnLiga, Liga
from Src.models.usuario import Usuario


def headers_con_token(usuario_id=1):
    token = crear_token_de_acceso(
        usuario_id,
        f"usuario{usuario_id}@prueba.com",
    )
    return {"Authorization": f"Bearer {token}"}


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
    return liga.id


def test_obtener_clubes_de_liga_devuelve_200_y_los_clubes_inscriptos(cliente):
    db = SessionLocal()
    try:
        club_1 = crear_club(db, 1, "Club 1", "club1.png")
        club_2 = crear_club(db, 2, "Club 2", "club2.png")
        club_3 = crear_club(db, 3, "Club 3", "club3.png")

        liga_id = crear_liga(
            db,
            "Liga de prueba",
            club_1,
            [club_1, club_2, club_3],
        )

        ids_clubes = [club_1.id, club_2.id, club_3.id]
    finally:
        db.close()

    respuesta = cliente.get(
        f"/ligas/{liga_id}/clubes",
        headers=headers_con_token(),
    )

    assert respuesta.status_code == 200
    assert respuesta.json() == {
        "clubes_liga": [
            {
                "nuevo_club_id": ids_clubes[0],
                "nuevo_club_nombre": "Club 1",
                "avatar": "club1.png",
            },
            {
                "nuevo_club_id": ids_clubes[1],
                "nuevo_club_nombre": "Club 2",
                "avatar": "club2.png",
            },
            {
                "nuevo_club_id": ids_clubes[2],
                "nuevo_club_nombre": "Club 3",
                "avatar": "club3.png",
            },
        ]
    }


def test_obtener_clubes_de_liga_no_devuelve_clubes_de_otra_liga(cliente):
    db = SessionLocal()
    try:
        club_1 = crear_club(db, 1, "Club 1", "club1.png")
        club_2 = crear_club(db, 2, "Club 2", "club2.png")
        club_3 = crear_club(db, 3, "Club 3", "club3.png")
        club_4 = crear_club(db, 4, "Club 4", "club4.png")

        liga_1_id = crear_liga(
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

        ids_liga_1 = [club_1.id, club_2.id]
        ids_otra_liga = [club_3.id, club_4.id]
    finally:
        db.close()

    respuesta = cliente.get(
        f"/ligas/{liga_1_id}/clubes",
        headers=headers_con_token(),
    )

    assert respuesta.status_code == 200

    clubes = respuesta.json()["clubes_liga"]
    ids_obtenidos = [
        club["nuevo_club_id"]
        for club in clubes
    ]

    assert ids_obtenidos == ids_liga_1
    assert all(
        club_id not in ids_obtenidos
        for club_id in ids_otra_liga
    )


def test_obtener_clubes_de_liga_devuelve_lista_vacia_si_no_hay_clubes(cliente):
    db = SessionLocal()
    try:
        club_creador = crear_club(
            db,
            1,
            "Club creador",
            "creador.png",
        )

        liga_id = crear_liga(
            db,
            "Liga vacía",
            club_creador,
            [],
        )
    finally:
        db.close()

    respuesta = cliente.get(
        f"/ligas/{liga_id}/clubes",
        headers=headers_con_token(),
    )

    assert respuesta.status_code == 200
    assert respuesta.json() == {"clubes_liga": []}


def test_obtener_clubes_de_liga_devuelve_404_si_la_liga_no_existe(cliente):
    respuesta = cliente.get(
        "/ligas/999/clubes",
        headers=headers_con_token(),
    )

    assert respuesta.status_code == 404


def test_obtener_clubes_de_liga_devuelve_401_si_no_hay_token(cliente):
    respuesta = cliente.get("/ligas/1/clubes")

    assert respuesta.status_code == 401
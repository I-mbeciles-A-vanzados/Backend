import pytest
from unittest.mock import MagicMock
from types import SimpleNamespace
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from Src.config.bd import Base
from Src.models.club import Club
from Src.models.jugador import Jugador
from Src.models.ligas import EstadisticasClub, Liga
from Src.schemas.club_schemas import CrearClub
from Src.services.club_services import (
    DatosUsuarioInvalidosError,
    ClubExistenteError,
    calcular_puntos,
    crear_club,
    obtener_ranking_clubes,
    obtener_todos_los_clubes,
    obtener_clubes_por_usuario
    )

@pytest.fixture
def club_datos():
    return CrearClub(
        nombre_club="cabj",
        avatar="cabj.png",
    )

def test_crear_club_guarda_club_correctamente(club_datos):
    db = MagicMock()
   
    db.query.return_value.filter.return_value.first.return_value = None
   
    club = crear_club(club_datos, 10, db)

    assert club.nombre_club == club_datos.nombre_club
    assert club.avatar == club_datos.avatar
    assert club.id_usuario == 10

    db.add.assert_called_once_with(club)
    db.commit.assert_called_once_with()
    db.refresh.assert_called_once_with(club)


def test_crear_club_devuelve_409_si_el_club_ya_existe(
    club_datos
):
    db = MagicMock()

    club_existente = MagicMock()

    db.query.return_value.filter.return_value.first.return_value = (
        club_existente
    )

    with pytest.raises(ClubExistenteError):
        crear_club(
            club_datos,
            10,
            db,
        )

    db.add.assert_not_called()
    db.commit.assert_not_called()
    db.refresh.assert_not_called()


def test_crear_club_lanza_error_si_los_datos_son_invalidos():
    datos = CrearClub(
        nombre_club="",
        avatar="cabj.png",
    )

    db = MagicMock()

    with pytest.raises(DatosUsuarioInvalidosError):
        crear_club(datos, 10, db)

    db.query.assert_not_called()


def test_obtener_clubes_por_usuario_devuelve_clubes_obtenidos():
    db = MagicMock()

    clubes = [
        SimpleNamespace(
            id=1,
            nombre_club="Boca Juniors",
            avatar="boca.png",
            id_usuario=10,
        ),
        SimpleNamespace(
            id=2,
            nombre_club="River Plate",
            avatar="river.png",
            id_usuario=10,
        ),
    ]

    db.query.return_value.filter.return_value.all.return_value = clubes

    resultado = obtener_clubes_por_usuario(10, db)

    assert resultado == clubes

def test_obtener_clubes_por_usuario_devuelve_lista_vacia_si_no_hay_clubes():
    db = MagicMock()

    db.query.return_value.filter.return_value.all.return_value = []

    resultado = obtener_clubes_por_usuario(10, db)

    assert resultado == []

def test_obtener_todos_los_clubes_devuelve_clubes_sin_filtrar_usuario():
    db = MagicMock()
    clubes = [SimpleNamespace(id=1), SimpleNamespace(id=2)]
    db.query.return_value.all.return_value = clubes

    resultado = obtener_todos_los_clubes(db)

    assert resultado == clubes
    db.query.assert_called_once_with(Club)
    db.query.return_value.filter.assert_not_called()


def test_obtener_todos_los_clubes_devuelve_lista_vacia_si_no_hay_clubes():
    db = MagicMock()
    db.query.return_value.all.return_value = []

    resultado = obtener_todos_los_clubes(db)

    assert resultado == []


@pytest.mark.parametrize(
    ("goles_a_favor", "goles_en_contra", "puntos"),
    [(2, 1, 3), (1, 1, 2), (0, 1, 0)],
)
def test_calcular_puntos(goles_a_favor, goles_en_contra, puntos):
    assert calcular_puntos(goles_a_favor, goles_en_contra) == puntos


def test_obtener_ranking_clubes_agrega_solo_estadisticas_publicas():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(bind=engine)
    db = sessionmaker(bind=engine)()
    try:
        club_publico = Club(
            nombre_club="Publico",
            avatar="publico.png",
            id_usuario=1,
        )
        club_privado = Club(
            nombre_club="Privado",
            avatar="privado.png",
            id_usuario=1,
        )
        club_sin_partidos = Club(
            nombre_club="Nuevo",
            avatar="nuevo.png",
            id_usuario=1,
        )
        db.add_all([club_publico, club_privado, club_sin_partidos])
        db.flush()

        liga_publica = Liga(
            nombre_liga="Liga publica",
            duracion_partido=10,
            min_equipos=2,
            max_equipos=8,
            privada=False,
            creador_club_id=club_publico.id,
        )
        liga_privada = Liga(
            nombre_liga="Liga privada",
            duracion_partido=10,
            min_equipos=2,
            max_equipos=8,
            privada=True,
            creador_club_id=club_privado.id,
        )
        db.add_all([liga_publica, liga_privada])
        db.flush()
        db.add_all(
            [
                EstadisticasClub(
                    liga_id=liga_publica.id,
                    club_id=club_publico.id,
                    puntos=3,
                    goles_a_favor=2,
                    goles_en_contra=1,
                ),
                EstadisticasClub(
                    liga_id=liga_privada.id,
                    club_id=club_privado.id,
                    puntos=99,
                    goles_a_favor=20,
                    goles_en_contra=0,
                ),
            ]
        )
        db.commit()

        ranking = obtener_ranking_clubes(db)

        assert ranking == [
            {
                "club_id": club_publico.id,
                "nombre": "Publico",
                "avatar": "publico.png",
                "puntos": 3,
                "goles_a_favor": 2,
                "goles_en_contra": 1,
                "diferencia_de_goles": 1,
            },
            {
                "club_id": club_sin_partidos.id,
                "nombre": "Nuevo",
                "avatar": "nuevo.png",
                "puntos": 0,
                "goles_a_favor": 0,
                "goles_en_contra": 0,
                "diferencia_de_goles": 0,
            },
            {
                "club_id": club_privado.id,
                "nombre": "Privado",
                "avatar": "privado.png",
                "puntos": 0,
                "goles_a_favor": 0,
                "goles_en_contra": 0,
                "diferencia_de_goles": 0,
            },
        ]
    finally:
        db.close()
        engine.dispose()
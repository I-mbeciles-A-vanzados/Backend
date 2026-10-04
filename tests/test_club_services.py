import pytest
from unittest.mock import MagicMock
from types import SimpleNamespace

from Src.models.club import Club
from Src.models.jugador import Jugador
from Src.schemas.club_schemas import CrearClub
from Src.services.club_services import (
    DatosUsuarioInvalidosError,
    ClubExistenteError,
    crear_club,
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
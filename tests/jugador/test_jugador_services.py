import pytest
from unittest.mock import MagicMock
from types import SimpleNamespace

from Src.models.club import Club
from Src.models.jugador import Jugador
from Src.schemas.jugador_schemas import CreacionJugador
from Src.services.jugador_services import (
    DatosJugadorInvalidosError,
    PacssPuntosNegativos,
    PacssSuperanLimiteError,
    crear_jugador,
    obtener_jugadores_por_club,
)


@pytest.fixture
def jugador_datos():
    return CreacionJugador(
        nombre_jugador="Lionel Messi",
        dorsal=10,
        power=50,
        agility=50,
        control=60,
        speed=60,
        strength=80,
    )


def test_crear_jugador_guarda_jugador_correctamente(jugador_datos):
    db = MagicMock()
    db.query.return_value.filter.return_value.first.return_value = None

    jugador = crear_jugador(jugador_datos, 10, db)

    assert jugador.nombre_jugador == jugador_datos.nombre_jugador
    assert jugador.dorsal == jugador_datos.dorsal
    assert jugador.power == jugador_datos.power
    assert jugador.agility == jugador_datos.agility
    assert jugador.control == jugador_datos.control
    assert jugador.speed == jugador_datos.speed
    assert jugador.strength == jugador_datos.strength
    assert jugador.id_club == 10

    db.add.assert_called_once_with(jugador)
    db.commit.assert_called_once_with()
    db.refresh.assert_called_once_with(jugador)


def test_crear_jugador_lanza_error_si_faltan_datos():
    datos = CreacionJugador(
        nombre_jugador="",
        dorsal=10,
        power=80,
        agility=90,
        control=95,
        speed=85,
        strength=70,
    )
    db = MagicMock()

    with pytest.raises(DatosJugadorInvalidosError):
        crear_jugador(datos, 10, db)

    db.add.assert_not_called()
    db.commit.assert_not_called()
    db.refresh.assert_not_called()


def test_crear_jugador_lanza_error_si_hay_skills_negativas(jugador_datos):
    jugador_datos.power = -1
    db = MagicMock()
    db.query.return_value.filter.return_value.first.return_value = None

    with pytest.raises(PacssPuntosNegativos):
        crear_jugador(jugador_datos, 10, db)

    db.add.assert_not_called()
    db.commit.assert_not_called()
    db.refresh.assert_not_called()


def test_crear_jugador_lanza_error_si_supera_limite_de_atributos(jugador_datos):
    jugador_datos.power = 101
    db = MagicMock()
    db.query.return_value.filter.return_value.first.return_value = None

    with pytest.raises(PacssSuperanLimiteError):
        crear_jugador(jugador_datos, 10, db)

    db.add.assert_not_called()
    db.commit.assert_not_called()
    db.refresh.assert_not_called()


def test_crear_jugador_lanza_error_si_la_suma_no_es_300(jugador_datos):
    jugador_datos.strength = 81
    db = MagicMock()
    db.query.return_value.filter.return_value.first.return_value = None

    with pytest.raises(PacssSuperanLimiteError):
        crear_jugador(jugador_datos, 10, db)

    db.add.assert_not_called()
    db.commit.assert_not_called()
    db.refresh.assert_not_called()

def test_obtener_jugadores_por_club_devuelve_jugadores_del_club():
    db = MagicMock()

    jugadores = [
        SimpleNamespace(id=1, nombre_jugador="Messi", id_club=10),
        SimpleNamespace(id=2, nombre_jugador="Di María", id_club=10),
    ]

    (
        db.query.return_value
        .filter.return_value
        .order_by.return_value
        .all.return_value
    ) = jugadores

    resultado = obtener_jugadores_por_club(10, db)

    db.query.assert_called_once_with(Jugador)
    db.query.return_value.filter.assert_called_once()
    db.query.return_value.filter.return_value.order_by.assert_called_once_with(
        Jugador.id
    )
    assert resultado == jugadores
from unittest.mock import MagicMock

import pytest

from Src.models.EquipoEnPartido import EquipoEnPartido
from Src.models.JugadorEnPartido import JugadorEnPartido
from Src.models.comportamiento import Comportamiento
from Src.models.jugador import Jugador
from Src.schemas.jugador_en_partido_schemas import JugadorEnPartidoCreate
from Src.services.jugador_en_partido_services import (
    ComportamientoReferenciadoNoEncontradoError,
    EquipoEnPartidoReferenciadoNoEncontradoError,
    JugadorReferenciadoNoEncontradoError,
    JugadorEnPartidoNoEncontradoError,
    actualizar_posicion,
    asignar_comportamiento,
    cambiar_titularidad,
    crear_jugador_en_partido,
    obtener_jugador_en_partido_por_id,
)


@pytest.fixture
def jugador_datos():
    return JugadorEnPartidoCreate(
        equipo_en_partido_id=1,
        jugador_id=7,
        comportamiento_id=None,
        es_titular=True,
        posicion_x=0,
        posicion_y=0,
    )


def test_crear_jugador_en_partido_guarda_jugador_correctamente(jugador_datos):
    db = MagicMock()

    jugador = crear_jugador_en_partido(jugador_datos, db)

    assert jugador.equipo_en_partido_id == jugador_datos.equipo_en_partido_id
    assert jugador.jugador_id == jugador_datos.jugador_id
    assert jugador.comportamiento_id == jugador_datos.comportamiento_id
    assert jugador.es_titular == jugador_datos.es_titular
    assert jugador.posicion_x == jugador_datos.posicion_x
    assert jugador.posicion_y == jugador_datos.posicion_y

    db.add.assert_called_once_with(jugador)
    db.commit.assert_called_once_with()
    db.refresh.assert_called_once_with(jugador)
    db.get.assert_any_call(EquipoEnPartido, jugador_datos.equipo_en_partido_id)
    db.get.assert_any_call(Jugador, jugador_datos.jugador_id)


def test_crear_jugador_en_partido_permite_id_cero_si_existe():
    db = MagicMock()
    datos = JugadorEnPartidoCreate(
        equipo_en_partido_id=0,
        jugador_id=0,
        comportamiento_id=None,
        es_titular=True,
        posicion_x=0,
        posicion_y=0,
    )

    crear_jugador_en_partido(datos, db)

    db.get.assert_any_call(EquipoEnPartido, 0)
    db.get.assert_any_call(Jugador, 0)


def test_crear_jugador_en_partido_falla_si_no_existe_el_equipo_referenciado(jugador_datos):
    db = MagicMock()
    db.get.side_effect = [None]

    with pytest.raises(EquipoEnPartidoReferenciadoNoEncontradoError):
        crear_jugador_en_partido(jugador_datos, db)

    db.add.assert_not_called()
    db.commit.assert_not_called()


def test_crear_jugador_en_partido_falla_si_no_existe_el_jugador_referenciado(jugador_datos):
    db = MagicMock()
    db.get.side_effect = [object(), None]

    with pytest.raises(JugadorReferenciadoNoEncontradoError):
        crear_jugador_en_partido(jugador_datos, db)

    db.add.assert_not_called()
    db.commit.assert_not_called()
    db.refresh.assert_not_called()


def test_obtener_jugador_en_partido_por_id_devuelve_jugador():
    db = MagicMock()
    jugador_esperado = MagicMock()

    db.query.return_value.filter.return_value.first.return_value = jugador_esperado

    jugador = obtener_jugador_en_partido_por_id(5, db)

    assert jugador is jugador_esperado


def test_obtener_jugador_en_partido_por_id_lanza_error_si_no_existe():
    db = MagicMock()
    db.query.return_value.filter.return_value.first.return_value = None

    with pytest.raises(JugadorEnPartidoNoEncontradoError):
        obtener_jugador_en_partido_por_id(99, db)


def test_actualizar_posicion_cambia_las_coordenadas():
    db = MagicMock()
    jugador = MagicMock()
    jugador.posicion = (0, 0)

    db.query.return_value.filter.return_value.first.return_value = jugador

    resultado = actualizar_posicion(5, (10, 20), db)

    assert resultado is jugador
    assert jugador.posicion == (10, 20)
    db.commit.assert_called_once_with()
    db.refresh.assert_called_once_with(jugador)


def test_cambiar_titularidad_actualiza_el_estado():
    db = MagicMock()
    jugador = MagicMock()
    jugador.es_titular = True

    db.query.return_value.filter.return_value.first.return_value = jugador

    resultado = cambiar_titularidad(5, False, db)

    assert resultado is jugador
    assert jugador.es_titular is False
    db.commit.assert_called_once_with()
    db.refresh.assert_called_once_with(jugador)


def test_asignar_comportamiento_actualiza_y_persiste_la_relacion():
    db = MagicMock()
    jugador = MagicMock()
    comportamiento = MagicMock()
    db.query.return_value.filter.return_value.first.return_value = jugador
    db.get.return_value = comportamiento

    resultado = asignar_comportamiento(5, 12, db)

    assert resultado is jugador
    assert jugador.comportamiento is comportamiento
    db.get.assert_called_once_with(Comportamiento, 12)
    db.commit.assert_called_once_with()
    db.refresh.assert_called_once_with(jugador)


def test_asignar_comportamiento_falla_si_no_existe():
    db = MagicMock()
    jugador = MagicMock()
    db.query.return_value.filter.return_value.first.return_value = jugador
    db.get.return_value = None

    with pytest.raises(ComportamientoReferenciadoNoEncontradoError):
        asignar_comportamiento(5, 404, db)

    db.commit.assert_not_called()
    db.refresh.assert_not_called()


@pytest.mark.parametrize("posicion", [(0, 0), (100, 100), (0, 100), (100, 0)])
def test_posicion_acepta_los_limites_de_la_cancha(posicion):
    jugador = JugadorEnPartido()

    jugador.posicion = posicion

    assert jugador.posicion == posicion


@pytest.mark.parametrize("posicion", [(-1, 50), (101, 50), (50, -1), (50, 101)])
def test_posicion_rechaza_coordenadas_fuera_de_la_cancha(posicion):
    jugador = JugadorEnPartido()

    with pytest.raises(ValueError, match="dentro de la cancha"):
        jugador.posicion = posicion

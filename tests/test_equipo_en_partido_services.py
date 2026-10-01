from unittest.mock import MagicMock

import pytest
from sqlalchemy import text

from Src.config.bd import engine
from Src.schemas.equipo_en_partido_schemas import EquipoEnPartidoCreate
from Src.services.equipo_en_partido_services import (
    ClubReferenciadoNoEncontradoError,
    DatosEquipoEnPartidoInvalidosError,
    EquipoEnPartidoNoEncontradoError,
    PartidoReferenciadoNoEncontradoError,
    RolEquipoDuplicadoError,
    anotar_gol,
    crear_equipo_en_partido,
    obtener_equipo_en_partido_por_id,
    obtener_jugadores_por_equipo,
    obtener_suplentes,
    obtener_titulares,
    validar_plantel,
)


@pytest.fixture
def equipo_datos():
    return EquipoEnPartidoCreate(
        club_id=1,
        partido_id=10,
        goles=0,
        rol="IZQUIERDA",
    )


def test_sqlite_tiene_activada_la_validacion_de_claves_foraneas():
    with engine.connect() as conexion:
        claves_foraneas_activadas = conexion.execute(
            text("PRAGMA foreign_keys")
        ).scalar_one()

    assert claves_foraneas_activadas == 1


def test_crear_equipo_en_partido_guarda_equipo_correctamente(equipo_datos):
    db = MagicMock()
    db.query.return_value.filter.return_value.first.return_value = None

    equipo = crear_equipo_en_partido(equipo_datos, db)

    assert equipo.club_id == equipo_datos.club_id
    assert equipo.partido_id == equipo_datos.partido_id
    assert equipo.goles == equipo_datos.goles
    assert equipo.rol == equipo_datos.rol

    db.add.assert_called_once_with(equipo)
    db.commit.assert_called_once_with()
    db.refresh.assert_called_once_with(equipo)


def test_crear_equipo_en_partido_falla_si_no_existe_el_club(equipo_datos):
    db = MagicMock()
    db.get.side_effect = [None]

    with pytest.raises(ClubReferenciadoNoEncontradoError):
        crear_equipo_en_partido(equipo_datos, db)

    db.add.assert_not_called()
    db.commit.assert_not_called()


def test_crear_equipo_en_partido_falla_si_no_existe_el_partido(equipo_datos):
    db = MagicMock()
    db.get.side_effect = [object(), None]

    with pytest.raises(PartidoReferenciadoNoEncontradoError):
        crear_equipo_en_partido(equipo_datos, db)

    db.add.assert_not_called()
    db.commit.assert_not_called()


def test_crear_equipo_en_partido_falla_si_el_rol_ya_esta_ocupado(equipo_datos):
    db = MagicMock()
    db.query.return_value.filter.return_value.first.return_value = object()

    with pytest.raises(RolEquipoDuplicadoError):
        crear_equipo_en_partido(equipo_datos, db)

    db.add.assert_not_called()
    db.commit.assert_not_called()


def test_crear_equipo_en_partido_rechaza_un_rol_invalido(equipo_datos):
    db = MagicMock()
    equipo_datos.rol = "CENTRO"

    with pytest.raises(DatosEquipoEnPartidoInvalidosError):
        crear_equipo_en_partido(equipo_datos, db)

    db.get.assert_not_called()
    db.add.assert_not_called()


def test_obtener_equipo_en_partido_por_id_devuelve_equipo():
    db = MagicMock()
    equipo_esperado = MagicMock()

    db.query.return_value.filter.return_value.first.return_value = equipo_esperado

    equipo = obtener_equipo_en_partido_por_id(5, db)

    assert equipo is equipo_esperado


def test_obtener_equipo_en_partido_por_id_lanza_error_si_no_existe():
    db = MagicMock()
    db.query.return_value.filter.return_value.first.return_value = None

    with pytest.raises(EquipoEnPartidoNoEncontradoError):
        obtener_equipo_en_partido_por_id(99, db)


def test_anotar_gol_incrementa_goles():
    db = MagicMock()
    equipo = MagicMock()
    equipo.goles = 2
    equipo.anotar_gol.side_effect = lambda: setattr(equipo, "goles", equipo.goles + 1)

    db.query.return_value.filter.return_value.first.return_value = equipo

    resultado = anotar_gol(1, db)

    assert resultado is equipo
    assert equipo.goles == 3
    db.commit.assert_called_once_with()
    db.refresh.assert_called_once_with(equipo)


def test_obtener_titulares_y_suplentes_devuelve_los_correspondientes():
    db = MagicMock()
    equipo = MagicMock()
    equipo.titulares = ["titular_1", "titular_2"]
    equipo.suplentes = ["suplente_1"]

    db.query.return_value.filter.return_value.first.return_value = equipo

    assert obtener_titulares(1, db) == ["titular_1", "titular_2"]
    assert obtener_suplentes(1, db) == ["suplente_1"]


def test_obtener_jugadores_por_equipo_devuelve_lista():
    db = MagicMock()
    jugadores = [MagicMock(), MagicMock()]

    db.query.return_value.filter.return_value.all.return_value = jugadores

    resultado = obtener_jugadores_por_equipo(7, db)

    assert resultado == jugadores


def test_validar_plantel_acepta_3_titulares_y_3_suplentes():
    db = MagicMock()

    jugadores = [
        MagicMock(es_titular=True),
        MagicMock(es_titular=True),
        MagicMock(es_titular=True),
        MagicMock(es_titular=False),
        MagicMock(es_titular=False),
        MagicMock(es_titular=False),
    ]

    db.query.return_value.filter.return_value.all.return_value = jugadores

    validar_plantel(7, db)


def test_validar_plantel_lanza_error_si_no_hay_3_y_3():
    db = MagicMock()

    jugadores = [
        MagicMock(es_titular=True),
        MagicMock(es_titular=True),
        MagicMock(es_titular=False),
        MagicMock(es_titular=False),
    ]

    db.query.return_value.filter.return_value.all.return_value = jugadores

    with pytest.raises(ValueError):
        validar_plantel(7, db)

from unittest.mock import MagicMock

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from Src.config.bd import Base
from Src.models.EquipoEnPartido import EquipoEnPartido, LadoEnum
from Src.models.Partido import Partido
from Src.models.club import Club
from Src.schemas.partido_schemas import PartidoCreate
from Src.services.partido_services import (
    PartidoNoEncontradoError,
    cambiar_posicion_pelota,
    crear_partido,
    iniciar_partido,
    obtener_equipos,
    obtener_partido_por_id,
)


@pytest.fixture
def partido_datos():
    return PartidoCreate(
        duracion_partido=60,
        estado_partido="EN_ESPERA",
    )


def test_crear_partido_guarda_partido_correctamente(partido_datos):
    db = MagicMock()

    partido = crear_partido(partido_datos, db)

    assert partido.duracion_partido == partido_datos.duracion_partido
    assert partido.estado_partido == partido_datos.estado_partido
    assert partido.equipos == []

    db.add.assert_called_once_with(partido)
    db.commit.assert_called_once_with()
    db.refresh.assert_called_once_with(partido)


def test_obtener_partido_por_id_devuelve_partido():
    db = MagicMock()
    partido_esperado = MagicMock()

    db.query.return_value.filter.return_value.first.return_value = partido_esperado

    partido = obtener_partido_por_id(5, db)

    assert partido is partido_esperado


def test_obtener_partido_por_id_lanza_error_si_no_existe():
    db = MagicMock()
    db.query.return_value.filter.return_value.first.return_value = None

    with pytest.raises(PartidoNoEncontradoError):
        obtener_partido_por_id(99, db)


def test_iniciar_partido_cambia_estado_y_centra_pelota():
    db = MagicMock()
    partido = MagicMock()
    partido.iniciar_partido = MagicMock()

    db.query.return_value.filter.return_value.first.return_value = partido

    resultado = iniciar_partido(1, db)

    assert resultado is partido
    partido.iniciar_partido.assert_called_once_with()
    db.commit.assert_called_once_with()
    db.refresh.assert_called_once_with(partido)


def test_cambiar_posicion_pelota_actualiza_ubicacion():
    db = MagicMock()
    partido = MagicMock()
    partido.cambiar_posicion_pelota = MagicMock()

    db.query.return_value.filter.return_value.first.return_value = partido

    resultado = cambiar_posicion_pelota(1, (12, 18), db)

    assert resultado is partido
    partido.cambiar_posicion_pelota.assert_called_once_with((12, 18))
    db.commit.assert_called_once_with()
    db.refresh.assert_called_once_with(partido)


def test_obtener_equipos_retorna_los_dos_equipos():
    db = MagicMock()
    partido = MagicMock()
    partido.obtener_equipos.return_value = ("equipo_izq", "equipo_der")

    db.query.return_value.filter.return_value.first.return_value = partido

    resultado = obtener_equipos(1, db)

    assert resultado == ("equipo_izq", "equipo_der")
    partido.obtener_equipos.assert_called_once_with()


def test_los_equipos_y_el_partido_se_relacionan_en_ambos_sentidos():
    partido = Partido()
    izquierda = EquipoEnPartido(rol=LadoEnum.IZQUIERDA)
    derecha = EquipoEnPartido(rol=LadoEnum.DERECHA)
    partido.equipos.extend([izquierda, derecha])

    assert partido.obtener_equipos() == (izquierda, derecha)
    assert izquierda.partido is partido
    assert derecha.partido is partido


def test_no_se_puede_iniciar_un_partido_sin_un_equipo_por_lado():
    partido = Partido(estado_partido="EN_ESPERA")
    partido.equipos.append(EquipoEnPartido(rol=LadoEnum.IZQUIERDA))

    with pytest.raises(ValueError, match="un equipo de cada lado"):
        partido.iniciar_partido()


def test_persistencia_relaciona_partido_con_equipos_por_una_sola_fk():
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(engine)

    with Session(engine) as db:
        clubes = [
            Club(nombre_club="Local", avatar=None, id_usuario=1),
            Club(nombre_club="Visitante", avatar=None, id_usuario=1),
        ]
        partido = Partido(duracion_partido=60, estado_partido="EN_ESPERA")
        db.add_all([*clubes, partido])
        db.flush()

        equipos = [
            EquipoEnPartido(club=clubes[0], rol=LadoEnum.IZQUIERDA),
            EquipoEnPartido(club=clubes[1], rol=LadoEnum.DERECHA),
        ]
        partido.equipos.extend(equipos)
        db.commit()

        db.expire_all()
        partido_cargado = db.query(Partido).filter(Partido.id == partido.id).one()

        assert partido_cargado.obtener_equipos()[0].rol == LadoEnum.IZQUIERDA
        assert partido_cargado.obtener_equipos()[1].rol == LadoEnum.DERECHA
        assert all(equipo.partido_id == partido.id for equipo in partido_cargado.equipos)

    Base.metadata.drop_all(engine)
    engine.dispose()

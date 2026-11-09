from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest
from sqlalchemy.exc import SQLAlchemyError

from Src.models.ligas import ClubesEnLiga, EstadisticasClub, SeleccionLiga
from Src.models.partido import Partido, SeleccionPartido
from Src.services.liga_services import (
    CancelacionLigaNoAutorizadaError,
    DatosLigaInvalidosError,
    EstadoLigaNoPermiteCancelacionError,
    LigaNoEncontradaError,
    cancelar_liga,
)


@pytest.mark.parametrize("estado", ["ABIERTA", "LLENA"])
def test_cancelar_liga_elimina_la_liga_y_devuelve_clubes_inscriptos(estado):
    db = MagicMock()
    liga = SimpleNamespace(
        id=7,
        estado=estado,
        creador_club_id=10,
    )
    creador = SimpleNamespace(id=10, id_usuario=1)
    db.get.side_effect = [liga, creador]
    db.query.return_value.filter.return_value.order_by.return_value.all.return_value = [
        (10,),
        (20,),
    ]
    db.query.return_value.filter.return_value.delete.return_value = 1

    resultado = cancelar_liga(7, 1, db)

    assert resultado == {
        "clubes_inscriptos": [10, 20],
        "club_creador_id": 10,
    }
    consultas_esperadas = [
        ClubesEnLiga.club_id,
        SeleccionPartido,
        Partido.id,
        Partido,
        EstadisticasClub,
        SeleccionLiga,
        ClubesEnLiga,
    ]
    assert all(
        llamada.args[0] is consulta
        for llamada, consulta in zip(db.query.call_args_list, consultas_esperadas)
    )
    assert db.delete.call_args_list[-1].args == (liga,)
    db.commit.assert_called_once_with()
    db.rollback.assert_not_called()


def test_cancelar_liga_rechaza_una_liga_inexistente():
    db = MagicMock()
    db.get.return_value = None

    with pytest.raises(LigaNoEncontradaError):
        cancelar_liga(7, 1, db)

    db.query.assert_not_called()
    db.commit.assert_not_called()


def test_cancelar_liga_rechaza_un_usuario_que_no_es_el_creador():
    db = MagicMock()
    liga = SimpleNamespace(id=7, estado="ABIERTA", creador_club_id=10)
    creador = SimpleNamespace(id=10, id_usuario=2)
    db.get.side_effect = [liga, creador]

    with pytest.raises(CancelacionLigaNoAutorizadaError):
        cancelar_liga(7, 1, db)

    db.query.assert_not_called()
    db.commit.assert_not_called()


@pytest.mark.parametrize("estado", ["INICIADA", "FINALIZADA"])
def test_cancelar_liga_rechaza_estados_no_permitidos(estado):
    db = MagicMock()
    liga = SimpleNamespace(id=7, estado=estado, creador_club_id=10)
    creador = SimpleNamespace(id=10, id_usuario=1)
    db.get.side_effect = [liga, creador]

    with pytest.raises(EstadoLigaNoPermiteCancelacionError):
        cancelar_liga(7, 1, db)

    db.query.assert_not_called()
    db.commit.assert_not_called()


def test_cancelar_liga_hace_rollback_si_falla_el_commit():
    db = MagicMock()
    liga = SimpleNamespace(id=7, estado="ABIERTA", creador_club_id=10)
    creador = SimpleNamespace(id=10, id_usuario=1)
    db.get.side_effect = [liga, creador]
    db.query.return_value.filter.return_value.order_by.return_value.all.return_value = [
        (10,),
    ]
    db.query.return_value.filter.return_value.delete.return_value = 1
    db.commit.side_effect = SQLAlchemyError("Fallo de base de datos")

    with pytest.raises(
        DatosLigaInvalidosError,
        match="No se pudo cancelar la liga",
    ):
        cancelar_liga(7, 1, db)

    db.rollback.assert_called_once_with()

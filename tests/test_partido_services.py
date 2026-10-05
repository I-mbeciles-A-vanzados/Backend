from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest

from Src.models.partido import Partido
from Src.schemas.partido_schemas import (
    CrearAmistosoRequest,
    JugadorSeleccionRequest,
    SeleccionClubRequest,
)
from Src.services.partido_service import (
    RequisitosAmistosoNoCumplidosError,
    crear_amistoso,
    AmistosoNoExisteError,
    rechazar_partido,
)


@pytest.fixture
def datos_amistoso():
    return CrearAmistosoRequest(
        id_creador=10,
        id_invitado=20,
        seleccion=SeleccionClubRequest(
            titulares=[
                JugadorSeleccionRequest(
                    id_jugador=jugador_id,
                    id_comportamiento=1,
                )
                for jugador_id in (1, 2, 3)
            ],
            suplentes=[
                JugadorSeleccionRequest(id_jugador=jugador_id)
                for jugador_id in (4, 5, 6)
            ],
        ),
    )


def preparar_db_valida():
    db = MagicMock()

    club_creador = SimpleNamespace(
        id=10,
        id_usuario=1,
    )
    club_invitado = SimpleNamespace(
        id=20,
        id_usuario=2,
    )

    db.get.side_effect = [
        club_creador,
        club_invitado,
    ]

    consulta_jugadores = MagicMock()
    consulta_jugadores.filter.return_value.count.return_value = 6

    consulta_comportamiento_propio = MagicMock()
    consulta_comportamiento_propio.filter.return_value.first.return_value = (
        MagicMock()
    )

    db.query.side_effect = [
        consulta_jugadores,
        consulta_comportamiento_propio,
    ]

    return db, club_creador, club_invitado


def test_crear_amistoso_falla_si_el_club_creador_no_existe(
    datos_amistoso,
):
    db = MagicMock()
    db.get.return_value = None

    with pytest.raises(
        RequisitosAmistosoNoCumplidosError,
        match="El club creador no existe",
    ):
        crear_amistoso(datos_amistoso, 1, db)

    db.add.assert_not_called()
    db.commit.assert_not_called()


def test_crear_amistoso_falla_si_el_club_invitado_no_existe(
    datos_amistoso,
):
    db = MagicMock()

    db.get.side_effect = [
        SimpleNamespace(id=10, id_usuario=1),
        None,
    ]

    with pytest.raises(
        RequisitosAmistosoNoCumplidosError,
        match="El club invitado no existe",
    ):
        crear_amistoso(datos_amistoso, 1, db)


def test_crear_amistoso_falla_si_se_invita_al_mismo_club():
    db = MagicMock()

    datos = CrearAmistosoRequest(
        id_creador=10,
        id_invitado=10,
        seleccion=SeleccionClubRequest(),
    )

    db.get.side_effect = [
        SimpleNamespace(id=10, id_usuario=1),
        SimpleNamespace(id=10, id_usuario=2),
    ]

    with pytest.raises(
        RequisitosAmistosoNoCumplidosError,
        match="No puedes invitar al mismo club",
    ):
        crear_amistoso(datos, 1, db)


def test_crear_amistoso_falla_si_la_seleccion_no_tiene_tres_titulares(
    datos_amistoso,
):
    db = MagicMock()

    db.get.side_effect = [
        SimpleNamespace(id=10, id_usuario=1),
        SimpleNamespace(id=20, id_usuario=2),
    ]

    datos_amistoso.seleccion.titulares = []

    with pytest.raises(
        RequisitosAmistosoNoCumplidosError,
        match="exactamente 3 titulares",
    ):
        crear_amistoso(datos_amistoso, 1, db)


def test_crear_amistoso_falla_si_no_hay_comportamientos_disponibles(
    datos_amistoso,
):
    db = MagicMock()

    db.get.side_effect = [
        SimpleNamespace(id=10, id_usuario=1),
        SimpleNamespace(id=20, id_usuario=2),
    ]

    consulta_comportamiento_propio = MagicMock()
    consulta_comportamiento_propio.filter.return_value.first.return_value = None

    consulta_comportamiento_default = MagicMock()
    consulta_comportamiento_default.filter.return_value.first.return_value = None

    db.query.side_effect = [
        consulta_comportamiento_propio,
        consulta_comportamiento_default,
    ]

    with pytest.raises(
        RequisitosAmistosoNoCumplidosError,
        match="No tienes comportamientos disponibles",
    ):
        crear_amistoso(datos_amistoso, 1, db)


def test_rechazar_amistoso_elimina_el_amistoso_y_devuelve_datos_correctos():
    db = MagicMock()

    club_creador = SimpleNamespace(id=10, id_usuario=1, nombre="FC Barcelona")
    club_invitado = SimpleNamespace(id=20, id_usuario=2, nombre="Real Madrid")

    partido = SimpleNamespace(
        id=7,
        tipo="AMISTOSO",
        estado="PENDIENTE",
        club_creador_id=10,
        club_invitado_id=20,
        club_creador=club_creador,
        club_invitado=club_invitado,
    )

    db.get.return_value = partido

    resultado = rechazar_partido(partido_id=7, usuario_id=2, db=db)

    db.delete.assert_called_once_with(partido)
    db.commit.assert_called_once()

    assert resultado == {
        "amistoso_id": 7,
        "estado": "RECHAZADO",
        "club_creador_id": 10,
        "club_invitado_id": 20,
    }


def test_rechazar_partido_falla_si_no_existe():
    db = MagicMock()
    db.get.return_value = None

    with pytest.raises(
        AmistosoNoExisteError,
        match="no existe",
    ):
        rechazar_partido(
            partido_id=999,
            usuario_id=2,
            db=db,
        )

    db.delete.assert_not_called()
    db.commit.assert_not_called()

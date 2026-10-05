import asyncio
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from fastapi import HTTPException

from Src.endpoints.partido_endpoints import (
    invitar_amistoso,
    rechazar_partido_amistoso,
    unirse_a_amistoso,
)
from Src.schemas.partido_schemas import (
    CrearAmistosoRequest,
    JugadorSeleccionRequest,
    SeleccionClubRequest,
    UnirseAmistosoRequest,
)
from Src.services.partido_service import (
    AccesoAmistosoDenegadoError,
    AmistosoNoDisponibleError,
    RequisitosAmistosoNoCumplidosError,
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
                JugadorSeleccionRequest(id_jugador=jugador_id, id_comportamiento=1)
                for jugador_id in (1, 2, 3)
            ],
            suplentes=[
                JugadorSeleccionRequest(id_jugador=jugador_id)
                for jugador_id in (4, 5, 6)
            ],
        ),
    )


def test_invitar_amistoso_devuelve_el_amistoso_y_notifica_al_invitado(
    datos_amistoso,
):
    db = MagicMock()

    amistoso = SimpleNamespace(
        id=7,
        tipo="AMISTOSO",
        estado="PENDIENTE",
        club_creador_id=10,
        club_invitado_id=20,
        club_invitado=SimpleNamespace(id_usuario=2),
    )

    with patch(
        "Src.endpoints.partido_endpoints.crear_amistoso",
        return_value=amistoso,
    ) as crear_amistoso_mock, patch(
        "Src.endpoints.partido_endpoints.websocket_manager.broadcast_a_club",
        new_callable=AsyncMock,
    ) as broadcast_a_club_mock:
        respuesta = asyncio.run(
            invitar_amistoso(
                datos_amistoso,
                usuario_id=1,
                db=db,
            )
        )

    crear_amistoso_mock.assert_called_once_with(
        datos_amistoso,
        1,
        db,
    )

    broadcast_a_club_mock.assert_awaited_once_with(
        20,
        {
            "evento": "amistoso.invitacion_creada",
            "amistoso": {
                "amistoso_id": 7,
                "tipo": "AMISTOSO",
                "estado": "PENDIENTE",
                "club_creador_id": 10,
                "club_invitado_id": 20,
            },
        },
    )

    assert respuesta == {
        "amistoso_id": 7,
        "tipo": "AMISTOSO",
        "estado": "PENDIENTE",
        "club_creador_id": 10,
        "club_invitado_id": 20,
    }


def test_invitar_amistoso_devuelve_422_si_no_se_cumplen_requisitos(
    datos_amistoso,
):
    with patch(
        "Src.endpoints.partido_endpoints.crear_amistoso",
        side_effect=RequisitosAmistosoNoCumplidosError(
            "El club creador debe tener al menos 6 jugadores"
        ),
    ):
        with pytest.raises(HTTPException) as error:
            asyncio.run(
                invitar_amistoso(
                    datos_amistoso,
                    usuario_id=1,
                    db=MagicMock(),
                )
            )

    assert error.value.status_code == 422
    assert error.value.detail == (
        "El club creador debe tener al menos 6 jugadores"
    )


def test_unirse_amistoso_notifica_al_club_creador():
    db = MagicMock()
    partido = SimpleNamespace(
        id=7,
        tipo="AMISTOSO",
        estado="INICIADO",
        club_creador_id=10,
        club_invitado_id=20,
    )
    director = SimpleNamespace(jugar=AsyncMock())
    datos = UnirseAmistosoRequest(
        titulares=[],
        suplentes=[],
    )
    db.get.return_value = partido

    with patch(
        "Src.endpoints.partido_endpoints.unirse_amistoso",
        return_value=director,
    ) as unirse_mock, patch(
        "Src.endpoints.partido_endpoints.websocket_manager.broadcast_a_club",
        new_callable=AsyncMock,
    ) as broadcast_mock:
        respuesta = asyncio.run(
            unirse_a_amistoso(
                partido_id=7,
                datos=datos,
                background_tasks=MagicMock(),
                usuario_id=2,
                db=db,
            )
        )

    unirse_mock.assert_called_once_with(7, datos, 2, db)
    broadcast_mock.assert_awaited_once_with(
        10,
        {
            "evento": "amistoso.aceptado",
            "amistoso": {
                "amistoso_id": 7,
                "tipo": "AMISTOSO",
                "estado": "INICIADO",
                "club_creador_id": 10,
                "club_invitado_id": 20,
            },
        },
    )
    assert respuesta == {"amistoso_id": 7, "estado": "INICIADO"}


def test_rechazar_amistoso_notifica_solo_al_club_creador():
    db = MagicMock()

    datos_rechazo = {
        "amistoso_id": 7,
        "estado": "RECHAZADO",
        "club_creador_id": 10,
        "club_invitado_id": 20,
    }

    with patch(
        "Src.endpoints.partido_endpoints.rechazar_partido", 
        return_value=datos_rechazo,
    ) as rechazar_mock, patch(
        "Src.endpoints.partido_endpoints.websocket_manager.broadcast_a_club",
        new_callable=AsyncMock,
    ) as broadcast_mock:
        respuesta = asyncio.run(
            rechazar_partido_amistoso( 
                partido_id=7,
                usuario_id=2,
                db=db,
            )
        )

    rechazar_mock.assert_called_once_with(7, 2, db)

    broadcast_mock.assert_awaited_once_with(
        10,
        {
            "evento": "amistoso.rechazado",  
            "amistoso": {
                "amistoso_id": 7,
                "estado": "RECHAZADO",
                "club_creador_id": 10,
                "club_invitado_id": 20,
            },
        },
    )

    assert respuesta == {
        "amistoso_id": 7,
        "estado": "rechazado",
        "mensaje": "Invitación rechazada correctamente",
    }


def test_rechazar_amistoso_devuelve_404_si_no_existe():
    with patch(
        "Src.endpoints.partido_endpoints.rechazar_partido",  
        side_effect=AmistosoNoExisteError("El partido amistoso no existe"),
    ):
        with pytest.raises(HTTPException) as error:
            asyncio.run(
                rechazar_partido_amistoso(  
                    partido_id=999,
                    usuario_id=2,
                    db=MagicMock(),
                )
            )

    assert error.value.status_code == 404
    assert error.value.detail == "El partido amistoso no existe"
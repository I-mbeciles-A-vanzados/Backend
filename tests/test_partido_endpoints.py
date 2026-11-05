import asyncio
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from fastapi import HTTPException

from Src.endpoints.partido_endpoints import (
    cambiar_comportamiento_en_partido_endpoint,
    invitar_amistoso,
    rechazar_partido_amistoso,
    unirse_a_amistoso,
)
from Src.schemas.partido_schemas import (
    CambiarComportamientoRequest,
    CrearAmistosoRequest,
    JugadorSeleccionRequest,
    SeleccionClubRequest,
    UnirseAmistosoRequest,
)
from Src.services.comportamiento_partido_service import (
    AccesoJugadorDenegadoError,
    ComportamientoNoDisponibleError,
    ErrorDeCargaEnPartidoError,
    JugadorNoEnPartidoError,
    JugadorNoTitularError,
    PartidoNoEnEjecucionError,
    PartidoNoExisteError,
)
from Src.services.partido_service import (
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


@pytest.fixture
def datos_cambiar_comportamiento():
    return CambiarComportamientoRequest(
        jugador=5,
        comportamiento=20,
    )


@pytest.mark.parametrize(
    "excepcion, status_esperado",
    [
        (PartidoNoExisteError("El partido no existe"), 404),
        (PartidoNoEnEjecucionError("El partido no está en ejecución"), 409),
        (AccesoJugadorDenegadoError("No puedes modificar este jugador"), 403),
        (JugadorNoEnPartidoError("El jugador no participa"), 422),
        (JugadorNoTitularError("El jugador no es titular"), 422),
        (ComportamientoNoDisponibleError("No disponible"), 422),
        (ErrorDeCargaEnPartidoError("Carga fallida"), 422),
    ],
)
def test_cambiar_comportamiento_traduce_excepciones(
    datos_cambiar_comportamiento,
    excepcion,
    status_esperado,
):
    db = MagicMock()

    with patch(
        "Src.endpoints.partido_endpoints.cambiar_comportamiento_en_partido",
        side_effect=excepcion,
    ):
        with pytest.raises(HTTPException) as error:
            asyncio.run(
                cambiar_comportamiento_en_partido_endpoint(
                    partido_id=7,
                    datos=datos_cambiar_comportamiento,
                    usuario_id=1,
                    db=db,
                )
            )

    assert error.value.status_code == status_esperado
    assert error.value.detail == excepcion.args[0]


def test_cambiar_comportamiento_devuelve_202_cuando_es_exitoso(
    datos_cambiar_comportamiento,
):
    db = MagicMock()
    resultado_esperado = {
        "jugador_id": 100,
        "comportamiento_id": 20,
    }

    with patch(
        "Src.endpoints.partido_endpoints.cambiar_comportamiento_en_partido",
        return_value=resultado_esperado,
    ) as servicio_mock:
        respuesta = asyncio.run(
            cambiar_comportamiento_en_partido_endpoint(
                partido_id=7,
                datos=datos_cambiar_comportamiento,
                usuario_id=1,
                db=db,
            )
        )

    servicio_mock.assert_called_once_with(db, 7, datos_cambiar_comportamiento, 1)
    assert respuesta == resultado_esperado

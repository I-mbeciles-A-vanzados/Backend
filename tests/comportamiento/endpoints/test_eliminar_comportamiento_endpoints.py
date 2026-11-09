import asyncio

import pytest

from fastapi.testclient import TestClient

from types import SimpleNamespace

from unittest.mock import MagicMock, patch

from fastapi import HTTPException

from Src.app import app

from Src.config.bd import get_db

from Src.config.security import obtener_id_usuario_actual

from Src.endpoints import comportamiento_endpoints

from Src.endpoints.comportamiento_endpoints import (
    crear_comportamiento_endpoint,
    eliminar_comportamiento_endpoint,
    modificar_comportamiento,
)

from Src.schemas.comportamiento_schemas import (
    ActualizarComportamiento,
    CrearComportamientoRequest,
)

from Src.services.comportamiento_service import (
    ComportamientoDuplicadoError,
    ComportamientoInvalidoError,
    ComportamientoNoExisteError,
    ComportamientoNoEliminableError,
    UsuarioEnPartidoError,
    ComportamientoNoEditableError,
    NombreComportamientoDuplicadoError,
    DatosComportamientoInvalidosError,
)

def test_eliminar_comportamiento_devuelve_respuesta_exitosa():
    db = MagicMock()

    with patch(
        "Src.endpoints.comportamiento_endpoints.eliminar_comportamiento"
    ) as eliminar_mock:
        respuesta = asyncio.run(
            eliminar_comportamiento_endpoint(10, 7, db)
        )

    eliminar_mock.assert_called_once_with(10, 7, db)

    assert respuesta == {
        "mensaje": "Comportamiento eliminado exitosamente"
    }


def test_eliminar_comportamiento_devuelve_404_si_no_existe():
    with patch(
        "Src.endpoints.comportamiento_endpoints.eliminar_comportamiento",
        side_effect=ComportamientoNoExisteError(
            "El comportamiento no existe"
        ),
    ):
        respuesta = asyncio.run(
            eliminar_comportamiento_endpoint(10, 7, MagicMock())
        )

    assert respuesta.status_code == 404
    assert respuesta.body == b'{"error":"El comportamiento no existe"}'


def test_eliminar_comportamiento_devuelve_403_si_no_es_eliminable():
    mensaje = "El comportamiento es por default o pertenece a otro usuario"

    with patch(
        "Src.endpoints.comportamiento_endpoints.eliminar_comportamiento",
        side_effect=ComportamientoNoEliminableError(mensaje),
    ):
        respuesta = asyncio.run(
            eliminar_comportamiento_endpoint(10, 7, MagicMock())
        )

    assert respuesta.status_code == 403
    assert respuesta.body == (
        b'{"error":"El comportamiento es por default o pertenece a otro usuario"}'
    )


def test_eliminar_comportamiento_devuelve_409_si_usuario_esta_en_partido():
    mensaje = "El usuario está en un partido activo"

    with patch(
        "Src.endpoints.comportamiento_endpoints.eliminar_comportamiento",
        side_effect=UsuarioEnPartidoError(mensaje),
    ):
        respuesta = asyncio.run(
            eliminar_comportamiento_endpoint(10, 7, MagicMock())
        )

    assert respuesta.status_code == 409
    assert respuesta.body == b'{"error":"El usuario est\xc3\xa1 en un partido activo"}'

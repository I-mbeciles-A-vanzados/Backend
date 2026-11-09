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


@pytest.fixture
def client():
    app.dependency_overrides[obtener_id_usuario_actual] = lambda: 7
    app.dependency_overrides[get_db] = lambda: None

    with TestClient(app) as cliente:
        yield cliente

    app.dependency_overrides.clear()


@pytest.fixture
def datos_comportamiento():
    return CrearComportamientoRequest(
        nombre_comportamiento="defender arco",
        codigo_python="def comportamiento():\n    return 'correr'",
    )


@pytest.fixture
def datos_actualizar_comportamiento():
    return ActualizarComportamiento(
        nombre="Nuevo comportamiento",
        codigo="def comportamiento(): pass",
    )

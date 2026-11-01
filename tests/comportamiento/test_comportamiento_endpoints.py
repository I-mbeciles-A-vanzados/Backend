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
from Src.endpoints.comportamiento_endpoints import crear_comportamiento_endpoint, eliminar_comportamiento_endpoint
from Src.schemas.comportamiento_schemas import CrearComportamientoRequest
from Src.services.comportamiento_service import (
    ComportamientoDuplicadoError,
    ComportamientoInvalidoError,
    ComportamientoNoExisteError,
    ComportamientoNoEliminableError,
    UsuarioEnPartidoError,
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


def test_crear_comportamiento_devuelve_respuesta_de_creacion_exitosa(datos_comportamiento):
    db = MagicMock()
    comportamiento_creado = SimpleNamespace(
        id=1,
        id_usuario=7,
        nombre=datos_comportamiento.nombre_comportamiento,
        codigo=datos_comportamiento.codigo_python,
    )

    # simular la función crear_comportamiento para devolver el comportamiento creado
    with patch(
        "Src.endpoints.comportamiento_endpoints.crear_comportamiento",
        return_value=comportamiento_creado,
    ) as crear_comportamiento_mock:
        respuesta = asyncio.run(
            crear_comportamiento_endpoint(datos_comportamiento, 7, db)
        )

    crear_comportamiento_mock.assert_called_once_with(datos_comportamiento, 7, db)

    assert respuesta == {
        "comportamiento_id": 1,
        "id_usuario": 7,
        "nombre_comportamiento": datos_comportamiento.nombre_comportamiento,
        "codigo_python": datos_comportamiento.codigo_python,
    }


def test_crear_comportamiento_devuelve_400_si_comportamiento_invalido(datos_comportamiento):
    errores = ["El comportamiento es invalido"]

    with patch(
        "Src.endpoints.comportamiento_endpoints.crear_comportamiento",
        side_effect=ComportamientoInvalidoError(errores),
    ):
        with pytest.raises(HTTPException) as error:
            asyncio.run(
                crear_comportamiento_endpoint(
                    datos_comportamiento, 7, MagicMock()
                )
            )

    assert error.value.status_code == 400
    assert error.value.detail == errores


def test_crear_comportamiento_devuelve_409_si_comportamiento_duplicado(datos_comportamiento):
    error = ComportamientoDuplicadoError(
        "Ya existe un comportamiento con ese nombre"
    )

    with patch(
        "Src.endpoints.comportamiento_endpoints.crear_comportamiento",
        side_effect=error,
    ):
        with pytest.raises(HTTPException) as error_http:
            asyncio.run(
                crear_comportamiento_endpoint(
                    datos_comportamiento, 7, MagicMock()
                )
            )

    assert error_http.value.status_code == 409
    assert error_http.value.detail == str(error)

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

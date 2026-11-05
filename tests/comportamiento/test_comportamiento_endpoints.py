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
from Src.endpoints.comportamiento_endpoints import crear_comportamiento_endpoint, modificar_comportamiento
from Src.schemas.comportamiento_schemas import CrearComportamientoRequest, ActualizarComportamiento
from Src.services.comportamiento_service import (
    ComportamientoDuplicadoError,
    ComportamientoInvalidoError,
    ComportamientoNoEditableError,
    NombreComportamientoDuplicadoError,
    UsuarioEnPartidoError,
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

@pytest.fixture
def datos_actualizar_comportamiento():
    return ActualizarComportamiento(
        nombre="Nuevo comportamiento",
        codigo="def comportamiento(): pass",
    )


def test_modificar_comportamiento_devuelve_200_si_se_actualiza_correctamente(
    datos_actualizar_comportamiento,
):
    db = MagicMock()

    comportamiento = SimpleNamespace(
        id=15,
        id_usuario=7,
        nombre="Nuevo comportamiento",
        codigo="def comportamiento(): pass",
    )

    with patch(
        "Src.endpoints.comportamiento_endpoints.actualizar_comportamiento",
        return_value=comportamiento,
    ) as actualizar_mock:
        respuesta = modificar_comportamiento(
            comportamiento_id=15,
            datos=datos_actualizar_comportamiento,
            usuario_id=7,
            db=db,
        )

    actualizar_mock.assert_called_once_with(
        comportamiento_id=15,
        usuario_id=7,
        datos=datos_actualizar_comportamiento,
        db=db,
    )

    assert respuesta == {
        "comportamiento_id": 15,
        "nombre": "Nuevo comportamiento",
        "codigo": "def comportamiento(): pass",
    }


@pytest.mark.parametrize(
    "error_esperado",
    [
        ComportamientoNoEditableError,
        NombreComportamientoDuplicadoError,
        UsuarioEnPartidoError,
        DatosComportamientoInvalidosError,
    ],
)
def test_modificar_comportamiento_traduce_errores_del_servicio_a_http(
    datos_actualizar_comportamiento,
    error_esperado,
):
    db = MagicMock()

    with patch(
        "Src.endpoints.comportamiento_endpoints.actualizar_comportamiento",
        side_effect=error_esperado(),
    ):
        with pytest.raises(HTTPException) as error:
            modificar_comportamiento(
                comportamiento_id=15,
                datos=datos_actualizar_comportamiento,
                usuario_id=7,
                db=db,
            )

    codigos_esperados = {
        ComportamientoNoEditableError: 403,
        NombreComportamientoDuplicadoError: 409,
        UsuarioEnPartidoError: 409,
        DatosComportamientoInvalidosError: 400,
    }

    assert error.value.status_code == codigos_esperados[error_esperado]


def test_modificar_comportamiento_devuelve_403_si_no_es_editable(
    datos_actualizar_comportamiento,
):
    db = MagicMock()

    with patch(
        "Src.endpoints.comportamiento_endpoints.actualizar_comportamiento",
        side_effect=ComportamientoNoEditableError(),
    ):
        with pytest.raises(HTTPException) as error:
            modificar_comportamiento(
                comportamiento_id=15,
                datos=datos_actualizar_comportamiento,
                usuario_id=7,
                db=db,
            )

    assert error.value.status_code == 403
    assert error.value.detail == "No puedes editar este comportamiento."


def test_modificar_comportamiento_devuelve_409_si_el_nombre_esta_duplicado(
    datos_actualizar_comportamiento,
):
    db = MagicMock()

    with patch(
        "Src.endpoints.comportamiento_endpoints.actualizar_comportamiento",
        side_effect=NombreComportamientoDuplicadoError(),
    ):
        with pytest.raises(HTTPException) as error:
            modificar_comportamiento(
                comportamiento_id=15,
                datos=datos_actualizar_comportamiento,
                usuario_id=7,
                db=db,
            )

    assert error.value.status_code == 409
    assert error.value.detail == "Ya existe un comportamiento con ese nombre."


def test_modificar_comportamiento_devuelve_409_si_el_usuario_esta_en_partido(
    datos_actualizar_comportamiento,
):
    db = MagicMock()

    with patch(
        "Src.endpoints.comportamiento_endpoints.actualizar_comportamiento",
        side_effect=UsuarioEnPartidoError(),
    ):
        with pytest.raises(HTTPException) as error:
            modificar_comportamiento(
                comportamiento_id=15,
                datos=datos_actualizar_comportamiento,
                usuario_id=7,
                db=db,
            )

    assert error.value.status_code == 409


def test_modificar_comportamiento_devuelve_400_si_el_codigo_es_invalido(
    datos_actualizar_comportamiento,
):
    db = MagicMock()

    with patch(
        "Src.endpoints.comportamiento_endpoints.actualizar_comportamiento",
        side_effect=DatosComportamientoInvalidosError(),
    ):
        with pytest.raises(HTTPException) as error:
            modificar_comportamiento(
                comportamiento_id=15,
                datos=datos_actualizar_comportamiento,
                usuario_id=7,
                db=db,
            )

    assert error.value.status_code == 400


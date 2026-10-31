import pytest
from unittest.mock import MagicMock, patch
from fastapi import HTTPException
from types import SimpleNamespace

from Src.endpoints.usuario_endpoints import obtener_mis_comportamientos, registrar, login
from Src.services.usuario_services import (
    DatosUsuarioInvalidosError,
    UsuarioExistenteError,
    CredencialesInvalidasError,
)

from Src.schemas.usuario_schemas import RegistroUsuario, LoginUsuario


@pytest.fixture
def usuario_registro():
    return RegistroUsuario(
        nombre="Martina Correa",
        contrasena="contrasenia",
        email="marticrack@email.com",
    )

def test_registrar_devuelve_201(usuario_registro):
    datos = usuario_registro
    db = MagicMock()
    usuario_creado = SimpleNamespace(id=1, nombre=datos.nombre)

    with patch(
        "Src.endpoints.usuario_endpoints.crear_usuario",
        return_value=usuario_creado,
    ) as crear_usuario_mock:
        respuesta = registrar(datos, db)

    crear_usuario_mock.assert_called_once_with(datos, db)

    assert respuesta.status_code == 201
    assert respuesta.body == b""


def test_registrar_devuelve_400_si_los_datos_son_invalidos(usuario_registro):
    datos = usuario_registro

    with patch(
        "Src.endpoints.usuario_endpoints.crear_usuario",
        side_effect=DatosUsuarioInvalidosError,
    ):
        with pytest.raises(HTTPException) as error:
            registrar(datos, MagicMock())

    assert error.value.status_code == 400
    assert error.value.detail == "Datos invalidos"


def test_registrar_devuelve_409_si_el_email_ya_existe(usuario_registro):
    datos = usuario_registro

    with patch(
        "Src.endpoints.usuario_endpoints.crear_usuario",
        side_effect=UsuarioExistenteError,
    ):
        with pytest.raises(HTTPException) as error:
            registrar(datos, MagicMock())

    assert error.value.status_code == 409
    assert error.value.detail == "El mail ingresado ya existe en el sistema"

@pytest.fixture
def usuario_login():
    return LoginUsuario(
        email="ana@test.com",
        contrasena="123456",
    )

def test_login_devuelve_200_con_token(usuario_login):
    db = MagicMock()
    usuario_logueado = MagicMock()
    usuario_logueado.id = 1
    usuario_logueado.nombre = "Ana"
    usuario_logueado.email = "ana@test.com"

    with patch(
        "Src.endpoints.usuario_endpoints.login_usuario",
        return_value=usuario_logueado,
    ), patch(
        "Src.endpoints.usuario_endpoints.crear_token_de_acceso",
        return_value="token_mockeado",
    ) as crear_token_mock:
        respuesta = login(usuario_login, db)

    crear_token_mock.assert_called_once_with(1, "ana@test.com")

    assert respuesta == {
        "token": "token_mockeado"
    }

def test_login_devuelve_400_si_las_credenciales_son_invalidas(usuario_login):
    db = MagicMock()

    with patch(
        "Src.endpoints.usuario_endpoints.login_usuario",
        side_effect=CredencialesInvalidasError,
    ):
        with pytest.raises(HTTPException) as error:
            login(usuario_login, db)

    assert error.value.status_code == 400
    assert error.value.detail == "Email o contraseña incorrecta."


def test_obtener_mis_comportamientos_devuelve_propios_y_defaults():
    db = MagicMock()

    comportamientos = [
        SimpleNamespace(
            id=1,
            id_usuario=0,
            nombre="Ir al arco",
            codigo="def comportamiento(): pass",
        ),
        SimpleNamespace(
            id=10,
            id_usuario=7,
            nombre="Mi comportamiento",
            codigo="def comportamiento(): pass",
        ),
    ]

    with patch(
        "Src.endpoints.usuario_endpoints.obtener_comportamientos_disponibles",
        return_value=comportamientos,
    ) as obtener_comportamientos_mock:
        respuesta = obtener_mis_comportamientos(usuario_id=7, db=db)

    obtener_comportamientos_mock.assert_called_once_with(7, db)

    assert respuesta == {
        "comportamientos": [
            {
                "comportamiento_id": 1,
                "nombre": "Ir al arco",
                "codigo": "def comportamiento(): pass",
                "es_default": True,
            },
            {
                "comportamiento_id": 10,
                "nombre": "Mi comportamiento",
                "codigo": "def comportamiento(): pass",
                "es_default": False,
            },
        ]
    }
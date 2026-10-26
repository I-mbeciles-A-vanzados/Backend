import pytest
from unittest.mock import MagicMock, patch
from fastapi import HTTPException
from types import SimpleNamespace

from Src.endpoints.usuario_endpoints import obtener_mis_comportamientos, registrar, login, modificar_comportamiento
from Src.services.usuario_services import (
    DatosUsuarioInvalidosError,
    UsuarioExistenteError,
    CredencialesInvalidasError,
    ComportamientoNoEditableError,
    NombreComportamientoDuplicadoError,
    UsuarioEnPartidoError,
    DatosComportamientoInvalidosError,
)

from Src.schemas.usuario_schemas import RegistroUsuario, LoginUsuario, ActualizarComportamiento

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


def test_obtener_mis_comportamientos_devuelve_los_comportamientos_del_usuario():
    db = MagicMock()

    comportamientos = [
        SimpleNamespace(
            id=1,
            nombre="Ir al arco",
            codigo="def comportamiento(): pass",
        )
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
            }
        ]
    }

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
        "Src.endpoints.usuario_endpoints.actualizar_comportamiento",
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
        "Src.endpoints.usuario_endpoints.actualizar_comportamiento",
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
        "Src.endpoints.usuario_endpoints.actualizar_comportamiento",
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
        "Src.endpoints.usuario_endpoints.actualizar_comportamiento",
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
        "Src.endpoints.usuario_endpoints.actualizar_comportamiento",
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
        "Src.endpoints.usuario_endpoints.actualizar_comportamiento",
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

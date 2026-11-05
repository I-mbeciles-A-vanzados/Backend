import pytest
from unittest.mock import MagicMock, patch
from argon2 import PasswordHasher

from types import SimpleNamespace

from Src.models.comportamiento import Comportamiento
from Src.models.usuario import Usuario
from Src.schemas.usuario_schemas import RegistroUsuario, LoginUsuario
from Src.services.usuario_services import (
    DatosUsuarioInvalidosError,
    UsuarioExistenteError,
    crear_usuario,
    CredencialesInvalidasError,
    login_usuario,
    obtener_comportamientos_disponibles,
)


@pytest.fixture
def usuario_registro():
    return RegistroUsuario(
        nombre="Martina Correa",
        contrasena="contrasenia",
        email="marticrack@email.com",
    )


def test_crear_usuario_guarda_usuario_con_contrasena_hasheada(usuario_registro):
    db = MagicMock()
    db.query.return_value.filter.return_value.first.return_value = None 
    hash_contrasena = "hash"

    with patch("Src.services.usuario_services.PasswordHasher") as password_hasher:
        password_hasher.return_value.hash.return_value = hash_contrasena

        usuario = crear_usuario(usuario_registro, db)

    password_hasher.return_value.hash.assert_called_once_with("contrasenia")
    assert usuario.nombre == usuario_registro.nombre
    assert usuario.email == usuario_registro.email
    assert usuario.hash_contrasena == hash_contrasena
    db.add.assert_called_once_with(usuario)
    db.commit.assert_called_once_with()
    db.refresh.assert_called_once_with(usuario)


def test_crear_usuario_lanza_error_si_los_datos_son_invalidos():
    datos = RegistroUsuario(nombre="", contrasena="contrasenia", email="correo@email.com")
    db = MagicMock()

    with pytest.raises(DatosUsuarioInvalidosError):
        crear_usuario(datos, db)

    db.query.assert_not_called()


def test_crear_usuario_lanza_error_si_el_usuario_ya_existe(usuario_registro):
    db = MagicMock()
    usuario_existente = MagicMock()
    db.query.return_value.filter.return_value.first.return_value = usuario_existente

    with pytest.raises(UsuarioExistenteError):
        crear_usuario(usuario_registro, db)

    db.add.assert_not_called()
    db.commit.assert_not_called()
    db.refresh.assert_not_called()

def test_login_usuario_devuelve_usuario_si_la_contrasena_es_correcta():
    db = MagicMock()
    password = "123456"
    hash_ok = PasswordHasher().hash(password)

    usuario = Usuario(
        id=1,
        nombre="Ana",
        email="ana@test.com",
        hash_contrasena=hash_ok,
    )

    db.query.return_value.filter.return_value.first.return_value = usuario

    datos_login = LoginUsuario(email="ana@test.com", contrasena=password)

    resultado = login_usuario(datos_login, db)

    assert resultado.email == "ana@test.com"
    assert resultado.nombre == "Ana"


def test_login_usuario_lanza_error_si_la_contrasena_no_coincide():
    db = MagicMock()

    usuario = Usuario(
        id=1,
        nombre="Ana",
        email="ana@test.com",
        hash_contrasena=PasswordHasher().hash("123456"),
    )

    db.query.return_value.filter.return_value.first.return_value = usuario

    datos_login = LoginUsuario(email="ana@test.com", contrasena="otra")

    with pytest.raises(CredencialesInvalidasError):
        login_usuario(datos_login, db)

def test_obtener_comportamientos_devuelve_los_comportamientos_propios():
    db = MagicMock()

    propios = [
        SimpleNamespace(
            id=10,
            id_usuario=1,
            nombre="Comportamiento propio",
            codigo="def comportamiento(): pass",
        )
    ]

    db.query.return_value.filter.return_value.order_by.return_value.all.return_value = propios

    resultado = obtener_comportamientos_disponibles(1, db)

    assert resultado == propios

def test_obtener_comportamientos_devuelve_defaults_si_no_hay_comportamientos_propios():
    db = MagicMock()

    defaults = [
        SimpleNamespace(
            id=1,
            id_usuario=0,
            nombre="Buscar la pelota y patear",
            codigo="def comportamiento(): pass",
        ),
        SimpleNamespace(
            id=2,
            id_usuario=0,
            nombre="Defender el arco",
            codigo="def comportamiento(): pass",
        ),
        SimpleNamespace(
            id=3,
            id_usuario=0,
            nombre="Apoyar al compañero",
            codigo="def comportamiento(): pass",
        ),
    ]

    consulta_propios = MagicMock()
    consulta_propios.filter.return_value.order_by.return_value.all.return_value = []

    consulta_defaults = MagicMock()
    consulta_defaults.filter.return_value.order_by.return_value.all.return_value = defaults

    db.query.side_effect = [
        consulta_propios,
        consulta_defaults,
    ]

    resultado = obtener_comportamientos_disponibles(1, db)

    assert resultado == defaults
    assert len(resultado) == 3
    assert all(comportamiento.id_usuario == 0 for comportamiento in resultado)


def test_obtener_comportamientos_devuelve_lista_vacia_si_no_hay_propios_ni_defaults():
    db = MagicMock()

    consulta_propios = MagicMock()
    consulta_propios.filter.return_value.order_by.return_value.all.return_value = []

    consulta_defaults = MagicMock()
    consulta_defaults.filter.return_value.order_by.return_value.all.return_value = []

    db.query.side_effect = [
        consulta_propios,
        consulta_defaults,
    ]

    resultado = obtener_comportamientos_disponibles(1, db)

    assert resultado == []
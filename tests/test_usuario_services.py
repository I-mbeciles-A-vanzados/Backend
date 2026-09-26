import pytest
from unittest.mock import MagicMock, patch

from Src.schemas.usuario_schemas import RegistroUsuario
from Src.services.usuario_services import (
    DatosUsuarioInvalidosError,
    UsuarioExistenteError,
    crear_usuario,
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

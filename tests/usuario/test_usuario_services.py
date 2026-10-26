import pytest
from unittest.mock import MagicMock, patch
from argon2 import PasswordHasher

from types import SimpleNamespace

from Src.models.comportamiento import Comportamiento
from Src.models.usuario import Usuario
from Src.schemas.usuario_schemas import RegistroUsuario, LoginUsuario, ActualizarComportamiento
from Src.services.usuario_services import (
    DatosUsuarioInvalidosError,
    UsuarioExistenteError,
    crear_usuario,
    CredencialesInvalidasError,
    login_usuario,
    obtener_comportamientos_disponibles,
    actualizar_comportamiento,
    ComportamientoNoEditableError,
    NombreComportamientoDuplicadoError,
    DatosComportamientoInvalidosError,
)


from Src.partido.cerebro.comportamiento.errores_de_comportamiento import (
    ErrorValidacionComportamiento,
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
            nombre="Ir al arco",
            codigo="def comportamiento(): pass",
        ),
        SimpleNamespace(
            id=3,
            id_usuario=0,
            nombre="Ir al mediocampo",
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


CODIGO_VALIDO = "def comportamiento():\n    obtener_mi_posicion()"


def crear_comportamiento_mock(
    id=10,
    id_usuario=1,
    nombre="Comportamiento original",
    codigo=CODIGO_VALIDO,
):
    return SimpleNamespace(
        id=id,
        id_usuario=id_usuario,
        nombre=nombre,
        codigo=codigo,
    )


def crear_datos_actualizacion(
    nombre="Comportamiento actualizado",
    codigo=CODIGO_VALIDO,
):
    return ActualizarComportamiento(
        nombre=nombre,
        codigo=codigo,
    )


def configurar_busqueda_comportamiento(db, comportamiento):
    """
    Configura la primera consulta, que busca el comportamiento
    por su identificador.
    """
    consulta = MagicMock()
    consulta.filter.return_value.with_for_update.return_value.first.return_value = (
        comportamiento
    )
    db.query.return_value = consulta
    return consulta


def test_actualizar_comportamiento_actualiza_nombre_y_codigo():
    db = MagicMock()
    original = crear_comportamiento_mock()

    consulta_original = MagicMock()
    consulta_original.filter.return_value.with_for_update.return_value.first.return_value = (
        original
    )

    consulta_duplicados = MagicMock()
    consulta_duplicados.filter.return_value.first.return_value = None

    consulta_partido = MagicMock()
    consulta_partido.join.return_value.filter.return_value.first.return_value = None

    db.query.side_effect = [
        consulta_original,
        consulta_duplicados,
        consulta_partido,
    ]

    datos = crear_datos_actualizacion()

    with patch(
        "Src.services.usuario_services.ValidadorComportamiento.validar_modulo",
    ) as validar:
        resultado = actualizar_comportamiento(
            comportamiento_id=10,
            usuario_id=1,
            datos=datos,
            db=db,
        )

    assert resultado is original
    assert original.nombre == "Comportamiento actualizado"
    assert original.codigo == CODIGO_VALIDO

    validar.assert_called_once_with(CODIGO_VALIDO)
    db.commit.assert_called_once_with()
    db.refresh.assert_called_once_with(original)
    db.rollback.assert_not_called()


def test_actualizar_comportamiento_lanza_error_si_no_existe():
    db = MagicMock()
    configurar_busqueda_comportamiento(db, None)

    with pytest.raises(ComportamientoNoEditableError):
        actualizar_comportamiento(
            comportamiento_id=999,
            usuario_id=1,
            datos=crear_datos_actualizacion(),
            db=db,
        )

    db.commit.assert_not_called()
    db.refresh.assert_not_called()
    db.rollback.assert_called_once_with()


def test_actualizar_comportamiento_lanza_error_si_es_de_otro_usuario():
    db = MagicMock()
    otro = crear_comportamiento_mock(id=10, id_usuario=2)
    configurar_busqueda_comportamiento(db, otro)

    with pytest.raises(ComportamientoNoEditableError):
        actualizar_comportamiento(
            comportamiento_id=10,
            usuario_id=1,
            datos=crear_datos_actualizacion(),
            db=db,
        )

    assert otro.nombre == "Comportamiento original"
    db.commit.assert_not_called()
    db.refresh.assert_not_called()
    db.rollback.assert_called_once_with()


def test_actualizar_comportamiento_lanza_error_si_es_default():
    db = MagicMock()
    default = crear_comportamiento_mock(id=10, id_usuario=0)
    configurar_busqueda_comportamiento(db, default)

    with pytest.raises(ComportamientoNoEditableError):
        actualizar_comportamiento(
            comportamiento_id=10,
            usuario_id=1,
            datos=crear_datos_actualizacion(),
            db=db,
        )

    assert default.nombre == "Comportamiento original"
    db.commit.assert_not_called()
    db.refresh.assert_not_called()
    db.rollback.assert_called_once_with()


@pytest.mark.parametrize(
    "nombre,codigo",
    [
        ("", CODIGO_VALIDO),
        ("   ", CODIGO_VALIDO),
        ("Nombre válido", "   "),
    ],
)
def test_actualizar_comportamiento_rechaza_datos_invalidos(nombre, codigo):
    db = MagicMock()
    original = crear_comportamiento_mock()
    configurar_busqueda_comportamiento(db, original)

    # Se evita la validación de Pydantic para probar específicamente
    # las comprobaciones que realiza el servicio.
    datos = SimpleNamespace(nombre=nombre, codigo=codigo)

    with pytest.raises(DatosComportamientoInvalidosError):
        actualizar_comportamiento(
            comportamiento_id=10,
            usuario_id=1,
            datos=datos,
            db=db,
        )

    assert original.nombre == "Comportamiento original"
    assert original.codigo == CODIGO_VALIDO
    db.commit.assert_not_called()
    db.refresh.assert_not_called()
    db.rollback.assert_called_once_with()


def test_actualizar_comportamiento_rechaza_codigo_no_valido():
    db = MagicMock()
    original = crear_comportamiento_mock()
    configurar_busqueda_comportamiento(db, original)

    datos = crear_datos_actualizacion(
        nombre="Nombre nuevo",
        codigo="def comportamiento(:",
    )

    with patch(
        "Src.services.usuario_services.ValidadorComportamiento.validar_modulo",
        side_effect=ErrorValidacionComportamiento("Código inválido"),
    ):
        with pytest.raises(DatosComportamientoInvalidosError):
            actualizar_comportamiento(
                comportamiento_id=10,
                usuario_id=1,
                datos=datos,
                db=db,
            )

    assert original.nombre == "Comportamiento original"
    assert original.codigo == CODIGO_VALIDO
    db.commit.assert_not_called()
    db.refresh.assert_not_called()
    db.rollback.assert_called_once_with()


def test_actualizar_comportamiento_lanza_error_si_nombre_duplicado():
    db = MagicMock()
    original = crear_comportamiento_mock()

    consulta_original = MagicMock()
    consulta_original.filter.return_value.with_for_update.return_value.first.return_value = (
        original
    )

    duplicado = crear_comportamiento_mock(
        id=20,
        id_usuario=1,
        nombre="Nombre duplicado",
    )

    consulta_duplicado = MagicMock()
    consulta_duplicado.filter.return_value.first.return_value = duplicado

    db.query.side_effect = [consulta_original, consulta_duplicado]

    datos = crear_datos_actualizacion(nombre="Nombre duplicado")

    with patch(
        "Src.services.usuario_services.ValidadorComportamiento.validar_modulo",
        autospec=True,
    ):
        with pytest.raises(NombreComportamientoDuplicadoError):
            actualizar_comportamiento(
                comportamiento_id=10,
                usuario_id=1,
                datos=datos,
                db=db,
            )

    assert original.nombre == "Comportamiento original"
    assert original.codigo == CODIGO_VALIDO
    db.commit.assert_not_called()
    db.refresh.assert_not_called()
    db.rollback.assert_called_once_with()


def test_actualizar_comportamiento_permite_nombre_existente_de_otro_usuario():
    db = MagicMock()
    original = crear_comportamiento_mock()

    consulta_original = MagicMock()
    consulta_original.filter.return_value.with_for_update.return_value.first.return_value = (
        original
    )

    # No existe un comportamiento con ese nombre dentro del usuario 1.
    consulta_duplicado = MagicMock()
    consulta_duplicado.filter.return_value.first.return_value = None

    consulta_partido = MagicMock()
    consulta_partido.join.return_value.filter.return_value.first.return_value = None

    db.query.side_effect = [
        consulta_original,
        consulta_duplicado,
        consulta_partido,
    ]

    datos = crear_datos_actualizacion(nombre="Nombre de otro usuario")

    with patch(
        "Src.services.usuario_services.ValidadorComportamiento.validar_modulo",
        autospec=True,
    ):
        resultado = actualizar_comportamiento(
            comportamiento_id=10,
            usuario_id=1,
            datos=datos,
            db=db,
        )

    assert resultado is original
    assert original.nombre == "Nombre de otro usuario"
    db.commit.assert_called_once_with()
    db.refresh.assert_called_once_with(original)
    db.rollback.assert_not_called()
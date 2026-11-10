from types import SimpleNamespace

from unittest.mock import MagicMock, patch

import pytest

from Src.models.comportamiento import Comportamiento

from Src.models.jugador import Jugador

from Src.models.ligas import ClubesEnLiga, SeleccionLiga

from Src.schemas.comportamiento_schemas import ActualizarComportamiento

from Src.services.comportamiento_service import (
    crear_comportamiento,
    eliminar_comportamiento,
    ComportamientoDuplicadoError,
    ComportamientoInvalidoError,
    ComportamientoNoExisteError,
    ComportamientoNoEliminableError,
    UsuarioEnPartidoError,
    ComportamientoNoEditableError,
    DatosComportamientoInvalidosError,
    NombreComportamientoDuplicadoError,
    actualizar_comportamiento,
)

from Src.partido.cerebro.comportamiento.errores_de_comportamiento import (
    ErrorValidacionComportamiento,
)

from Src.models.partido import Partido, SeleccionPartido

from Src.models.club import Club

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
        "Src.partido.cerebro.comportamiento.validar_comportamiento.ValidadorComportamiento.validar_modulo",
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
       "Src.partido.cerebro.comportamiento.validar_comportamiento.ValidadorComportamiento.validar_modulo",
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
        "Src.partido.cerebro.comportamiento.validar_comportamiento.ValidadorComportamiento.validar_modulo",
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
        "Src.partido.cerebro.comportamiento.validar_comportamiento.ValidadorComportamiento.validar_modulo",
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

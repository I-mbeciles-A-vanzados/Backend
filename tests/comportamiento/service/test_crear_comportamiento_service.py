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

@patch("Src.services.comportamiento_service.ValidadorComportamiento")
def test_crear_comportamiento_guarda_correctamente(
    mock_validador, db, datos
):
    resultado = crear_comportamiento(datos, 7, db)

    mock_validador.return_value.validar_modulo.assert_called_once_with(
        datos.codigo_python
    )

    db.add.assert_called_once()

    guardado = db.add.call_args.args[0]

    assert isinstance(guardado, Comportamiento)
    assert guardado.id_usuario == 7
    assert guardado.nombre == "Buscar pelota"
    assert guardado.codigo == datos.codigo_python

    db.commit.assert_called_once_with()
    db.refresh.assert_called_once_with(guardado)

    assert resultado is guardado


def test_crear_comportamiento_duplicado_lanza_error(db, datos):
    existente = SimpleNamespace(id=20)

    db.query.return_value.filter.return_value.first.return_value = (
        existente
    )

    with pytest.raises(ComportamientoDuplicadoError):
        crear_comportamiento(datos, 7, db)

    # No debe continuar con la validación ni guardar otro registro.
    db.add.assert_not_called()
    db.commit.assert_not_called()
    db.refresh.assert_not_called()


@patch("Src.services.comportamiento_service.ValidadorComportamiento")
def test_crear_comportamiento_invalido_lanza_error(
    mock_validador, db, datos
):
    errores = ["El código contiene una estructura no permitida"]

    mock_validador.return_value.validar_modulo.side_effect = (
        ErrorValidacionComportamiento(errores)
    )

    with pytest.raises(ComportamientoInvalidoError) as exc_info:
        crear_comportamiento(datos, 7, db)

    assert exc_info.value.errores == errores

    db.add.assert_not_called()
    db.commit.assert_not_called()
    db.refresh.assert_not_called()


@patch("Src.services.comportamiento_service.ValidadorComportamiento")
def test_crear_comportamiento_valida_codigo_antes_de_guardar(
    mock_validador, db, datos
):
    crear_comportamiento(datos, 7, db)

    mock_validador.return_value.validar_modulo.assert_called_once_with(
        datos.codigo_python
    )

    mock_validador.return_value.validar_modulo.assert_called_once()

    db.add.assert_called_once()
    db.commit.assert_called_once()

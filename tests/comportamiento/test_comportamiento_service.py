from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import pytest

from Src.models.comportamiento import Comportamiento
from Src.models.jugador import Jugador
from Src.models.ligas import ClubesEnLiga, SeleccionLiga
from Src.services.comportamiento_service import (
    crear_comportamiento,
    eliminar_comportamiento,
    ComportamientoDuplicadoError,
    ComportamientoInvalidoError,
    ComportamientoNoExisteError,
    ComportamientoNoEliminableError,
    UsuarioEnPartidoError,
)
from Src.partido.cerebro.comportamiento.errores_de_comportamiento import (
    ErrorValidacionComportamiento,
)
from Src.models.partido import Partido, SeleccionPartido
from Src.models.club import Club

@pytest.fixture
def db():
    session = MagicMock()

    # Simula que no existe un comportamiento con ese nombre.
    session.query.return_value.filter.return_value.first.return_value = None

    return session


@pytest.fixture
def datos():
    return SimpleNamespace(
        nombre_comportamiento="Buscar pelota",
        codigo_python="def comportamiento():\n    return 1",
    )

def configurar_db_eliminacion(
    db,
    comportamiento=None,
    partido_activo=None,
):
    query_comportamiento = MagicMock()
    query_comportamiento.filter.return_value.first.return_value = (
        comportamiento
    )

    query_partido = MagicMock()
    query_partido.join.return_value.filter.return_value.first.return_value = (
        partido_activo
    )

    query_seleccion = MagicMock()
    query_seleccion_liga = MagicMock()

    def obtener_query(modelo):
        if modelo == Comportamiento:
            return query_comportamiento

        if modelo == Partido:
            return query_partido

        if modelo == SeleccionPartido:
            return query_seleccion

        if modelo == SeleccionLiga:
            return query_seleccion_liga

    db.query.side_effect = obtener_query

    return (
        query_comportamiento,
        query_partido,
        query_seleccion,
        query_seleccion_liga,
    )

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

def test_eliminar_comportamiento_elimina_correctamente(db):
    comportamiento = Comportamiento(
        id_usuario=7,
        nombre="Buscar pelota",
        codigo="def comportamiento():\n    return 1",
    )
    comportamiento.id = 10

    _, _, query_seleccion, _ = configurar_db_eliminacion(
        db,
        comportamiento=comportamiento,
    )

    eliminar_comportamiento(10, 7, db)

    db.delete.assert_called_once_with(comportamiento)
    db.commit.assert_called_once_with()

    query_seleccion.filter.assert_called_once()
    query_seleccion.filter.return_value.update.assert_called_once_with(
        {SeleccionPartido.id_comportamiento: None},
        synchronize_session=False,
    )

def test_eliminar_comportamiento_inexistente_lanza_error(db):

    configurar_db_eliminacion(db)

    with pytest.raises(ComportamientoNoExisteError):
        eliminar_comportamiento(10, 7, db)

    db.delete.assert_not_called()
    db.commit.assert_not_called()

def test_eliminar_comportamiento_de_otro_usuario_lanza_error(db):

    comportamiento = Comportamiento(
        id_usuario=8,
        nombre="Buscar pelota",
        codigo="def comportamiento():\n    return 1",
    )
    comportamiento.id = 10

    configurar_db_eliminacion(
        db,
        comportamiento=comportamiento,
    )

    with pytest.raises(ComportamientoNoEliminableError):
        eliminar_comportamiento(10, 7, db)

    db.delete.assert_not_called()
    db.commit.assert_not_called()

def test_eliminar_comportamiento_default_lanza_error(db):

    comportamiento = Comportamiento(
        id_usuario=0,
        nombre="Ir al arco",
        codigo="def comportamiento():\n    return 1",
    )
    comportamiento.id = 10

    configurar_db_eliminacion(
        db,
        comportamiento=comportamiento,
    )

    with pytest.raises(ComportamientoNoEliminableError):
        eliminar_comportamiento(10, 7, db)

    db.delete.assert_not_called()
    db.commit.assert_not_called()

def test_eliminar_comportamiento_usuario_en_partido_activo_lanza_error(db):

    comportamiento = Comportamiento(
        id_usuario=7,
        nombre="Buscar pelota",
        codigo="def comportamiento():\n    return 1",
    )
    comportamiento.id = 10

    partido_activo = SimpleNamespace(id=5)

    configurar_db_eliminacion(
        db,
        comportamiento=comportamiento,
        partido_activo=partido_activo,
    )

    with pytest.raises(UsuarioEnPartidoError):
        eliminar_comportamiento(10, 7, db)

    db.delete.assert_not_called()
    db.commit.assert_not_called()

def test_eliminar_comportamiento_desasigna_jugadores(db):

    comportamiento = Comportamiento(
        id_usuario=7,
        nombre="Buscar pelota",
        codigo="def comportamiento():\n    return 1",
    )
    comportamiento.id = 10

    _, _, query_seleccion, query_seleccion_liga = configurar_db_eliminacion(
        db,
        comportamiento=comportamiento,
    )

    eliminar_comportamiento(10, 7, db)

    query_seleccion.filter.assert_called_once()

    filtro = query_seleccion.filter.call_args.args[0]

    assert filtro.left == SeleccionPartido.id_comportamiento
    assert filtro.right.value == 10

    query_seleccion.filter.return_value.update.assert_called_once_with(
        {SeleccionPartido.id_comportamiento: None},
        synchronize_session=False,
    )

    query_seleccion_liga.filter.return_value.update.assert_called_once_with(
        {SeleccionLiga.id_comportamiento: None},
        synchronize_session=False,
    )

    db.delete.assert_called_once_with(comportamiento)
    db.commit.assert_called_once_with()

def test_eliminar_comportamiento_sin_asignaciones(db):

    comportamiento = Comportamiento(
        id_usuario=7,
        nombre="Buscar pelota",
        codigo="def comportamiento():\n    return 1",
    )
    comportamiento.id = 10

    _, _, query_seleccion, query_seleccion_liga = configurar_db_eliminacion(
        db,
        comportamiento=comportamiento,
    )

    eliminar_comportamiento(10, 7, db)

    query_seleccion.filter.return_value.update.assert_called_once()
    query_seleccion_liga.filter.return_value.update.assert_called_once()

    db.delete.assert_called_once_with(comportamiento)
    db.commit.assert_called_once_with()
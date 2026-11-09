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


def test_eliminar_comportamiento_permite_eliminar_tras_partido_finalizado(db):
    comportamiento = Comportamiento(
        id_usuario=7,
        nombre="Buscar pelota",
        codigo="def comportamiento():\n    return 1",
    )
    comportamiento.id = 10

    _, query_partido, _, _ = configurar_db_eliminacion(
        db,
        comportamiento=comportamiento,
        partido_activo=None,
    )

    eliminar_comportamiento(10, 7, db)

    filtro_estado_activo = (
        query_partido.join.return_value.filter.call_args.args[-1]
    )
    assert filtro_estado_activo.compare(Partido.estado == "INICIADO")
    db.delete.assert_called_once_with(comportamiento)
    db.commit.assert_called_once_with()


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

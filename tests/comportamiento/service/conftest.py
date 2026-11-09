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

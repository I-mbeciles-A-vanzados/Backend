from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import pytest

from Src.models.club import Club
from Src.models.comportamiento import Comportamiento
from Src.models.partido import Partido, SeleccionPartido
from Src.partido.cerebro.comportamiento.cargador import (
    ErrorDeCargaDeComportamiento,
)
from Src.schemas.partido_schemas import CambiarComportamientoRequest
from Src.services.comportamiento_partido_service import (
    AccesoJugadorDenegadoError,
    ComportamientoNoDisponibleError,
    ErrorDeCargaEnPartidoError,
    JugadorNoEnPartidoError,
    JugadorNoTitularError,
    PartidoNoEnEjecucionError,
    PartidoNoExisteError,
    cambiar_comportamiento_en_partido,
)


@pytest.fixture
def db():
    return MagicMock()


@pytest.fixture
def partido_mock():
    return SimpleNamespace(id=7, estado="INICIADO")


@pytest.fixture
def club_mock():
    return SimpleNamespace(id=10, id_usuario=1)


@pytest.fixture
def seleccion_mock():
    return SimpleNamespace(
        id=5,
        partido_id=7,
        club_id=10,
        jugador_id=100,
        es_titular=True,
    )


@pytest.fixture
def comportamiento_mock():
    return SimpleNamespace(id=20, id_usuario=1)


@pytest.fixture
def jugador_en_partido_mock():
    return MagicMock()


@pytest.fixture
def director_mock(jugador_en_partido_mock, seleccion_mock):
    jugador_en_partido_mock.seleccion_partido_id = seleccion_mock.id
    equipo = SimpleNamespace(titulares=[jugador_en_partido_mock])
    estado = SimpleNamespace(equipos=[equipo])
    return SimpleNamespace(estado=estado)


def _configurar_db(
    db,
    partido_mock=None,
    club_mock=None,
    seleccion_mock=None,
    comportamiento_mock=None,
):
    def get_side_effect(model, _id):
        if model is Partido:
            return partido_mock
        if model is Club:
            return club_mock
        return MagicMock()

    db.get.side_effect = get_side_effect

    query_seleccion = MagicMock()
    query_seleccion.filter_by.return_value.one_or_none.return_value = seleccion_mock

    query_comportamiento = MagicMock()
    query_comportamiento.filter.return_value.one_or_none.return_value = comportamiento_mock

    def query_side_effect(model):
        if model is SeleccionPartido:
            return query_seleccion
        if model is Comportamiento:
            return query_comportamiento
        return MagicMock()

    db.query.side_effect = query_side_effect


@pytest.fixture
def datos():
    return CambiarComportamientoRequest(
        jugador=5,
        comportamiento=20,
    )


def test_partido_no_existe_devuelve_404(db, datos):
    _configurar_db(db, partido_mock=None)

    with pytest.raises(PartidoNoExisteError, match="no existe"):
        cambiar_comportamiento_en_partido(db, 7, datos, usuario_id=1)


def test_partido_no_en_ejecucion_devuelve_409(
    db, partido_mock, datos
):
    _configurar_db(db, partido_mock=partido_mock)

    with patch(
        "Src.services.comportamiento_partido_service.obtener_partido_activo",
        return_value=None,
    ):
        with pytest.raises(
            PartidoNoEnEjecucionError, match="no está en ejecución"
        ):
            cambiar_comportamiento_en_partido(db, 7, datos, usuario_id=1)


def test_jugador_no_participa_devuelve_422(
    db, partido_mock, datos
):
    _configurar_db(
        db,
        partido_mock=partido_mock,
        seleccion_mock=None,
    )

    with patch(
        "Src.services.comportamiento_partido_service.obtener_partido_activo",
        return_value=MagicMock(),
    ):
        with pytest.raises(
            JugadorNoEnPartidoError, match="no participa"
        ):
            cambiar_comportamiento_en_partido(db, 7, datos, usuario_id=1)


def test_jugador_no_titular_devuelve_422(
    db, partido_mock, seleccion_mock, datos
):
    seleccion_mock.es_titular = False
    _configurar_db(
        db,
        partido_mock=partido_mock,
        seleccion_mock=seleccion_mock,
    )

    with patch(
        "Src.services.comportamiento_partido_service.obtener_partido_activo",
        return_value=MagicMock(),
    ):
        with pytest.raises(
            JugadorNoTitularError, match="no es titular"
        ):
            cambiar_comportamiento_en_partido(db, 7, datos, usuario_id=1)


def test_club_no_pertenece_a_usuario_devuelve_403(
    db, partido_mock, seleccion_mock, datos
):
    _configurar_db(
        db,
        partido_mock=partido_mock,
        seleccion_mock=seleccion_mock,
        club_mock=SimpleNamespace(id=10, id_usuario=99),
    )

    with patch(
        "Src.services.comportamiento_partido_service.obtener_partido_activo",
        return_value=MagicMock(),
    ):
        with pytest.raises(
            AccesoJugadorDenegadoError, match="No puedes modificar"
        ):
            cambiar_comportamiento_en_partido(db, 7, datos, usuario_id=1)


def test_comportamiento_no_disponible_devuelve_422(
    db, partido_mock, seleccion_mock, club_mock, datos
):
    _configurar_db(
        db,
        partido_mock=partido_mock,
        seleccion_mock=seleccion_mock,
        club_mock=club_mock,
        comportamiento_mock=None,
    )

    with patch(
        "Src.services.comportamiento_partido_service.obtener_partido_activo",
        return_value=MagicMock(),
    ):
        with pytest.raises(
            ComportamientoNoDisponibleError, match="no existe o no está disponible"
        ):
            cambiar_comportamiento_en_partido(db, 7, datos, usuario_id=1)


def test_error_de_carga_devuelve_422_y_conserva_comportamiento(
    db,
    partido_mock,
    seleccion_mock,
    club_mock,
    comportamiento_mock,
    director_mock,
    jugador_en_partido_mock,
    datos,
):
    _configurar_db(
        db,
        partido_mock=partido_mock,
        seleccion_mock=seleccion_mock,
        club_mock=club_mock,
        comportamiento_mock=comportamiento_mock,
    )

    with patch(
        "Src.services.comportamiento_partido_service.obtener_partido_activo",
        return_value=director_mock,
    ), patch(
        "Src.services.comportamiento_partido_service.cargar_comportamiento",
        side_effect=ErrorDeCargaDeComportamiento(
            20, "Comportamiento 20", "código inválido"
        ),
    ):
        with pytest.raises(
            ErrorDeCargaEnPartidoError,
            match="No se pudo cargar el comportamiento",
        ):
            cambiar_comportamiento_en_partido(db, 7, datos, usuario_id=1)

    jugador_en_partido_mock.cambiar_comportamiento.assert_not_called()


def test_cambio_exitoso_actualiza_jugador_en_memoria(
    db,
    partido_mock,
    seleccion_mock,
    club_mock,
    comportamiento_mock,
    director_mock,
    jugador_en_partido_mock,
    datos,
):
    _configurar_db(
        db,
        partido_mock=partido_mock,
        seleccion_mock=seleccion_mock,
        club_mock=club_mock,
        comportamiento_mock=comportamiento_mock,
    )

    comportamiento_cargado = MagicMock()
    jugador_en_partido_mock.id_jugador = seleccion_mock.jugador_id
    jugador_en_partido_mock.id_comportamiento = datos.comportamiento

    with patch(
        "Src.services.comportamiento_partido_service.obtener_partido_activo",
        return_value=director_mock,
    ), patch(
        "Src.services.comportamiento_partido_service.cargar_comportamiento",
        return_value=comportamiento_cargado,
    ) as cargar_mock:
        resultado = cambiar_comportamiento_en_partido(
            db, 7, datos, usuario_id=1
        )

    assert cargar_mock.call_args[0][0] == 20
    # El segundo argumento posicional es el diccionario de primitivas.
    assert len(cargar_mock.call_args[0]) == 2
    assert cargar_mock.call_args[0][1] is not None

    jugador_en_partido_mock.cambiar_comportamiento.assert_called_once_with(
        20,
        comportamiento_cargado,
    )

    db.commit.assert_not_called()
    db.flush.assert_not_called()

    assert resultado == {
        "jugador_id": seleccion_mock.jugador_id,
        "comportamiento_id": 20,
    }


def test_comportamiento_por_defecto_es_valido(
    db,
    partido_mock,
    seleccion_mock,
    club_mock,
    director_mock,
    jugador_en_partido_mock,
    datos,
):
    comportamiento_default = SimpleNamespace(id=20, id_usuario=0)
    _configurar_db(
        db,
        partido_mock=partido_mock,
        seleccion_mock=seleccion_mock,
        club_mock=club_mock,
        comportamiento_mock=comportamiento_default,
    )

    with patch(
        "Src.services.comportamiento_partido_service.obtener_partido_activo",
        return_value=director_mock,
    ), patch(
        "Src.services.comportamiento_partido_service.cargar_comportamiento",
        return_value=MagicMock(),
    ):
        cambiar_comportamiento_en_partido(db, 7, datos, usuario_id=1)

    jugador_en_partido_mock.cambiar_comportamiento.assert_called_once()

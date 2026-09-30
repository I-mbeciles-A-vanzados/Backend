import pytest
from fastapi import HTTPException
from unittest.mock import MagicMock, patch
from types import SimpleNamespace

from Src.endpoints.jugador_endpoints import crear_jugador_endpoint
from Src.schemas.jugador_schemas import CreacionJugador
from Src.services.jugador_services import (
    DatosJugadorInvalidosError,
    PacssPuntosNegativos,
    PacssSuperanLimiteError,
)


@pytest.fixture
def jugador_datos():
    return CreacionJugador(
        nombre_jugador="Lionel Messi",
        dorsal=10,
        power=50,
        agility=50,
        control=60,
        speed=60,
        strength=70,
    )


def test_crear_jugador_devuelve_datos_del_jugador_creado(jugador_datos):
    db = MagicMock()
    jugador_creado = SimpleNamespace(
        id=1,
        nombre_jugador=jugador_datos.nombre_jugador,
        dorsal=jugador_datos.dorsal,
        power=jugador_datos.power,
        agility=jugador_datos.agility,
        control=jugador_datos.control,
        speed=jugador_datos.speed,
        strength=jugador_datos.strength,
        id_club=10,
    )

    with patch(
        "Src.endpoints.jugador_endpoints.crear_jugador",
        return_value=jugador_creado,
    ) as crear_jugador_mock:
        respuesta = crear_jugador_endpoint(10, jugador_datos, db, 1)

    crear_jugador_mock.assert_called_once_with(jugador_datos, 10, db)
    assert respuesta == jugador_creado


def test_crear_jugador_devuelve_400_si_los_datos_son_invalidos(
    jugador_datos,
):
    with patch(
        "Src.endpoints.jugador_endpoints.crear_jugador",
        side_effect=DatosJugadorInvalidosError,
    ):
        with pytest.raises(HTTPException) as error:
            crear_jugador_endpoint(10, jugador_datos, MagicMock(), 1)

    assert error.value.status_code == 400
    assert error.value.detail == "datos invalidos"


def test_crear_jugador_devuelve_422_si_hay_skills_negativas(jugador_datos):
    with patch(
        "Src.endpoints.jugador_endpoints.crear_jugador",
        side_effect=PacssPuntosNegativos,
    ):
        with pytest.raises(HTTPException) as error:
            crear_jugador_endpoint(10, jugador_datos, MagicMock(), 1)

    assert error.value.status_code == 422
    assert error.value.detail == "skills negativas"


def test_crear_jugador_devuelve_422_si_supera_limite(jugador_datos):
    with patch(
        "Src.endpoints.jugador_endpoints.crear_jugador",
        side_effect=PacssSuperanLimiteError,
    ):
        with pytest.raises(HTTPException) as error:
            crear_jugador_endpoint(10, jugador_datos, MagicMock(), 1)

    assert error.value.status_code == 422
    assert error.value.detail == (
        "Suma de Atributos != 300 o Atributo no entre [20-100]"
    )
import pytest
from unittest.mock import MagicMock, patch
from fastapi import HTTPException
from types import SimpleNamespace

from Src.endpoints.club_endpoints import crear_club_endpoint
from Src.services.club_services import (
    DatosUsuarioInvalidosError,
    ClubExistenteError,
)
from Src.schemas.club_schemas import CrearClub


@pytest.fixture
def club_datos():
    return CrearClub(
        nombre_club="Barcelona",
        avatar="barcelona.png",
    )

def test_crear_club_devuelve_datos_del_club_creado(club_datos):
    datos = club_datos
    db = MagicMock()

    club_creado = SimpleNamespace(
        id=1,
        nombre_club=datos.nombre_club,
        avatar=datos.avatar,
        id_usuario=10,
    )

    with patch(
        "Src.endpoints.club_endpoints.crear_club",
        return_value=club_creado,
    ) as crear_club_mock:

        respuesta = crear_club_endpoint(datos, 10, db)

    crear_club_mock.assert_called_once_with(
        datos,
        10,
        db,
    )

    assert respuesta == {
        "id": 1,
        "nombre_club": "Barcelona",
        "avatar": "barcelona.png",
        "id_usuario": 10,
    }

def test_crear_club_devuelve_400_si_los_datos_son_invalidos(
    club_datos
):
    with patch(
        "Src.endpoints.club_endpoints.crear_club",
        side_effect=DatosUsuarioInvalidosError,
    ):
        with pytest.raises(HTTPException) as error:
            crear_club_endpoint(
                club_datos,
                10,
                MagicMock(),
            )

    assert error.value.status_code == 400
    assert error.value.detail == "Datos invalidos"


def test_crear_club_devuelve_409_si_el_club_ya_existe(
    club_datos
):
    with patch(
        "Src.endpoints.club_endpoints.crear_club",
        side_effect=ClubExistenteError,
    ):
        with pytest.raises(HTTPException) as error:
            crear_club_endpoint(
                club_datos,
                10,
                MagicMock(),
            )

    assert error.value.status_code == 409
    assert error.value.detail == (
        "El club ingresado ya existe en el sistema"
    )
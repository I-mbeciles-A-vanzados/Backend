import asyncio

import pytest
from unittest.mock import MagicMock, patch
from fastapi import HTTPException
from types import SimpleNamespace

from Src.endpoints.club_endpoints import (
    crear_club_endpoint,
    obtener_mis_clubes,
    obtener_ranking_global,
    obtener_todos_los_clubs_existentes,
)
from Src.services.club_services import (
    DatosUsuarioInvalidosError,
    ClubExistenteError,
    obtener_clubes_por_usuario,
    obtener_ranking_clubes,
    obtener_todos_los_clubes,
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
    )

    with patch(
        "Src.endpoints.club_endpoints.crear_club",
        return_value=club_creado,
    ) as crear_club_mock:

        respuesta = asyncio.run(crear_club_endpoint(datos, 10, db))

    crear_club_mock.assert_called_once_with(
        datos,
        10,
        db,
    )

    assert respuesta == {
        "id": 1,
        "nombre_club": "Barcelona",
        "avatar": "barcelona.png",
    }

def test_crear_club_devuelve_400_si_los_datos_son_invalidos(
    club_datos
):
    with patch(
        "Src.endpoints.club_endpoints.crear_club",
        side_effect=DatosUsuarioInvalidosError,
    ):
        with pytest.raises(HTTPException) as error:
            asyncio.run(crear_club_endpoint(
                club_datos,
                10,
                MagicMock(),
            ))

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
            asyncio.run(crear_club_endpoint(
                club_datos,
                10,
                MagicMock(),
            ))

    assert error.value.status_code == 409
    assert error.value.detail == (
        "El club ingresado ya existe en el sistema"
    )

def test_obtener_mis_clubes():
    db = MagicMock()

    clubes = [
        SimpleNamespace(
            id=1,
            nombre_club="barcelona",
            avatar="barcelona.png",
            id_usuario=10,
        ),
        SimpleNamespace(
            id=2,
            nombre_club="rma",
            avatar="rma.png",
            id_usuario=10,
        ),
    ]

    with patch(
        "Src.endpoints.club_endpoints.obtener_clubes_por_usuario",
        return_value=clubes,
    ) as obtener_clubes_mock:
        respuesta = obtener_mis_clubes(10, db)

    obtener_clubes_mock.assert_called_once_with(10, db)
    assert respuesta == {
        "clubs": [
            {
                "club_id": 1,
                "nombre": "barcelona",
                "avatar": "barcelona.png",
            },
            {
                "club_id": 2,
                "nombre": "rma",
                "avatar": "rma.png",
            },
        ]
    }

def test_obtener_mis_clubes_devuelve_lista_vacia_si_no_hay_clubes():
    db = MagicMock()

    with patch(
        "Src.endpoints.club_endpoints.obtener_clubes_por_usuario",
        return_value=[],
    ) as obtener_clubes_mock:
        respuesta = obtener_mis_clubes(10, db)

    obtener_clubes_mock.assert_called_once_with(10, db)
    assert respuesta == {"clubs": []}

def test_obtener_todos_los_clubes():
    db = MagicMock()

    clubes = [
        SimpleNamespace(
            id=1,
            nombre_club="barcelona",
            avatar="barcelona.png",
            id_usuario=10,
        ),
        SimpleNamespace(
            id=2,
            nombre_club="rma",
            avatar="rma.png",
            id_usuario=10,
        ),
    ]

    with patch(
        "Src.endpoints.club_endpoints.obtener_todos_los_clubes",
        return_value=clubes,
    ) as obtener_clubes_mock:
        respuesta = obtener_todos_los_clubs_existentes(db)

    obtener_clubes_mock.assert_called_once_with(db)
    assert respuesta == {
        "clubs": [
            {
                "club_id": 1,
                "nombre": "barcelona",
                "avatar": "barcelona.png",
            },
            {
                "club_id": 2,
                "nombre": "rma",
                "avatar": "rma.png",
            },
        ]
    }

def test_obtener_todos_los_clubes_devuelve_lista_vacia_si_no_hay_clubes():
    db = MagicMock()

    with patch(
        "Src.endpoints.club_endpoints.obtener_todos_los_clubes",
        return_value=[],
    ) as obtener_clubes_mock:
        respuesta = obtener_todos_los_clubs_existentes(db)

    obtener_clubes_mock.assert_called_once_with(db)
    assert respuesta == {"clubs": []}


def test_obtener_ranking_global_devuelve_estadisticas():
    db = MagicMock()
    ranking = [
        {
            "club_id": 1,
            "nombre": "Barcelona",
            "avatar": "barcelona.png",
            "puntos": 3,
            "goles_a_favor": 2,
            "goles_en_contra": 1,
            "diferencia_de_goles": 1,
        },
    ]

    with patch(
        "Src.endpoints.club_endpoints.obtener_ranking_clubes",
        return_value=ranking,
    ) as obtener_ranking_mock:
        respuesta = obtener_ranking_global(db)

    obtener_ranking_mock.assert_called_once_with(db)
    assert respuesta == {"clubs": ranking}
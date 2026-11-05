# tests/liga/services/test_cambiar_alineacion.py
from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest
from sqlalchemy.exc import SQLAlchemyError

from Src.schemas.liga_schemas import JugadorSeleccionRequest, SeleccionClubRequest
from Src.services.liga_services import (
    AccesoLigaDenegadoError,
    ClubNoEncontradoError,
    ClubNoPerteneceALigaError,
    DatosLigaInvalidosError,
    LigaNoEncontradaError,
    SeleccionInvalidaError,
    cambiar_alineacion,
)


def _datos_request():
    return SeleccionClubRequest(
        titulares=[
            JugadorSeleccionRequest(id_jugador=4, id_comportamiento=10),
            JugadorSeleccionRequest(id_jugador=2, id_comportamiento=20),
            JugadorSeleccionRequest(id_jugador=3, id_comportamiento=30),
        ],
        suplentes=[
            JugadorSeleccionRequest(id_jugador=1),
            JugadorSeleccionRequest(id_jugador=5),
            JugadorSeleccionRequest(id_jugador=6),
        ],
    )


def _seleccion_row(jugador_id, es_titular, id_comportamiento, nombre):
    return SimpleNamespace(
        jugador_id=jugador_id,
        es_titular=es_titular,
        id_comportamiento=id_comportamiento,
        jugador=SimpleNamespace(nombre_jugador=nombre),
    )


def _jugador_row(jugador_id, id_club=10):
    return SimpleNamespace(id=jugador_id, id_club=id_club)


def _comportamiento_row(comportamiento_id, id_usuario=1):
    return SimpleNamespace(id=comportamiento_id, id_usuario=id_usuario)


def _preparar_db(
    liga_existe=True,
    club_existe=True,
    pertenece_a_liga=True,
    usuario_club=1,
    jugadores_en_club=None,
    comportamientos_disponibles=None,
    commit_falla=False,
):
    db = MagicMock()

    liga = SimpleNamespace(id=1, estado="ABIERTA") if liga_existe else None
    club = SimpleNamespace(id=10, id_usuario=usuario_club) if club_existe else None
    db.get.side_effect = [liga, club]

    pertenece = SimpleNamespace(liga_id=1, club_id=10) if pertenece_a_liga else None

    if jugadores_en_club is None:
        jugadores_en_club = [1, 2, 3, 4, 5, 6]

    if comportamientos_disponibles is None:
        comportamientos_disponibles = [10, 20, 30]

    jugadores = [_jugador_row(jid) for jid in jugadores_en_club]
    comportamientos = [_comportamiento_row(cid) for cid in comportamientos_disponibles]

    selecciones_finales = [
        _seleccion_row(4, True, 10, "J4"),
        _seleccion_row(2, True, 20, "J2"),
        _seleccion_row(3, True, 30, "J3"),
        _seleccion_row(1, False, None, "J1"),
        _seleccion_row(5, False, None, "J5"),
        _seleccion_row(6, False, None, "J6"),
    ]

    def _query_side_effect(modelo):
        consulta = MagicMock()
        filtro = MagicMock()

        if modelo.__name__ == "ClubesEnLiga":
            filtro.first.return_value = pertenece
        elif modelo.__name__ == "Jugador":
            filtro.all.return_value = jugadores
        elif modelo.__name__ == "Comportamiento":
            filtro.all.return_value = comportamientos
        elif modelo.__name__ == "SeleccionLiga":
            filtro.all.return_value = selecciones_finales

        consulta.filter.return_value = filtro
        return consulta

    db.query.side_effect = _query_side_effect

    if commit_falla:
        db.commit.side_effect = SQLAlchemyError("fallo de base de datos")

    return db


def test_cambiar_alineacion_reemplaza_seleccion_completa():
    db = _preparar_db()

    resultado = cambiar_alineacion(1, 10, _datos_request(), 1, db)

    assert resultado["liga_id"] == 1
    assert resultado["club_id"] == 10
    assert len(resultado["titulares"]) == 3
    assert len(resultado["suplentes"]) == 3
    assert all(j["jugador_id"] in {2, 3, 4} for j in resultado["titulares"])
    assert all(j["jugador_id"] in {1, 5, 6} for j in resultado["suplentes"])
    assert any(
        j["jugador_id"] == 4 and j["id_comportamiento"] == 10
        for j in resultado["titulares"]
    )
    assert any(
        j["jugador_id"] == 1 and j["id_comportamiento"] is None
        for j in resultado["suplentes"]
    )
    db.commit.assert_called_once()
    db.rollback.assert_not_called()


def test_cambiar_alineacion_rechaza_liga_inexistente():
    db = _preparar_db(liga_existe=False)

    with pytest.raises(LigaNoEncontradaError, match="La liga no existe"):
        cambiar_alineacion(1, 10, _datos_request(), 1, db)

    db.commit.assert_not_called()


def test_cambiar_alineacion_rechaza_club_inexistente():
    db = _preparar_db(club_existe=False)

    with pytest.raises(ClubNoEncontradoError, match="El club no existe"):
        cambiar_alineacion(1, 10, _datos_request(), 1, db)

    db.commit.assert_not_called()


def test_cambiar_alineacion_rechaza_club_que_no_pertenece_a_liga():
    db = _preparar_db(pertenece_a_liga=False)

    with pytest.raises(ClubNoPerteneceALigaError, match="El club no pertenece a la liga"):
        cambiar_alineacion(1, 10, _datos_request(), 1, db)

    db.commit.assert_not_called()


def test_cambiar_alineacion_rechaza_usuario_no_propietario():
    db = _preparar_db(usuario_club=2)

    with pytest.raises(AccesoLigaDenegadoError, match="El club no pertenece al usuario"):
        cambiar_alineacion(1, 10, _datos_request(), 1, db)

    db.commit.assert_not_called()


def test_cambiar_alineacion_rechaza_seleccion_incompleta():
    db = _preparar_db()
    datos = SeleccionClubRequest(
        titulares=[JugadorSeleccionRequest(id_jugador=1, id_comportamiento=10)],
        suplentes=[JugadorSeleccionRequest(id_jugador=4)],
    )

    with pytest.raises(SeleccionInvalidaError, match="exactamente 3 titulares"):
        cambiar_alineacion(1, 10, datos, 1, db)

    db.commit.assert_not_called()


def test_cambiar_alineacion_rechaza_titular_sin_comportamiento():
    db = _preparar_db()
    datos = SeleccionClubRequest(
        titulares=[
            JugadorSeleccionRequest(id_jugador=1, id_comportamiento=10),
            JugadorSeleccionRequest(id_jugador=2, id_comportamiento=20),
            JugadorSeleccionRequest(id_jugador=3),
        ],
        suplentes=[
            JugadorSeleccionRequest(id_jugador=4),
            JugadorSeleccionRequest(id_jugador=5),
            JugadorSeleccionRequest(id_jugador=6),
        ],
    )

    with pytest.raises(SeleccionInvalidaError, match="Cada titular debe tener un comportamiento"):
        cambiar_alineacion(1, 10, datos, 1, db)

    db.commit.assert_not_called()


def test_cambiar_alineacion_rechaza_jugadores_repetidos():
    db = _preparar_db()
    datos = SeleccionClubRequest(
        titulares=[
            JugadorSeleccionRequest(id_jugador=1, id_comportamiento=10),
            JugadorSeleccionRequest(id_jugador=2, id_comportamiento=20),
            JugadorSeleccionRequest(id_jugador=1, id_comportamiento=30),
        ],
        suplentes=[
            JugadorSeleccionRequest(id_jugador=4),
            JugadorSeleccionRequest(id_jugador=5),
            JugadorSeleccionRequest(id_jugador=6),
        ],
    )

    with pytest.raises(SeleccionInvalidaError, match="jugadores repetidos"):
        cambiar_alineacion(1, 10, datos, 1, db)

    db.commit.assert_not_called()


def test_cambiar_alineacion_rechaza_jugador_que_no_pertenece_al_club():
    db = _preparar_db(jugadores_en_club=[1, 2, 3, 4, 5])

    with pytest.raises(SeleccionInvalidaError, match="Todos los jugadores deben pertenecer al club"):
        cambiar_alineacion(1, 10, _datos_request(), 1, db)

    db.commit.assert_not_called()


def test_cambiar_alineacion_rechaza_comportamiento_no_disponible():
    db = _preparar_db(comportamientos_disponibles=[10, 20])

    with pytest.raises(
        SeleccionInvalidaError, match="comportamientos de los titulares no están disponibles"
    ):
        cambiar_alineacion(1, 10, _datos_request(), 1, db)

    db.commit.assert_not_called()


def test_cambiar_alineacion_hace_rollback_si_falla_el_commit():
    db = _preparar_db(commit_falla=True)

    with pytest.raises(DatosLigaInvalidosError, match="No se pudo actualizar la alineación"):
        cambiar_alineacion(1, 10, _datos_request(), 1, db)

    db.rollback.assert_called_once()

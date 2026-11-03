# tests/liga/services/test_cambiar_alineacion.py
from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest
from sqlalchemy.exc import SQLAlchemyError

from Src.schemas.liga_schemas import CambiarAlineacionRequest
from Src.services.liga_services import (
    AccesoLigaDenegadoError,
    ClubNoEncontradoError,
    ClubNoPerteneceALigaError,
    DatosLigaInvalidosError,
    JugadorNoEncontradoError,
    LigaNoEncontradaError,
    SeleccionInvalidaError,
    cambiar_alineacion,
)


def _datos_request(titular_id=1, suplente_id=4):
    return CambiarAlineacionRequest(
        jugador_titular_id=titular_id,
        jugador_suplente_id=suplente_id,
    )


def _seleccion_row(jugador_id, es_titular, id_comportamiento, nombre):
    return SimpleNamespace(
        jugador_id=jugador_id,
        es_titular=es_titular,
        id_comportamiento=id_comportamiento,
        jugador=SimpleNamespace(nombre_jugador=nombre),
    )


def _preparar_db(
    liga_existe=True,
    club_existe=True,
    pertenece_a_liga=True,
    usuario_club=1,
    titular_es_titular=True,
    suplente_es_titular=False,
    titular_en_seleccion=True,
    suplente_en_seleccion=True,
    mismo_jugador=False,
    commit_falla=False,
):
    db = MagicMock()

    liga = SimpleNamespace(id=1, estado="ABIERTA") if liga_existe else None
    club = SimpleNamespace(id=10, id_usuario=usuario_club) if club_existe else None
    db.get.side_effect = [liga, club]

    pertenece = SimpleNamespace(liga_id=1, club_id=10) if pertenece_a_liga else None

    titular = (
        _seleccion_row(1, titular_es_titular, 5, "J1")
        if titular_en_seleccion
        else None
    )
    suplente = (
        titular
        if mismo_jugador
        else _seleccion_row(4, suplente_es_titular, None, "J4")
        if suplente_en_seleccion
        else None
    )

    selecciones_finales = [
        _seleccion_row(4, True, None, "J4"),
        _seleccion_row(2, True, 5, "J2"),
        _seleccion_row(3, True, 5, "J3"),
        _seleccion_row(1, False, 5, "J1"),
        _seleccion_row(5, False, None, "J5"),
        _seleccion_row(6, False, None, "J6"),
    ]

    # Contador real (no MagicMock) para distinguir los tres usos de SeleccionLiga.
    contador = {"seleccion": 0}

    def _query_side_effect(modelo):
        consulta = MagicMock()
        filtro = MagicMock()

        if modelo.__name__ == "ClubesEnLiga":
            filtro.first.return_value = pertenece
        elif modelo.__name__ == "SeleccionLiga":
            # Primer y segundo uso: búsqueda puntual de jugador.
            # Tercer uso: trae toda la selección del club en la liga.
            if contador["seleccion"] == 0:
                filtro.first.return_value = titular
            elif contador["seleccion"] == 1:
                filtro.first.return_value = suplente
            else:
                filtro.all.return_value = selecciones_finales
            contador["seleccion"] += 1

        consulta.filter.return_value = filtro
        return consulta

    db.query.side_effect = _query_side_effect

    if commit_falla:
        db.commit.side_effect = SQLAlchemyError("fallo de base de datos")

    return db


def test_cambiar_alineacion_intercambia_titularidad_y_conserva_comportamientos():
    db = _preparar_db()

    resultado = cambiar_alineacion(1, 10, _datos_request(), 1, db)

    assert resultado["liga_id"] == 1
    assert resultado["club_id"] == 10
    assert len(resultado["titulares"]) == 3
    assert len(resultado["suplentes"]) == 3
    assert any(j["jugador_id"] == 4 for j in resultado["titulares"])
    assert any(j["jugador_id"] == 1 for j in resultado["suplentes"])
    assert any(
        j["jugador_id"] == 4 and j["id_comportamiento"] is None
        for j in resultado["titulares"]
    )
    assert any(
        j["jugador_id"] == 1 and j["id_comportamiento"] == 5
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


def test_cambiar_alineacion_rechaza_jugador_no_en_seleccion():
    db = _preparar_db(titular_en_seleccion=False)

    with pytest.raises(JugadorNoEncontradoError, match="Jugador no encontrado en la alineación"):
        cambiar_alineacion(1, 10, _datos_request(), 1, db)

    db.commit.assert_not_called()


def test_cambiar_alineacion_rechaza_mismo_jugador():
    db = _preparar_db(mismo_jugador=True)

    with pytest.raises(SeleccionInvalidaError, match="Los jugadores seleccionados son el mismo"):
        cambiar_alineacion(1, 10, _datos_request(titular_id=1, suplente_id=1), 1, db)

    db.commit.assert_not_called()


def test_cambiar_alineacion_rechaza_titular_que_no_es_titular():
    db = _preparar_db(titular_es_titular=False)

    with pytest.raises(SeleccionInvalidaError, match="El primer jugador no es titular"):
        cambiar_alineacion(1, 10, _datos_request(), 1, db)

    db.commit.assert_not_called()


def test_cambiar_alineacion_rechaza_suplente_que_es_titular():
    db = _preparar_db(suplente_es_titular=True)

    with pytest.raises(SeleccionInvalidaError, match="El segundo jugador no es suplente"):
        cambiar_alineacion(1, 10, _datos_request(), 1, db)

    db.commit.assert_not_called()


def test_cambiar_alineacion_hace_rollback_si_falla_el_commit():
    db = _preparar_db(commit_falla=True)

    with pytest.raises(DatosLigaInvalidosError, match="No se pudo actualizar la alineación"):
        cambiar_alineacion(1, 10, _datos_request(), 1, db)

    db.rollback.assert_called_once()

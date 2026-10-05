import pytest

from Src.partido.cerebro.percepcion import constantes_de, percepcion_de


def test_percepcion_de_incluye_posiciones_y_pacss_del_jugador(estado_partido):
    jugador = estado_partido.jugador(1)

    percepcion = percepcion_de(estado_partido, jugador.id_jugador)

    assert percepcion["mi_posicion"] == jugador.posicion_tick
    assert percepcion["posicion_pelota"] == estado_partido.posicion_pelota
    assert percepcion["mi_pacss"] == jugador.pacss


def test_percepcion_de_incluye_solo_posiciones_de_titulares(estado_partido):
    jugador = estado_partido.jugador(1)
    equipo = estado_partido.equipo_de(jugador.id_jugador)
    rival = estado_partido.rival_de(equipo.id_club)

    percepcion = percepcion_de(estado_partido, jugador.id_jugador)

    assert percepcion["posicion_companeros"] == tuple(
        companero.posicion_tick
        for companero in equipo.titulares
        if companero.id_jugador != jugador.id_jugador
    )
    assert percepcion["posicion_contrincantes"] == tuple(
        contrincante.posicion_tick for contrincante in rival.titulares
    )
    assert len(percepcion["posicion_companeros"]) == 2
    assert len(percepcion["posicion_contrincantes"]) == 3


def test_percepcion_de_no_expone_comportamientos(estado_partido):
    percepcion = percepcion_de(estado_partido, 1)

    assert set(percepcion) == {
        "mi_posicion",
        "posicion_pelota",
        "posicion_companeros",
        "posicion_contrincantes",
        "mi_pacss",
        "puede_patear_por_recuperacion",
    }

    assert len(percepcion) == 6
    assert all("comportamiento" not in clave for clave in percepcion)


def test_percepcion_de_es_de_solo_lectura(estado_partido):
    percepcion = percepcion_de(estado_partido, 1)

    with pytest.raises(TypeError):
        percepcion["mi_posicion"] = (0, 0)


def test_percepcion_de_es_una_copia_del_estado_en_el_momento_de_consultarla(
    estado_partido,
):
    percepcion = percepcion_de(estado_partido, 1)

    estado_partido.mover_jugador(1, (40, 40))
    estado_partido.mover_jugador(2, (41, 41))
    estado_partido.mover_jugador(11, (60, 40))
    estado_partido.mover_pelota((50, 30))

    assert percepcion["mi_posicion"] == (10, 10)
    assert percepcion["posicion_pelota"] == (50, 25)
    assert percepcion["posicion_companeros"] == ((20, 20), (30, 30))
    assert percepcion["posicion_contrincantes"] == ((70, 10), (80, 20), (90, 30))


@pytest.mark.parametrize("id_jugador", [4, 99])
def test_percepcion_de_rechaza_suplentes_y_jugadores_que_no_juegan(
    estado_partido, id_jugador
):
    with pytest.raises(ValueError):
        percepcion_de(estado_partido, id_jugador)


@pytest.mark.parametrize(
    ("id_jugador", "arco_propio", "arco_contrincante"),
    [
        (1, (0, 25), (100, 25)),
        (11, (100, 25), (0, 25)),
    ],
)
def test_constantes_de_devuelve_constantes_del_equipo(
    estado_partido, id_jugador, arco_propio, arco_contrincante
):
    constantes = constantes_de(estado_partido, id_jugador)

    assert constantes["POSICION_ARCO_PROPIO"] == arco_propio
    assert constantes["POSICION_ARCO_CONTRINCANTE"] == arco_contrincante
    assert constantes["POSICION_MEDIOCAMPO"] == (50, 25)
    assert set(constantes) == {
        "POSICION_ARCO_PROPIO",
        "POSICION_ARCO_CONTRINCANTE",
        "POSICION_MEDIOCAMPO",
    }


@pytest.mark.parametrize("id_jugador", [4, 99])
def test_constantes_de_rechaza_suplentes_y_jugadores_que_no_juegan(
    estado_partido, id_jugador
):
    with pytest.raises(ValueError):
        constantes_de(estado_partido, id_jugador)


def test_constantes_de_es_de_solo_lectura(estado_partido):
    constantes = constantes_de(estado_partido, 1)

    with pytest.raises(TypeError):
        constantes["POSICION_ARCO_PROPIO"] = (50, 25)

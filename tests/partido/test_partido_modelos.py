from unittest.mock import Mock

import pytest

from Src.partido.modelos.cancha import (
    ANCHO_CANCHA,
    LARGO_CANCHA,
    Cancha,
    Posicion,
    validar_posicion,
)
from Src.partido.modelos.equipo_en_partido import EquipoEnPartido
from Src.partido.modelos.estado_partido import EstadoPartido
from Src.partido.modelos.jugador_en_partido import JugadorEnPartido, Pacss


PACSS = Pacss(60, 60, 60, 60, 60)


def crear_jugadores_dinamicos(id_inicial: int):
    return [
        JugadorEnPartido(
            id_jugador=id_inicial + indice,
            pacss=PACSS,
            posicion_inicial=(indice, 10),
            es_titular=indice <= 3,
            id_comportamiento=id_inicial + indice if indice <= 3 else None,
            comportamiento_cargado=Mock() if indice <= 3 else None,
        )
        for indice in range(1, 7)
    ]


def crear_equipo(id_club: int, id_jugador_inicial: int, lado_izquierdo: bool):
    if lado_izquierdo:
        arco_propio = Cancha.arco_izquierdo
        arco_contrincante = Cancha.arco_derecho
    else:
        arco_propio = Cancha.arco_derecho
        arco_contrincante = Cancha.arco_izquierdo

    return EquipoEnPartido(
        id_club,
        crear_jugadores_dinamicos(id_jugador_inicial),
        arco_propio,
        arco_contrincante,
        nombre_club=f"Club {id_club}",
        avatar=f"club{id_club}.png",
    )


def test_cancha_define_posiciones_fijas_y_valida_limites():
    assert Cancha.arco_izquierdo == Posicion(0, ANCHO_CANCHA // 2)
    assert Cancha.arco_derecho == Posicion(LARGO_CANCHA, ANCHO_CANCHA // 2)
    assert Cancha.mediocampo == Posicion(LARGO_CANCHA // 2, ANCHO_CANCHA // 2)
    assert validar_posicion((0, 0)) == Posicion(0, 0)
    assert validar_posicion((LARGO_CANCHA, ANCHO_CANCHA)) == Posicion(100, 50)

    with pytest.raises(ValueError):
        validar_posicion((LARGO_CANCHA + 1, 0))


def test_jugador_valida_rol_y_mueve_su_posicion():
    jugador = crear_jugadores_dinamicos(0)[0]

    assert jugador.es_titular is True
    assert jugador.id_comportamiento == 1
    assert jugador.comportamiento_cargado is not None
    jugador.mover_a((20, 30))
    assert jugador.posicion_tick == Posicion(20, 30)

    with pytest.raises(ValueError):
        JugadorEnPartido(99, PACSS, (0, 0), True)

    with pytest.raises(ValueError):
        JugadorEnPartido(100, PACSS, (0, 0), False, 10)

    with pytest.raises(ValueError):
        JugadorEnPartido(101, PACSS, (0, 0), True, id_comportamiento=1)

    with pytest.raises(ValueError):
        JugadorEnPartido(
            102, PACSS, (0, 0), False, comportamiento_cargado=Mock()
        )


def test_jugador_cambia_comportamiento_de_forma_consistente():
    jugador = crear_jugadores_dinamicos(0)[0]
    nuevo = Mock()

    jugador.cambiar_comportamiento(99, nuevo)

    assert jugador.id_comportamiento == 99
    assert jugador.comportamiento_cargado is nuevo


def test_jugador_permite_limpiar_comportamiento_a_suplente():
    jugador = JugadorEnPartido(
        99, PACSS, (0, 0), True, id_comportamiento=1, comportamiento_cargado=Mock()
    )

    jugador.es_titular = False
    jugador.cambiar_comportamiento(None, None)

    assert jugador.id_comportamiento is None
    assert jugador.comportamiento_cargado is None


def test_equipo_conserva_jugadores_arcos_y_goles():
    equipo = crear_equipo(1, 0, lado_izquierdo=True)

    assert len(equipo.jugadores) == 6
    assert len(equipo.titulares) == 3
    assert len(equipo.suplentes) == 3
    assert equipo.arco_propio == Cancha.arco_izquierdo
    assert equipo.arco_contrincante == Cancha.arco_derecho
    assert equipo.tiene_jugador(1) is True
    assert equipo.jugador(1) is equipo.titulares[0]

    equipo.sumar_gol()
    assert equipo.goles == 1

    with pytest.raises(ValueError):
        equipo.jugador(999)


def test_estado_consulta_y_actualiza_el_partido():
    equipo_1 = crear_equipo(1, 0, lado_izquierdo=True)
    equipo_2 = crear_equipo(2, 10, lado_izquierdo=False)
    estado = EstadoPartido(equipo_1, equipo_2, Cancha.mediocampo, partido_id=42)

    assert estado.posicion_pelota == Cancha.mediocampo
    assert estado.movimiento_pelota == (0, 0, 0)
    assert estado.partido_id == 42
    assert estado.tick_actual == 0
    assert estado.equipo(1) is equipo_1
    assert estado.rival_de(1) is equipo_2
    assert estado.equipo_de(1) is equipo_1
    assert estado.jugador(11) is equipo_2.jugador(11)

    estado.mover_pelota((40, 25))
    estado.fijar_movimiento_pelota(1, 0, 3)
    estado.mover_jugador(1, (5, 5))
    estado.avanzar_tick()
    estado.sumar_gol(2)

    assert estado.posicion_pelota == Posicion(40, 25)
    assert estado.jugador(1).posicion_tick == Posicion(5, 5)
    assert estado.movimiento_pelota == (1, 0, 3)
    assert estado.tick_actual == 1
    assert estado.goles_de(2) == 1
    assert "EstadoPartido(tick=1" in repr(estado)


def test_estado_conserva_el_id_del_partido():
    estado = EstadoPartido(
        crear_equipo(1, 0, lado_izquierdo=True),
        crear_equipo(2, 10, lado_izquierdo=False),
        Cancha.mediocampo,
        partido_id=42,
    )

    assert estado.partido_id == 42


def test_estado_rechaza_clubes_iguales_y_jugadores_repetidos():
    equipo_1 = crear_equipo(1, 0, lado_izquierdo=True)
    equipo_mismo_club = crear_equipo(1, 10, lado_izquierdo=False)
    with pytest.raises(ValueError):
        EstadoPartido(equipo_1, equipo_mismo_club, (50, 25), partido_id=42)

    equipo_con_ids_repetidos = EquipoEnPartido(
        2,
        crear_jugadores_dinamicos(0),
        Cancha.arco_derecho,
        Cancha.arco_izquierdo,
        nombre_club="Club 2",
        avatar="club2.png",
    )
    with pytest.raises(ValueError):
        EstadoPartido(equipo_1, equipo_con_ids_repetidos, (50, 25), partido_id=42)


def test_estado_rechaza_un_id_de_partido_nulo():
    with pytest.raises(ValueError, match="partido_id es obligatorio"):
        EstadoPartido(
            crear_equipo(1, 0, lado_izquierdo=True),
            crear_equipo(2, 10, lado_izquierdo=False),
            Cancha.mediocampo,
            partido_id=None,
        )
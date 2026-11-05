from unittest.mock import Mock

import pytest

from Src.partido.modelos.cancha import Cancha
from Src.partido.modelos.equipo_en_partido import EquipoEnPartido
from Src.partido.modelos.estado_partido import EstadoPartido
from Src.partido.modelos.jugador_en_partido import JugadorEnPartido, Pacss


@pytest.fixture
def estado_partido():
    posiciones_equipo_1 = (
        (10, 10),
        (20, 20),
        (30, 30),
        (5, 5),
        (15, 15),
        (25, 25),
    )
    posiciones_equipo_2 = (
        (70, 10),
        (80, 20),
        (90, 30),
        (75, 5),
        (85, 15),
        (95, 25),
    )

    def crear_equipo(id_club, id_jugador_inicial, posiciones, arco_propio, arco_contrincante):
        
        jugadores = [
            JugadorEnPartido(
                id_jugador=id_jugador_inicial + indice,
                pacss=Pacss(
                    power=50 + indice,
                    agility=60 + indice,
                    control=70 + indice,
                    speed=80 + indice,
                    strength=90 + indice,
                ),
                dorsal=indice + 1,
                nombre_jugador=f"Jugador {id_jugador_inicial + indice}",
                posicion_inicial=posiciones[indice],
                es_titular=indice < 3,
                id_comportamiento=id_jugador_inicial + indice if indice < 3 else None,
                comportamiento_cargado=Mock() if indice < 3 else None,
            )
            for indice in range(6)
        ]
        return EquipoEnPartido(
            id_club=id_club,
            jugadores=jugadores,
            arco_propio=arco_propio,
            arco_contrincante=arco_contrincante,
            nombre_club=f"Club {id_club}",
            avatar=f"club{id_club}.png",
        )

    equipo_1 = crear_equipo(
        id_club=1,
        id_jugador_inicial=1,
        posiciones=posiciones_equipo_1,
        arco_propio=Cancha.arco_izquierdo,
        arco_contrincante=Cancha.arco_derecho,
    )
    equipo_2 = crear_equipo(
        id_club=2,
        id_jugador_inicial=11,
        posiciones=posiciones_equipo_2,
        arco_propio=Cancha.arco_derecho,
        arco_contrincante=Cancha.arco_izquierdo,
    )
    return EstadoPartido(equipo_1, equipo_2, posicion_pelota=(50, 25), partido_id=42)

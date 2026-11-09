from unittest.mock import Mock

import pytest

from Src.partido.modelos.cancha import Cancha
from Src.partido.modelos.equipo_en_partido import EquipoEnPartido
from Src.partido.modelos.estado_partido import EstadoPartido
from Src.partido.modelos.jugador_en_partido import JugadorEnPartido, Pacss
from Src.ws.websocket_partido_mensajes import (
    crear_mensaje_gol,
    crear_mensaje_inicio_partido,
    crear_mensaje_partido_finalizado,
    crear_mensaje_tick,
)


def crear_equipo(id_club: int, id_jugador_inicial: int, lado_izquierdo: bool):
    jugadores = [
        JugadorEnPartido(
            id_jugador=id_jugador_inicial + indice,
            pacss=Pacss(
                power=40 + id_jugador_inicial + indice,
                agility=50,
                control=60,
                speed=70,
                strength=80 - id_jugador_inicial - indice,
            ),
            posicion_inicial=(indice, 10),
            es_titular=indice <= 3,
            id_comportamiento=id_jugador_inicial + indice if indice <= 3 else None,
            seleccion_partido_id=1000 + id_jugador_inicial + indice,
            comportamiento_cargado=Mock() if indice <= 3 else None,
            dorsal=indice,
            nombre_jugador=f"Jugador {id_jugador_inicial + indice}",
        )
        for indice in range(1, 7)
    ]
    arco_propio = Cancha.arco_izquierdo if lado_izquierdo else Cancha.arco_derecho
    arco_contrincante = Cancha.arco_derecho if lado_izquierdo else Cancha.arco_izquierdo

    sufijo = "" if lado_izquierdo else "2"
    avatar = f"club{sufijo}.png"

    return EquipoEnPartido(
        id_club,
        jugadores,
        arco_propio,
        arco_contrincante,
        nombre_club=f"Club {id_club}",
        avatar=avatar,
    )


def test_crear_mensaje_tick_serializa_jugadores_y_pelota():
    estado = EstadoPartido(
        crear_equipo(1, 0, True),
        crear_equipo(2, 10, False),
        Cancha.mediocampo,
        partido_id=1,
    )

    mensaje = crear_mensaje_tick(estado)

    assert mensaje["evento"] == "tick"
    assert len(mensaje["Jugadores"]) == 12
    assert mensaje["Jugadores"][0] == {
        "id": 1,
        "dorsal": 1,
        "posicion": (1, 10),
    }
    assert mensaje["pelota"] == (50, 25)


def test_crear_mensaje_inicio_partido_serializa_clubes_y_jugadores():
    estado = EstadoPartido(
        crear_equipo(1, 0, True),
        crear_equipo(2, 10, False),
        Cancha.mediocampo,
        partido_id=1,
    )

    mensaje = crear_mensaje_inicio_partido(estado)

    assert mensaje.pop("estado") == "JUGANDO"
    assert mensaje.pop("tiempo_transcurrido") == 0
    assert mensaje.pop("tick_actual") == 0
    assert mensaje.pop("goles_por_club") == {"1": 0, "2": 0}
    assert mensaje.pop("pelota") == (50, 25)
    assert len(mensaje.pop("Jugadores")) == 12
    pacss_esperados = {
        jugador_id: {
            "power": 40 + jugador_id,
            "agility": 50,
            "control": 60,
            "speed": 70,
            "strength": 80 - jugador_id,
        }
        for jugador_id in (*range(1, 7), *range(11, 17))
    }

    assert mensaje == {
        "evento": "inicio_partido",
        "club_izquierda": {
            "club_id": 1,
            "nombre": "Club 1",
            "avatar": "club.png",
            "titulares": [
                {"id": 1, "seleccion_partido_id": 1001, "dorsal": 1, "nombre": "Jugador 1", "id_comportamiento": 1, "pacss": pacss_esperados[1]},
                {"id": 2, "seleccion_partido_id": 1002, "dorsal": 2, "nombre": "Jugador 2", "id_comportamiento": 2, "pacss": pacss_esperados[2]},
                {"id": 3, "seleccion_partido_id": 1003, "dorsal": 3, "nombre": "Jugador 3", "id_comportamiento": 3, "pacss": pacss_esperados[3]},
            ],
            "suplentes": [
                {"id": 4, "seleccion_partido_id": 1004, "dorsal": 4, "nombre": "Jugador 4", "pacss": pacss_esperados[4]},
                {"id": 5, "seleccion_partido_id": 1005, "dorsal": 5, "nombre": "Jugador 5", "pacss": pacss_esperados[5]},
                {"id": 6, "seleccion_partido_id": 1006, "dorsal": 6, "nombre": "Jugador 6", "pacss": pacss_esperados[6]},
            ],
        },
        "club_derecha": {
            "club_id": 2,
            "nombre": "Club 2",
            "avatar": "club2.png",
            "titulares": [
                {"id": 11, "seleccion_partido_id": 1011, "dorsal": 1, "nombre": "Jugador 11", "id_comportamiento": 11, "pacss": pacss_esperados[11]},
                {"id": 12, "seleccion_partido_id": 1012, "dorsal": 2, "nombre": "Jugador 12", "id_comportamiento": 12, "pacss": pacss_esperados[12]},
                {"id": 13, "seleccion_partido_id": 1013, "dorsal": 3, "nombre": "Jugador 13", "id_comportamiento": 13, "pacss": pacss_esperados[13]},
            ],
            "suplentes": [
                {"id": 14, "seleccion_partido_id": 1014, "dorsal": 4, "nombre": "Jugador 14", "pacss": pacss_esperados[14]},
                {"id": 15, "seleccion_partido_id": 1015, "dorsal": 5, "nombre": "Jugador 15", "pacss": pacss_esperados[15]},
                {"id": 16, "seleccion_partido_id": 1016, "dorsal": 6, "nombre": "Jugador 16", "pacss": pacss_esperados[16]},
            ],
        },
    }

def test_crear_mensaje_gol_serializa_club_anotador():
    estado = EstadoPartido(
        crear_equipo(1, 0, True),
        crear_equipo(2, 10, False),
        Cancha.mediocampo,
        partido_id=1,
    )

    mensaje = crear_mensaje_gol(estado, 1)

    assert mensaje == {
        "evento": "gol",
        "id_club": 1,
        "nombre_club": "Club 1",
    }


def test_crear_mensaje_partido_finalizado_serializa_ganador_y_goles():
    estado = EstadoPartido(
        crear_equipo(1, 0, True),
        crear_equipo(2, 10, False),
        Cancha.mediocampo,
        partido_id=1,
    )
    estado.sumar_gol(1)
    estado.sumar_gol(1)
    estado.sumar_gol(2)

    mensaje = crear_mensaje_partido_finalizado(estado)

    assert mensaje == {
        "evento": "partido_finalizado",
        "tipo": "AMISTOSO",
        "liga_id": None,
        "resultado": "victoria",
        "ganador": "Club 1",
        "goles_club_izquierda": 2,
        "goles_club_derecha": 1,
    }


def test_crear_mensaje_partido_finalizado_serializa_empate():
    estado = EstadoPartido(
        crear_equipo(1, 0, True),
        crear_equipo(2, 10, False),
        Cancha.mediocampo,
        partido_id=1,
    )

    assert crear_mensaje_partido_finalizado(estado) == {
        "evento": "partido_finalizado",
        "tipo": "AMISTOSO",
        "liga_id": None,
        "resultado": "empate",
        "ganador": None,
        "goles_club_izquierda": 0,
        "goles_club_derecha": 0,
    }

def test_mensaje_inicio_partido_nunca_tiene_nombre_ni_avatar_nulos():
    estado = EstadoPartido(crear_equipo(1, 0, True),
            crear_equipo(2, 10, False),
            Cancha.mediocampo,
            partido_id=1,)
    mensaje = crear_mensaje_inicio_partido(estado)

    for lado in ("club_izquierda", "club_derecha"):
        club = mensaje[lado]
        assert "nombre" in club, f"{lado} no tiene clave 'nombre'"
        assert "avatar" in club, f"{lado} no tiene clave 'avatar'"
        assert club["nombre"], f"{lado} tiene nombre nulo o vacío"
        assert club["avatar"], f"{lado} tiene avatar nulo o vacío"

def test_fin_partido_identifica_liga_y_conserva_resultado():
    estado = EstadoPartido(crear_equipo(1, 0, True), crear_equipo(2, 10, False),
                           Cancha.mediocampo, partido_id=1)
    estado.sumar_gol(1)
    mensaje = crear_mensaje_partido_finalizado(estado, tipo="LIGA", liga_id=7)
    assert mensaje["tipo"] == "LIGA"
    assert mensaje["liga_id"] == 7
    assert mensaje["resultado"] == "victoria"
    assert mensaje["goles_club_izquierda"] == 1
    assert mensaje["goles_club_derecha"] == 0

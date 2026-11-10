from ..partido.modelos.estado_partido import EstadoPartido


def _crear_datos_jugador(jugador) -> dict:
    datos = {
        "id": jugador.id_jugador,
        "seleccion_partido_id": jugador.seleccion_partido_id,
        "dorsal": jugador.dorsal,
        "nombre": jugador.nombre_jugador,
        "pacss": {
            "power": jugador.pacss.power,
            "agility": jugador.pacss.agility,
            "control": jugador.pacss.control,
            "speed": jugador.pacss.speed,
            "strength": jugador.pacss.strength,
        },
    }

    if jugador.id_comportamiento is not None:
        datos["id_comportamiento"] = jugador.id_comportamiento

    return datos


def _crear_datos_equipo(equipo) -> dict:

    return {
        "club_id": equipo.id_club,
        "nombre": equipo.nombre_club,
        "avatar": equipo.avatar,
        "titulares": [_crear_datos_jugador(jugador) for jugador in equipo.titulares],
        "suplentes": [_crear_datos_jugador(jugador) for jugador in equipo.suplentes],
    }


def crear_mensaje_inicio_partido(estado: EstadoPartido) -> dict:
    equipo_izquierda, equipo_derecha = estado.equipos

    datos_tick = crear_mensaje_tick(estado)
    datos_tick.pop("evento")

    mensaje = {
        "evento": "inicio_partido",
        "estado": "JUGANDO",
        "tiempo_transcurrido": 0,
        "club_izquierda": _crear_datos_equipo(equipo_izquierda),
        "club_derecha": _crear_datos_equipo(equipo_derecha),
    }

    mensaje.update(datos_tick)
    return mensaje


def crear_mensaje_tick(estado: EstadoPartido) -> dict:
    jugadores = []
    for equipo in estado.equipos:
        for jugador in equipo.jugadores:
            jugadores.append(
                {
                    "id": jugador.id_jugador,
                    "dorsal": jugador.dorsal,
                    "posicion": tuple(jugador.posicion_tick),
                }
            )

    return {
        "evento": "tick",
        "tick_actual": estado.tick_actual,
        "goles_por_club": {str(e.id_club): e.goles for e in estado.equipos},
        "Jugadores": jugadores,
        "pelota": tuple(estado.posicion_pelota),
    }

def crear_mensaje_gol(estado: EstadoPartido, id_club: int) -> dict:
    equipo = estado.equipo(id_club)

    return {
        "evento": "gol",
        "id_club": equipo.id_club,
        "nombre_club": equipo.nombre_club,
    }


def crear_mensaje_partido_finalizado(
    estado: EstadoPartido, *, tipo: str = "AMISTOSO", liga_id: int | None = None,
) -> dict:
    equipo_1, equipo_2 = estado.equipos

    if equipo_1.goles == equipo_2.goles:
        resultado = "empate"
        ganador = None
    else:
        resultado = "victoria"
        ganador = equipo_1 if equipo_1.goles > equipo_2.goles else equipo_2

    return {
        "evento": "partido_finalizado",
        "tipo": tipo,
        "liga_id": liga_id,
        "resultado": resultado,
        "ganador": ganador.nombre_club if ganador is not None else None,
        "goles_club_izquierda": equipo_1.goles,
        "goles_club_derecha": equipo_2.goles,
    }
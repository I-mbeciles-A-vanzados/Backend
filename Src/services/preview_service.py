from itertools import count
from typing import Callable

from sqlalchemy.orm import Session

from ..models.comportamiento import Comportamiento
from ..models.club import Club
from ..partido.cerebro.cerebro_jugador import CerebroLocal
from ..partido.cerebro.comportamiento.cargador import (
    ComportamientoCargado,
    cargar_comportamiento,
)
from ..partido.cerebro.comportamiento.primitivas import (
    PRIMITIVAS,
    moverse_hacia,
    obtener_mi_posicion,
)
from ..partido.direccion.director_del_partido import DirectorDelPartido
from ..partido.engine.motor_de_juego import MotorDeJuego
from ..partido.modelos.cancha import Cancha
from ..partido.modelos.equipo_en_partido import EquipoEnPartido
from ..partido.modelos.estado_partido import EstadoPartido
from ..partido.modelos.jugador_en_partido import JugadorEnPartido, Pacss

TICKS_PRUEBA = 300  # Aproximadamente 30 segundos a 0.1 segundos por tick.

_ID_PATRULLA = -1
_RADIO_PATRULLA = 3
_VELOCIDAD_PATRULLA = 20

_ids_pruebas = count(start=-1, step=-1)


class AccesoComportamientoDenegadoError(Exception):
    pass


class ComportamientoNoExisteError(Exception):
    pass

# funcion que decide el movimiento de un jugador de "apoyo" en cada tick
def _crear_funcion_patrulla(
    centro_y: int,
    comienza_hacia_abajo: bool, # permite que unos comiencen subiendo y otros bajando
) -> Callable[[], None]:
    hacia_abajo = comienza_hacia_abajo 

    # devuelve _crear_funcion_patrulla, la q' realmente se ejecuta durante la simulacion
    def patrullar() -> None:
        nonlocal hacia_abajo

        _, y = obtener_mi_posicion()

        if y >= centro_y + _RADIO_PATRULLA:
            hacia_abajo = False
        elif y <= centro_y - _RADIO_PATRULLA:
            hacia_abajo = True

        direccion = "abajo" if hacia_abajo else "arriba"
        moverse_hacia(direccion, _VELOCIDAD_PATRULLA)

    return patrullar


# "envuelve" la funcion de patrulla en un ComportamientoCargado, 
# para poder asignarlo a un jugador (CerebroLocal espera un objeto 
# que tenga el metodo ejecutar(contexto))
def _crear_patrulla(
    centro_y: int,
    comienza_hacia_abajo: bool,
) -> ComportamientoCargado:
    return ComportamientoCargado(
        id_comportamiento=_ID_PATRULLA,
        nombre="patrulla_vertical",
        _funcion=_crear_funcion_patrulla(centro_y, comienza_hacia_abajo),
    )


# Construye un equipo completo en memoria, 3 titulares y 3 suplentes, 
# con un comportamiento de prueba en el primer titular.
def _crear_equipo(
    id_club: int,
    primer_id_jugador: int,
    nombre: str,
    avatar: str,
    posiciones: tuple[tuple[int, int], ...],
    es_local: bool,
    comportamiento_prueba: ComportamientoCargado | None = None,
) -> EquipoEnPartido:
    jugadores = []

    for indice in range(6):
        es_titular = indice < 3
        comportamiento = None

        if es_titular:
            if indice == 0 and comportamiento_prueba is not None:
                comportamiento = comportamiento_prueba
            else:
                comportamiento = _crear_patrulla(
                    centro_y=posiciones[indice][1],
                    comienza_hacia_abajo=(indice % 2 == 0),
                )

        jugadores.append(
            JugadorEnPartido(
                id_jugador=primer_id_jugador - indice,
                pacss=Pacss(
                    power=60,
                    agility=60,
                    control=60,
                    speed=60,
                    strength=60,
                ),
                posicion_inicial=(
                    posiciones[indice] if es_titular else (0, 0)
                ),
                es_titular=es_titular,
                id_comportamiento=(
                    comportamiento.id_comportamiento
                    if comportamiento is not None
                    else None
                ),
                comportamiento_cargado=comportamiento,
                dorsal=indice + 1,
                nombre_jugador=f"Jugador {indice + 1}",
            )
        )

    return EquipoEnPartido(
        id_club=id_club,
        jugadores=jugadores,
        arco_propio=(
            Cancha.arco_izquierdo if es_local else Cancha.arco_derecho
        ),
        arco_contrincante=(
            Cancha.arco_derecho if es_local else Cancha.arco_izquierdo
        ),
        nombre_club=nombre,
        avatar=avatar,
    )


def iniciar_prueba_comportamiento(
    comportamiento_id: int,
    usuario_id: int,
    db: Session,
) -> tuple[int, DirectorDelPartido]:
    """
    Prepara una simulación de prueba sin escribir en la base de datos.
    """
    with db.no_autoflush:
        comportamiento = db.get(Comportamiento, comportamiento_id)

        if comportamiento is None:
            raise ComportamientoNoExisteError(
                "El comportamiento solicitado no existe"
            )

        if comportamiento.id_usuario != usuario_id:
            raise AccesoComportamientoDenegadoError(
                "El comportamiento no pertenece al usuario"
            )

    # convierte el codigo en un comportamiento ejecutable
    comportamiento_cargado = cargar_comportamiento(
        comportamiento_id,
        PRIMITIVAS,
    )

    # Solo se leen los datos de presentación del club; el plantel es ficticio.
    with db.no_autoflush:
        club = (
            db.query(Club)
            .filter(Club.id_usuario == usuario_id)
            .order_by(Club.id)
            .first()
        )

    # preparacionde los escenarios de prueba
    equipo_prueba = _crear_equipo(
        id_club=club.id if club is not None else -1,
        primer_id_jugador=-1,
        nombre=club.nombre_club if club is not None else "Equipo de prueba",
        avatar=(club.avatar or "") if club is not None else "",
        posiciones=((25, 25), (25, 12), (25, 38)),
        es_local=True,
        comportamiento_prueba=comportamiento_cargado,
    )

    equipo_rival = _crear_equipo(
        id_club=-2,
        primer_id_jugador=-7,
        nombre="Equipo rival",
        avatar="",
        posiciones=((75, 25), (75, 12), (75, 38)),
        es_local=False,
    )

    prueba_id = next(_ids_pruebas)

    estado = EstadoPartido(
        equipo_prueba,
        equipo_rival,
        Cancha.mediocampo,
        prueba_id,
    )

    posiciones_saque = {
        jugador.id_jugador: jugador.posicion_tick
        for equipo in estado.equipos
        for jugador in equipo.jugadores
    }

    # crea el director del partido para ejecutar la simulacion
    director = DirectorDelPartido(
        estado=estado,
        cerebro=CerebroLocal(),
        motor=MotorDeJuego(estado),
        total_ticks_partido=TICKS_PRUEBA,
        ejecucion_continua=True,
        posicion_pelota_saque=Cancha.mediocampo,
        posiciones_jugadores_saque=posiciones_saque,
    )

    return prueba_id, director

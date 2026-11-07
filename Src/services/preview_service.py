from itertools import count
from typing import Callable

from sqlalchemy.orm import Session

from ..models.comportamiento import Comportamiento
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

TICKS_PRUEBA = 100

_ID_PATRULLA = -1
_LIMITE_SUPERIOR_PATRULLA = 22
_LIMITE_INFERIOR_PATRULLA = 28
_VELOCIDAD_PATRULLA = 20

_ids_pruebas = count(start=-1, step=-1)


class AccesoComportamientoDenegadoError(Exception):
    pass


class ComportamientoNoExisteError(Exception):
    pass

# funcion que decide el movimiento de un jugador de "apoyo" en cada tick
def _crear_funcion_patrulla(
    comienza_hacia_abajo: bool, # permite que unos comiencen subiendo y otros bajando
) -> Callable[[], None]:
    hacia_abajo = comienza_hacia_abajo 

    # devuelve _crear_funcion_patrulla, la q' realmente se ejecuta durante la simulacion
    def patrullar() -> None:
        nonlocal hacia_abajo

        _, y = obtener_mi_posicion()

        if y >= _LIMITE_INFERIOR_PATRULLA:
            hacia_abajo = False
        elif y <= _LIMITE_SUPERIOR_PATRULLA:
            hacia_abajo = True

        direccion = "abajo" if hacia_abajo else "arriba"
        moverse_hacia(direccion, _VELOCIDAD_PATRULLA)

    return patrullar


"""
escenarios_de_prueba.py  (M1 del validador dinámico)

Situaciones de partido SINTÉTICAS para probar un comportamiento ejecutándolo.
Cada Escenario trae lo mismo que el Cerebro le entrega a un jugador en un tick,
con la MISMA forma que arman percepcion.percepcion_de y percepcion.constantes_de:

  percepcion: mi_posicion, posicion_pelota, posicion_companeros (2),
              posicion_contrincantes (3), mi_pacss
  constantes: POSICION_ARCO_PROPIO, POSICION_ARCO_CONTRINCANTE,
              POSICION_MEDIOCAMPO, jugador

Son datos de solo lectura (MappingProxyType), como en el partido real.
La idea es cubrir bordes y situaciones raras: pelota encima del jugador, esquinas,
todos en la misma celda, equipo que ataca hacia la izquierda, habilidades extremas.
"""
from dataclasses import dataclass
from types import MappingProxyType
from typing import Mapping, Sequence, Tuple

from Src.partido.modelos.cancha import ANCHO_CANCHA, LARGO_CANCHA, validar_posicion
from Src.partido.modelos.jugador_en_partido import Pacss

MITAD_X = LARGO_CANCHA // 2
MITAD_Y = ANCHO_CANCHA // 2

# Habilidades (power, agility, control, speed, strength). Cada perfil suma 300.
EQUILIBRADO = Pacss(60, 60, 60, 60, 60)
SIN_CONTROL = Pacss(100, 0, 0, 100, 100)
SIN_VELOCIDAD_NI_FUERZA = Pacss(100, 100, 100, 0, 0)

_COMPANEROS = ((20, 10), (20, 40))
_RIVALES = ((70, 25), (80, 10), (80, 40))


@dataclass(frozen=True)
class Escenario:
    nombre: str
    percepcion: Mapping
    constantes: Mapping


def _escenario(
    nombre: str,
    yo: Tuple[int, int],
    pelota: Tuple[int, int],
    companeros: Sequence[Tuple[int, int]] = _COMPANEROS,
    rivales: Sequence[Tuple[int, int]] = _RIVALES,
    pacss: Pacss = EQUILIBRADO,
    ataca_a_derecha: bool = True,
) -> Escenario:
    """Arma un Escenario validando que TODA posición esté dentro de la cancha."""
    izquierda, derecha = (0, MITAD_Y), (LARGO_CANCHA, MITAD_Y)
    arco_propio, arco_rival = (izquierda, derecha) if ataca_a_derecha else (derecha, izquierda)

    percepcion = {
        "mi_posicion": validar_posicion(yo),
        "posicion_pelota": validar_posicion(pelota),
        "posicion_companeros": tuple(validar_posicion(p) for p in companeros),
        "posicion_contrincantes": tuple(validar_posicion(p) for p in rivales),
        "mi_pacss": pacss,
    }
    constantes = {
        "POSICION_ARCO_PROPIO": validar_posicion(arco_propio),
        "POSICION_ARCO_CONTRINCANTE": validar_posicion(arco_rival),
        "POSICION_MEDIOCAMPO": validar_posicion((MITAD_X, MITAD_Y)),
        "jugador": pacss,
    }
    return Escenario(nombre, MappingProxyType(percepcion), MappingProxyType(constantes))


def crear_escenarios() -> Tuple[Escenario, ...]:
    """POST: tupla de escenarios con nombres únicos. Cada llamada arma datos nuevos."""
    centro = (MITAD_X, MITAD_Y)
    return (
        _escenario("inicio de partido", yo=(30, 25), pelota=centro),
        _escenario("pelota al alcance", yo=(50, 25), pelota=(51, 25)),
        _escenario("pelota debajo del jugador", yo=(50, 25), pelota=(50, 25)),
        _escenario("pelota lejos", yo=(10, 10), pelota=(90, 40)),
        _escenario("esquina superior izquierda", yo=(0, 0), pelota=(30, 20)),
        _escenario("esquina inferior derecha", yo=(LARGO_CANCHA, ANCHO_CANCHA), pelota=(60, 30)),
        _escenario("pelota en el arco propio", yo=(5, 25), pelota=(0, 25)),
        _escenario("pelota en el arco rival", yo=(95, 25), pelota=(LARGO_CANCHA, 25)),
        _escenario("rivales encimados", yo=(50, 25), pelota=(52, 25),
                   rivales=((51, 25), (49, 25), (50, 26))),
        _escenario("todos en la misma celda", yo=centro, pelota=centro,
                   companeros=(centro, centro), rivales=(centro, centro, centro)),
        _escenario("equipo que ataca a la izquierda", yo=(70, 25), pelota=(60, 25),
                   companeros=((80, 10), (80, 40)), rivales=((30, 25), (20, 10), (20, 40)),
                   ataca_a_derecha=False),
        _escenario("habilidades: sin control", yo=(30, 25), pelota=(31, 25), pacss=SIN_CONTROL),
        _escenario("habilidades: sin velocidad ni fuerza", yo=(30, 25), pelota=(31, 25),
                   pacss=SIN_VELOCIDAD_NI_FUERZA),
    )

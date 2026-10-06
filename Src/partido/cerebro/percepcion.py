"""
percepcion.py  (REAL — pieza E5 de EstadoPartido)

Arma lo que UN jugador "ve" en un tick, listo para entregarlo a ContextoDeJugada:

  - percepcion_de(estado, id_jugador): lo que cambia tick a tick (posiciones).
  - constantes_de(estado, id_jugador): los valores fijos de su equipo
    (POSICION_ARCO_PROPIO, POSICION_ARCO_CONTRINCANTE, POSICION_MEDIOCAMPO).

Las dos devuelven un diccionario de SOLO LECTURA hecho de datos inmutables:
el código del usuario puede mirar, pero nunca modificar el estado real.

Dependencia en un solo sentido: este módulo conoce a EstadoPartido,
pero EstadoPartido no sabe que existe (no conoce el contrato con el usuario).
"""
from types import MappingProxyType
from typing import Mapping

from ..modelos.estado_partido import EstadoPartido
from ..modelos.cancha import Cancha


def _titular_de(estado: EstadoPartido, id_jugador: int):
    for equipo in estado.equipos:
        for jugador in equipo.titulares:
            if jugador.id_jugador == id_jugador:
                return jugador
    raise ValueError(
        f"el jugador {id_jugador} no forma parte de los titulares: no tiene percepción"
    )


def percepcion_de(estado: EstadoPartido, id_jugador: int) -> Mapping:
    """
    PRE:  id_jugador juega este partido y es titular (los suplentes no actúan).
    POST: devuelve un diccionario de solo lectura, con una COPIA de los datos de
          este instante, con las claves:
            "mi_posicion"            Posicion del jugador
            "posicion_pelota"        Posicion de la pelota
            "posicion_companeros"    tupla con las Posicion de sus 2 compañeros titulares
            "posicion_contrincantes" tupla con las Posicion de los 3 titulares rivales
            "mi_pacss"               sus habilidades (Pacss, inmutable)
            "puede_patear_por_recuperacion" si ya terminó su enfriamiento de patada
          No incluye los comportamientos de nadie (el rival no debe verlos).
          Los cambios posteriores del estado NO alteran lo ya devuelto.
          Si la PRE falla, lanza ValueError.
    """
    jugador = _titular_de(estado, id_jugador)

    propio = estado.equipo_de(id_jugador)
    rival = estado.rival_de(propio.id_club)

    datos = {
        "mi_posicion": jugador.posicion_tick,
        "posicion_pelota": estado.posicion_pelota,
        "posicion_companeros": tuple(
            companero.posicion_tick
            for companero in propio.titulares
            if companero.id_jugador != id_jugador
        ),
        "posicion_contrincantes": tuple(
            contrincante.posicion_tick for contrincante in rival.titulares
        ),
        "mi_pacss": jugador.pacss,
        "puede_patear_por_recuperacion": jugador.puede_patear_en_tick(
            estado.tick_actual
        ),
    }
    return MappingProxyType(datos)


def constantes_de(estado: EstadoPartido, id_jugador: int) -> Mapping:
    """
    PRE:  id_jugador juega este partido y es titular.
    POST: devuelve un diccionario de solo lectura con las claves
          "POSICION_ARCO_PROPIO", "POSICION_ARCO_CONTRINCANTE" y
          "POSICION_MEDIOCAMPO", con los valores del equipo de ese jugador.
          Si el jugador no juega o es suplente, lanza ValueError.
    """
    _titular_de(estado, id_jugador)
    propio = estado.equipo_de(id_jugador)
    cancha = Cancha()
    return MappingProxyType(
        {
            "POSICION_ARCO_PROPIO": propio.arco_propio,
            "POSICION_ARCO_CONTRINCANTE": propio.arco_contrincante,
            "POSICION_MEDIOCAMPO": cancha.mediocampo,
        }
    )

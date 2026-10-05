"""
motor_de_juego.py

MotorDeJuego: aplica las intenciones de los jugadores al estado del partido.
NO decide qué quiere hacer cada jugador (Cerebro) ni cuándo termina un tiempo (Director).

Reglas:
  - mover: 1 celda por tick como máximo. Se mueve en (speed * porcentaje / 100)%
    de los ticks, repartidos parejo.
  - Si varios quieren la misma celda, entra el de más strength (empate: alterna por tick).
    Si hay alguien quieto en esa celda, nadie entra.
  - patear: si puede_patear(), la pelota sale con velocidad = strength * fuerza / 1000
    celdas por tick y pierde 1 celda/tick de velocidad hasta frenar. Tras patear,
    espera entre 1 y 10 ticks según agility antes de volver a patear.
  - La pelota en vuelo avanza celda por celda:
      * LIBRE: avanza.
      * PARED (borde de la cancha o un jugador): NO entra a la celda, invierte su
        dirección y rebota. Cada rebote consume un paso del tick y 1 de velocidad extra.
      * ARCO (zona de gol): entra, se frena y es gol.
  - El arco es una ZONA: la columna x del arco, con |y - arco.y| <= SEMIANCHO_ARCO.
    Un jugador parado en la zona la bloquea (hace de arquero).
  - Quien se mueve desde o hacia la celda de la pelota la conduce (gana mayor control; empate: alterna por tick).
  - Hay gol cuando la pelota está en la zona del arco rival.
"""
from dataclasses import dataclass
from enum import Enum, auto
from typing import Dict, Iterable, List, Mapping, Optional, Tuple

from ..cerebro.contexto_ejecucion import Intencion
from ..cerebro.comportamiento.primitivas import PASOS, puede_patear
from ..modelos.cancha import Posicion

# Medio ancho de la zona de gol: el arco ocupa 2 * SEMIANCHO_ARCO + 1 celdas (7).
SEMIANCHO_ARCO = 3


class Casilla(Enum):
    """Lo que puede haber en la celda siguiente de la pelota."""
    LIBRE = auto()
    PARED = auto()   # fuera de la cancha o un jugador: la pelota rebota
    ARCO = auto()    # zona de gol: la pelota entra y se frena


@dataclass(frozen=True)
class Gol:
    id_club: int  # club que anotó


class MotorDeJuego:

    def resolver(self, estado, intenciones: Mapping[int, Intencion]) -> List[Gol]:
        """
        PRE:  intenciones: id_jugador -> Intencion, una por cada titular.
        POST: jugadores y pelota quedan movidos en el estado. Devuelve los eventos.
        """
        actuales = {i: estado.jugador(i).posicion_tick for i in intenciones}

        patada = self._buscar_patada(estado, intenciones, actuales)
        destinos = self._calcular_destinos(estado, intenciones, actuales)
        destinos = self._evitar_choques(estado, actuales, destinos)

        pelota, movimiento = estado.posicion_pelota, estado.movimiento_pelota
        if patada:
            id_pateador, dx, dy, velocidad = patada
            movimiento = (dx, dy, velocidad)
        else:
            id_pateador = None
            conductor = self._conductor(estado, actuales, destinos)
            if conductor is not None:  # la toma un jugador: queda quieta junto a él
                pelota, movimiento = destinos[conductor], (0, 0, 0)
        pelota, movimiento = self._avanzar_pelota(estado, pelota, movimiento, set(destinos.values()))

        estado.reposicionar(pelota, destinos)  # valida todo y aplica junto
        estado.fijar_movimiento_pelota(*movimiento)
        if id_pateador is not None:
            estado.jugador(id_pateador).registrar_patada(estado.tick_actual)
        return self._detectar_goles(estado)

    # ---- Patadas (se evalúan con las posiciones del INICIO del tick) -------
    @staticmethod
    def _buscar_patada(
        estado, intenciones, actuales
    ) -> Optional[Tuple[int, int, int, int]]:
        # determinar si hay o no jugadores con intencion de patear
        pelota = estado.posicion_pelota
        pateadores = [
            i for i, it in intenciones.items()
            if it.tipo == "patear" and it.detalle in PASOS
            and estado.jugador(i).puede_patear_en_tick(estado.tick_actual)
            and puede_patear(actuales[i], pelota, estado.jugador(i).pacss)
        ]
        if not pateadores: 
            return None
        i = min(pateadores, key=lambda j: (-estado.jugador(j).pacss.power, j)) #elegir jugador pateador
        dx, dy = PASOS[intenciones[i].detalle] # calcula la direccion de la pelota
        velocidad = max(1, estado.jugador(i).pacss.power * intenciones[i].porcentaje // 1000)
        return (i, dx, dy, velocidad)

    # ---- Movimiento de jugadores -------------------------------------------
    def _calcular_destinos(self, estado, intenciones, actuales) -> Dict[int, Posicion]:
        destinos = {}
        for i, intencion in intenciones.items():
            actual = actuales[i]
            destino = actual
            paso = PASOS.get(intencion.detalle) if intencion.tipo == "mover" else None
            if paso:
                efectiva = estado.jugador(i).pacss.speed * intencion.porcentaje // 100
                if self._le_toca_moverse(efectiva, estado.tick_actual):
                    candidato = Posicion(actual.x + paso[0], actual.y + paso[1])
                    if candidato.esta_en_cancha():
                        destino = candidato
            destinos[i] = destino
        return destinos

    @staticmethod
    def _le_toca_moverse(velocidad: int, tick: int) -> bool:
        """Con velocidad=60 da paso en 60 de cada 100 ticks, repartidos parejo."""
        return (tick + 1) * velocidad // 100 > tick * velocidad // 100

    @staticmethod
    def _evitar_choques(estado, actuales, destinos) -> Dict[int, Posicion]:
        destinos = dict(destinos)
        while True:
            ids_por_celda: Dict[Posicion, List[int]] = {}
            for i, celda in destinos.items():
                ids_por_celda.setdefault(celda, []).append(i)

            hubo_choque = False
            for ids in ids_por_celda.values():
                moviendose = [i for i in ids if destinos[i] != actuales[i]]
                if len(ids) < 2 or not moviendose:
                    continue
                if len(moviendose) == len(ids):  # todos llegan: entra uno solo
                    ganador = min(moviendose, key=lambda i: (
                        -estado.jugador(i).pacss.strength,
                        i if estado.tick_actual % 2 == 0 else -i))
                    moviendose.remove(ganador)
                for i in moviendose:
                    destinos[i] = actuales[i]
                    hubo_choque = True
                    
            if not hubo_choque:
                return destinos

    # ---- Pelota ------------------------------------------------------------
    @staticmethod
    def _conductor(estado, actuales, destinos) -> Optional[int]:
        pelota = estado.posicion_pelota
        candidatos = [i for i in destinos
                      if destinos[i] != actuales[i] and pelota in (actuales[i], destinos[i])]
        if not candidatos:
            return None
        # Gana el de más control; si empatan, alterna por tick (nunca queda trabado).
        return min(candidatos, key=lambda i: (
            -estado.jugador(i).pacss.control,
            i if estado.tick_actual % 2 == 0 else -i))

    # Módulo A: una sola fuente de verdad para "¿esto es arco?"
    @staticmethod
    def _en_zona_de_arco(celda: Posicion, arco: Posicion) -> bool:
        """
        PRE:  celda y arco son Posicion (arco = centro de la zona).
        POST: True si la celda está en la columna del arco y a no más de
              SEMIANCHO_ARCO filas de su centro.
        """
        return celda.x == arco.x and abs(celda.y - arco.y) <= SEMIANCHO_ARCO

    # Módulo B: detectar (qué hay) separado de decidir (qué hacer)
    @staticmethod
    def _clasificar_casilla(celda: Posicion, ocupadas, arcos: Iterable[Posicion]) -> Casilla:
        """
        PRE:  celda candidata; ocupadas: celdas con jugador; arcos: centros de los arcos.
        POST: exactamente una categoría, con esta precedencia:
              PARED (fuera de la cancha o jugador) > ARCO (zona de gol) > LIBRE.
              El jugador va antes que el arco: así un defensor en la zona hace de arquero.
        """
        if not celda.esta_en_cancha() or celda in ocupadas:
            return Casilla.PARED
        if any(MotorDeJuego._en_zona_de_arco(celda, arco) for arco in arcos):
            return Casilla.ARCO
        return Casilla.LIBRE


    # Nivel 0: orquesta el recorrido de la pelota en el tick
    @staticmethod
    def _avanzar_pelota(estado, pelota, movimiento, ocupadas):
        """
        PRE:  movimiento = (dx, dy, velocidad); ocupadas: celdas donde quedan los jugadores.
        POST: devuelve (nueva_posicion, nuevo_movimiento). No modifica el estado.
              - Entra a una zona de arco: se frena ahí, devuelve (0, 0, 0).
              - Choca con borde o jugador: no entra, invierte la dirección; el rebote
                consume un paso del tick y 1 de velocidad extra.
              - Velocidad final = velocidad - 1 - rebotes; si es <= 0, queda detenida.
        Termina siempre: el bucle hace como máximo `velocidad` pasos.
        """
        dx, dy, velocidad = movimiento
        if velocidad <= 0:
            return pelota, (0, 0, 0)

        arcos = [equipo.arco_propio for equipo in estado.equipos]  # los dos arcos
        rebotes = 0
        for _ in range(velocidad):  # celda por celda: así nada se "saltea"
            siguiente = Posicion(pelota.x + dx, pelota.y + dy)
            tipo = MotorDeJuego._clasificar_casilla(siguiente, ocupadas, arcos)
            if tipo is Casilla.ARCO:
                return siguiente, (0, 0, 0)          # gol: entra y se frena
            if tipo is Casilla.PARED:
                dx, dy = -dx, -dy
                rebotes += 1
                continue
            pelota = siguiente

        velocidad_final = velocidad - 1 - rebotes
        if velocidad_final <= 0:
            return pelota, (0, 0, 0)
        return pelota, (dx, dy, velocidad_final)

    # Módulo D: gol si la pelota está en la ZONA del arco rival
    @staticmethod
    def _detectar_goles(estado) -> List[Gol]:
        """
        POST: un Gol por cada equipo cuya zona de arco_contrincante contiene la pelota.
              En la práctica 0 o 1, porque las zonas no se solapan.
        """
        pelota = estado.posicion_pelota
        return [Gol(e.id_club) for e in estado.equipos
                if MotorDeJuego._en_zona_de_arco(pelota, e.arco_contrincante)]

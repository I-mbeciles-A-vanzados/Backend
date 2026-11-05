"""
director_del_partido.py

El Director orquesta el partido: NO mueve jugadores ni lee .py.
También transmite por WebSocket los eventos del partido.

Colaboradores (se los entregan desde afuera):
  estado   -> EstadoPartido (real). Usa: equipos, sumar_gol, reposicionar,
              avanzar_tick. La percepción la arma percepcion.py.
  cerebro  -> CerebroLocal.decidir(id_jugador, percepcion, constantes) -> Intencion
  motor    -> MotorDeJuego.resolver(estado, intenciones) -> lista de eventos
  relator  -> publicar(estado)
"""
import asyncio
from typing import Mapping

from ..engine.motor_de_juego import Gol
from ..cerebro.percepcion import constantes_de, percepcion_de
from ..modelos.estado_partido import EstadoPartido
from ..cerebro.cerebro_jugador import CerebroLocal
from ..engine.motor_de_juego import MotorDeJuego
from ...ws.websocket_partido_mensajes import (
    crear_mensaje_gol,
    crear_mensaje_inicio_partido,
    crear_mensaje_partido_finalizado,
    crear_mensaje_tick,
)
from ...ws.websocket_manager import websocket_manager

TIMEOUT_INICIO_PARTIDO_SEGUNDOS = 5

class DirectorDelPartido:

    def __init__(
        self,
        estado: EstadoPartido,
        cerebro: CerebroLocal,
        motor: MotorDeJuego,
        total_ticks_partido: int,
        posicion_pelota_saque,
        posiciones_jugadores_saque: Mapping[int, object],
    ):
        """
        posicion_pelota_saque / posiciones_jugadores_saque: dónde se ubica todo
        tras un gol (se usan en estado.reposicionar).
        PRE:  posiciones_jugadores_saque tiene una posición para CADA uno de los
              6 titulares (de los dos equipos). Si falta alguno, lanza ValueError.
        """
        faltan = set(self._ids_titulares_de(estado)) - set(posiciones_jugadores_saque)
        if faltan:
            raise ValueError(f"faltan posiciones de saque para los jugadores: {sorted(faltan)}")
        self._estado = estado
        self._cerebro = cerebro
        self._motor = motor
        self._total_ticks_partido = total_ticks_partido
        self._saque_pelota = posicion_pelota_saque
        self._saque_jugadores = posiciones_jugadores_saque
        self._iniciado = False

    # ---- API pública -------------------------------------------------------
    async def jugar(self) -> None:
        """
        PRE:  el partido no se inició previamente.
        POST: se ejecutaron total_ticks_partido ticks.
        """
        if self._iniciado:
            raise ValueError("el partido ya empezó")
        self._iniciado = True

        # mandar mensaje de inicio de partido
        msg_iniciar = crear_mensaje_inicio_partido(self._estado)
        await asyncio.wait_for(
            websocket_manager.broadcast_a_partido(self._estado.partido_id, msg_iniciar),
            timeout=TIMEOUT_INICIO_PARTIDO_SEGUNDOS,
        )
        
        for tick in range(self._total_ticks_partido):
            await self.ejecutar_tick()
            if tick < self._total_ticks_partido - 1:
                await asyncio.sleep(0.1)

        # mandar mensaje de finalizar partido
        msg_finalizar = crear_mensaje_partido_finalizado(self._estado)
        await websocket_manager.broadcast_a_partido(self._estado.partido_id, msg_finalizar)

    async def ejecutar_tick(self) -> None:
        """Ejecuta un tick del partido."""
        estado = self._estado

        # 1-2. PERCIBIR y DECIDIR: todos deciden mirando la misma foto del estado.
        intenciones = {
            id_jugador: self._cerebro.decidir(
                id_jugador,
                percepcion_de(estado, id_jugador),
                constantes_de(estado, id_jugador),
            )
            for id_jugador in self._ids_titulares_de(estado)
        }

        # 3. RESOLVER: recién ahora el motor aplica las 6 intenciones juntas.
        eventos = self._motor.resolver(estado, intenciones)

        # 4. REACCIONAR a lo que pasó.
        for evento in eventos:
            if isinstance(evento, Gol):
                msg_gol = crear_mensaje_gol(estado, evento.id_club)
                await websocket_manager.broadcast_a_partido(estado.partido_id, msg_gol)

                estado.sumar_gol(evento.id_club)
                estado.reposicionar(self._saque_pelota, self._saque_jugadores)
                estado.fijar_movimiento_pelota(0, 0, 0)
                self._motor.sincronizar_estado(estado)

        # 5. AVANZAR el reloj.
        estado.avanzar_tick()

        # 6. PUBLICAR el estado nuevo.
        msg_tick = crear_mensaje_tick(estado)
        await websocket_manager.broadcast_a_partido(estado.partido_id, msg_tick)

    # ---- Internos ----------------------------------------------------------
    @staticmethod
    def _ids_titulares_de(estado) -> list:
        return [j.id_jugador for equipo in estado.equipos for j in equipo.titulares]
"""
director_del_partido.py

El Director orquesta el partido: NO mueve jugadores ni lee .py.
También transmite por WebSocket los eventos del partido.

Colaboradores (se los entregan desde afuera):
  estado   -> EstadoPartido (real). Usa: equipos, sumar_gol, reposicionar,
              avanzar_tick. La percepción la arma percepcion.py.
  cerebro  -> CerebroLocal.decidir(
                  id_jugador,
                  id_comportamiento,
                  percepcion,
                  constantes
              ) -> Intencion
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
        comportamientos_asignados: Mapping[int, int],
    ):
        """
        posicion_pelota_saque:
            Posición de la pelota después de un gol.

        posiciones_jugadores_saque:
            Posiciones de los jugadores después de un gol.

        comportamientos_asignados:
            Diccionario que relaciona el ID de cada titular con el ID
            de su comportamiento.

            Ejemplo:
                {
                    12: 4,
                    15: 7,
                    18: 4,
                    23: 9,
                    26: 7,
                    30: 9,
                }

        PRE:
            posiciones_jugadores_saque tiene una posición para cada uno
            de los 6 titulares de ambos equipos.

            comportamientos_asignados contiene un comportamiento para
            cada titular.

        POST:
            El director queda preparado para orquestar el partido.
        """

        ids_titulares = set(self._ids_titulares_de(estado))

        faltan_posiciones = (
            ids_titulares - set(posiciones_jugadores_saque)
        )

        if faltan_posiciones:
            raise ValueError(
                "Faltan posiciones de saque para los jugadores: "
                f"{sorted(faltan_posiciones)}"
            )

        faltan_comportamientos = (
            ids_titulares - set(comportamientos_asignados)
        )

        if faltan_comportamientos:
            raise ValueError(
                "Faltan comportamientos asignados para los jugadores: "
                f"{sorted(faltan_comportamientos)}"
            )

        self._estado = estado
        self._cerebro = cerebro
        self._motor = motor

        self._total_ticks_partido = total_ticks_partido

        self._saque_pelota = posicion_pelota_saque
        self._saque_jugadores = dict(posiciones_jugadores_saque)

        # Copiamos las asignaciones para mantener el estado interno
        # del director independiente del diccionario recibido.
        self._comportamientos_asignados = dict(
            comportamientos_asignados
        )

        self._iniciado = False

    # ---- API pública -------------------------------------------------------

    async def jugar(self) -> None:
        """
        PRE:
            El partido no se inició previamente.

        POST:
            Se ejecutaron total_ticks_partido ticks.
        """

        if self._iniciado:
            raise ValueError("el partido ya empezó")

        self._iniciado = True

        # 1. Notificar el inicio del partido.
        msg_iniciar = crear_mensaje_inicio_partido(
            self._estado
        )

        await asyncio.wait_for(
            websocket_manager.broadcast_a_partido(
                self._estado.partido_id,
                msg_iniciar,
            ),
            timeout=TIMEOUT_INICIO_PARTIDO_SEGUNDOS,
        )

        # 2. Ejecutar los ticks del partido.
        for tick in range(self._total_ticks_partido):
            await self.ejecutar_tick()

            if tick < self._total_ticks_partido - 1:
                await asyncio.sleep(0.1)

        # 3. Notificar la finalización del partido.
        msg_finalizar = crear_mensaje_partido_finalizado(
            self._estado
        )

        await websocket_manager.broadcast_a_partido(
            self._estado.partido_id,
            msg_finalizar,
        )

    async def ejecutar_tick(self) -> None:
        """
        Ejecuta un tick del partido.

        Todos los titulares perciben el mismo estado antes de que
        el motor aplique las intenciones.
        """

        estado = self._estado

        # 1. PERCIBIR Y DECIDIR.
        #
        # Cada jugador utiliza el comportamiento que tiene asignado.
        # El director conoce la asignación, pero no carga ni ejecuta
        # directamente el código del comportamiento.

        intenciones = {
            id_jugador: self._cerebro.decidir(
                id_jugador,
                self._comportamientos_asignados[id_jugador],
                percepcion_de(estado, id_jugador),
                constantes_de(estado, id_jugador),
            )
            for id_jugador in self._ids_titulares_de(estado)
        }

        # 2. RESOLVER.
        #
        # El motor aplica conjuntamente las intenciones de los jugadores.

        eventos = self._motor.resolver(
            estado,
            intenciones,
        )

        # 3. REACCIONAR A LOS EVENTOS.
        #
        # Si hay un gol, se notifica, se actualiza el marcador
        # y se reposicionan los jugadores y la pelota.

        for evento in eventos:
            if isinstance(evento, Gol):

                msg_gol = crear_mensaje_gol(
                    estado,
                    evento.id_club,
                )

                await websocket_manager.broadcast_a_partido(
                    estado.partido_id,
                    msg_gol,
                )

                estado.sumar_gol(evento.id_club)

                estado.reposicionar(
                    self._saque_pelota,
                    self._saque_jugadores,
                )

        # 4. AVANZAR EL RELOJ.

        estado.avanzar_tick()

        # 5. PUBLICAR EL NUEVO ESTADO.

        msg_tick = crear_mensaje_tick(estado)

        await websocket_manager.broadcast_a_partido(
            estado.partido_id,
            msg_tick,
        )

    # ---- Internos ----------------------------------------------------------

    @staticmethod
    def _ids_titulares_de(estado) -> list:
        """
        Devuelve los IDs de los titulares de ambos equipos.
        """

        return [
            jugador.id_jugador
            for equipo in estado.equipos
            for jugador in equipo.titulares
        ]
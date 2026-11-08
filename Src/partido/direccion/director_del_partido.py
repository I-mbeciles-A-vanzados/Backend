"""
director_del_partido.py

El Director orquesta el partido: NO mueve jugadores ni lee archivos .py.
También transmite por WebSocket los eventos del partido.

Colaboradores:
    estado:
        EstadoPartido. Usa equipos, sumar_gol, reposicionar y avanzar_tick.
    cerebro:
        CerebroLocal.decidir(
            jugador,
            percepcion,
            constantes,
        ) -> Intencion
    motor:
        MotorDeJuego.resolver(estado, intenciones) -> lista de eventos
"""

import asyncio
import logging
from typing import Callable, Mapping

from ..engine.motor_de_juego import Gol, MotorDeJuego
from ..cerebro.percepcion import constantes_de, percepcion_de
from ..cerebro.cerebro_jugador import CerebroLocal
from ..modelos.estado_partido import EstadoPartido
from ..partidos_activos import (
    eliminar as eliminar_partido_activo,
    registrar as registrar_partido_activo,
)

from ...ws.websocket_partido_mensajes import (
    crear_mensaje_gol,
    crear_mensaje_inicio_partido,
    crear_mensaje_partido_finalizado,
    crear_mensaje_tick,
)
from ...ws.websocket_manager import websocket_manager

logger = logging.getLogger(__name__)

TIMEOUT_INICIO_PARTIDO_SEGUNDOS = 5

# Tiempo real entre ticks consecutivos de un mismo tiempo.
DURACION_TICK_SEGUNDOS = 0.1

# Duración real de la pausa entre tiempos.
DURACION_ENTRETIEMPO_SEGUNDOS = 8

CANTIDAD_TIEMPOS = 4


class DirectorDelPartido:
    def __init__(
        self,
        estado: EstadoPartido,
        cerebro: CerebroLocal,
        motor: MotorDeJuego,
        total_ticks_partido: int,
        posicion_pelota_saque,
        posiciones_jugadores_saque: Mapping[int, object],
        selecciones_por_jugador: Mapping[int, int] | None = None,
        guardar_cambios=None,
        actualizar_estado_partido: Callable[[str], None] | None = None,
        ejecucion_continua: bool = False,
    ):
        """
        posicion_pelota_saque:
            Posición de la pelota después de un gol.

        posiciones_jugadores_saque:
            Posiciones de los jugadores después de un gol.

        PRE:
            posiciones_jugadores_saque contiene una posición para
            cada titular.
            Cada titular en el estado tiene un comportamiento cargado.

        POST:
            El director queda preparado para orquestar el partido.
            Se crea una entrada de caché para cada club participante.
        """
        if total_ticks_partido < 0:
            raise ValueError(
                "La duración total del partido no puede ser negativa"
            )

        ids_titulares = set(self._ids_titulares_de(estado))

        faltan_posiciones = (
            ids_titulares - set(posiciones_jugadores_saque)
        )
        if faltan_posiciones:
            raise ValueError(
                "Faltan posiciones de saque para los jugadores: "
                f"{sorted(faltan_posiciones)}"
            )

        titulares_sin_comportamiento = [
            jugador.id_jugador
            for equipo in estado.equipos
            for jugador in equipo.titulares
            if jugador.comportamiento_cargado is None
        ]
        if titulares_sin_comportamiento:
            raise ValueError(
                "Faltan comportamientos cargados para los jugadores: "
                f"{sorted(titulares_sin_comportamiento)}"
            )

        self._estado = estado
        self._cerebro = cerebro
        self._motor = motor
        self._ejecucion_continua = ejecucion_continua
        self._total_ticks_partido = total_ticks_partido
        self._saque_pelota = posicion_pelota_saque
        self._saque_jugadores = dict(posiciones_jugadores_saque)
        self._selecciones_por_jugador = dict(selecciones_por_jugador or {
            jugador.id_jugador: jugador.id_jugador
            for equipo in estado.equipos
            for jugador in equipo.jugadores
        })
        self._guardar_cambios = guardar_cambios
        self._actualizar_estado_partido = actualizar_estado_partido
        self._ultimo_entretiempo = 0
        self._finalizado = False
        self._error_partido = None

        # Cada club tiene como máximo una sustitución pendiente.
        # El valor es (id_titular, id_suplente) o None.
        self._cambios_pendientes: dict[
            int, tuple[int, int] | None
        ] = {
            equipo.id_club: None
            for equipo in estado.equipos
        }

        self._iniciado = False

    @property
    def estado(self) -> EstadoPartido:
        """Devuelve el estado del partido en ejecución."""
        return self._estado

    # ------------------------------------------------------------------
    # API pública
    # ------------------------------------------------------------------

    async def jugar(self) -> None:
        if self._iniciado:
            raise ValueError("el partido ya empezó")
        try:
            await self._jugar()
        finally:
            eliminar_partido_activo(self._estado.partido_id)
            if self._actualizar_estado_partido is not None:
                estado_final = (
                    "FINALIZADO" if self._finalizado else "ERROR"
                )
                self._actualizar_estado_partido(estado_final)

    async def _jugar(self) -> None:
        """
        Ejecuta el partido en cuatro tiempos con entretiempos,
        o en un único tiempo si se configura ejecución continua.

        La suma de los ticks ejecutados coincide con la duración
        total configurada. Durante los entretiempos no se ejecutan
        ticks de juego.
        """
        if self._iniciado:
            raise ValueError("el partido ya empezó")

        self._iniciado = True
        registrar_partido_activo(self._estado.partido_id, self)

        # 1. Notificar el inicio del partido.
        mensaje_inicio = crear_mensaje_inicio_partido(
            self._estado
        )

        await asyncio.wait_for(
            websocket_manager.broadcast_a_partido(
                self._estado.partido_id,
                mensaje_inicio,
            ),
            timeout=TIMEOUT_INICIO_PARTIDO_SEGUNDOS,
        )

        # 2. Repartir los ticks entre los tiempos configurados.
        # Los ticks sobrantes se distribuyen entre los primeros
        # tiempos para no perder ni duplicar ninguno.
        cantidad_tiempos = 1 if self._ejecucion_continua else CANTIDAD_TIEMPOS
        ticks_base = (
            self._total_ticks_partido // cantidad_tiempos
        )
        ticks_sobrantes = (
            self._total_ticks_partido % cantidad_tiempos
        )

        ticks_por_tiempo = [
            ticks_base + (
                1 if indice < ticks_sobrantes else 0
            )
            for indice in range(cantidad_tiempos)
        ]

        # 3. Ejecutar los tiempos y sus entretiempos.
        for indice_tiempo, cantidad_ticks in enumerate(
            ticks_por_tiempo
        ):
            for indice_tick in range(cantidad_ticks):
                await self.ejecutar_tick()

                # No esperar después del último tick de cada tiempo.
                if indice_tick < cantidad_ticks - 1:
                    await asyncio.sleep(
                        DURACION_TICK_SEGUNDOS
                    )

            # Después de los tiempos 1, 2 y 3 hay un entretiempo.
            if indice_tiempo < cantidad_tiempos - 1:
                try:
                    await self.entretiempo(
                        numero_entretiempo=indice_tiempo + 1
                    )
                except Exception as error:
                    self._error_partido = str(error)
                    logger.exception(
                        "No se pudo completar el entretiempo del partido %s",
                        self._estado.partido_id,
                    )
                    return

        self._finalizado = True

        # 4. Notificar la finalización del partido.
        mensaje_finalizacion = (
            crear_mensaje_partido_finalizado(self._estado)
        )

        await websocket_manager.broadcast_a_partido(
            self._estado.partido_id,
            mensaje_finalizacion,
        )

    def solicitar_cambio_jugadores(
        self,
        id_club: int,
        id_titular: int,
        id_suplente: int,
    ) -> None:
        """
        Registra una solicitud de sustitución para un club participante.

        Si ya existe una solicitud para ese club, la reemplaza por
        la nueva.

        Valida que:
            - El club participe en el partido.
            - Ambos jugadores pertenezcan al club.
            - El jugador que sale sea titular.
            - El jugador que entra sea suplente.
        """
        if self._finalizado or self._ultimo_entretiempo >= 3:
            raise ValueError("No quedan entretiempos para aplicar el cambio")

        if id_club not in self._cambios_pendientes:
            raise ValueError(
                f"El club {id_club} no participa en este partido"
            )

        equipo = next(
            equipo
            for equipo in self._estado.equipos
            if equipo.id_club == id_club
        )

        jugadores = {
            jugador.id_jugador: jugador
            for jugador in equipo.jugadores
        }

        titular = jugadores.get(id_titular)
        suplente = jugadores.get(id_suplente)

        if titular is None:
            raise ValueError(
                f"El jugador {id_titular} no pertenece "
                f"al club {id_club}"
            )

        if suplente is None:
            raise ValueError(
                f"El jugador {id_suplente} no pertenece "
                f"al club {id_club}"
            )

        if not titular.es_titular:
            raise ValueError(
                f"El jugador {id_titular} no es titular"
            )

        if suplente.es_titular:
            raise ValueError(
                f"El jugador {id_suplente} no es suplente"
            )

        # La nueva solicitud reemplaza cualquier solicitud anterior
        # que todavía esté pendiente para el mismo club.
        self._cambios_pendientes[id_club] = (
            id_titular,
            id_suplente,
        )

    async def entretiempo(
        self,
        numero_entretiempo: int,
    ) -> None:
        if numero_entretiempo <= self._ultimo_entretiempo:
            return
        if (
            numero_entretiempo != self._ultimo_entretiempo + 1
            or numero_entretiempo > 3
        ):
            raise ValueError("Número de entretiempo inválido")

        cambios = self._aplicar_cambios_solicitados()
        self._ultimo_entretiempo = numero_entretiempo

        await websocket_manager.broadcast_a_partido(
            self._estado.partido_id,
            {
                "evento": "entretiempo",
                "cambios": cambios,
            },
        )

        await asyncio.sleep(
            DURACION_ENTRETIEMPO_SEGUNDOS
        )
        self._restablecer_posiciones_de_saque()

    async def ejecutar_tick(self) -> None:
        """
        Ejecuta un tick del partido.

        Todos los titulares perciben el mismo estado antes de que
        el motor aplique las intenciones.
        """
        estado = self._estado

        # 1. PERCIBIR Y DECIDIR.
        intenciones = {
            jugador.id_jugador: self._cerebro.decidir(
                jugador,
                percepcion_de(estado, jugador.id_jugador),
                constantes_de(estado, jugador.id_jugador),
            )
            for equipo in estado.equipos
            for jugador in equipo.titulares
        }

        # 2. RESOLVER.
        eventos = self._motor.resolver(
            estado,
            intenciones,
        )

        # 3. REACCIONAR A LOS EVENTOS.
        for evento in eventos:
            if isinstance(evento, Gol):
                mensaje_gol = crear_mensaje_gol(
                    estado,
                    evento.id_club,
                )

                await websocket_manager.broadcast_a_partido(
                    estado.partido_id,
                    mensaje_gol,
                )

                estado.sumar_gol(evento.id_club)
                estado.reposicionar(self._saque_pelota, self._saque_jugadores)
                estado.fijar_movimiento_pelota(0, 0, 0)
                self._motor.sincronizar_estado(estado)

        # 4. AVANZAR EL RELOJ DE JUEGO.
        estado.avanzar_tick()

        # 5. PUBLICAR EL NUEVO ESTADO.
        mensaje_tick = crear_mensaje_tick(estado)

        await websocket_manager.broadcast_a_partido(
            estado.partido_id,
            mensaje_tick,
        )

    # ------------------------------------------------------------------
    # Métodos internos
    # ------------------------------------------------------------------
    async def _jugar(self) -> None:
        """
        Ejecuta el partido en cuatro tiempos separados por tres
        entretiempos.

        La suma de los ticks ejecutados coincide con la duración
        total configurada. Durante los entretiempos no se ejecutan
        ticks de juego.
        """
        if self._iniciado:
            raise ValueError("el partido ya empezó")

        self._iniciado = True
        registrar_partido_activo(self._estado.partido_id, self)

        # 1. Notificar el inicio del partido.
        mensaje_inicio = crear_mensaje_inicio_partido(
            self._estado
        )

        await asyncio.wait_for(
            websocket_manager.broadcast_a_partido(
                self._estado.partido_id,
                mensaje_inicio,
            ),
            timeout=TIMEOUT_INICIO_PARTIDO_SEGUNDOS,
        )

        # 2. Repartir los ticks entre los cuatro tiempos.
        # Los ticks sobrantes se distribuyen entre los primeros
        # tiempos para no perder ni duplicar ninguno.
        ticks_base = (
            self._total_ticks_partido // CANTIDAD_TIEMPOS
        )
        ticks_sobrantes = (
            self._total_ticks_partido % CANTIDAD_TIEMPOS
        )

        ticks_por_tiempo = [
            ticks_base + (
                1 if indice < ticks_sobrantes else 0
            )
            for indice in range(CANTIDAD_TIEMPOS)
        ]

        # 3. Ejecutar los cuatro tiempos y sus entretiempos.
        for indice_tiempo, cantidad_ticks in enumerate(
            ticks_por_tiempo
        ):
            for indice_tick in range(cantidad_ticks):
                await self.ejecutar_tick()

                # No esperar después del último tick de cada tiempo.
                if indice_tick < cantidad_ticks - 1:
                    await asyncio.sleep(
                        DURACION_TICK_SEGUNDOS
                    )

            # Después de los tiempos 1, 2 y 3 hay un entretiempo.
            if indice_tiempo < CANTIDAD_TIEMPOS - 1:
                try:
                    await self.entretiempo(
                        numero_entretiempo=indice_tiempo + 1
                    )
                except Exception as error:
                    self._error_partido = str(error)
                    logger.exception(
                        "No se pudo completar el entretiempo del partido %s",
                        self._estado.partido_id,
                    )
                    return

        self._finalizado = True

        # 4. Notificar la finalización del partido.
        mensaje_finalizacion = (
            crear_mensaje_partido_finalizado(self._estado)
        )

        await websocket_manager.broadcast_a_partido(
            self._estado.partido_id,
            mensaje_finalizacion,
        )

    def _aplicar_cambios_solicitados(self) -> list[dict]:
        """Aplica cambios y devuelve los datos para anunciarlos al frontend."""
        preparados = []
        cambios = []
        cambios_para_guardar = []
        for id_club, cambio in self._cambios_pendientes.items():
            if cambio is None:
                continue
            sale, entra = cambio
            equipo = next(e for e in self._estado.equipos if e.id_club == id_club)
            titular = equipo.jugador(sale)
            suplente = equipo.jugador(entra)

            if not titular.es_titular or suplente.es_titular:
                raise ValueError("Roles inválidos para la sustitución")
            if titular.id_comportamiento is None or titular.comportamiento_cargado is None:
                raise ValueError("El nuevo titular necesita comportamiento")

            preparados.append((titular, suplente, self._saque_jugadores[sale]))
            cambio_publico = {
                "sale": self._selecciones_por_jugador[sale],
                "entra": self._selecciones_por_jugador[entra],
                "club_id": id_club,
                "sale_dorsal": titular.dorsal,
                "sale_nombre": titular.nombre_jugador,
                "entra_dorsal": suplente.dorsal,
                "entra_nombre": suplente.nombre_jugador,
            }
            cambios.append(cambio_publico)
            cambios_para_guardar.append({
                "sale": cambio_publico["sale"],
                "entra": cambio_publico["entra"],
                "id_comportamiento": titular.id_comportamiento,
            })


        if cambios and self._guardar_cambios is not None:
            self._guardar_cambios(cambios_para_guardar)

        for titular, suplente, posicion_saque in preparados:
            sale, entra = titular.id_jugador, suplente.id_jugador
            titular.reemplazar_por(suplente)
            suplente.mover_a(posicion_saque)
            self._saque_jugadores[sale] = (0, 0)
            self._saque_jugadores[entra] = posicion_saque

        self._restablecer_posiciones_de_saque(
            jugadores_a_recrear=tuple(
                suplente.id_jugador
                for _, suplente, _ in preparados
            ),
        )

        for id_club in self._cambios_pendientes:
            self._cambios_pendientes[id_club] = None
        return cambios

    def _restablecer_posiciones_de_saque(
        self,
        *,
        jugadores_a_recrear=(),
    ) -> None:
        reposicionar = getattr(self._estado, "reposicionar", None)
        if callable(reposicionar):
            reposicionar(
                self._saque_pelota,
                self._saque_jugadores,
            )
        sincronizar_estado = getattr(self._motor, "sincronizar_estado", None)
        if callable(sincronizar_estado):
            sincronizar_estado(
                self._estado,
                jugadores_a_recrear=jugadores_a_recrear,
            )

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

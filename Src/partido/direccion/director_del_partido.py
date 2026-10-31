"""
director_del_partido.py

El Director orquesta el partido: NO mueve jugadores ni lee archivos .py.
También transmite por WebSocket los eventos del partido.

Colaboradores:
    estado:
        EstadoPartido. Usa equipos, sumar_gol, reposicionar y avanzar_tick.
    cerebro:
        CerebroLocal.decidir(
            id_jugador,
            id_comportamiento,
            percepcion,
            constantes,
        ) -> Intencion
    motor:
        MotorDeJuego.resolver(estado, intenciones) -> lista de eventos
"""

import asyncio
from typing import Mapping

from ..engine.motor_de_juego import Gol, MotorDeJuego
from ..cerebro.percepcion import constantes_de, percepcion_de
from ..cerebro.cerebro_jugador import CerebroLocal
from ..modelos.estado_partido import EstadoPartido

from ...ws.websocket_partido_mensajes import (
    crear_mensaje_gol,
    crear_mensaje_inicio_partido,
    crear_mensaje_partido_finalizado,
    crear_mensaje_tick,
)
from ...ws.websocket_manager import websocket_manager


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
        comportamientos_asignados: Mapping[int, int],
        procesar_entretiempo = None,
    ):
        """
        posicion_pelota_saque:
            Posición de la pelota después de un gol.

        posiciones_jugadores_saque:
            Posiciones de los jugadores después de un gol.

        comportamientos_asignados:
            Diccionario que relaciona cada titular con su
            comportamiento asignado.

        PRE:
            posiciones_jugadores_saque contiene una posición para
            cada titular.
            comportamientos_asignados contiene un comportamiento
            para cada titular.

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
        self._procesar_entretiempo = procesar_entretiempo

        # Relaciona cada titular activo con su comportamiento.
        self._comportamientos_asignados = dict(
            comportamientos_asignados
        )

        # Cada club tiene como máximo una sustitución pendiente.
        # El valor es (id_titular, id_suplente) o None.
        self._cambios_pendientes: dict[
            int, tuple[int, int] | None
        ] = {
            equipo.id_club: None
            for equipo in estado.equipos
        }

        self._iniciado = False

    # ------------------------------------------------------------------
    # API pública
    # ------------------------------------------------------------------

    async def jugar(self) -> None:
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
                await self.entretiempo(
                    numero_entretiempo=indice_tiempo + 1
                )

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
        if id_club not in self._cambios_pendientes:
            raise ValueError(
                f"El club {id_club} no participa en este partido"
            )

        equipo = next(
            equipo
            for equipo in self._estado.equipos
            if equipo.club_id == id_club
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
        if self._procesar_entretiempo is None:
            raise RuntimeError(
                "Falta configurar el procesamiento del entretiempo"
            )

        cambios = self._procesar_entretiempo(
            numero_entretiempo
        )

        # Una segunda llamada para el mismo entretiempo no
        # vuelve a aplicar cambios ni a publicar el evento.
        if cambios is None:
            return

        for cambio in cambios:
            sale = cambio["jugador_sale"]
            entra = cambio["jugador_entra"]

            equipo = next(
                equipo
                for equipo in self._estado.equipos
                if equipo.tiene_jugador(sale)
            )

            titular = equipo.jugador(sale)
            suplente = equipo.jugador(entra)

            titular.reemplazar_por(
                suplente,
                cambio["comportamiento"],
            )

            self._comportamientos_asignados.pop(sale)
            self._comportamientos_asignados[entra] = (
                cambio["comportamiento"]
            )

            # Un gol posterior debe reposicionar al nuevo titular
            # en el lugar de saque que ocupaba quien salió.
            posicion_saque = self._saque_jugadores[sale]
            self._saque_jugadores[sale] = (0, 0)
            self._saque_jugadores[entra] = posicion_saque

        await websocket_manager.broadcast_a_partido(
            self._estado.partido_id,
            {
                "event": "entretiempo",
                "cambios": [
                    {
                        "sale": cambio["sale"],
                        "entra": cambio["entra"],
                    }
                    for cambio in cambios
                ],
            },
        )

        await asyncio.sleep(
            DURACION_ENTRETIEMPO_SEGUNDOS
        )

    async def ejecutar_tick(self) -> None:
        """
        Ejecuta un tick del partido.

        Todos los titulares perciben el mismo estado antes de que
        el motor aplique las intenciones.
        """
        estado = self._estado

        # 1. PERCIBIR Y DECIDIR.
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

                estado.reposicionar(
                    self._saque_pelota,
                    self._saque_jugadores,
                )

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

    def _aplicar_cambios_solicitados(self) -> None:
        """
        Aplica las sustituciones pendientes durante el entretiempo.

        Las solicitudes se validan al registrarse, por lo que aquí
        no se vuelven a validar los jugadores ni su titularidad.

        Después de aplicar los cambios, las entradas del caché
        se conservan y sus valores vuelven a None.
        """
        for id_club, cambio in self._cambios_pendientes.items():
            if cambio is None:
                continue

            id_titular, id_suplente = cambio

            equipo = next(
                equipo
                for equipo in self._estado.equipos
                if equipo.club_id == id_club
            )

            jugadores = {
                jugador.id_jugador: jugador
                for jugador in equipo.jugadores
            }

            titular = jugadores[id_titular]
            suplente = jugadores[id_suplente]

            # Actualizar la titularidad.
            titular.es_titular = False
            suplente.es_titular = True

            # Transferir el comportamiento al nuevo titular.
            id_comportamiento = (
                self._comportamientos_asignados.pop(id_titular)
            )
            self._comportamientos_asignados[id_suplente] = (
                id_comportamiento
            )

        # Limpiar las solicitudes sin eliminar las claves de los clubes.
        for id_club in self._cambios_pendientes:
            self._cambios_pendientes[id_club] = None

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

import asyncio
from unittest.mock import AsyncMock, MagicMock

import pytest

from Src.partido.cerebro.contexto_ejecucion import Intencion
from Src.partido.direccion.director_del_partido import DirectorDelPartido
from Src.partido.engine.motor_de_juego import Gol
from Src.partido.partidos_activos import obtener
from Src.ws.websocket_manager import websocket_manager
from Src.partido.direccion import director_del_partido as modulo_director


class CerebroQuieto:
    def __init__(self):
        self.jugadores_decididos = []
        self.comportamientos_recibidos = []

    def decidir(
        self,
        jugador,
        _percepcion,
        _constantes,
    ):
        self.jugadores_decididos.append(jugador.id_jugador)
        self.comportamientos_recibidos.append(
            (jugador.id_jugador, jugador.id_comportamiento)
        )
        return Intencion("quieto")


class MotorDeEventos:
    def __init__(self, eventos=()):
        self.eventos = list(eventos)
        self.llamadas = []

    def resolver(self, estado, intenciones):
        self.llamadas.append((estado, intenciones))
        return self.eventos

    def sincronizar_estado(
        self,
        estado,
        *,
        jugadores_a_recrear=(),
    ):
        self.estado_sincronizado = estado
        self.jugadores_a_recrear = tuple(jugadores_a_recrear)
        
def nombres_eventos(enviar):
    return [
        llamada.args[1].get("event")
        or llamada.args[1].get("evento")
        for llamada in enviar.await_args_list
    ]



@pytest.fixture(autouse=True)
def duraciones_de_prueba(monkeypatch):
    monkeypatch.setattr(
        modulo_director,
        "DURACION_TICK_SEGUNDOS",
        0,
    )
    monkeypatch.setattr(
        modulo_director,
        "DURACION_ENTRETIEMPO_SEGUNDOS",
        0,
    )

def crear_director(
    estado_partido,
    motor,
    cerebro=None,
    total_ticks_partido=0,
    posiciones_jugadores_saque=None,
    actualizar_estado_partido=None,
    tipo_partido="AMISTOSO",
    liga_id=None,
):
    if posiciones_jugadores_saque is None:
        posiciones_jugadores_saque = {
            jugador.id_jugador: jugador.posicion_tick
            for equipo in estado_partido.equipos
            for jugador in equipo.titulares
        }

    return DirectorDelPartido(
        estado=estado_partido,
        cerebro=cerebro or CerebroQuieto(),
        motor=motor,
        total_ticks_partido=total_ticks_partido,
        posicion_pelota_saque=estado_partido.posicion_pelota,
        posiciones_jugadores_saque=posiciones_jugadores_saque,
        actualizar_estado_partido=actualizar_estado_partido,
        tipo_partido=tipo_partido,
        liga_id=liga_id,
    )


def test_jugar_espera_y_envia_todos_los_eventos_del_partido(
    estado_partido,
    monkeypatch,
):
    enviar = AsyncMock()
    monkeypatch.setattr(websocket_manager, "broadcast_a_partido", enviar)
    estado_partido.fijar_movimiento_pelota(1, 0, 3)
    motor = MotorDeEventos([Gol(id_club=1)])
    director = crear_director(
        estado_partido,
        motor,
        total_ticks_partido=1,
    )

    assert obtener(estado_partido.partido_id) is None

    asyncio.run(director.jugar())

    assert obtener(estado_partido.partido_id) is None

    assert nombres_eventos(enviar) == [
        "inicio_partido",
        "gol",
        "tick",
        "entretiempo",
        "entretiempo",
        "entretiempo",
        "partido_finalizado",
    ]

    assert all(
        llamada.args[0] == estado_partido.partido_id
        for llamada in enviar.await_args_list
    )

    assert estado_partido.goles_de(1) == 1
    assert estado_partido.movimiento_pelota == (0, 0, 0)
    assert estado_partido.tick_actual == 1
    assert motor.estado_sincronizado is estado_partido


def test_jugar_persiste_finalizacion_y_limpia_el_registro(
    estado_partido,
    monkeypatch,
):
    actualizar_estado = MagicMock()
    monkeypatch.setattr(
        websocket_manager,
        "broadcast_a_partido",
        AsyncMock(),
    )
    director = crear_director(
        estado_partido,
        MotorDeEventos(),
        actualizar_estado_partido=actualizar_estado,
    )

    asyncio.run(director.jugar())

    actualizar_estado.assert_called_once_with("FINALIZADO")
    assert obtener(estado_partido.partido_id) is None


def test_fallo_de_partido_persiste_error_y_limpia_el_registro(
    estado_partido,
    monkeypatch,
):
    actualizar_estado = MagicMock()
    monkeypatch.setattr(
        websocket_manager,
        "broadcast_a_partido",
        AsyncMock(side_effect=RuntimeError("websocket caído")),
    )
    director = crear_director(
        estado_partido,
        MotorDeEventos(),
        actualizar_estado_partido=actualizar_estado,
    )

    with pytest.raises(RuntimeError, match="websocket caído"):
        asyncio.run(director.jugar())

    actualizar_estado.assert_called_once_with("ERROR")
    assert obtener(estado_partido.partido_id) is None


def test_jugar_persiste_finalizacion_antes_de_limpiar_partido_activo(
    estado_partido,
    monkeypatch,
):
    enviar = AsyncMock()
    monkeypatch.setattr(
        websocket_manager,
        "broadcast_a_partido",
        enviar,
    )
    finalizar = MagicMock()
    actualizar_estado = MagicMock()
    director = DirectorDelPartido(
        estado=estado_partido,
        cerebro=CerebroQuieto(),
        motor=MotorDeEventos(),
        total_ticks_partido=0,
        posicion_pelota_saque=estado_partido.posicion_pelota,
        posiciones_jugadores_saque={
            jugador.id_jugador: jugador.posicion_tick
            for equipo in estado_partido.equipos
            for jugador in equipo.titulares
        },
        al_finalizar=finalizar,
        actualizar_estado_partido=actualizar_estado,
    )

    asyncio.run(director.jugar())

    finalizar.assert_called_once_with({
        "goles_club_creador": 0,
        "goles_club_invitado": 0,
    })
    actualizar_estado.assert_called_once_with("FINALIZADO")
    assert obtener(estado_partido.partido_id) is None
    assert nombres_eventos(enviar) == [
        "inicio_partido",
        "entretiempo",
        "entretiempo",
        "entretiempo",
        "partido_finalizado",
    ]


def test_ejecutar_tick_decide_por_titular_y_publica_sin_gol(
    estado_partido,
    monkeypatch,
):
    enviar = AsyncMock()
    monkeypatch.setattr(
        websocket_manager,
        "broadcast_a_partido",
        enviar,
    )

    cerebro = CerebroQuieto()
    motor = MotorDeEventos()

    director = crear_director(
        estado_partido,
        motor,
        cerebro=cerebro,
    )

    asyncio.run(director.ejecutar_tick())

    assert cerebro.jugadores_decididos == [1, 2, 3, 11, 12, 13]

    assert len(motor.llamadas) == 1

    estado_resuelto, intenciones = motor.llamadas[0]

    assert estado_resuelto is estado_partido
    assert set(intenciones) == set(cerebro.jugadores_decididos)

    assert all(
        intencion == Intencion("quieto")
        for intencion in intenciones.values()
    )

    assert estado_partido.tick_actual == 1

    enviar.assert_awaited_once_with(
        estado_partido.partido_id,
        {
            "evento": "tick",
            "tick_actual": 1,
            "goles_por_club": {"1": 0, "2": 0},
            "tiempo_transcurrido": modulo_director.DURACION_TICK_SEGUNDOS,
            "Jugadores": [
                {
                    "id": jugador.id_jugador,
                    "dorsal": jugador.dorsal,
                    "posicion": tuple(jugador.posicion_tick),
                }
                for equipo in estado_partido.equipos
                for jugador in equipo.jugadores
            ],
            "pelota": tuple(estado_partido.posicion_pelota),
        },
    )


def test_director_pasa_el_comportamiento_asignado_a_cada_jugador(
    estado_partido,
    monkeypatch,
):
    enviar = AsyncMock()
    monkeypatch.setattr(
        websocket_manager,
        "broadcast_a_partido",
        enviar,
    )

    esperados = [
        (jugador.id_jugador, jugador.id_comportamiento)
        for equipo in estado_partido.equipos
        for jugador in equipo.titulares
    ]

    cerebro = CerebroQuieto()

    director = crear_director(
        estado_partido,
        MotorDeEventos(),
        cerebro=cerebro,
    )

    asyncio.run(director.ejecutar_tick())

    assert cerebro.comportamientos_recibidos == esperados


def test_jugar_ejecuta_la_cantidad_configurada_de_ticks(
    estado_partido,
    monkeypatch,
):
    enviar = AsyncMock()
    monkeypatch.setattr(
        websocket_manager,
        "broadcast_a_partido",
        enviar,
    )

    motor = MotorDeEventos()

    director = crear_director(
        estado_partido,
        motor,
        total_ticks_partido=2,
    )

    asyncio.run(director.jugar())

    assert nombres_eventos(enviar) == [
        "inicio_partido",
        "tick",
        "entretiempo",
        "tick",
        "entretiempo",
        "entretiempo",
        "partido_finalizado",
    ]

    assert len(motor.llamadas) == 2
    assert estado_partido.tick_actual == 2


def test_jugar_no_permite_iniciar_dos_veces(
    estado_partido,
    monkeypatch,
):
    enviar = AsyncMock()
    monkeypatch.setattr(
        websocket_manager,
        "broadcast_a_partido",
        enviar,
    )

    motor = MotorDeEventos()

    director = crear_director(
        estado_partido,
        motor,
    )

    asyncio.run(director.jugar())

    with pytest.raises(
        ValueError,
        match="el partido ya empezó",
    ):
        asyncio.run(director.jugar())

    assert obtener(estado_partido.partido_id) is None

    assert nombres_eventos(enviar) == [
    "inicio_partido",
    "entretiempo",
    "entretiempo",
    "entretiempo",
    "partido_finalizado",
]

    assert motor.llamadas == []


def test_jugar_limpia_el_estado_si_el_motor_falla(
    estado_partido,
    monkeypatch,
):
    enviar = AsyncMock()
    monkeypatch.setattr(
        websocket_manager,
        "broadcast_a_partido",
        enviar,
    )

    class MotorRoto:
        def resolver(self, estado, intenciones):
            raise RuntimeError("fallo forzado")

    director = crear_director(
        estado_partido,
        MotorRoto(),
        total_ticks_partido=1,
    )

    with pytest.raises(RuntimeError, match="fallo forzado"):
        asyncio.run(director.jugar())

    assert obtener(estado_partido.partido_id) is None


def test_el_estado_esta_disponible_en_el_registro_durante_la_ejecucion(
    estado_partido,
    monkeypatch,
):
    enviar = AsyncMock()
    monkeypatch.setattr(
        websocket_manager,
        "broadcast_a_partido",
        enviar,
    )

    estados_durante_tick = []
    ejecutar_tick_original = DirectorDelPartido.ejecutar_tick

    async def ejecutar_tick_y_capturar(self):
        estados_durante_tick.append(
            obtener(self._estado.partido_id)
        )
        await ejecutar_tick_original(self)

    monkeypatch.setattr(
        DirectorDelPartido,
        "ejecutar_tick",
        ejecutar_tick_y_capturar,
    )

    director = crear_director(
        estado_partido,
        MotorDeEventos([Gol(id_club=1)]),
        total_ticks_partido=1,
    )

    asyncio.run(director.jugar())

    assert len(estados_durante_tick) == 1
    assert estados_durante_tick[0] is director
    assert estados_durante_tick[0].estado is estado_partido
    assert estados_durante_tick[0].estado.jugador(1).id_jugador == 1
    assert obtener(estado_partido.partido_id) is None


def test_constructor_rechaza_posiciones_de_saque_incompletas(
    estado_partido,
):
    posiciones_saque = {
        jugador.id_jugador: jugador.posicion_tick
        for equipo in estado_partido.equipos
        for jugador in equipo.titulares
    }

    posiciones_saque.pop(13)

    with pytest.raises(
        ValueError,
        match="13",
    ):
        crear_director(
            estado_partido,
            MotorDeEventos(),
            posiciones_jugadores_saque=posiciones_saque,
        )


def test_constructor_rechaza_comportamientos_cargados_incompletos(
    estado_partido,
):
    jugador_13 = estado_partido.jugador(13)
    jugador_13.cambiar_comportamiento(None, None)

    with pytest.raises(
        ValueError,
        match="13",
    ):
        crear_director(
            estado_partido,
            MotorDeEventos(),
        )


def test_cambiar_comportamiento_en_runtime_se_refleja_en_el_siguiente_tick(
    estado_partido,
    monkeypatch,
):
    enviar = AsyncMock()
    monkeypatch.setattr(
        websocket_manager,
        "broadcast_a_partido",
        enviar,
    )

    cerebro = CerebroQuieto()
    motor = MotorDeEventos()

    director = crear_director(
        estado_partido,
        motor,
        cerebro=cerebro,
    )

    asyncio.run(director.ejecutar_tick())

    assert (1, 1) in cerebro.comportamientos_recibidos

    jugador_1 = estado_partido.jugador(1)
    jugador_1.cambiar_comportamiento(999, jugador_1.comportamiento_cargado)

    asyncio.run(director.ejecutar_tick())

    comportamientos_del_jugador_1 = [
        comportamiento
        for jid, comportamiento in cerebro.comportamientos_recibidos
        if jid == 1
    ]
    assert comportamientos_del_jugador_1 == [1, 999]

    comportamientos_del_jugador_2 = [
        comportamiento
        for jid, comportamiento in cerebro.comportamientos_recibidos
        if jid == 2
    ]
    assert comportamientos_del_jugador_2 == [2, 2]


def test_jugar_aplica_timeout_al_mensaje_de_inicio(
    estado_partido,
    monkeypatch,
):
    async def enviar_lentamente(*_args):
        await asyncio.sleep(1)

    monkeypatch.setattr(
        websocket_manager,
        "broadcast_a_partido",
        enviar_lentamente,
    )

    monkeypatch.setattr(
        "Src.partido.direccion.director_del_partido."
        "TIMEOUT_INICIO_PARTIDO_SEGUNDOS",
        0.001,
    )

    director = crear_director(
        estado_partido,
        MotorDeEventos(),
    )

    with pytest.raises(TimeoutError):
        asyncio.run(director.jugar())


@pytest.mark.parametrize("tipo,liga_id", [("AMISTOSO", None), ("LIGA", 7)])
def test_evento_final_identifica_tipo_y_liga(estado_partido, monkeypatch, tipo, liga_id):
    enviar = AsyncMock()
    monkeypatch.setattr(websocket_manager, "broadcast_a_partido", enviar)
    director = crear_director(estado_partido, MotorDeEventos(), tipo_partido=tipo, liga_id=liga_id)
    asyncio.run(director.jugar())
    finales = [llamada.args[1] for llamada in enviar.await_args_list
               if llamada.args[1]["evento"] == "partido_finalizado"]
    assert len(finales) == 1
    assert finales[0]["tipo"] == tipo
    assert finales[0]["liga_id"] == liga_id

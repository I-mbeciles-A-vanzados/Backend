"""
Pruebas del director durante los entretiempos y las sustituciones.

Ejecutar desde la raíz del backend con:
    pytest tests_director_partido_entretiempos.py
"""

from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock, call

import pytest

from Src.partido.direccion import director_del_partido as modulo
from Src.partido.direccion.director_del_partido import DirectorDelPartido


class JugadorFalso:
    def __init__(
        self,
        id_jugador: int,
        es_titular: bool,
        id_comportamiento: int | None = None,
        comportamiento_cargado=None,
    ):
        self.id_jugador = id_jugador
        self.es_titular = es_titular
        self.id_comportamiento = id_comportamiento
        self.comportamiento_cargado = comportamiento_cargado

    def cambiar_comportamiento(
        self, id_comportamiento: int | None, comportamiento_cargado
    ):
        self.id_comportamiento = id_comportamiento
        self.comportamiento_cargado = comportamiento_cargado


class EquipoFalso:
    def __init__(self, club_id: int, jugadores: list[JugadorFalso]):
        self.club_id = club_id
        self.id_club = club_id
        self.jugadores = jugadores

    @property
    def titulares(self):
        return [
            jugador for jugador in self.jugadores
            if jugador.es_titular
        ]


class EstadoFalso:
    def __init__(self):
        self.partido_id = 999
        self.equipos = [
            EquipoFalso(
                10,
                [
                    JugadorFalso(101, True, 1001, Mock()),
                    JugadorFalso(102, True, 1002, Mock()),
                    JugadorFalso(103, False),
                    JugadorFalso(104, False),
                ],
            ),
            EquipoFalso(
                20,
                [
                    JugadorFalso(201, True, 2001, Mock()),
                    JugadorFalso(202, True, 2002, Mock()),
                    JugadorFalso(203, False),
                    JugadorFalso(204, False),
                ],
            ),
        ]
        self.ticks_avanzados = 0
        self.goles = []

    def avanzar_tick(self):
        self.ticks_avanzados += 1

    def sumar_gol(self, id_club):
        self.goles.append(id_club)

    def reposicionar(self, posicion_pelota, posiciones_jugadores):
        pass


def crear_director(total_ticks: int = 8) -> DirectorDelPartido:
    estado = EstadoFalso()
    posiciones_saque = {
        jugador.id_jugador: (0, 0)
        for equipo in estado.equipos
        for jugador in equipo.titulares
    }

    return DirectorDelPartido(
        estado=estado,
        cerebro=Mock(),
        motor=Mock(),
        total_ticks_partido=total_ticks,
        posicion_pelota_saque=(0, 0),
        posiciones_jugadores_saque=posiciones_saque,
    )


def buscar_jugador(director, id_club, id_jugador):
    equipo = next(
        equipo for equipo in director._estado.equipos
        if equipo.club_id == id_club
    )
    return next(
        jugador for jugador in equipo.jugadores
        if jugador.id_jugador == id_jugador
    )


def test_el_cache_se_inicializa_con_una_clave_por_club_y_valores_vacios():
    director = crear_director()

    assert director._cambios_pendientes == {
        10: None,
        20: None,
    }


def test_se_puede_solicitar_un_cambio_valido():
    director = crear_director()

    director.solicitar_cambio_jugadores(10, 101, 103)

    assert director._cambios_pendientes[10] == (101, 103)
    assert director._cambios_pendientes[20] is None


def test_la_nueva_solicitud_reemplaza_la_anterior_del_mismo_club():
    director = crear_director()

    director.solicitar_cambio_jugadores(10, 101, 103)
    director.solicitar_cambio_jugadores(10, 102, 104)

    assert director._cambios_pendientes[10] == (102, 104)


def test_los_clubes_pueden_tener_solicitudes_pendientes_independientes():
    director = crear_director()

    director.solicitar_cambio_jugadores(10, 101, 103)
    director.solicitar_cambio_jugadores(20, 201, 203)

    assert director._cambios_pendientes == {
        10: (101, 103),
        20: (201, 203),
    }


def test_no_se_puede_solicitar_un_cambio_para_un_club_ajeno():
    director = crear_director()

    with pytest.raises(ValueError, match="no participa"):
        director.solicitar_cambio_jugadores(999, 101, 103)


@pytest.mark.parametrize(
    ("id_club", "id_titular", "id_suplente", "mensaje"),
    [
        (10, 999, 103, "no pertenece"),
        (10, 101, 999, "no pertenece"),
        (10, 103, 104, "no es titular"),
        (10, 101, 102, "no es suplente"),
    ],
)
def test_se_rechazan_solicitudes_con_jugadores_invalidos(
    id_club, id_titular, id_suplente, mensaje
):
    director = crear_director()

    with pytest.raises(ValueError, match=mensaje):
        director.solicitar_cambio_jugadores(
            id_club, id_titular, id_suplente
        )


def test_aplicar_cambios_intercambia_titularidad_y_transfiere_comportamiento():
    director = crear_director()
    director.solicitar_cambio_jugadores(10, 101, 103)

    director._aplicar_cambios_solicitados()

    titular_que_sale = buscar_jugador(director, 10, 101)
    suplente_que_entra = buscar_jugador(director, 10, 103)

    assert titular_que_sale.es_titular is False
    assert suplente_que_entra.es_titular is True
    assert titular_que_sale.id_comportamiento is None
    assert titular_que_sale.comportamiento_cargado is None
    assert suplente_que_entra.id_comportamiento == 1001
    assert suplente_que_entra.comportamiento_cargado is not None


def test_aplicar_cambios_limpia_solicitudes_sin_eliminar_claves():
    director = crear_director()
    director.solicitar_cambio_jugadores(10, 101, 103)
    director.solicitar_cambio_jugadores(20, 201, 203)

    director._aplicar_cambios_solicitados()

    assert director._cambios_pendientes == {
        10: None,
        20: None,
    }


def test_aplicar_cambios_sin_solicitudes_no_modifica_jugadores():
    director = crear_director()
    jugador_101_antes = buscar_jugador(director, 10, 101)
    jugador_103_antes = buscar_jugador(director, 10, 103)

    director._aplicar_cambios_solicitados()

    assert buscar_jugador(director, 10, 101).es_titular is True
    assert buscar_jugador(director, 10, 103).es_titular is False
    assert jugador_101_antes.id_comportamiento == 1001
    assert jugador_101_antes.comportamiento_cargado is not None
    assert jugador_103_antes.id_comportamiento is None
    assert jugador_103_antes.comportamiento_cargado is None
    assert director._cambios_pendientes == {10: None, 20: None}


@pytest.mark.asyncio
async def test_entretiempo_notifica_aplica_cambios_y_espera_sin_avanzar_ticks(
    monkeypatch,
):
    director = crear_director()
    director.solicitar_cambio_jugadores(10, 101, 103)

    broadcast = AsyncMock()
    sleep = AsyncMock()
    monkeypatch.setattr(
        modulo.websocket_manager,
        "broadcast_a_partido",
        broadcast,
    )
    monkeypatch.setattr(modulo.asyncio, "sleep", sleep)
    monkeypatch.setattr(
        modulo,
        "crear_mensaje_entretiempo",
        Mock(return_value={"evento": "entretiempo"}),
    )

    await director.entretiempo(1)

    broadcast.assert_awaited_once_with(
        director._estado.partido_id,
        {"evento": "entretiempo"},
    )
    sleep.assert_awaited_once_with(
        modulo.DURACION_ENTRETIEMPO_SEGUNDOS
    )
    assert director._estado.ticks_avanzados == 0
    assert buscar_jugador(director, 10, 101).es_titular is False
    assert buscar_jugador(director, 10, 103).es_titular is True
    assert director._cambios_pendientes[10] is None


@pytest.mark.asyncio
async def test_jugar_distribuye_todos_los_ticks_y_ejecuta_tres_entretiempos(
    monkeypatch,
):
    director = crear_director(total_ticks=10)

    monkeypatch.setattr(
        modulo,
        "crear_mensaje_inicio_partido",
        Mock(return_value={"evento": "inicio"}),
    )
    monkeypatch.setattr(
        modulo,
        "crear_mensaje_partido_finalizado",
        Mock(return_value={"evento": "finalizado"}),
    )
    broadcast = AsyncMock()
    monkeypatch.setattr(
        modulo.websocket_manager,
        "broadcast_a_partido",
        broadcast,
    )

    ejecutar_tick = AsyncMock()
    entretiempo = AsyncMock()
    monkeypatch.setattr(director, "ejecutar_tick", ejecutar_tick)
    monkeypatch.setattr(director, "entretiempo", entretiempo)
    monkeypatch.setattr(modulo.asyncio, "sleep", AsyncMock())

    await director.jugar()

    assert ejecutar_tick.await_count == 10
    assert entretiempo.await_args_list == [
        call(numero_entretiempo=1),
        call(numero_entretiempo=2),
        call(numero_entretiempo=3),
    ]
    assert broadcast.await_args_list[0] == call(
        director._estado.partido_id,
        {"evento": "inicio"},
    )
    assert broadcast.await_args_list[-1] == call(
        director._estado.partido_id,
        {"evento": "finalizado"},
    )


@pytest.mark.asyncio
async def test_jugar_no_permite_iniciar_el_mismo_partido_dos_veces(
    monkeypatch,
):
    director = crear_director()
    director._iniciado = True

    with pytest.raises(ValueError, match="ya empezó"):
        await director.jugar()

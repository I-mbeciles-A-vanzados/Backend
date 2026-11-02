import asyncio
from unittest.mock import AsyncMock, Mock

from Src.partido.direccion import director_del_partido as modulo
from Src.partido.direccion.director_del_partido import (
    DirectorDelPartido,
)


def construir_director(estado, guardar=None):
    posiciones = {
        jugador.id_jugador: jugador.posicion_tick
        for equipo in estado.equipos
        for jugador in equipo.jugadores
    }
    comportamientos = {
        jugador.id_jugador: jugador.id_comportamiento
        for equipo in estado.equipos
        for jugador in equipo.titulares
    }

    return DirectorDelPartido(
        estado=estado,
        cerebro=Mock(),
        motor=Mock(),
        total_ticks_partido=4,
        posicion_pelota_saque=(50, 25),
        posiciones_jugadores_saque=posiciones,
        comportamientos_asignados=comportamientos,
        selecciones_por_jugador={1: 123, 4: 456},
        guardar_cambios=guardar,
    )


def test_publica_lista_vacia(
    estado_partido,
    monkeypatch,
):
    director = construir_director(
        estado_partido,
    )

    broadcast = AsyncMock()

    monkeypatch.setattr(
        modulo.websocket_manager,
        "broadcast_a_partido",
        broadcast,
    )
    monkeypatch.setattr(
        modulo.asyncio,
        "sleep",
        AsyncMock(),
    )

    asyncio.run(director.entretiempo(1))

    broadcast.assert_awaited_once_with(
        42,
        {"event": "entretiempo", "cambios": []},
    )

def test_nueva_solicitud_reemplaza_la_anterior(estado_partido):
    director = construir_director(estado_partido)
    director.solicitar_cambio_jugadores(1, 1, 4)
    director.solicitar_cambio_jugadores(1, 2, 5)
    assert director._cambios_pendientes[1] == (2, 5)
    assert estado_partido.equipos[0].jugador(1).es_titular


def test_cada_club_tiene_su_cambio_pendiente(estado_partido):
    director = construir_director(estado_partido)
    director.solicitar_cambio_jugadores(1, 1, 4)
    director.solicitar_cambio_jugadores(2, 11, 14)
    assert director._cambios_pendientes == {1: (1, 4), 2: (11, 14)}


def test_siguiente_tick_utiliza_al_nuevo_titular(estado_partido, monkeypatch):
    from Src.partido.cerebro.contexto_ejecucion import Intencion

    director = construir_director(estado_partido)
    director.solicitar_cambio_jugadores(1, 1, 4)
    director._cerebro.decidir.return_value = Intencion("quieto")
    director._motor.resolver.return_value = []
    monkeypatch.setattr(modulo, "DURACION_ENTRETIEMPO_SEGUNDOS", 0)
    monkeypatch.setattr(modulo.websocket_manager, "broadcast_a_partido", AsyncMock())

    async def ejecutar():
        await director.entretiempo(1)
        await director.ejecutar_tick()

    asyncio.run(ejecutar())
    ids = [llamada.args[0] for llamada in director._cerebro.decidir.call_args_list]
    assert 1 not in ids
    assert 4 in ids

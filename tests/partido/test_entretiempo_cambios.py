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
    return DirectorDelPartido(
        estado=estado,
        cerebro=Mock(),
        motor=Mock(),
        total_ticks_partido=4,
        posicion_pelota_saque=(50, 25),
        posiciones_jugadores_saque=posiciones,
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
        {"evento": "entretiempo", "cambios": []},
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
    ids = [llamada.args[0].id_jugador for llamada in director._cerebro.decidir.call_args_list]
    assert 1 not in ids
    assert 4 in ids


def test_suplente_ejecuta_el_ultimo_comportamiento_del_titular(
    estado_partido, monkeypatch,
):
    from Src.partido.cerebro.cerebro_jugador import CerebroLocal
    from Src.partido.cerebro.comportamiento.cargador import ComportamientoCargado
    from Src.partido.cerebro.contexto_ejecucion import Intencion, contexto_actual

    for equipo in estado_partido.equipos:
        for jugador in equipo.titulares:
            jugador.cambiar_comportamiento(
                jugador.id_comportamiento,
                ComportamientoCargado(jugador.id_comportamiento, "Quieto", lambda: None),
            )
    guardar = Mock()
    director = construir_director(estado_partido, guardar)
    director._cerebro = CerebroLocal()
    director._motor.resolver.return_value = []
    broadcast = AsyncMock()
    monkeypatch.setattr(modulo.websocket_manager, "broadcast_a_partido", broadcast)
    monkeypatch.setattr(modulo, "DURACION_ENTRETIEMPO_SEGUNDOS", 0)
    sale = estado_partido.jugador(1)
    entra = estado_partido.jugador(4)
    posicion = sale.posicion_tick
    nuevo = ComportamientoCargado(
        999, "Avanzar",
        lambda: contexto_actual().registrar(Intencion("mover", "adelante", 50)),
    )

    async def ejecutar():
        # La solicitud no debe congelar el comportamiento anterior.
        director.solicitar_cambio_jugadores(1, 1, 4)
        sale.cambiar_comportamiento(999, nuevo)
        await director.ejecutar_tick()
        intenciones = director._motor.resolver.call_args.args[1]
        assert intenciones[1] == Intencion("mover", "adelante", 50)
        await director.entretiempo(1)
        await director.entretiempo(1)
        await director.ejecutar_tick()

    asyncio.run(ejecutar())

    intenciones = director._motor.resolver.call_args.args[1]
    assert 1 not in intenciones
    assert intenciones[4] == Intencion("mover", "adelante", 50)
    assert entra.comportamiento_cargado is nuevo
    assert entra.id_comportamiento == 999
    assert sale.comportamiento_cargado is None
    assert sale.id_comportamiento is None
    assert entra.posicion_tick == posicion
    assert director._cerebro.incidentes == []
    guardar.assert_called_once_with([
        {"sale": 123, "entra": 456, "id_comportamiento": 999},
    ])
    entretiempos = [
        llamada.args[1] for llamada in broadcast.await_args_list
        if llamada.args[1].get("evento") == "entretiempo"
    ]
    assert entretiempos == [
        {"evento": "entretiempo", "cambios": [{"sale": 123, "entra": 456, "club_id": 1,
            "sale_dorsal": 1, "sale_nombre": "Jugador 1",
            "entra_dorsal": 4, "entra_nombre": "Jugador 4"}]},
    ]


def test_fallo_de_persistencia_conserva_jugadores_y_cola(estado_partido, monkeypatch):
    import pytest

    director = construir_director(
        estado_partido, Mock(side_effect=RuntimeError("BD no disponible")),
    )
    director.solicitar_cambio_jugadores(1, 1, 4)
    titular = estado_partido.jugador(1)
    comportamiento = titular.comportamiento_cargado
    broadcast = AsyncMock()
    monkeypatch.setattr(modulo.websocket_manager, "broadcast_a_partido", broadcast)

    with pytest.raises(RuntimeError, match="BD no disponible"):
        asyncio.run(director.entretiempo(1))

    assert titular.es_titular
    assert titular.comportamiento_cargado is comportamiento
    assert not estado_partido.jugador(4).es_titular
    assert director._cambios_pendientes[1] == (1, 4)
    assert director._ultimo_entretiempo == 0
    broadcast.assert_not_awaited()
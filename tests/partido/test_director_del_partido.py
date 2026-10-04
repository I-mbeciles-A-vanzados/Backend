from unittest.mock import AsyncMock

import pytest

from Src.partido.cerebro.contexto_ejecucion import Intencion
from Src.partido.direccion.director_del_partido import DirectorDelPartido
from Src.partido.engine.motor_de_juego import Gol
from Src.ws.websocket_manager import websocket_manager


class CerebroQuieto:
    def decidir(self, id_jugador, percepcion, constantes):
        return Intencion("quieto")


class MotorConGol:
    def resolver(self, estado, intenciones):
        return [Gol(id_club=1)]


@pytest.mark.asyncio
async def test_jugar_espera_y_envia_todos_los_eventos_del_partido(
    estado_partido, monkeypatch
):
    enviar = AsyncMock()
    monkeypatch.setattr(websocket_manager, "broadcast_a_partido", enviar)
    posiciones_saque = {
        jugador.id_jugador: jugador.posicion_tick
        for equipo in estado_partido.equipos
        for jugador in equipo.titulares
    }
    director = DirectorDelPartido(
        estado=estado_partido,
        cerebro=CerebroQuieto(),
        motor=MotorConGol(),
        relator=None,
        total_ticks_partido=1,
        posicion_pelota_saque=estado_partido.posicion_pelota,
        posiciones_jugadores_saque=posiciones_saque,
    )

    await director.jugar()

    assert [llamada.args[1]["evento"] for llamada in enviar.await_args_list] == [
        "inicio_partido",
        "gol",
        "tick",
        "partido_finalizado",
    ]
    assert all(
        llamada.args[0] == estado_partido.partido_id
        for llamada in enviar.await_args_list
    )

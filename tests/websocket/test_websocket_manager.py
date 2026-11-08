import asyncio
from unittest.mock import AsyncMock

import pytest

from Src.ws.websocket_manager import WebSocketManager


def test_conectar_acepta_y_registra_la_conexion():
    manager = WebSocketManager()
    websocket = AsyncMock()

    asyncio.run(manager.conectar(7, websocket))

    websocket.accept.assert_awaited_once()
    assert manager.active_connections == {7: [websocket]}


def test_desconectar_elimina_el_club_cuando_no_quedan_conexiones():
    manager = WebSocketManager()
    websocket = AsyncMock()
    manager.active_connections[7] = [websocket]

    manager.desconectar(7, websocket)

    assert manager.active_connections == {}


def test_desconectar_ignora_una_conexion_no_registrada():
    manager = WebSocketManager()
    websocket = AsyncMock()

    manager.desconectar(7, websocket)

    assert manager.active_connections == {}


def test_broadcast_envia_el_mensaje_a_todos_los_clubes():
    manager = WebSocketManager()
    websocket_a = AsyncMock()
    websocket_b = AsyncMock()
    manager.active_connections = {1: [websocket_a], 2: [websocket_b]}
    mensaje = {"tipo": "actualizacion"}

    asyncio.run(manager.broadcast(mensaje))

    websocket_a.send_json.assert_awaited_once_with(mensaje)
    websocket_b.send_json.assert_awaited_once_with(mensaje)


def test_broadcast_a_club_solo_envia_a_las_conexiones_del_club():
    manager = WebSocketManager()
    websocket_a = AsyncMock()
    websocket_b = AsyncMock()
    manager.active_connections = {1: [websocket_a], 2: [websocket_b]}
    mensaje = {"tipo": "gol"}

    asyncio.run(manager.broadcast_a_club(1, mensaje))

    websocket_a.send_json.assert_awaited_once_with(mensaje)
    websocket_b.send_json.assert_not_awaited()

def test_enviar_a_usuario_solo_envia_a_sus_conexiones():
    manager = WebSocketManager()
    websocket_a = AsyncMock()
    websocket_b = AsyncMock()
    manager.active_user_connections = {10: [websocket_a], 20: [websocket_b]}
    mensaje = {"evento": "amistoso.invitacion_creada"}

    asyncio.run(manager.enviar_a_usuario(10, mensaje))

    websocket_a.send_json.assert_awaited_once_with(mensaje)
    websocket_b.send_json.assert_not_awaited()


def test_conectar_y_desconectar_usuario_usan_el_registro_de_usuarios():
    manager = WebSocketManager()
    websocket = AsyncMock()

    asyncio.run(manager.conectar_usuario(10, websocket))
    manager.desconectar_usuario(10, websocket)

    websocket.accept.assert_awaited_once()
    assert manager.active_user_connections == {}

def test_broadcast_a_partido_solo_envia_a_las_conexiones_del_partido():
    manager = WebSocketManager()
    websocket_a = AsyncMock()
    websocket_b = AsyncMock()
    manager.partido_connections = {10: [websocket_a], 20: [websocket_b]}
    mensaje = {"evento": "tick"}

    asyncio.run(manager.broadcast_a_partido(10, mensaje))

    websocket_a.send_json.assert_awaited_once_with(mensaje)
    websocket_b.send_json.assert_not_awaited()

def test_conectar_a_partido_reenvia_el_inicio_si_se_conecta_tarde():
    manager = WebSocketManager()
    mensaje_inicio = {"evento": "inicio_partido", "club_izquierda": {}}
    websocket = AsyncMock()

    asyncio.run(manager.broadcast_a_partido(10, mensaje_inicio))
    asyncio.run(manager.conectar_partido(10, websocket))

    websocket.accept.assert_awaited_once()
    websocket.send_json.assert_awaited_once_with(mensaje_inicio)


def test_partido_finalizado_reenvia_inicio_y_resultado():
    manager = WebSocketManager()
    websocket = AsyncMock()
    manager.inicios_partido[10] = {"evento": "inicio_partido"}

    asyncio.run(
        manager.broadcast_a_partido(10, {"evento": "partido_finalizado"})
    )

    asyncio.run(manager.conectar_partido(10, websocket))
    assert websocket.send_json.await_args_list[0].args[0]["estado"] == "FINALIZADO"
    assert websocket.send_json.await_args_list[1].args[0] == {"evento": "partido_finalizado"}

def test_reconexion_recibe_marcador_posiciones_y_tiempo_actuales():
    manager = WebSocketManager()
    inicio = {"evento": "inicio_partido", "club_izquierda": {"club_id": 1}}
    tick = {"evento": "tick", "Jugadores": [{"id": 2, "posicion": [3, 4]}],
            "pelota": [5, 6], "tick_actual": 80, "tiempo_transcurrido": 8,
            "goles_por_club": {"1": 2, "2": 1}}
    asyncio.run(manager.broadcast_a_partido(10, inicio))
    asyncio.run(manager.broadcast_a_partido(10, tick))
    websocket = AsyncMock()
    asyncio.run(manager.conectar_partido(10, websocket))
    recibido = websocket.send_json.await_args.args[0]
    assert recibido == {**inicio, **{k: v for k, v in tick.items() if k != "evento"}, "estado": "JUGANDO"}
    assert "tick_actual" not in inicio


def test_cache_finalizada_tiene_limite():
    manager = WebSocketManager()
    manager.max_partidos_finalizados = 1
    for partido_id in (10, 20):
        asyncio.run(manager.broadcast_a_partido(partido_id, {"evento": "inicio_partido"}))
        asyncio.run(manager.broadcast_a_partido(partido_id, {"evento": "partido_finalizado"}))
    assert list(manager.finales_partido) == [20]
    assert 10 not in manager.inicios_partido


def test_reconexion_en_entretiempo_recibe_los_roles_actualizados():
    manager = WebSocketManager()
    inicio = {"evento": "inicio_partido", "club_izquierda": {
        "club_id": 1, "titulares": [{"seleccion_partido_id": 123}],
        "suplentes": [{"seleccion_partido_id": 456}]}}
    asyncio.run(manager.broadcast_a_partido(10, inicio))
    asyncio.run(manager.broadcast_a_partido(10, {"evento": "entretiempo", "cambios": [
        {"club_id": 1, "sale": 123, "entra": 456}]}))
    websocket = AsyncMock()
    asyncio.run(manager.conectar_partido(10, websocket))
    recibido = websocket.send_json.await_args.args[0]
    assert recibido["estado"] == "ENTRETIEMPO"
    assert recibido["club_izquierda"]["titulares"] == [{"seleccion_partido_id": 456}]
    assert recibido["club_izquierda"]["suplentes"] == [{"seleccion_partido_id": 123}]


def aviso_partido_liga(partido_id=10):
    return {"event": "partido_liga_iniciado", "liga_id": 7,
            "partido_id": partido_id, "club_creador": {"club_id": 1},
            "club_invitado": {"club_id": 2}}


def test_reconexion_clubes_recibe_ultimo_aviso_del_partido():
    manager = WebSocketManager()
    aviso = aviso_partido_liga()
    asyncio.run(manager.broadcast_a_club(1, aviso))
    aviso["numero_fecha"] = 2
    asyncio.run(manager.broadcast_a_club(2, aviso))
    for club_id in (1, 2):
        websocket = AsyncMock()
        asyncio.run(manager.conectar(club_id, websocket))
        websocket.send_json.assert_awaited_once_with(aviso)
    ajeno = AsyncMock()
    asyncio.run(manager.conectar(3, ajeno))
    ajeno.send_json.assert_not_awaited()
    assert len(manager.inicios_partido_liga) == 1


def test_partido_terminado_no_reenvia_aviso_para_redirigir():
    manager = WebSocketManager()
    asyncio.run(manager.broadcast_a_club(1, aviso_partido_liga()))
    asyncio.run(manager.broadcast_a_partido(10, {"evento": "partido_finalizado"}))
    websocket = AsyncMock()
    asyncio.run(manager.conectar(1, websocket))
    websocket.send_json.assert_not_awaited()
    assert manager.inicios_partido_liga == {}

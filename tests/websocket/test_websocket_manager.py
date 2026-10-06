import asyncio
from unittest.mock import AsyncMock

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


def test_partido_finalizado_limpia_el_inicio_guardado():
    manager = WebSocketManager()
    websocket = AsyncMock()
    manager.inicios_partido[10] = {"evento": "inicio_partido"}

    asyncio.run(
        manager.broadcast_a_partido(10, {"evento": "partido_finalizado"})
    )

    assert 10 not in manager.inicios_partido
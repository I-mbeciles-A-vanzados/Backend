import asyncio
from unittest.mock import AsyncMock, patch

from fastapi import HTTPException, WebSocketDisconnect, status
from fastapi.testclient import TestClient

from Src.app import app
from Src.ws.websocket_endpoints import club_websocket, websocket_amistosos
from Src.ws.websocket_manager import WebSocketManager


def test_club_websocket_desconecta_y_limpia_la_conexion():
    manager = WebSocketManager()
    websocket = AsyncMock()
    websocket.receive_text.side_effect = WebSocketDisconnect()

    with patch("Src.ws.websocket_endpoints.websocket_manager", manager):
        asyncio.run(club_websocket(websocket, 12))

    websocket.accept.assert_awaited_once()
    websocket.receive_text.assert_awaited_once()
    assert manager.active_connections == {}

def test_ruta_websocket_acepta_mensajes_y_cierra_la_conexion():
    manager = WebSocketManager()
    client = TestClient(app)

    with patch("Src.ws.websocket_endpoints.websocket_manager", manager):
        with client.websocket_connect("/ws/12") as websocket:
            websocket.send_text("mensaje de prueba")
            assert len(manager.active_connections[12]) == 1

    assert manager.active_connections == {}

def test_websocket_amistosos_autentica_registra_y_limpia_usuario():
    manager = WebSocketManager()
    websocket = AsyncMock()
    websocket.receive_text.side_effect = WebSocketDisconnect()

    with patch("Src.ws.websocket_endpoints.websocket_manager", manager), patch(
        "Src.ws.websocket_endpoints.obtener_user_id_desde_token",
        return_value=25,
    ):
        asyncio.run(websocket_amistosos(websocket, "token-valido"))

    websocket.accept.assert_awaited_once()
    websocket.receive_text.assert_awaited_once()
    assert manager.active_user_connections == {}

def test_websocket_amistosos_cierra_con_token_invalido():
    manager = WebSocketManager()
    websocket = AsyncMock()
    error = HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="token invalido")

    with patch("Src.ws.websocket_endpoints.websocket_manager", manager), patch(
        "Src.ws.websocket_endpoints.obtener_user_id_desde_token",
        side_effect=error,
    ):
        asyncio.run(websocket_amistosos(websocket, "token-invalido"))

    websocket.close.assert_awaited_once_with(code=status.WS_1008_POLICY_VIOLATION)
    websocket.accept.assert_not_awaited()
    assert manager.active_user_connections == {}

def test_ruta_websocket_de_partido_usa_conexiones_separadas():
    manager = WebSocketManager()
    client = TestClient(app)

    with patch("Src.ws.websocket_endpoints.websocket_manager", manager):
        with client.websocket_connect("/ws/partido/42") as websocket:
            websocket.send_text("mensaje de prueba")
            assert len(manager.partido_connections[42]) == 1

    assert manager.active_connections == {}
    assert manager.partido_connections == {}
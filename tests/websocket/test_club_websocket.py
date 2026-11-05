# tests/websocket/test_club_websocket.py
"""
Pruebas para el endpoint websocket de Clubes:
/ws/{club_id}
"""

import asyncio
from unittest.mock import AsyncMock, patch

from fastapi import WebSocketDisconnect
from fastapi.testclient import TestClient

from Src.app import app
from Src.ws.websocket_endpoints import club_websocket
from Src.ws.websocket_manager import WebSocketManager


def test_club_websocket_desconecta_y_limpia_la_conexion():
    """
    Verifica que al desconectarse el websocket de un club:
    1. Se acepte la conexión inicialmente.
    2. Al recibir WebSocketDisconnect se elimine del manager de conexiones activas.
    """
    manager = WebSocketManager()
    websocket = AsyncMock()
    websocket.receive_text.side_effect = WebSocketDisconnect()

    with patch("Src.ws.websocket_endpoints.websocket_manager", manager):
        asyncio.run(club_websocket(websocket, 12))

    websocket.accept.assert_awaited_once()
    websocket.receive_text.assert_awaited_once()
    assert manager.active_connections == {}


def test_ruta_websocket_club_acepta_mensajes_y_cierra_la_conexion():
    """
    Prueba de integración con TestClient:
    - Conecta al websocket '/ws/12'.
    - Envía texto y verifica que esté registrado en manager.active_connections[12].
    - Al salir del contexto 'with', se limpia la conexión.
    """
    manager = WebSocketManager()
    client = TestClient(app)

    with patch("Src.ws.websocket_endpoints.websocket_manager", manager):
        with client.websocket_connect("/ws/12") as websocket:
            websocket.send_text("mensaje de prueba")
            assert len(manager.active_connections[12]) == 1

    assert manager.active_connections == {}


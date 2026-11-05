# tests/websocket/test_partido_websocket.py
"""
Pruebas para el endpoint websocket de Partidos:
/ws/partido/{partido_id}
"""

from fastapi.testclient import TestClient

from Src.app import app
from Src.ws.websocket_manager import WebSocketManager
from unittest.mock import patch


def test_ruta_websocket_de_partido_usa_conexiones_separadas():
    """
    Verifica que la conexión a un partido específico (id=42):
    1. Se registre en `partido_connections[42]`.
    2. No afecte a `active_connections`.
    3. Al cerrarse el websocket, se limpien las conexiones de partido.
    """
    manager = WebSocketManager()
    client = TestClient(app)

    with patch("Src.ws.websocket_endpoints.websocket_manager", manager):
        with client.websocket_connect("/ws/partido/42") as websocket:
            websocket.send_text("mensaje de prueba")
            assert len(manager.partido_connections[42]) == 1

    assert manager.active_connections == {}
    assert manager.partido_connections == {}


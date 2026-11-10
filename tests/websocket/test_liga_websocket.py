# tests/websocket/test_liga_websocket.py
"""
Pruebas para el endpoint websocket de Ligas:
/ws/ligas/{liga_id}

Verifica:
1. Conexión, recepción y limpieza en desconexión directa (unidad con AsyncMock).
2. Conexión mediante TestClient en la ruta real `/ws/ligas/{liga_id}`.
3. Broadcast de eventos a la liga (ej: cuando se une un nuevo club).
"""

import asyncio
from unittest.mock import AsyncMock, patch

from fastapi import WebSocketDisconnect
from fastapi.testclient import TestClient

from Src.app import app
from Src.ws.websocket_endpoints import liga_websocket
from Src.ws.websocket_manager import WebSocketManager


def test_liga_websocket_conecta_y_limpia_en_desconexion():
    """
    Prueba unitaria:
    - Simula el ciclo de vida de la corrutina `liga_websocket`.
    - Verifica que se invoque `accept()`.
    - Al dispararse `WebSocketDisconnect`, verifica que la liga se remueva de `liga_connections`.
    """
    manager = WebSocketManager()
    websocket = AsyncMock()
    websocket.receive_text.side_effect = WebSocketDisconnect()

    with patch("Src.ws.websocket_endpoints.websocket_manager", manager):
        asyncio.run(liga_websocket(websocket, 7))

    websocket.accept.assert_awaited_once()
    websocket.receive_text.assert_awaited_once()
    assert manager.liga_connections == {}


def test_ruta_websocket_liga_acepta_conexion_y_registra_en_manager():
    """
    Prueba de integración con TestClient:
    - Se conecta a la ruta `/ws/ligas/7`.
    - Comprueba que la conexión quede registrada en `manager.liga_connections[7]`.
    - Al cerrar el cliente, el diccionario de conexiones queda vacío.
    """
    manager = WebSocketManager()
    client = TestClient(app)

    with patch("Src.ws.websocket_endpoints.websocket_manager", manager):
        with client.websocket_connect("/ws/ligas/7") as websocket:
            websocket.send_text("ping")
            assert len(manager.liga_connections[7]) == 1

    assert manager.liga_connections == {}


def test_broadcast_a_liga_envia_mensaje_a_conectados():
    """
    Verifica que `broadcast_a_liga` transmita el JSON a los clientes conectados en la liga:
    - Conecta un cliente a `/ws/ligas/5`.
    - El manager emite un mensaje de broadcast a la liga 5.
    - El cliente recibe el mensaje JSON esperado.
    """
    manager = WebSocketManager()
    client = TestClient(app)

    with patch("Src.ws.websocket_endpoints.websocket_manager", manager):
        with client.websocket_connect("/ws/ligas/5") as websocket:
            mensaje = {
                "evento": "union",
                "nuevo_club_id": 99,
                "nuevo_club_nombre": "Club Nuevo",
                "avatar": "avatar.png",
            }
            asyncio.run(manager.broadcast_a_liga(5, mensaje))

            recibido = websocket.receive_json()
            assert recibido == mensaje


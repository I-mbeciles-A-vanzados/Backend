# tests/websocket/test_amistosos_websocket.py
"""
Pruebas para el endpoint websocket de Amistosos:
/ws/amistosos?token=...
"""

import asyncio
from unittest.mock import AsyncMock, patch

from fastapi import HTTPException, WebSocketDisconnect, status

from Src.ws.websocket_endpoints import websocket_amistosos
from Src.ws.websocket_manager import WebSocketManager


def test_websocket_amistosos_autentica_registra_y_limpia_usuario():
    """
    Verifica que con un token válido:
    1. Se extraiga el usuario_id (25).
    2. Se acepte la conexión websocket.
    3. Al desconectarse, se limpie de `active_user_connections`.
    """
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
    """
    Verifica que con un token inválido:
    1. Se capture la HTTPException.
    2. Se cierre la conexión con código WS_1008_POLICY_VIOLATION.
    3. Nunca se llame a accept().
    4. No quede registrado ningún usuario.
    """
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


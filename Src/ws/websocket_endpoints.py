from fastapi import APIRouter, WebSocket, WebSocketDisconnect, HTTPException, Query, status
from ..config.security import obtener_user_id_desde_token

from .websocket_manager import websocket_manager

router = APIRouter()


@router.websocket('/ws/{club_id}')
async def club_websocket(websocket: WebSocket, club_id: int):
    await websocket_manager.conectar(club_id, websocket)
    try:
        while True:
            await websocket.receive_text()
    except WebSocketDisconnect:
        websocket_manager.desconectar(club_id, websocket)


@router.websocket('/ws/ligas/{liga_id}')
async def liga_websocket(websocket: WebSocket, liga_id: int):
    await websocket_manager.conectar_a_liga(liga_id, websocket)
    try:
        while True:
            await websocket.receive_text()
    except WebSocketDisconnect:
        websocket_manager.desconectar_de_liga(liga_id, websocket)

@router.websocket('/ws/amistosos')
async def websocket_amistosos(websocket: WebSocket, token: str = Query(...)):
    try:
        usuario_id = obtener_user_id_desde_token(token)
    except HTTPException:
        await websocket.close(
            code=status.WS_1008_POLICY_VIOLATION,
        )
        return

    await websocket_manager.conectar_usuario(usuario_id, websocket)

    try:
        while True:
            await websocket.receive_text()
    except WebSocketDisconnect:
        websocket_manager.desconectar_usuario(usuario_id, websocket)

@router.websocket('/ws/partido/{partido_id}')
async def partido_websocket(websocket: WebSocket, partido_id: int):
    await websocket_manager.conectar_partido(partido_id, websocket)
    try:
        while True:
            await websocket.receive_text()
    except WebSocketDisconnect:
        websocket_manager.desconectar_partido(partido_id, websocket)

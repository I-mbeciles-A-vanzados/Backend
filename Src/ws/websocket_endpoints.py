from fastapi import APIRouter, WebSocket, WebSocketDisconnect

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


@router.websocket('/ws/partido/{partido_id}')
async def partido_websocket(websocket: WebSocket, partido_id: int):
    await websocket_manager.conectar_partido(partido_id, websocket)
    try:
        while True:
            await websocket.receive_text()
    except WebSocketDisconnect:
        websocket_manager.desconectar_partido(partido_id, websocket)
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
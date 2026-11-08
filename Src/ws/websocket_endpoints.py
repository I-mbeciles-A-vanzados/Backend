import asyncio
import logging

from ..partido.pruebas_pendientes import reclamar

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
async def partido_websocket(
    websocket: WebSocket,
    partido_id: int,
    token: str | None = Query(default=None),
):
    if partido_id < 0:
        await _ejecutar_preview(websocket, partido_id, token)
        return
    await websocket_manager.conectar_partido(partido_id, websocket)
    try:
        while True:
            await websocket.receive_text()
    except WebSocketDisconnect:
        websocket_manager.desconectar_partido(partido_id, websocket)


async def _ejecutar_preview(
    websocket: WebSocket,
    prueba_id: int,
    token: str | None,
) -> None:
    if token is None:
        await websocket.close(code=status.WS_1008_POLICY_VIOLATION)
        return
    try:
        usuario_id = obtener_user_id_desde_token(token)
    except (HTTPException, ValueError, TypeError):
        await websocket.close(code=status.WS_1008_POLICY_VIOLATION)
        return

    # verifica q' la prueba exista, no haya vencido y pertenezca al usuario
    director = reclamar(prueba_id, usuario_id)
    if director is None:
        await websocket.close(code=status.WS_1008_POLICY_VIOLATION)
        return

    tareas = []
    try:
        await websocket_manager.conectar_partido(prueba_id, websocket)

        async def esperar_desconexion():
            while True:
                await websocket.receive_text()

    # ejecuta la simulación y espera q' termine o se desconecte el ws
        juego = asyncio.create_task(director.jugar())
        receptor = asyncio.create_task(esperar_desconexion())
        tareas = [juego, receptor]
        terminadas, _ = await asyncio.wait(
            tareas, return_when=asyncio.FIRST_COMPLETED,
        )
        for tarea in terminadas:
            tarea.result()
        await websocket.close(code=status.WS_1000_NORMAL_CLOSURE)
    except WebSocketDisconnect:
        pass
    except Exception:
        logging.getLogger(__name__).exception(
            "Falló la prueba de comportamiento %s", prueba_id,
        )
        await websocket.close(code=status.WS_1011_INTERNAL_ERROR)
    finally:
        websocket_manager.desconectar_partido(prueba_id, websocket)
        for tarea in tareas:
            if not tarea.done():
                tarea.cancel()
        await asyncio.gather(*tareas, return_exceptions=True)
        websocket_manager.inicios_partido.pop(prueba_id, None)

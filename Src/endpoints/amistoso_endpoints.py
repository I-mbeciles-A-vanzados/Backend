from fastapi import APIRouter, Depends, HTTPException, Query, WebSocket, WebSocketDisconnect, status
from sqlalchemy.orm import Session

from ..config.bd import get_db
from ..config.security import obtener_id_usuario_actual, obtener_user_id_desde_token
from ..schemas.amistoso_schemas import AmistosoResponse, CrearAmistosoRequest
from ..services.amistoso_service import RequisitosAmistosoNoCumplidosError, crear_amistoso
# from ..websoclet_manager import manager

router = APIRouter()

@router.post("/amistoso/invitar", response_model=AmistosoResponse, status_code=status.HTTP_201_CREATED)
async def invitar_amistoso(datos: CrearAmistosoRequest, usuario_id: int = Depends(obtener_id_usuario_actual), db: Session = Depends(get_db)):
    try:
        amistoso = crear_amistoso(datos, usuario_id, db)
    except RequisitosAmistosoNoCumplidosError as error:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=str(error),
        )

    await manager.enviar_a_usuario(
        amistoso.club_invitado.id_usuario,
        {
            "evento": "amistoso.invitacion_creada",
            "amistoso": {
                "amistoso_id": amistoso.id,
                "tipo": amistoso.tipo,
                "estado": amistoso.estado,
                "club_creador_id": amistoso.club_creador_id,
                "club_invitado_id": amistoso.club_invitado_id,
            },
        },
    )

    return {
        "amistoso_id": amistoso.id,
        "tipo": amistoso.tipo,
        "estado": amistoso.estado,
        "club_creador_id": amistoso.club_creador_id,
        "club_invitado_id": amistoso.club_invitado_id,
    }


@router.websocket("/ws/amistosos")
async def websocket_amistosos(
    websocket: WebSocket,
    token: str = Query(...),
):
    try:
        usuario_id = obtener_user_id_desde_token(token)
    except HTTPException:
        await websocket.close(
            code=status.WS_1008_POLICY_VIOLATION,
        )
        return

    await manager.conectar(usuario_id, websocket)

    try:
        while True:
            await websocket.receive_text()
    except WebSocketDisconnect:
        manager.desconectar(usuario_id, websocket)
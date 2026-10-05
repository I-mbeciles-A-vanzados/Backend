from fastapi import APIRouter, Depends, HTTPException, Query, WebSocket, WebSocketDisconnect, status
from sqlalchemy.orm import Session

from ..config.bd import get_db
from ..config.security import obtener_id_usuario_actual, obtener_user_id_desde_token
from ..schemas.partido_schemas import AmistosoResponse, CrearAmistosoRequest
from ..services.partido_service import RequisitosAmistosoNoCumplidosError, crear_amistoso
from ..ws.websocket_manager import websocket_manager

router = APIRouter()

@router.post("/amistoso/invitar", response_model=AmistosoResponse, status_code=status.HTTP_201_CREATED)
async def invitar_amistoso(datos: CrearAmistosoRequest, usuario_id: int = Depends(obtener_id_usuario_actual), db: Session = Depends(get_db)):
    try:
        amistoso = crear_amistoso(datos, usuario_id, db)
    except RequisitosAmistosoNoCumplidosError as error:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=str(error),
        )

    await websocket_manager.enviar_a_usuario(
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

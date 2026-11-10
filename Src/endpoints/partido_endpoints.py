from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Query, WebSocket, WebSocketDisconnect, status, Request
from sqlalchemy.orm import Session
from json import JSONDecodeError
from pydantic import ValidationError


from ..config.bd import get_db
from ..config.security import obtener_id_usuario_actual, obtener_user_id_desde_token
from ..models.partido import Partido
from ..schemas.partido_schemas import (
    AmistosoResponse,
    AmistososPendientesResponse,
    CambiarComportamientoRequest,
    CrearAmistosoRequest,
    SolicitarCambioRequest,
    UnirseAmistosoRequest,
)
from ..services.partido_service import (
    AccesoAmistosoDenegadoError,
    AmistosoNoDisponibleError,
    ClubNoExisteError,
    ErrorDeCargaEnPartidoError,
    RequisitosAmistosoNoCumplidosError,
    crear_amistoso,
    obtener_amistosos_pendientes,
    AmistosoNoExisteError,
    rechazar_partido,
    unirse_amistoso,
)
from ..services.cambio_partido_service import (
    CambioInvalidoError,
    JugadorEnPartidoNoExisteError,
    PartidoNoExisteError,
    solicitar_cambio,
)
from ..services.comportamiento_partido_service import (
    AccesoJugadorDenegadoError,
    ComportamientoNoDisponibleError,
    ErrorDeCargaEnPartidoError,
    JugadorNoEnPartidoError,
    JugadorNoTitularError,
    PartidoNoEnEjecucionError,
    PartidoNoExisteError as PartidoNoExisteComportamientoError,
    cambiar_comportamiento_en_partido,
)
from ..ws.websocket_manager import websocket_manager

router = APIRouter()


@router.get(
    "/amistosos/{club_id}/pendientes",
    response_model=AmistososPendientesResponse,
    status_code=status.HTTP_200_OK,
)
def obtener_amistosos_pendientes_endpoint(
    club_id: int,
    usuario_id: int = Depends(obtener_id_usuario_actual),
    db: Session = Depends(get_db),
):
    try:
        return obtener_amistosos_pendientes(club_id, usuario_id, db)
    except ClubNoExisteError as error:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(error),
        ) from error
    except AccesoAmistosoDenegadoError as error:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=str(error),
        ) from error


@router.post("/amistoso/{partido_id}/unirse", status_code=status.HTTP_202_ACCEPTED)
async def unirse_a_amistoso(partido_id: int, datos: UnirseAmistosoRequest,
    background_tasks: BackgroundTasks,
    usuario_id: int = Depends(obtener_id_usuario_actual),
    db: Session = Depends(get_db),
):
    partido = db.get(Partido, partido_id)
    try:
        director = unirse_amistoso(partido_id, datos, usuario_id, db)
    except AmistosoNoExisteError as error:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(error))
    except AccesoAmistosoDenegadoError as error:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(error))
    except AmistosoNoDisponibleError as error:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(error))
    except RequisitosAmistosoNoCumplidosError as error:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=str(error)
        )
    except ErrorDeCargaEnPartidoError as error:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=str(error)
        )

    await websocket_manager.broadcast_a_club(
        partido.club_creador_id,
        {
            "evento": "amistoso.aceptado",
            "amistoso": {
                "amistoso_id": partido.id,
                "tipo": partido.tipo,
                "estado": partido.estado,
                "club_creador_id": partido.club_creador_id,
                "club_invitado_id": partido.club_invitado_id,
            },
        },
    )

    background_tasks.add_task(director.jugar)
    return {
        "amistoso_id": partido_id,
        "estado": "INICIADO"
    }

@router.post("/amistoso/invitar", response_model=AmistosoResponse, status_code=status.HTTP_201_CREATED)
async def invitar_amistoso(datos: CrearAmistosoRequest, usuario_id: int = Depends(obtener_id_usuario_actual), db: Session = Depends(get_db)):
    try:
        amistoso = crear_amistoso(datos, usuario_id, db)
    except RequisitosAmistosoNoCumplidosError as error:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=str(error),
        )

    await websocket_manager.broadcast_a_club(
        amistoso.club_invitado_id,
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


@router.delete("/amistoso/{partido_id}/rechazar", status_code=status.HTTP_200_OK)
async def rechazar_partido_amistoso(partido_id: int, usuario_id: int = Depends(obtener_id_usuario_actual), db: Session = Depends(get_db)):
    try: 
        datos_rechazo = rechazar_partido(partido_id, usuario_id, db)
    except AmistosoNoExisteError as error:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(error),
        )
    await websocket_manager.broadcast_a_club(
        datos_rechazo["club_creador_id"],
        {
            "evento": "amistoso.rechazado",
            "amistoso": {
                "amistoso_id": datos_rechazo["amistoso_id"],
                "estado": datos_rechazo["estado"],
                "club_creador_id": datos_rechazo["club_creador_id"],
                "club_invitado_id": datos_rechazo["club_invitado_id"],
            },
        },
    )
    return {
        "amistoso_id": datos_rechazo["amistoso_id"],
        "estado": "rechazado",
        "mensaje": "Invitación rechazada correctamente",
    }

@router.put("/partidos/{partido_id}/cambio", status_code=status.HTTP_202_ACCEPTED)
async def solicitar_cambio_en_partido(
    partido_id: int,
    request: Request,
    usuario_id: int = Depends(obtener_id_usuario_actual),
    db: Session = Depends(get_db),
):
    try:
        datos = SolicitarCambioRequest.model_validate(
            await request.json()
        )
    except (
        JSONDecodeError,
        UnicodeDecodeError,
        ValidationError,
    ) as error:
        raise HTTPException(
            status_code=400,
            detail="Datos de cambio inválidos",
        ) from error

    try:
        return solicitar_cambio(
            db,
            partido_id,
            datos,
            usuario_id,
        )
    except (
        PartidoNoExisteError,
        JugadorEnPartidoNoExisteError,
    ) as error:
        raise HTTPException(
            status_code=404,
            detail=str(error),
        ) from error
    except CambioInvalidoError as error:
        raise HTTPException(
            status_code=400,
            detail=str(error),
        ) from error


@router.put(
    "/partidos/{partido_id}/cambiar_comportamiento",
    status_code=status.HTTP_202_ACCEPTED,
)
async def cambiar_comportamiento_en_partido_endpoint(
    partido_id: int,
    datos: CambiarComportamientoRequest,
    usuario_id: int = Depends(obtener_id_usuario_actual),
    db: Session = Depends(get_db),
):
    try:
        return cambiar_comportamiento_en_partido(
            db,
            partido_id,
            datos,
            usuario_id,
        )
    except PartidoNoExisteComportamientoError as error:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(error),
        ) from error
    except PartidoNoEnEjecucionError as error:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(error),
        ) from error
    except AccesoJugadorDenegadoError as error:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=str(error),
        ) from error
    except (
        JugadorNoEnPartidoError,
        JugadorNoTitularError,
        ComportamientoNoDisponibleError,
        ErrorDeCargaEnPartidoError,
    ) as error:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=str(error),
        ) from error

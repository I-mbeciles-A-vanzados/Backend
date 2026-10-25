from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from Src.models.ligas import Liga

from ..config.bd import get_db
from ..config.security import obtener_id_usuario_actual
from ..schemas.liga_schemas import CrearLigaRequest, LigaResponse
from ..schemas.liga_schemas import UnirseLigaRequest
from ..services.liga_services import (
    ClubYaInscriptoError,
    DatosLigaInvalidosError,
    LigaNoDisponibleError,
    LigaExistenteError,
    SeleccionInvalidaError,
    crear_liga,
    obtener_todas_las_ligas,
    unir_club_a_liga,
)
from ..ws.websocket_manager import websocket_manager

router = APIRouter()


@router.post('/Ligas', status_code=201)
async def crear_liga_endpoint(datos: CrearLigaRequest,usuario_id: int = Depends(obtener_id_usuario_actual),
db: Session = Depends(get_db)):
    try:
        liga = crear_liga(datos, usuario_id, db)
    except (DatosLigaInvalidosError, SeleccionInvalidaError):
        raise HTTPException(status_code=400, detail='datos inválidos')
    except LigaExistenteError:
        raise HTTPException(status_code=409, detail='El nombre de la liga ya existe')

    return {
        'liga_id': liga.id,
        'nombre_liga': liga.nombre_liga,
        'estado': liga.estado,
    }

@router.get('/ligas', status_code=200, response_model=list[LigaResponse])
async def obtener_ligas_disponibles(usuario_id: int = Depends(obtener_id_usuario_actual), db: Session = Depends(get_db)):
    ligas = obtener_todas_las_ligas(db)
    return [
        {
            "liga_id": liga.id,
            "nombre_liga": liga.nombre_liga,
            "duracion_partido": liga.duracion_partido,
            "min_equipos": liga.min_equipos,
            "max_equipos": liga.max_equipos,
            "es_privada": liga.privada,
            "contrasena": liga.contrasena,
            "creador_id": liga.creador_club_id,
            "estado": liga.estado,
        }
        for liga in ligas
    ]


@router.put('/ligas/{liga_id}/unirse', status_code=201)
async def unir_club_a_liga_endpoint(
    liga_id: int,
    datos: UnirseLigaRequest,
    usuario_id: int = Depends(obtener_id_usuario_actual),
    db: Session = Depends(get_db),
):
    try:
        nuevo_club = unir_club_a_liga(
            liga_id,
            datos.club_a_unirse,
            usuario_id,
            db,
            seleccion=datos.seleccion,
        )
    except DatosLigaInvalidosError as error:
        raise HTTPException(status_code=404, detail=str(error))
    except SeleccionInvalidaError as error:
        raise HTTPException(status_code=400, detail=str(error))
    except LigaNoDisponibleError as error:
        raise HTTPException(status_code=409, detail=str(error))
    except ClubYaInscriptoError as error:
        raise HTTPException(status_code=409, detail=str(error))

    await websocket_manager.broadcast_a_liga(
        liga_id,
        {
            "event": "union",
            "nuevo_club_id": nuevo_club.id,
            "nuevo_club_nombre": nuevo_club.nombre_club,
            "avatar": nuevo_club.avatar,
        },
    )
    return {"liga_id": liga_id, "club_id": nuevo_club.id}

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from ..config.bd import get_db

from ..schemas.club_schemas import (
    CrearClub,
    MisClubesResponse,
    RankingClubesResponse,
)
from ..services.club_services import (
    DatosUsuarioInvalidosError,
    ClubExistenteError,
    crear_club,
    obtener_todos_los_clubes,
    obtener_clubes_por_usuario,
    obtener_ranking_clubes,
)

from ..config.security import obtener_id_usuario_actual
from ..ws.websocket_manager import websocket_manager

router = APIRouter()


@router.post('/club', status_code=201)
async def crear_club_endpoint(club: CrearClub, usuario: int = Depends(obtener_id_usuario_actual), db: Session = Depends(get_db)):
    try:
        nuevo_club = crear_club(club, usuario, db)
    except DatosUsuarioInvalidosError:
        raise HTTPException(status_code=400, detail='Datos invalidos')
    except ClubExistenteError:
        raise HTTPException(status_code=409, detail='El club ingresado ya existe en el sistema')

    await websocket_manager.broadcast({
        'evento': 'nuevo_club',
        'datos': {
            'id': nuevo_club.id,
            'nombre_club': nuevo_club.nombre_club,
            'avatar': nuevo_club.avatar,
        },
    })

    return {
        'id': nuevo_club.id,
        'nombre_club': nuevo_club.nombre_club,
        'avatar': nuevo_club.avatar,
    }

@router.get('/mis_clubes', response_model=MisClubesResponse, status_code=200)
def obtener_mis_clubes(usuario_id: int = Depends(obtener_id_usuario_actual), db: Session = Depends(get_db)):
    clubes = obtener_clubes_por_usuario(usuario_id, db)
    
    return {
        "clubs" : [
            {
                "club_id": club.id,
                "nombre": club.nombre_club,
                "avatar": club.avatar,
            }
            for club in clubes
        ]
    }

@router.get('/clubes', response_model=MisClubesResponse, status_code=200)
def obtener_todos_los_clubs_existentes(db: Session = Depends(get_db)):
    clubes = obtener_todos_los_clubes(db)
    
    return {
        "clubs" : [
            {
                "club_id": club.id,
                "nombre": club.nombre_club,
                "avatar": club.avatar,
            }
            for club in clubes
        ]
    }


@router.get('/ranking', response_model=RankingClubesResponse, status_code=200)
def obtener_ranking_global(db: Session = Depends(get_db)):
    return {"clubs": obtener_ranking_clubes(db)}
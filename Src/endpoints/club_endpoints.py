from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from ..config.bd import get_db

from ..schemas.club_schemas import CrearClub
from ..services.club_services import (
    DatosUsuarioInvalidosError,
    ClubExistenteError,
    crear_club
)

from ..config.security import obtener_id_usuario_actual

router = APIRouter()

@router.post('/club', status_code=201)
def crear_club_endpoint(club: CrearClub, usuario: int = Depends(obtener_id_usuario_actual), db: Session = Depends(get_db)):
    try:
        nuevo_club = crear_club(club, usuario, db)
    except DatosUsuarioInvalidosError:
        raise HTTPException(status_code=400, detail='Datos invalidos')
    except ClubExistenteError:
        raise HTTPException(status_code=409, detail='El club ingresado ya existe en el sistema')

    return {
        'id': nuevo_club.id,
        'nombre_club': nuevo_club.nombre_club,
        'avatar': nuevo_club.avatar,
        'id_usuario': nuevo_club.id_usuario
    }
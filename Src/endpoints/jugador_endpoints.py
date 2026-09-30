from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from ..config.bd import get_db
from ..schemas.jugador_schemas import CreacionJugador

from ..services.jugador_services import (
    crear_jugador,
    DatosJugadorInvalidosError,
    PacssSuperanLimiteError,
    PacssPuntosNegativos
)


router = APIRouter()

@router.post('/club/{club_id}/jugadores', status_code=201)
def crear_jugador_endpoint(club_id: int, jugador: CreacionJugador, db: Session = Depends(get_db)):
    try:
        nuevo_jugador = crear_jugador(jugador, club_id, db)
    except DatosJugadorInvalidosError:
        raise HTTPException(status_code=400,detail='datos invalidos')
    except PacssSuperanLimiteError:
        raise HTTPException(status_code=422, detail='Suma de Atributos > 300 o Atributo > 100')
    except PacssPuntosNegativos:
        raise HTTPException(status_code=422, detail='skills negativas')
    
    return nuevo_jugador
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

@router.post('/club/{club_id}/jugadores'):
    def crear_jugador_endpoint(jugador: CreacionJugador, db: Session = Depends(get_db)):
        try:
            nuevo_jugador: crear_jugador(jugador, db)
        except DatosJugadorInvalidosError:
            raise HTTPException(status_code=400,detail='datos invalidos')
        except PacssSuperanLimiteError:
            raise HTTPException(status_code=422, detail='suma de puntaje mayor a 300')
        except PacssPuntosNegativos:
            raise HTTPException(status_code=422, detail='skills negativas')
       
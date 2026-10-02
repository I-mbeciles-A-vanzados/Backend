from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from ..config.bd import get_db
from ..config.security import obtener_id_usuario_actual
from ..models.club import Club
from ..schemas.jugador_schemas import CreacionJugador, JugadoresClubResponse

from ..services.jugador_services import (
    crear_jugador,
    obtener_jugadores_por_club,
    JugadorExisteError,
    DatosJugadorInvalidosError,
    PacssSuperanLimiteError,
    PacssPuntosNegativos
)


router = APIRouter()

@router.post('/club/{club_id}/jugadores', status_code=201)
def crear_jugador_endpoint( club_id: int, jugador: CreacionJugador, db: Session = Depends(get_db), usuario: int = Depends(obtener_id_usuario_actual)):

    club = db.query(Club).filter(
        Club.id == club_id,
        Club.id_usuario == usuario,
    ).first()
    
    if club is None:
        raise HTTPException(status_code=403, detail='No tienes acceso a este club')

    try:
        nuevo_jugador = crear_jugador(jugador, club_id, db)
    except DatosJugadorInvalidosError:
        raise HTTPException(status_code=400,detail='datos invalidos')
    except JugadorExisteError:
        raise HTTPException(status_code=409, detail='El jugador ya existe')
    except PacssSuperanLimiteError:
        raise HTTPException(status_code=422, detail='Suma de Atributos != 300 o Atributo no entre [20-100]')
    except PacssPuntosNegativos:
        raise HTTPException(status_code=422, detail='skills negativas')
    
    return nuevo_jugador

@router.get('/club/{club_id}/jugadores', response_model=JugadoresClubResponse, status_code=200)
def obtener_jugadores_del_club(club_id: int, usuario_id: int = Depends(obtener_id_usuario_actual), db: Session = Depends(get_db)):
   club = db.query(Club).filter(Club.id == club_id).first()

   if club is None:
       raise HTTPException(status_code=404, detail="Club no encontrado")

   if club.id_usuario != usuario_id:
       raise HTTPException(status_code=403, detail="No tienes acceso a este club")

   jugadores = obtener_jugadores_por_club(club_id, db)

   return {
         "jugadores": [
            {
               "jugador_id": jugador.id,
               "nombre": jugador.nombre_jugador,
               "dorsal": jugador.dorsal,
               "pacss": {
                  "power": jugador.power,
                  "agility": jugador.agility,
                  "control": jugador.control,
                  "speed": jugador.speed,
                  "strength": jugador.strength
               }
            } for jugador in jugadores
         ]
   }
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from ..config.bd import get_db
from ..config.security import obtener_id_usuario_actual
from ..schemas.liga_schemas import CrearLigaRequest
from ..services.liga_services import (
    DatosLigaInvalidosError,
    LigaExistenteError,
    SeleccionInvalidaError,
    crear_liga,
    abandonar_liga,
    LigaNoEncontradaError,
    ClubNoEncontradoError,
    ClubNoPerteneceALigaError,
    CreadorNoPuedeAbandonarError,
    LigaNoAbandobaleError,
    LigaIniciadaError
)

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


@router.delete('/ligas/{liga_id}/{club_id}', status_code=200)
async def abandonar_liga_endpoint(liga_id: int, club_id: int, usuario_id: int = Depends(obtener_id_usuario_actual), db: Session = Depends(get_db)):
    try:
        abandonar_liga(liga_id, club_id, usuario_id, db)
    except LigaNoEncontradaError:
        raise HTTPException(status_code=404, detail='Liga no encontrada')
    except ClubNoEncontradoError:
        raise HTTPException(status_code=404, detail='Club no encontrado')
    except ClubNoPerteneceALigaError:
        raise HTTPException(status_code=400, detail='El club no pertenece a la liga')
    except CreadorNoPuedeAbandonarError:
        raise HTTPException(status_code=409, detail='El creador de la liga no puede abandonarla')
    except LigaNoAbandobaleError as error:
        raise HTTPException(status_code=409, detail=str(error))
    except DatosLigaInvalidosError as error:
        raise HTTPException(status_code=400, detail=str(error))

    return {'message': 'Abandonaste la liga exitosamente'}

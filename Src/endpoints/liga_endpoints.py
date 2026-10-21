from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from Src.models.ligas import Liga

from ..config.bd import get_db
from ..config.security import obtener_id_usuario_actual
from ..schemas.liga_schemas import CrearLigaRequest, LigaResponse
from ..services.liga_services import (
    DatosLigaInvalidosError,
    LigaExistenteError,
    SeleccionInvalidaError,
    crear_liga,
    obtener_todas_las_ligas,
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

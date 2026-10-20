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


    mensaje = {
        "evento": "nueva_liga",
        "liga_id": liga.id,
        "nombre_liga": liga.nombre_liga,
        "min_clubes": liga.min_equipos,
        "max_clubes": liga.max_equipos,
        "es_privada": liga.privada
    }

    await websocket_manager.broadcast(mensaje)

    return {
        'liga_id': liga.id,
        'nombre_liga': liga.nombre_liga,
        'estado': liga.estado,
    }

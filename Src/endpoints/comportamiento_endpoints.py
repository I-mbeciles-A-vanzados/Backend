from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from ..config.bd import get_db
from ..config.security import obtener_id_usuario_actual
from ..schemas.comportamiento_schemas import (
    CrearComportamientoResponse,
    CrearComportamientoRequest,
)
from ..services.comportamiento_service import (
    ComportamientoInvalidoError,
    ComportamientoDuplicadoError,
    crear_comportamiento,
)

router = APIRouter()


@router.post("/usuario/comportamientos", response_model=CrearComportamientoResponse, status_code=status.HTTP_201_CREATED)
async def crear_comportamiento_endpoint(datos: CrearComportamientoRequest, id_usuario: int = Depends(obtener_id_usuario_actual), db: Session = Depends(get_db)):
    try:
        comportamiento = crear_comportamiento(datos, id_usuario, db)
    except ComportamientoDuplicadoError as error:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(error))
    except ComportamientoInvalidoError as error:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=error.errores)

    return {
        "comportamiento_id": comportamiento.id,
        "id_usuario": comportamiento.id_usuario,
        "nombre_comportamiento": comportamiento.nombre,
        "codigo_python": comportamiento.codigo,
    }
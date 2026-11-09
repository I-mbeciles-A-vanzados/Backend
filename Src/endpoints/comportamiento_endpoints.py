import asyncio

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from fastapi.responses import JSONResponse

from ..config.bd import get_db
from ..config.security import obtener_id_usuario_actual
from ..schemas.comportamiento_schemas import (
    CrearComportamientoResponse,
    CrearComportamientoRequest,
    ActualizarComportamiento,
)
from ..services.comportamiento_service import (
    ComportamientoInvalidoError,
    ComportamientoDuplicadoError,
    crear_comportamiento,
    eliminar_comportamiento,
    ComportamientoNoExisteError,
    ComportamientoNoEliminableError,
    UsuarioEnPartidoError,
    ComportamientoNoEditableError,
    NombreComportamientoDuplicadoError,
    UsuarioEnPartidoError,
    DatosComportamientoInvalidosError,
    actualizar_comportamiento,
)

from ..services.preview_service import (
    AccesoComportamientoDenegadoError,
    ComportamientoNoExisteError as ComportamientoNoExisteEnPruebaError,
    iniciar_prueba_comportamiento,
)
from ..partido.cerebro.comportamiento.cargador import ErrorDeCargaDeComportamiento
from ..partido.pruebas_pendientes import (
    TIEMPO_CONEXION_SEGUNDOS, pruebas_pendientes, registrar,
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

@router.delete("/usuario/comportamientos/{comportamiento_id}")
async def eliminar_comportamiento_endpoint(
    comportamiento_id: int,
    id_usuario: int = Depends(obtener_id_usuario_actual),
    db: Session = Depends(get_db),
):

    try:
        eliminar_comportamiento(comportamiento_id, id_usuario, db)

    except ComportamientoNoExisteError as error:
        return JSONResponse(
            status_code=status.HTTP_404_NOT_FOUND,
            content={"error": str(error)},
        )

    except ComportamientoNoEliminableError as error:
        return JSONResponse(
            status_code=status.HTTP_403_FORBIDDEN,
            content={"error": str(error)},
        )

    except UsuarioEnPartidoError as error:
        return JSONResponse(
            status_code=status.HTTP_409_CONFLICT,
            content={"error": str(error)},
        )

    return {
        "mensaje": "Comportamiento eliminado exitosamente"
    }

@router.put(
    "/usuario/comportamientos/{comportamiento_id}",
    status_code=200,
)
def modificar_comportamiento(
    comportamiento_id: int,
    datos: ActualizarComportamiento,
    usuario_id: int = Depends(obtener_id_usuario_actual),
    db: Session = Depends(get_db),
):
    try:
        comportamiento = actualizar_comportamiento(
            comportamiento_id=comportamiento_id,
            usuario_id=usuario_id,
            datos=datos,
            db=db,
        )

    except ComportamientoNoEditableError:
        raise HTTPException(
            status_code=403,
            detail="No puedes editar este comportamiento.",
        )

    except NombreComportamientoDuplicadoError:
        raise HTTPException(
            status_code=409,
            detail="Ya existe un comportamiento con ese nombre.",
        )

    except UsuarioEnPartidoError:
        raise HTTPException(
            status_code=409,
            detail="No puedes editar comportamientos mientras estás en un partido.",
        )

    except DatosComportamientoInvalidosError:
        raise HTTPException(
            status_code=400,
            detail="Los datos o el código del comportamiento son inválidos.",
        )

    return {
        "comportamiento_id": comportamiento.id,
        "nombre": comportamiento.nombre,
        "codigo": comportamiento.codigo,
    }

@router.post("/usuario/comportamientos/{comportamiento_id}/prueba", status_code=201)
async def crear_prueba_comportamiento_endpoint(
    comportamiento_id: int,
    usuario_id: int = Depends(obtener_id_usuario_actual),
    db: Session = Depends(get_db),
):
    try:
        prueba_id, director = iniciar_prueba_comportamiento(
            comportamiento_id, usuario_id, db,
        )
    except ComportamientoNoExisteEnPruebaError as error:
        raise HTTPException(status_code=404, detail=str(error)) from error
    except AccesoComportamientoDenegadoError as error:
        raise HTTPException(status_code=403, detail=str(error)) from error
    except ErrorDeCargaDeComportamiento as error:
        raise HTTPException(status_code=422, detail=str(error)) from error

    # guarda la prueba pendiente en el registro definido en pruebas_pendientes
    registrar(prueba_id, usuario_id, director)
    asyncio.get_running_loop().call_later(
        TIEMPO_CONEXION_SEGUNDOS, pruebas_pendientes.pop, prueba_id, None,
    )
    return {
        "prueba_id": prueba_id,
    }

import logging
from fastapi import APIRouter, Depends, HTTPException, Response, BackgroundTasks
from sqlalchemy.orm import Session
from fastapi.responses import JSONResponse


from Src.models.club import Club
from Src.models.ligas import Liga

from ..config.bd import get_db, SessionLocal
from ..config.security import obtener_id_usuario_actual
from ..schemas.liga_schemas import (
    ClubesLigaResponse,
    LigaResponse,
    CrearLigaRequest,
    UnirseLigaRequest,
    FixtureResponse,
    GenerarFixtureResponse,
    SeleccionClubRequest,
)
from ..services.liga_services import (
    DatosLigaInvalidosError,
    AccesoLigaDenegadoError,
    ContrasenaLigaIncorrectaError,
    LigaIniciadaError,
    LigaNoDisponibleError,
    LigaExistenteError,
    SeleccionInvalidaError,
    LigaNoExisteError,
    FixtureYaGeneradoError,
    FixtureNoValidoError,
    obtener_fixture,
    generar_fixture,
    crear_liga,
    unirse_liga,
    obtener_todas_las_ligas,
    obtener_ids_ligas_inscritas,
    abandonar_liga,
    cambiar_alineacion,
    obtener_clubes_de_liga,
    LigaNoEncontradaError,
    ClubNoEncontradoError,
    ClubNoPerteneceALigaError,
    CreadorNoPuedeAbandonarError,
    LigaNoAbandobaleError,
    EquiposInsuficientesError,
    EstadoLigaNoPermiteInicioError,
    CancelacionLigaNoAutorizadaError,
    EstadoLigaNoPermiteCancelacionError,
    InicioLigaNoAutorizadoError,
    iniciar_liga,
    cancelar_liga,
    generar_fixture_tras_inicio,
    obtener_clasificacion_inicial,
)

from ..ws.websocket_manager import websocket_manager

logger = logging.getLogger(__name__)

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
        "event": "nueva_liga",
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

@router.put('/Liga/{liga_id}/unirse', status_code=200)
async def unirse_liga_endpoint(liga_id: int,datos: UnirseLigaRequest,usuario_id: int = Depends(obtener_id_usuario_actual),
    db: Session = Depends(get_db)
):
    try:
        unirse_liga(datos, liga_id, usuario_id, db)
    except LigaNoExisteError as error:
        raise HTTPException(status_code=404, detail=str(error))
    except ContrasenaLigaIncorrectaError as error:
        raise HTTPException(status_code=401, detail=str(error))
    except LigaIniciadaError as error:
        raise HTTPException(status_code=400, detail=str(error))
    except AccesoLigaDenegadoError as error:
        raise HTTPException(status_code=403, detail=str(error))
    except LigaNoDisponibleError as error:
        raise HTTPException(status_code=409, detail=str(error))
    except (DatosLigaInvalidosError, SeleccionInvalidaError) as error:
        raise HTTPException(status_code=422, detail=str(error))

    await notificar_inscripcion_liga_actualizada(datos.club_id, liga_id)

    club = db.get(Club, datos.club_id)
    if club:
        await websocket_manager.broadcast_a_liga(
            liga_id,
            {
                "evento": "union",
                "nuevo_club_id": club.id,
                "nuevo_club_nombre": club.nombre_club,
                "avatar": club.avatar,
            },
        )


    return Response(status_code=200)


@router.get('/club/{club_id}/ligas', status_code=200, response_model=list[LigaResponse])
async def obtener_ligas_disponibles(
    club_id: int,
    usuario_id: int = Depends(obtener_id_usuario_actual),
    db: Session = Depends(get_db),
):
    club = db.get(Club, club_id)
    if club is None or club.id_usuario != usuario_id:
        raise HTTPException(
            status_code=403,
            detail="El club no existe o no pertenece al usuario autenticado",
        )

    ligas = obtener_todas_las_ligas(db)
    ligas_inscritas = obtener_ids_ligas_inscritas(club_id, db)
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
            "campeon_club_id": liga.campeon_club_id,
            "participa": liga.id in ligas_inscritas,
        }
        for liga in ligas
    ]

@router.post("/ligas/{liga_id}/fixture", response_model=GenerarFixtureResponse, status_code=201)
def generar_fixture_endpoint(liga_id: int,db: Session = Depends(get_db),
                             usuario_id: int = Depends(obtener_id_usuario_actual)):
    try:
        return generar_fixture(liga_id, db)

    except LigaNoExisteError as error:
        raise HTTPException(status_code=404, detail=str(error))

    except LigaIniciadaError as error:
        raise HTTPException(status_code=400, detail=str(error))

    except FixtureYaGeneradoError as error:
        raise HTTPException(status_code=409, detail=str(error))

    except FixtureNoValidoError as error:
        raise HTTPException(status_code=400, detail=str(error))

@router.get("/ligas/{liga_id}/fixture", response_model=FixtureResponse, status_code=200)
def obtener_fixture_endpoint(liga_id: int, db: Session = Depends(get_db), usuario_id: int = Depends(obtener_id_usuario_actual)):
    try:
        return obtener_fixture(liga_id, db)

    except LigaNoExisteError as error:
        raise HTTPException(status_code=404, detail=str(error))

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

    await notificar_inscripcion_liga_actualizada(club_id, liga_id)

    mensaje = {
        "evento": "club_abandono",
        "club_abandono_id": club_id,
    }

    await websocket_manager.broadcast_a_liga(liga_id, mensaje)

    return {'message': 'Abandonaste la liga exitosamente'}


async def notificar_inscripcion_liga_actualizada(club_id: int, liga_id: int) -> None:
    try:
        await websocket_manager.broadcast_a_club(
            club_id,
            {"event": "inscripcion_liga_actualizada", "liga_id": liga_id},
        )
    except Exception:
        logger.exception(
            "No se pudo notificar al club %s el cambio de inscripción en la liga %s",
            club_id,
            liga_id,
        )


@router.post("/ligas/{liga_id}/cancelar", status_code=200)
async def cancelar_liga_endpoint(
    liga_id: int,
    usuario_id: int = Depends(obtener_id_usuario_actual),
    db: Session = Depends(get_db),
):
    try:
        resultado_cancelacion = cancelar_liga(liga_id, usuario_id, db)
    except LigaNoEncontradaError as error:
        raise HTTPException(status_code=404, detail=str(error)) from error
    except CancelacionLigaNoAutorizadaError as error:
        raise HTTPException(status_code=403, detail=str(error)) from error
    except EstadoLigaNoPermiteCancelacionError as error:
        raise HTTPException(status_code=409, detail=str(error)) from error
    except DatosLigaInvalidosError as error:
        logger.exception("No se pudo cancelar la liga %s", liga_id)
        raise HTTPException(status_code=500, detail=str(error)) from error

    mensaje_liga_cancelada = {
        "event": "liga_cancelada",
        "liga_id": liga_id,
    }
    mensaje_retiro = {
        "evento": "liga.cancelada",
        "liga_id": liga_id,
        "mensaje": "La liga fue cancelada por su creador y tu club fue retirado.",
    }
    try:
        await websocket_manager.broadcast_a_liga(liga_id, mensaje_liga_cancelada)
    except Exception:
        logger.warning(
            "No se pudo notificar la cancelación de la liga %s por su canal WebSocket",
            liga_id,
            exc_info=True,
        )

    for club_id in resultado_cancelacion["clubes_inscriptos"]:
        mensajes = [mensaje_liga_cancelada]
        if club_id != resultado_cancelacion["club_creador_id"]:
            mensajes.insert(0, mensaje_retiro)
        for mensaje in mensajes:
            try:
                await websocket_manager.broadcast_a_club(club_id, mensaje)
            except Exception:
                logger.warning(
                    "No se pudo notificar la cancelación de la liga %s al club %s",
                    liga_id,
                    club_id,
                    exc_info=True,
                )

    return {
        "liga_id": liga_id,
        "estado": "CANCELADA",
    }


@router.put('/liga/{liga_id}/{club_id}/alineacion', status_code=204)
async def cambiar_alineacion_endpoint(
    liga_id: int,
    club_id: int,
    datos: SeleccionClubRequest,
    usuario_id: int = Depends(obtener_id_usuario_actual),
    db: Session = Depends(get_db),
):
    try:
        cambiar_alineacion(liga_id, club_id, datos, usuario_id, db)
    except (LigaNoEncontradaError, ClubNoEncontradoError) as error:
        raise HTTPException(status_code=404, detail=str(error))
    except ClubNoPerteneceALigaError as error:
        raise HTTPException(status_code=409, detail=str(error))
    except AccesoLigaDenegadoError as error:
        raise HTTPException(status_code=403, detail=str(error))
    except SeleccionInvalidaError as error:
        raise HTTPException(status_code=422, detail=str(error))

    return Response(status_code=204)


@router.put("/ligas/{liga_id}/iniciar", status_code=200)
async def iniciar_liga_endpoint(
    liga_id: int,
    background_tasks: BackgroundTasks,
    usuario_id: int = Depends(obtener_id_usuario_actual),
    db: Session = Depends(get_db),
):
    try:
        respuesta = iniciar_liga(
            liga_id,
            usuario_id,
            db,
        )
    except LigaNoExisteError as error:
        return JSONResponse(
            status_code=404,
            content={"error": str(error)},
        )
    except InicioLigaNoAutorizadoError as error:
        return JSONResponse(
            status_code=403,
            content={"error": str(error)},
        )
    except EstadoLigaNoPermiteInicioError as error:
        return JSONResponse(
            status_code=409,
            content={"error": str(error)},
        )
    except EquiposInsuficientesError as error:
        return JSONResponse(
            status_code=400,
            content={"error": str(error)},
        )

    # La liga ya quedó guardada como INICIADA.
    background_tasks.add_task(
        notificar_inicio_liga,
        liga_id,
    )

    # generar fixture en background tras iniciar liga
    background_tasks.add_task(
        generar_fixture_tras_inicio,
        liga_id,
    )

    return respuesta

async def notificar_inicio_liga(liga_id: int) -> None:
    try:
        with SessionLocal() as db:
            clasificacion = obtener_clasificacion_inicial(db, liga_id)
        mensaje = {
            "evento": "liga_iniciada",
            "liga_id": liga_id,
            "clasificacion": clasificacion,
        }
    except Exception:
        logger.exception(
            "No se pudo preparar la clasificación inicial de la liga %s",
            liga_id,
        )
        return

    try:
        await websocket_manager.broadcast_a_liga(
            liga_id,
            mensaje,
        )
    except Exception:
        logger.exception(
            "No se pudo notificar el inicio de la liga %s al lobby",
            liga_id,
        )

    try:
        await websocket_manager.broadcast(mensaje)
    except Exception:
        logger.exception(
            "No se pudo actualizar el listado para la liga %s",
            liga_id,
        )

@router.get("/ligas/{liga_id}/clubes", response_model=ClubesLigaResponse, status_code=200)
def obtener_clubes_de_liga_endpoint(
    liga_id: int,
    db: Session = Depends(get_db),
    usuario_id: int = Depends(obtener_id_usuario_actual),
):
    try:
        return obtener_clubes_de_liga(liga_id, db)

    except LigaNoExisteError as error:
        raise HTTPException(
            status_code=404,
            detail=str(error),
        )

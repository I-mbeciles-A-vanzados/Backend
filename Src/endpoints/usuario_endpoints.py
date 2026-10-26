from fastapi import APIRouter, Depends, HTTPException, Response
from sqlalchemy.orm import Session
from ..config.bd import get_db
from ..schemas.usuario_schemas import (
    ComportamientosResponse,
    LoginUsuario,
    RegistroUsuario,
    ActualizarComportamiento,
)

from ..services.usuario_services import (
    DatosUsuarioInvalidosError,
    UsuarioExistenteError,
    CredencialesInvalidasError,
    ComportamientoNoEditableError,
    NombreComportamientoDuplicadoError,
    UsuarioEnPartidoError,
    DatosComportamientoInvalidosError,
    actualizar_comportamiento,
    crear_usuario,
    login_usuario,
    obtener_comportamientos_disponibles,
)
from ..config.security import crear_token_de_acceso, obtener_id_usuario_actual

router = APIRouter()


@router.post('/usuario/registrar', status_code=201)
def registrar(usuario: RegistroUsuario, db: Session = Depends(get_db)):
    try:
        nuevo_usuario = crear_usuario(usuario, db)
    except DatosUsuarioInvalidosError:
        raise HTTPException(status_code=400, detail='Datos invalidos')
    except UsuarioExistenteError:
        raise HTTPException(status_code=409, detail='El mail ingresado ya existe en el sistema')

    return Response(status_code=201)

@router.post('/usuario/iniciar-sesion', status_code=200)
def login(usuario: LoginUsuario, db: Session = Depends(get_db)):
    try:
        usuario_logueado = login_usuario(usuario, db)
    except CredencialesInvalidasError:
        raise HTTPException(status_code=400, detail='Email o contraseña incorrecta.')

    token = crear_token_de_acceso(usuario_logueado.id, usuario_logueado.email)

    return {
        "token": token
    }


@router.get("/usuario/comportamientos", response_model=ComportamientosResponse, status_code=200)
def obtener_mis_comportamientos(
    usuario_id: int = Depends(obtener_id_usuario_actual),
    db: Session = Depends(get_db),
):
    comportamientos = obtener_comportamientos_disponibles(usuario_id, db)

    return {
        "comportamientos": [
            {
                "comportamiento_id": comportamiento.id,
                "nombre": comportamiento.nombre,
                "codigo": comportamiento.codigo,
            }
            for comportamiento in comportamientos
        ]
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

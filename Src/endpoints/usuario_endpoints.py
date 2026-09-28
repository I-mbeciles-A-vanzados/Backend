from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from ..config.bd import get_db
from ..schemas.usuario_schemas import RegistroUsuario, LoginUsuario

from ..services.usuario_services import (
    DatosUsuarioInvalidosError,
    UsuarioExistenteError,
    CredencialesInvalidasError,
    crear_usuario,
    login_usuario
)
from ..config.security import crear_token_de_acceso

router = APIRouter()


@router.post('/usuario/registrar', status_code=201)
def registrar(usuario: RegistroUsuario, db: Session = Depends(get_db)):
    try:
        nuevo_usuario = crear_usuario(usuario, db)
    except DatosUsuarioInvalidosError:
        raise HTTPException(status_code=400, detail='Datos invalidos')
    except UsuarioExistenteError:
        raise HTTPException(status_code=409, detail='El mail ingresado ya existe en el sistema')

    return {
        'id': nuevo_usuario.id,
        'nombre': nuevo_usuario.nombre
    }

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

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from ..config.bd import get_db
from ..schemas.usuario_schemas import RegistroUsuario

from ..services.usuario_services import (
    DatosUsuarioInvalidosError,
    UsuarioExistenteError,
    crear_usuario,
)

router = APIRouter()


@router.post('/usuario/registrarse', status_code=201)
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

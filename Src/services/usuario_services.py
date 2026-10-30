# ----- Imports del proyecto
from ..models.usuario import Usuario
from ..models.comportamiento import Comportamiento
from ..models.partido import Partido
from ..models.club import Club
from ..schemas.usuario_schemas import RegistroUsuario, LoginUsuario

# ------- Imports de librerias externas
# ----> Imports para generar y verificar hashes 
from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError

# -----> Imports para base de datos
from sqlalchemy.orm import Session


class DatosUsuarioInvalidosError(Exception):
    pass


class UsuarioExistenteError(Exception):
    pass


class CredencialesInvalidasError(Exception):
    pass


def crear_usuario(datos_usuario: RegistroUsuario, db: Session) -> Usuario:

    if not datos_usuario.nombre or not datos_usuario.contrasena or not datos_usuario.email:
        raise DatosUsuarioInvalidosError

    usuario_existente = db.query(Usuario).filter(Usuario.email == datos_usuario.email).first()
    
    if usuario_existente:
        raise UsuarioExistenteError

    ph = PasswordHasher()

    nuevo_usuario = Usuario(
        nombre=datos_usuario.nombre,
        email=datos_usuario.email,
        hash_contrasena=ph.hash(datos_usuario.contrasena),
    )

    db.add(nuevo_usuario)
    db.commit()
    db.refresh(nuevo_usuario)

    return nuevo_usuario


def login_usuario(datos_login: LoginUsuario, db: Session) -> Usuario:
    email = datos_login.email_normalizado

    if not email or not datos_login.contrasena:
        raise CredencialesInvalidasError

    usuario = db.query(Usuario).filter(Usuario.email == email).first()

    if not usuario:
        raise CredencialesInvalidasError

    ph = PasswordHasher()

    try:
        ph.verify(usuario.hash_contrasena, datos_login.contrasena)
    except VerifyMismatchError:
        raise CredencialesInvalidasError

    return usuario


def obtener_comportamientos_disponibles(usuario_id: int, db: Session) -> list[Comportamiento]:
    comportamientos_propios = (
        db.query(Comportamiento)
        .filter(Comportamiento.id_usuario == usuario_id)
        .order_by(Comportamiento.id)
        .all()
    )

    if comportamientos_propios:
        return comportamientos_propios

    return (
        db.query(Comportamiento)
        .filter(Comportamiento.id_usuario == 0)
        .order_by(Comportamiento.id)
        .all()
    )

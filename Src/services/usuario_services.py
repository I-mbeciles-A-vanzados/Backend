# ----- Imports del proyecto
from ..models.usuario import Usuario
from ..models.comportamiento import Comportamiento
from ..models.partido import Partido
from ..models.club import Club
from ..schemas.usuario_schemas import RegistroUsuario, LoginUsuario, ActualizarComportamiento
from Src.partido.cerebro.comportamiento.validar_comportamiento import (
    ValidadorComportamiento,
)
from ..partido.cerebro.comportamiento.errores_de_comportamiento import (
    ErrorValidacionComportamiento,
)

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

class ComportamientoNoEditableError(Exception):
    """El comportamiento es por defecto o pertenece a otro usuario."""


class NombreComportamientoDuplicadoError(Exception):
    """El usuario ya tiene un comportamiento con ese nombre."""


class UsuarioEnPartidoError(Exception):
    """El usuario se encuentra en un partido."""


class DatosComportamientoInvalidosError(Exception):
    """Los datos o el código del comportamiento no son válidos."""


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


def actualizar_comportamiento(
    comportamiento_id: int,
    usuario_id: int,
    datos: ActualizarComportamiento,
    db: Session,
) -> Comportamiento:
    """
    Actualiza el nombre y el código de un comportamiento propio.

    Si ocurre un error, revierte los cambios de la transacción.
    """

    try:
        # 1. Buscar el comportamiento que se quiere actualizar.
        comportamiento = (
            db.query(Comportamiento)
            .filter(Comportamiento.id == comportamiento_id)
            .with_for_update()
            .first()
        )

        # No se puede editar un comportamiento inexistente,
        # uno por defecto o uno de otro usuario.
        if (
            comportamiento is None
            or comportamiento.id_usuario == 0
            or comportamiento.id_usuario != usuario_id
        ):
            raise ComportamientoNoEditableError()

        # 2. Validar los datos básicos.
        nombre = datos.nombre.strip()
        codigo = datos.codigo

        if not nombre or not codigo.strip():
            raise DatosComportamientoInvalidosError()

        if len(nombre) > 100:
            raise DatosComportamientoInvalidosError()

        # 3. Validar que el código cumpla las reglas del proyecto.
        try:
            ValidadorComportamiento().validar_modulo(codigo)
        except ErrorValidacionComportamiento as error:
            raise DatosComportamientoInvalidosError() from error

        # 4. Comprobar que no exista otro comportamiento
        # con el mismo nombre para este usuario.
        duplicado = (
            db.query(Comportamiento)
            .filter(
                Comportamiento.id_usuario == usuario_id,
                Comportamiento.nombre == nombre,
                Comportamiento.id != comportamiento_id,
            )
            .first()
        )

        if duplicado is not None:
            raise NombreComportamientoDuplicadoError()

       # 5. Comprobar que el usuario no esté en un partido activo.
        partido_activo = (
            db.query(Partido)
            .join(
                Club,
                (Club.id == Partido.club_creador_id)
                | (Club.id == Partido.club_invitado_id),
            )
            .filter(
                Club.id_usuario == usuario_id,
                Partido.estado == "INICIADO",
            )
            .first()
        )

        if partido_activo is not None:
            raise UsuarioEnPartidoError()

        # 6. Modificar el registro existente.
        comportamiento.nombre = nombre
        comportamiento.codigo = codigo

        # 7. Persistir ambos cambios en una sola transacción.
        db.commit()
        db.refresh(comportamiento)

        return comportamiento

    except Exception:
        db.rollback()
        raise

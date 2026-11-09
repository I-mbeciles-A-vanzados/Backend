from sqlalchemy.orm import Session

from ..models.comportamiento import Comportamiento
from ..models.ligas import SeleccionLiga
from ..models.partido import Partido, SeleccionPartido
from ..models.club import Club

from ..schemas.comportamiento_schemas import CrearComportamientoRequest, ActualizarComportamiento
from ..partido.cerebro.comportamiento.validar_comportamiento import (
    ValidadorComportamiento,
)
from ..partido.cerebro.comportamiento.errores_de_comportamiento import (
    ErrorValidacionComportamiento,
)

class ComportamientoDuplicadoError(Exception):
    pass

class ComportamientoNoEditableError(Exception):
    """El comportamiento es por defecto o pertenece a otro usuario."""


class NombreComportamientoDuplicadoError(Exception):
    """El usuario ya tiene un comportamiento con ese nombre."""


class UsuarioEnPartidoError(Exception):
    """El usuario se encuentra en un partido."""


class DatosComportamientoInvalidosError(Exception):
    """Los datos o el código del comportamiento no son válidos."""


class ComportamientoInvalidoError(Exception):
    def __init__(self, errores: list[str]):
        self.errores = errores
        super().__init__(f"Comportamiento inválido: {errores}")


class ComportamientoNoExisteError(Exception):
    pass


class UsuarioEnPartidoError(Exception):
    pass

class ComportamientoNoEliminableError(Exception):
    pass

def crear_comportamiento(
    datos: CrearComportamientoRequest,
    id_usuario: int, 
    db: Session,
    ) -> Comportamiento:

    nombre_existente = (db.query(Comportamiento).filter(
        Comportamiento.id_usuario == id_usuario,
        Comportamiento.nombre == datos.nombre_comportamiento,
    )
    .first()
    )
    if nombre_existente:
        raise ComportamientoDuplicadoError(f"Ya existe un comportamiento con ese nombre '{datos.nombre_comportamiento}'")

    validador = ValidadorComportamiento()
    try:
        validador.validar_modulo(datos.codigo_python)
    except ErrorValidacionComportamiento as error:
        raise ComportamientoInvalidoError(error.errors) from error

    nuevo_comportamiento = Comportamiento(
        id_usuario=id_usuario,
        nombre=datos.nombre_comportamiento,
        codigo=datos.codigo_python,
    )
    db.add(nuevo_comportamiento)
    db.commit()
    db.refresh(nuevo_comportamiento)
    return nuevo_comportamiento

def eliminar_comportamiento(
    comportamiento_id: int,
    id_usuario: int,
    db: Session,
) -> None:

    # 1. Buscar el comportamiento.
    comportamiento = (
        db.query(Comportamiento)
        .filter(Comportamiento.id == comportamiento_id)
        .first()
    )

    if comportamiento is None:
        raise ComportamientoNoExisteError(
            "El comportamiento no existe"
        )

    # 2. Verificar que pertenezca al usuario y no sea default.
    if comportamiento.es_default or comportamiento.id_usuario != id_usuario:
        raise ComportamientoNoEliminableError(
            "El comportamiento es por default o pertenece a otro usuario"
        )

    # 3. Comprobar que el usuario no esté en un partido activo.
    partido_activo = (
        db.query(Partido)
        .join(
            Club,
            (Club.id == Partido.club_creador_id)
            | (Club.id == Partido.club_invitado_id),
        )
        .filter(
            Club.id_usuario == id_usuario,
            Partido.estado == "INICIADO",
        )
        .first()
    )

    if partido_activo is not None:
        raise UsuarioEnPartidoError(
            "No se puede eliminar un comportamiento mientras el usuario está en un partido activo"
        )

    # 4. Desasignar el comportamiento de las selecciones.
    db.query(SeleccionPartido).filter(
        SeleccionPartido.id_comportamiento == comportamiento_id
    ).update(
        {SeleccionPartido.id_comportamiento: None},
        synchronize_session=False,
    )
    db.query(SeleccionLiga).filter(
        SeleccionLiga.id_comportamiento == comportamiento_id
    ).update(
        {SeleccionLiga.id_comportamiento: None},
        synchronize_session=False,
    )

    # 5. Eliminar el comportamiento.
    db.delete(comportamiento)

    db.commit()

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
                Partido.estado.in_(["INICIADO", "JUGANDO"]),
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

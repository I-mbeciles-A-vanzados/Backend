from sqlalchemy.orm import Session

from ..models.comportamiento import Comportamiento
from ..models.partido import Partido
from ..schemas.comportamiento_schemas import CrearComportamientoRequest
from ..partido.cerebro.comportamiento.validar_comportamiento import (
    ValidadorComportamiento,
)
from ..partido.cerebro.comportamiento.errores_de_comportamiento import (
    ErrorValidacionComportamiento,
)

class ComportamientoDuplicadoError(Exception):
    pass


class ComportamientoInvalidoError(Exception):
    def __init__(self, errores: list[str]):
        self.errores = errores
        super().__init__(f"Comportamiento inválido: {errores}")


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

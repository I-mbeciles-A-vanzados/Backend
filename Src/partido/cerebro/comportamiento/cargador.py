from dataclasses import dataclass, field
from typing import Callable, Mapping

from sqlalchemy.exc import SQLAlchemyError

from Src.config.bd import SessionLocal
from Src.models.comportamiento import Comportamiento

from ..contexto_ejecucion import (
    ContextoDeEjecucion,
    Intencion,
    activar_contexto,
    desactivar_contexto,
)

from .errores_de_comportamiento import (
    ErrorDeCargaDeComportamiento,
    ErrorDeEjecucionDeComportamiento,
)


NOMBRE_FUNCION_ENTRADA = "comportamiento"


@dataclass(frozen=True)
class ComportamientoCargado:
    id_comportamiento: int
    nombre: str
    _funcion: Callable[[], None] = field(
        repr=False,
        compare=False,
    )

    def ejecutar(self, contexto: ContextoDeEjecucion) -> Intencion:
        token = activar_contexto(contexto)

        try:
            try:
                self._funcion()
            except Exception as error:
                raise ErrorDeEjecucionDeComportamiento(
                    self.id_comportamiento,
                    self.nombre,
                    error,
                ) from error
        finally:
            desactivar_contexto(token)

        return contexto.intencion_final()


def cargar_comportamiento(
    id_comportamiento: int,
    primitivas: Mapping[str, Callable],
) -> ComportamientoCargado:
    """
    Busca un comportamiento en la base de datos, carga su código
    y devuelve un objeto ComportamientoCargado listo para ejecutarse.

    Args:
        id_comportamiento: ID del comportamiento que se desea cargar.
        primitivas: Funciones disponibles para el código del comportamiento.

    Raises:
        ErrorDeCargaDeComportamiento: Si no existe el comportamiento,
        falla la consulta, el código no puede cargarse o falta
        la función de entrada.
    """

    nombre = f"Comportamiento {id_comportamiento}"

    # 1. Buscar el comportamiento en la base de datos.
    try:
        with SessionLocal() as db:
            comportamiento = db.get(Comportamiento, id_comportamiento)

            if comportamiento is None:
                raise ErrorDeCargaDeComportamiento(
                    id_comportamiento,
                    nombre,
                    "no existe un comportamiento con ese ID",
                )

            # Guardamos los datos antes de cerrar la sesión.
            nombre = comportamiento.nombre
            codigo = comportamiento.codigo

    except ErrorDeCargaDeComportamiento:
        raise
    except SQLAlchemyError as error:
        raise ErrorDeCargaDeComportamiento(
            id_comportamiento,
            nombre,
            f"error al consultar la base de datos: {error!r}",
        ) from error

    # 2. Preparar el entorno de ejecución del código Python.
    espacio = {
        "__builtins__": {},
        **primitivas,
    }

    # 3. Cargar el código del comportamiento.
    try:
        exec(codigo, espacio)
    except Exception as error:
        raise ErrorDeCargaDeComportamiento(
            id_comportamiento,
            nombre,
            f"el código no se pudo cargar: {error!r}",
        ) from error

    # 4. Verificar que exista la función de entrada.
    funcion = espacio.get(NOMBRE_FUNCION_ENTRADA)

    if not callable(funcion):
        raise ErrorDeCargaDeComportamiento(
            id_comportamiento,
            nombre,
            f"no define una función llamada '{NOMBRE_FUNCION_ENTRADA}'",
        )

    # 5. Devolver el comportamiento cargado.
    return ComportamientoCargado(
        id_comportamiento=id_comportamiento,
        nombre=nombre,
        _funcion=funcion,
    )

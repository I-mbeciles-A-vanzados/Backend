from dataclasses import dataclass, field
from typing import Callable, Mapping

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
    texto: str,
    id_comportamiento: int,
    nombre: str,
    primitivas: Mapping[str, Callable],
) -> ComportamientoCargado:

    espacio = {
        "__builtins__": {},
        **primitivas,
    }

    try:
        exec(texto, espacio)
    except Exception as error:
        raise ErrorDeCargaDeComportamiento(
            id_comportamiento,
            nombre,
            f"el texto no se pudo cargar: {error!r}",
        ) from error

    funcion = espacio.get(NOMBRE_FUNCION_ENTRADA)

    if not callable(funcion):
        raise ErrorDeCargaDeComportamiento(
            id_comportamiento,
            nombre,
            f"no define una función llamada '{NOMBRE_FUNCION_ENTRADA}'",
        )

    return ComportamientoCargado(
        id_comportamiento,
        nombre,
        funcion,
    )
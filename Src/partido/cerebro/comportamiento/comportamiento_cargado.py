from __future__ import annotations

from dataclasses import dataclass, field
from typing import Callable

from ..contexto_ejecucion import (
    ContextoDeEjecucion,
    Intencion,
    activar_contexto,
    desactivar_contexto,
)
from .errores_de_comportamiento import ErrorDeEjecucionDeComportamiento


@dataclass(frozen=True) # inmutabilidad
class ComportamientoCargado: # comportamiento listo para ejecutarse
    id_comportamiento: int
    nombre: str
    _funcion: Callable[[], None] = field(repr=False, compare=False)

    def ejecutar(self, contexto: ContextoDeEjecucion) -> Intencion:
        self._funcion.__globals__.update(contexto.constantes)

        token = activar_contexto(contexto)
        try:
            self._funcion()
        except Exception as error:
            raise ErrorDeEjecucionDeComportamiento(
                self.id_comportamiento, self.nombre, error
            ) from error
        finally:
            desactivar_contexto(token)

        return contexto.intencion_final()

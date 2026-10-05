"""
errores_de_comportamiento.py  (PROVISORIO)

Tipos de error que pueden venir de un comportamiento.
Incluye los errores de validación (Violacion y ErrorDeValidacionDeComportamiento).
"""
from dataclasses import dataclass
from typing import Iterable, Optional, Tuple


class ErrorDeComportamiento(Exception):
    """Base de todos los errores que pueden venir de un comportamiento."""


class ErrorDeCargaDeComportamiento(ErrorDeComportamiento):
    """El texto no pudo convertirse en un comportamiento ejecutable."""

    def __init__(self, id_comportamiento: int, nombre: str, motivo: str):
        self.id_comportamiento = id_comportamiento
        self.nombre = nombre
        self.motivo = motivo
        super().__init__(
            f"No se pudo cargar el comportamiento '{nombre}' "
            f"(id={id_comportamiento}): {motivo}"
        )


class ErrorDeEjecucionDeComportamiento(ErrorDeComportamiento):
    """El código del usuario falló mientras se ejecutaba."""

    def __init__(self, id_comportamiento: int, nombre: str, causa: Exception):
        self.id_comportamiento = id_comportamiento
        self.nombre = nombre
        self.causa = causa
        super().__init__(
            f"El comportamiento '{nombre}' (id={id_comportamiento}) "
            f"falló al ejecutarse: {causa!r}"
        )


# --- Validación ------------------------------------------------------------
@dataclass(frozen=True)
class Violacion:
    """Un problema concreto encontrado en el texto: qué regla, dónde y qué pasó."""

    regla: str                 # "R1" .. "R8"
    linea: Optional[int]       # None si el problema no tiene una línea concreta
    mensaje: str

    def __str__(self) -> str:
        donde = f"línea {self.linea}: " if self.linea else ""
        return f"[{self.regla}] {donde}{self.mensaje}"


class ErrorDeValidacionDeComportamiento(ErrorDeComportamiento):
    """El texto incumple una o más reglas de forma. Lleva TODAS las violaciones."""

    def __init__(self, violaciones: Iterable[Violacion]):
        self.violaciones: Tuple[Violacion, ...] = tuple(violaciones)
        super().__init__(
            "El comportamiento no es válido:\n"
            + "\n".join(f"  - {v}" for v in self.violaciones)
        )

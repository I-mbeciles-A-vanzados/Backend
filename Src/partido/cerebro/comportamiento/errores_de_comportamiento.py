"""
errores_de_comportamiento.py  (PROVISORIO)

Tipos de error que pueden venir de un comportamiento.
Incluye los errores de validación de forma y del validador estático.
"""
from typing import Iterable, List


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
class ErrorValidacionComportamiento(ErrorDeComportamiento):
    """Errores textuales producidos por el validador estático de AST."""

    def __init__(self, errors: Iterable[str]) -> None:
        self.errors: List[str] = list(errors)
        pretty = "\n".join(f" • {error}" for error in self.errors)
        super().__init__(f"Comportamiento no válido:\n{pretty}")

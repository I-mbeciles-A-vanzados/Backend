from __future__ import annotations

from contextvars import ContextVar, Token
from dataclasses import dataclass
from typing import Mapping, Optional


@dataclass(frozen=True)
class Intencion:
    tipo: str                       # "quieto", "mover" o "patear"
    detalle: Optional[str] = None   # la dirección: "adelante", "atrás", "arriba", "abajo"
    porcentaje: int = 100           # mover: % de la speed; patear: % de la fuerza basado en los atributo del jugador


INTENCION_POR_DEFECTO = Intencion("quieto")


class ContextoDeEjecucion:
    def __init__(self, percepcion: Mapping, constantes: Mapping):
        self.percepcion = percepcion      # vista de solo lectura
        self.constantes = constantes      # valores propios del equipo (inmutables)
        self._intencion = INTENCION_POR_DEFECTO

    def registrar(self, intencion: Intencion) -> None:
        if not isinstance(intencion, Intencion):
            raise TypeError(f"se esperaba una Intencion, no {intencion!r}")
        self._intencion = intencion

    def intencion_final(self) -> Intencion:
        return self._intencion


# El "casillero": guarda el contexto del jugador que se está ejecutando ahora.
_contexto_activo: ContextVar[Optional[ContextoDeEjecucion]] = ContextVar(
    "contexto_activo", default=None
)


def activar_contexto(contexto: ContextoDeEjecucion) -> Token:
    return _contexto_activo.set(contexto)


def desactivar_contexto(token: Token) -> None:
    _contexto_activo.reset(token)


def contexto_actual() -> ContextoDeEjecucion:
    contexto = _contexto_activo.get()
    if contexto is None:
        raise RuntimeError("Una primitiva se usó fuera de la ejecución de un comportamiento")
    return contexto

"""
ejecutar_comportamiento.py

Entorno de ejecución de comportamientos de jugadores:
- Intencion: acción que el jugador decide realizar en el tick.
- ContextoDeEjecucion: memoria volátil asignada a un jugador para un tick.
- ComportamientoCargado: función compilada lista para ejecutarse dentro de un contexto aislado.
"""
from __future__ import annotations

import types
from contextvars import ContextVar, Token
from dataclasses import dataclass, field
from typing import Callable, Mapping, Optional

from .errores_de_comportamiento import ErrorDeEjecucionDeComportamiento


# --- Intención de acción del jugador ---------------------------------------
@dataclass(frozen=True)
class Intencion:
    tipo: str                       # "quieto", "mover" o "patear"
    detalle: Optional[str] = None   # la dirección: "adelante", "atrás", "arriba", "abajo"
    porcentaje: int = 100           # mover: % de la speed; patear: % de la fuerza


INTENCION_POR_DEFECTO = Intencion("quieto")


# --- Contexto de ejecución en el tick --------------------------------------
class ContextoDeEjecucion:
    """Paquete 'quién y cuándo': lo arma el CerebroDelJugador por jugador y por tick."""

    def __init__(self, percepcion: Mapping, constantes: Mapping):
        self.percepcion = percepcion      # vista de solo lectura del mundo
        self.constantes = constantes      # valores propios del equipo (inmutables)
        self._intencion = INTENCION_POR_DEFECTO

    def registrar(self, intencion: Intencion) -> None:
        self._intencion = intencion       # gana la última acción llamada

    def intencion_final(self) -> Intencion:
        return self._intencion


# El "casillero" de hilo/contexto: guarda el contexto del jugador que se está ejecutando ahora.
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


# --- Comportamiento compilado y ejecutable ----------------------------------
@dataclass(frozen=True)
class ComportamientoCargado:
    """
    Un comportamiento ya validado y cargado, listo para ejecutarse.

    - Representa a un COMPORTAMIENTO, no a un jugador: lo pueden compartir varios jugadores.
    - Es inmutable (frozen) y no guarda datos de jugadores ni de ticks.
    - Su única operación pública es ejecutar(contexto).
    """

    id_comportamiento: int
    nombre: str
    _funcion: Callable[[], None] = field(repr=False, compare=False)

    def ejecutar(self, contexto: ContextoDeEjecucion) -> Intencion:
        """
        PRE:  contexto es nuevo (sin intención registrada) para un jugador y un tick.
        POST: devuelve la última intención registrada, o INTENCION_POR_DEFECTO si
              el comportamiento no llamó a ninguna acción.
              El contexto deja de estar activo al terminar, haya habido error o no.
        Lanza ErrorDeEjecucionDeComportamiento si el código del usuario falla.
        """
        # Aislamiento seguro: ejecutamos con una copia de globals que incluye las
        # constantes del equipo sin contaminar la función original compartida.
        globals_aislados = {**self._funcion.__globals__, **contexto.constantes}
        funcion_aislada = types.FunctionType(
            self._funcion.__code__,
            globals_aislados,
            self._funcion.__name__,
            self._funcion.__defaults__,
            self._funcion.__closure__,
        )

        token = activar_contexto(contexto)
        try:
            funcion_aislada()
        except Exception as error:
            raise ErrorDeEjecucionDeComportamiento(
                self.id_comportamiento, self.nombre, error
            ) from error
        finally:
            desactivar_contexto(token)

        return contexto.intencion_final()

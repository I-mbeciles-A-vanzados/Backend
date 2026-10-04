"""
protocolos.py

Contratos formales (Protocolos de tipado estructural) para desacoplar
el DirectorDelPartido de las implementaciones concretas de sus colaboradores.
"""
from typing import List, Mapping, Protocol, runtime_checkable

from .modelos.estado_partido import EstadoPartido


@runtime_checkable
class IRelator(Protocol):
    """Contrato para relatores o transmisores de eventos del partido."""

    def publicar(self, estado: EstadoPartido) -> None:
        """Publica o registra una foto del estado en el tick actual."""
        ...


@runtime_checkable
class IMotorDeJuego(Protocol):
    """Contrato para el motor que resuelve la física y reglas del juego."""

    def resolver(self, estado: EstadoPartido, intenciones: Mapping[int, object]) -> List[object]:
        """
        Aplica las intenciones de los jugadores al estado del partido y resuelve la física.
        Devuelve la lista de eventos ocurridos en el tick (p. ej. goles).
        """
        ...


@runtime_checkable
class ICerebro(Protocol):
    """Contrato para el sistema de decisión e inteligencia de los jugadores."""

    def decidir(self, id_jugador: int, percepcion: Mapping, constantes: Mapping) -> object:
        """Determina la intención de acción de un jugador para el tick actual."""
        ...

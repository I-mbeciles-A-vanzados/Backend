from typing import List, Mapping

from .comportamiento.comportamiento_cargado import ComportamientoCargado
from .contexto_ejecucion import (
    ContextoDeEjecucion,
    Intencion,
    INTENCION_POR_DEFECTO,
)
from .comportamiento.errores_de_comportamiento import ErrorDeEjecucionDeComportamiento

# Devuelve una intención para un jugador y un tick.
class CerebroLocal:

    def __init__(self, asignaciones: Mapping[int, ComportamientoCargado]):
        self._asignaciones = asignaciones
        self.incidentes: List[ErrorDeEjecucionDeComportamiento] = []

    def decidir(self, id_jugador: int, percepcion: Mapping, constantes: Mapping) -> Intencion:
        comportamiento = self._asignaciones.get(id_jugador) # busca el comportamiento asignado al jugador
        if comportamiento is None:
            raise ValueError(f"El jugador {id_jugador} no tiene comportamiento asignado")

        contexto = ContextoDeEjecucion(percepcion, constantes) # contexto nuevo para este jugador y tick
        try:
            return comportamiento.ejecutar(contexto) # ejecuta el comportamiento
        except ErrorDeEjecucionDeComportamiento as error:
            self.incidentes.append(error)
            return INTENCION_POR_DEFECTO
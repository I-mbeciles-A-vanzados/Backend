from Src.partido.cerebro.contexto_ejecucion import (
    ContextoDeEjecucion,
    INTENCION_POR_DEFECTO,
)

from ..modelos.jugador_en_partido import JugadorEnPartido

from .comportamiento.errores_de_comportamiento import (
    ErrorDeEjecucionDeComportamiento,
)


class CerebroLocal:

    def __init__(self):
        self.incidentes = []

    def decidir(
        self,
        jugador: JugadorEnPartido,
        percepcion: dict,
        constantes: dict,
    ):

        try:
            comportamiento = jugador.comportamiento_cargado

            contexto = ContextoDeEjecucion(
                percepcion,
                constantes,
            )

            return comportamiento.ejecutar(contexto)

        except ErrorDeEjecucionDeComportamiento as error:

            self.incidentes.append({
                "id_jugador": jugador.id_jugador,
                "id_comportamiento": jugador.id_comportamiento,
                "error": str(error),
            })

            return INTENCION_POR_DEFECTO

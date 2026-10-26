from Src.partido.cerebro.contexto_ejecucion import (
    ContextoDeEjecucion,
    INTENCION_POR_DEFECTO,
)

from .comportamiento.primitivas import PRIMITIVAS

from .comportamiento.cargador import (
    ComportamientoCargado,
    cargar_comportamiento,
)

from .comportamiento.errores_de_comportamiento import (
    ErrorDeCargaDeComportamiento,
    ErrorDeEjecucionDeComportamiento,
)


class CerebroLocal:

    def __init__(self):
        self._cache: dict[int, ComportamientoCargado] = {}
        self.incidentes = []

    def _obtener_comportamiento(
        self,
        id_comportamiento: int,
    ) -> ComportamientoCargado:

        # Si ya está cargado, reutilizamos la función.
        if id_comportamiento in self._cache:
            return self._cache[id_comportamiento]

        # El cargador consulta la BD y obtiene el nombre y el código.
        cargado = cargar_comportamiento(
            id_comportamiento,
            PRIMITIVAS,
        )

        # Guardamos únicamente los comportamientos cargados correctamente.
        self._cache[id_comportamiento] = cargado

        return cargado

    def decidir(
        self,
        id_jugador: int,
        id_comportamiento: int,
        percepcion: dict,
        constantes: dict,
    ):

        try:
            comportamiento = self._obtener_comportamiento(
                id_comportamiento
            )

            contexto = ContextoDeEjecucion(
                percepcion,
                constantes,
            )

            return comportamiento.ejecutar(contexto)

        except (
            ErrorDeCargaDeComportamiento,
            ErrorDeEjecucionDeComportamiento,
        ) as error:

            self.incidentes.append({
                "id_jugador": id_jugador,
                "id_comportamiento": id_comportamiento,
                "error": str(error),
            })

            return INTENCION_POR_DEFECTO

from Src.config.bd import SessionLocal
from Src.models.comportamiento import Comportamiento

from .contexto_ejecucion import (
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

    def _obtener_comportamiento(self, id_comportamiento: int) -> ComportamientoCargado | None:

        # Si ya está cargado, reutilizamos la función.
        if id_comportamiento in self._cache:
            return self._cache[id_comportamiento]

        # Si no está en caché, lo buscamos en la BD.
        with SessionLocal() as db:
            registro = db.get(Comportamiento, id_comportamiento)

            if registro is None:
                return None

            cargado = cargar_comportamiento(
                registro.codigo,
                registro.id,
                registro.nombre,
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

            if comportamiento is None:
                raise LookupError(
                    f"No existe el comportamiento {id_comportamiento}"
                )

            contexto = ContextoDeEjecucion(
                percepcion,
                constantes,
            )

            return comportamiento.ejecutar(contexto)

        except (
            LookupError,
            ErrorDeCargaDeComportamiento,
            ErrorDeEjecucionDeComportamiento,
        ) as error:

            self.incidentes.append({
                "id_jugador": id_jugador,
                "id_comportamiento": id_comportamiento,
                "error": str(error),
            })

            return INTENCION_POR_DEFECTO
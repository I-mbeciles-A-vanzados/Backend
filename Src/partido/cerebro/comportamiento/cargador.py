from typing import Callable, Mapping

from .comportamiento_cargado import ComportamientoCargado
from .errores_de_comportamiento import ErrorDeCargaDeComportamiento

NOMBRE_FUNCION_ENTRADA = "comportamiento"


def cargar_comportamiento(texto: str, id_comportamiento: int, nombre: str, primitivas: Mapping[str, Callable]) -> ComportamientoCargado:
    # los únicos nombres que el código del usuario podrá ver.
    espacio = {"__builtins__": {}, **primitivas} # sandbox porque no queremos que el bot haga cositas ilegales

    try:
        exec(texto, espacio)     # solo define la función, no ejecuta nati
    except Exception as error:
        raise ErrorDeCargaDeComportamiento(
            id_comportamiento, nombre, f"el texto no se pudo cargar: {error!r}"
        ) from error

    funcion = espacio.get(NOMBRE_FUNCION_ENTRADA)
    if not callable(funcion):
        raise ErrorDeCargaDeComportamiento(
            id_comportamiento,
            nombre,
            f"no define una función llamada '{NOMBRE_FUNCION_ENTRADA}'",
        )

    return ComportamientoCargado(id_comportamiento, nombre, funcion)
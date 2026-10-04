"""
cargador.py  (REAL — lado "cargar")

Convierte el TEXTO de un comportamiento en un ComportamientoCargado.

OJO: todavía NO valida el texto. La validación (reglas R1..R8) será otra pieza,
ValidadorDeForma, que se ejecutará antes que esta función.
"""
from typing import Callable, Mapping

from .ejecutar_comportamiento import ComportamientoCargado
from .errores_de_comportamiento import ErrorDeCargaDeComportamiento

NOMBRE_FUNCION_ENTRADA = "comportamiento"


def cargar_comportamiento(
    texto: str,
    id_comportamiento: int,
    nombre: str,
    primitivas: Mapping[str, Callable],
) -> ComportamientoCargado:
    """
    PRE:  texto es una cadena; primitivas es el catálogo correcto (nombre -> función).
    POST: devuelve un ComportamientoCargado si el texto define una función llamada
          'comportamiento' y su carga termina sin error.
          Si no, lanza ErrorDeCargaDeComportamiento.
    """
    # La "pizarra": los únicos nombres que el código del usuario podrá ver.
    espacio = {"__builtins__": {}, **primitivas}

    try:
        exec(texto, espacio)     # solo DEFINE la función; no ejecuta su cuerpo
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

"""Guarda temporalmente simulaciones preparadas que todavia no comenzaron"""
from dataclasses import dataclass
from time import monotonic

from .direccion.director_del_partido import DirectorDelPartido

TIEMPO_CONEXION_SEGUNDOS = 60


@dataclass
class PruebaPendiente:
    usuario_id: int
    director: DirectorDelPartido
    vence: float


pruebas_pendientes: dict[int, PruebaPendiente] = {}

# elimina entradas vencidas y guarda una prueba nueva, disponible durante 60 seg
def registrar(prueba_id: int, usuario_id: int, director: DirectorDelPartido) -> None:
    ahora = monotonic()
    for identificador, prueba in list(pruebas_pendientes.items()):
        if prueba.vence <= ahora:
            pruebas_pendientes.pop(identificador, None)
    pruebas_pendientes[prueba_id] = PruebaPendiente(
        usuario_id, director, ahora + TIEMPO_CONEXION_SEGUNDOS,
    )

# comprueba que exista, no haya vencido y pertenezca al usuario. 
# Si todo está bien, la retira del diccionario 
# y devuelve el director, permitiendo iniciarla una sola vez.
def reclamar(prueba_id: int, usuario_id: int) -> DirectorDelPartido | None:
    prueba = pruebas_pendientes.get(prueba_id)
    if prueba is None:
        return None
    if prueba.vence <= monotonic():
        pruebas_pendientes.pop(prueba_id, None)
        return None
    if prueba.usuario_id != usuario_id:
        return None
    return pruebas_pendientes.pop(prueba_id).director # retira la prueba del registro pendiente y entrega el director al ws
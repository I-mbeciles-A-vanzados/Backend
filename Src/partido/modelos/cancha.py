
from typing import NamedTuple

# Rectángulo con el origen (0, 0) arriba a la izquierda.
#   x crece hacia la derecha  ("adelante")
#   y crece hacia abajo       ("abajo"); "arriba" es y decreciente
LARGO_CANCHA = 100   # eje x
ANCHO_CANCHA = 50    # eje y

LARGO_ARCOS = 3 # si el arco tiene longitud de 6 unidades entonces aca va 3, es la distancia desde el centro
ANCHO_PAREDES = 2

class Posicion(NamedTuple):

    x: int
    y: int

    def esta_en_cancha(self) -> bool:
        return 0 <= self.x <= LARGO_CANCHA and 0 <= self.y <= ANCHO_CANCHA


class Cancha:

    arco_izquierdo = Posicion(0, ANCHO_CANCHA // 2)
    arco_derecho = Posicion(LARGO_CANCHA, ANCHO_CANCHA // 2)
    mediocampo = Posicion(LARGO_CANCHA // 2, ANCHO_CANCHA // 2)


def validar_posicion(valor) -> Posicion:

    try:
        posicion = Posicion(*valor)
    except TypeError:
        raise ValueError(f"una posición debe ser un par (x, y), no {valor!r}") from None
    if not all(type(coordenada) is int for coordenada in posicion):
        raise ValueError(f"las coordenadas deben ser enteros: {posicion!r}")
    if not posicion.esta_en_cancha():
        raise ValueError(
            f"la posición {tuple(posicion)} está fuera de la cancha "
            f"({LARGO_CANCHA} x {ANCHO_CANCHA})"
        )
    return posicion



from typing import Iterable, Optional, Tuple

from .jugador_en_partido import JugadorEnPartido
from .cancha import Posicion, validar_posicion

CANTIDAD_TITULARES = 3
CANTIDAD_SUPLENTES = 3

class EquipoEnPartido:

    def __init__(
        self,
        id_club: int,
        jugadores: Iterable[JugadorEnPartido],
        arco_propio,
        arco_contrincante,
        nombre_club: str,
        avatar: str,
    ):

        jugadores = tuple(jugadores)

        for jugador in jugadores:
            if not isinstance(jugador, JugadorEnPartido):
                raise TypeError(f"se esperaba un JugadorEnPartido, no {jugador!r}")

        cantidad_titulares = sum(1 for jugador in jugadores if jugador.es_titular)
        cantidad_suplentes = len(jugadores) - cantidad_titulares
        if (cantidad_titulares, cantidad_suplentes) != (CANTIDAD_TITULARES, CANTIDAD_SUPLENTES):
            raise ValueError(
                f"el equipo {id_club} necesita {CANTIDAD_TITULARES} titulares y "
                f"{CANTIDAD_SUPLENTES} suplentes, pero recibió {cantidad_titulares} "
                f"titulares y {cantidad_suplentes} suplentes"
            )

        ids = [jugador.id_jugador for jugador in jugadores]
        if len(set(ids)) != len(ids):
            raise ValueError(f"el equipo {id_club} tiene jugadores repetidos: {ids}")

        arco_propio = validar_posicion(arco_propio)
        arco_contrincante = validar_posicion(arco_contrincante)
        if arco_propio == arco_contrincante:
            raise ValueError("el arco propio y el arco contrincante deben ser distintos")

        self._id_club = id_club
        self._nombre_club = nombre_club
        self._avatar = avatar
        self._jugadores = jugadores
        self._goles = 0
        self._arco_propio = arco_propio
        self._arco_contrincante = arco_contrincante

    @property
    def id_club(self) -> int:
        return self._id_club

    @property
    def nombre_club(self) -> str:
        return self._nombre_club

    @property
    def avatar(self) -> str:
        return self._avatar

    @property
    def goles(self) -> int:
        return self._goles

    @property
    def jugadores(self) -> Tuple[JugadorEnPartido, ...]:
        return self._jugadores

    @property
    def titulares(self) -> Tuple[JugadorEnPartido, ...]:
        return tuple(jugador for jugador in self._jugadores if jugador.es_titular)

    @property
    def suplentes(self) -> Tuple[JugadorEnPartido, ...]:
        return tuple(jugador for jugador in self._jugadores if not jugador.es_titular)

    @property
    def arco_propio(self) -> Posicion:
        return self._arco_propio

    @property
    def arco_contrincante(self) -> Posicion:
        return self._arco_contrincante

    def tiene_jugador(self, id_jugador: int) -> bool:
        return any(jugador.id_jugador == id_jugador for jugador in self._jugadores)

    def jugador(self, id_jugador: int) -> JugadorEnPartido:

        for jugador in self._jugadores:
            if jugador.id_jugador == id_jugador:
                return jugador
        raise ValueError(f"el jugador {id_jugador} no pertenece al equipo {self._id_club}")

    def sumar_gol(self) -> None:
        self._goles += 1

    def __repr__(self) -> str:
        return f"EquipoEnPartido(club={self._id_club}, goles={self._goles}, jugadores={len(self._jugadores)})"

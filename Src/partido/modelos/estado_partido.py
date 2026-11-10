from typing import Mapping, Tuple

from .equipo_en_partido import EquipoEnPartido
from .jugador_en_partido import JugadorEnPartido
from .cancha import Posicion, validar_posicion


class EstadoPartido:

    def __init__(
        self,
        equipo_1: EquipoEnPartido,
        equipo_2: EquipoEnPartido,
        posicion_pelota,
        partido_id: int,
    ):

        for equipo in (equipo_1, equipo_2):
            if not isinstance(equipo, EquipoEnPartido):
                raise TypeError(f"se esperaba un EquipoEnPartido, no {equipo!r}")
        if equipo_1.id_club == equipo_2.id_club:
            raise ValueError(f"los dos equipos son del mismo club ({equipo_1.id_club})")

        ids_1 = {jugador.id_jugador for jugador in equipo_1.jugadores}
        ids_2 = {jugador.id_jugador for jugador in equipo_2.jugadores}
        if ids_1 & ids_2:
            raise ValueError(f"jugadores presentes en los dos equipos: {sorted(ids_1 & ids_2)}")
        if partido_id is None:
            raise ValueError("partido_id es obligatorio")

        pelota = validar_posicion(posicion_pelota)

        self._partido_id = partido_id
        self._equipos = (equipo_1, equipo_2)
        self._posicion_pelota = pelota
        self._movimiento_pelota = (0, 0, 0)
        self._tick_actual = 0

    @property
    def partido_id(self) -> int:
        return self._partido_id

    @property
    def posicion_pelota(self) -> Posicion:
        return self._posicion_pelota

    @property
    def movimiento_pelota(self) -> Tuple[int, int, int]:
        return self._movimiento_pelota

    @property
    def tick_actual(self) -> int:
        return self._tick_actual

    @property
    def equipos(self) -> Tuple[EquipoEnPartido, EquipoEnPartido]:
        return self._equipos

    def equipo(self, id_club: int) -> EquipoEnPartido:

        for equipo in self._equipos:
            if equipo.id_club == id_club:
                return equipo
        raise ValueError(f"el club {id_club} no juega este partido")

    def rival_de(self, id_club: int) -> EquipoEnPartido:

        propio = self.equipo(id_club)
        return self._equipos[1] if propio is self._equipos[0] else self._equipos[0]

    def equipo_de(self, id_jugador: int) -> EquipoEnPartido:

        for equipo in self._equipos:
            if equipo.tiene_jugador(id_jugador):
                return equipo
        raise ValueError(f"el jugador {id_jugador} no juega este partido")

    def jugador(self, id_jugador: int) -> JugadorEnPartido:
        """POST: el JugadorEnPartido con ese id. Si no juega, lanza ValueError."""
        return self.equipo_de(id_jugador).jugador(id_jugador)

    def titulares_de(self, id_club: int) -> Tuple[JugadorEnPartido, ...]:
        return self.equipo(id_club).titulares

    def goles_de(self, id_club: int) -> int:
        return self.equipo(id_club).goles


    def mover_pelota(self, nueva_posicion) -> None:

        self._posicion_pelota = validar_posicion(nueva_posicion)

    def fijar_movimiento_pelota(self, dx: int, dy: int, pasos: int) -> None:
        if any(type(valor) is not int for valor in (dx, dy, pasos)) or pasos < 0:
            raise ValueError(
                "el movimiento de la pelota debe contener enteros y pasos no negativos"
            )
        self._movimiento_pelota = (dx, dy, pasos)

    def mover_jugador(self, id_jugador: int, nueva_posicion) -> None:

        self.jugador(id_jugador).mover_a(nueva_posicion)

    def sumar_gol(self, id_club: int) -> None:

        self.equipo(id_club).sumar_gol()

    def avanzar_tick(self) -> None:

        self._tick_actual += 1

    def reposicionar(self, posicion_pelota, posiciones_jugadores: Mapping[int, object]) -> None:

        pelota = validar_posicion(posicion_pelota)
        destinos = []
        for id_jugador, posicion in posiciones_jugadores.items():
            destinos.append((self.jugador(id_jugador), validar_posicion(posicion)))

        self._posicion_pelota = pelota
        for jugador, posicion in destinos:
            jugador.mover_a(posicion)

    def __repr__(self) -> str:
        e1, e2 = self._equipos
        return (
            f"EstadoPartido(tick={self._tick_actual}, "
            f"pelota={tuple(self._posicion_pelota)}, "
            f"club {e1.id_club}: {e1.goles} - club {e2.id_club}: {e2.goles})"
        )
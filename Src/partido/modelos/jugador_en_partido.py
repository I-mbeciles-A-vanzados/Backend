from dataclasses import dataclass
from typing import Optional

from ..cerebro.comportamiento.cargador import ComportamientoCargado
from .cancha import Posicion, validar_posicion


def ticks_recuperacion_pateo(agility: int) -> int:
    return 10 - ((agility - 20) * 9 // 80)


@dataclass(frozen=True)
class Pacss:

    power: int
    agility: int
    control: int
    speed: int
    strength: int

class JugadorEnPartido:

    def __init__(
        self,
        id_jugador: int,
        pacss: Pacss,
        posicion_inicial,
        es_titular: bool,
        id_comportamiento: Optional[int] = None,
        comportamiento_cargado: Optional[ComportamientoCargado] = None,
        dorsal: Optional[int] = None,
        nombre_jugador: Optional[str] = None,
        seleccion_partido_id: int | None = None,
    ):

        if es_titular and (
            id_comportamiento is None or comportamiento_cargado is None
        ):
            raise ValueError(
                f"el titular {id_jugador} necesita un comportamiento asignado"
            )
        if not es_titular and (
            id_comportamiento is not None or comportamiento_cargado is not None
        ):
            raise ValueError(
                f"el suplente {id_jugador} no puede tener comportamiento asignado"
            )

        self._id_jugador = id_jugador
        self._dorsal = dorsal
        self._nombre_jugador = nombre_jugador
        self._pacss = pacss
        self._posicion_tick = validar_posicion(posicion_inicial)
        self._es_titular = es_titular
        self._id_comportamiento = id_comportamiento
        self._comportamiento_cargado = comportamiento_cargado
        self._esperando_cambio = False
        self._tick_disponible_para_patear = 0
        self._seleccion_partido_id = seleccion_partido_id


    @property
    def id_jugador(self) -> int:
        return self._id_jugador

    @property
    def dorsal(self) -> Optional[int]:
        return self._dorsal

    @property
    def nombre_jugador(self) -> Optional[str]:
        return self._nombre_jugador

    @property
    def pacss(self) -> Pacss:
        return self._pacss

    @property
    def posicion_tick(self) -> Posicion:
        return self._posicion_tick

    @property
    def es_titular(self) -> bool:
        return self._es_titular

    @es_titular.setter
    def es_titular(self, valor: bool) -> None:
        self._es_titular = valor

    @property
    def id_comportamiento(self) -> Optional[int]:
        return self._id_comportamiento

    @property
    def comportamiento_cargado(self) -> Optional[ComportamientoCargado]:
        return self._comportamiento_cargado

    @property
    def esperando_cambio(self) -> bool:
        return self._esperando_cambio

    @property
    def seleccion_partido_id(self) -> int | None:
        return self._seleccion_partido_id

    def cambiar_comportamiento(
        self,
        id_comportamiento: Optional[int],
        comportamiento_cargado: Optional[ComportamientoCargado],
    ) -> None:
        self._id_comportamiento = id_comportamiento
        self._comportamiento_cargado = comportamiento_cargado

    def puede_patear_en_tick(self, tick: int) -> bool:
        return tick >= self._tick_disponible_para_patear

    def registrar_patada(self, tick: int) -> None:
        self._tick_disponible_para_patear = tick + ticks_recuperacion_pateo(
            self._pacss.agility
        )

    def mover_a(self, nueva_posicion) -> None:

        self._posicion_tick = validar_posicion(nueva_posicion)

    def __repr__(self) -> str:
        rol = "titular" if self._es_titular else "suplente"
        return (
            f"JugadorEnPartido(id={self._id_jugador}, {rol}, "
            f"pos={tuple(self._posicion_tick)}, comportamiento={self._id_comportamiento})"
        )


    def reemplazar_por(self, suplente: "JugadorEnPartido") -> None:
        if self is suplente:
            raise ValueError("Los jugadores deben ser distintos")
        if not self.es_titular or suplente.es_titular:
            raise ValueError("Roles inválidos para la sustitución")
        if self.id_comportamiento is None or self.comportamiento_cargado is None:
            raise ValueError("El nuevo titular necesita comportamiento")

        posicion = self.posicion_tick
        suplente.cambiar_comportamiento(
            self.id_comportamiento,
            self.comportamiento_cargado,
        )
        self.cambiar_comportamiento(None, None)
        self._es_titular = False
        self._esperando_cambio = False
        suplente._es_titular = True
        suplente._esperando_cambio = False
        suplente.mover_a(posicion)
        self.mover_a((0, 0))

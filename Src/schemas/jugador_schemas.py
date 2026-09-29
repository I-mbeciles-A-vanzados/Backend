from pydantic import Basemodel

class CreacionJugador (Basemodel):
    nombre_jugador: str
    dorsal: int
    power: int
    agility: int
    control: int
    speed: int
    strength: int

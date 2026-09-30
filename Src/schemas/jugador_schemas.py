from pydantic import BaseModel

class CreacionJugador (BaseModel):
    nombre_jugador: str
    dorsal: int
    power: int
    agility: int
    control: int
    speed: int
    strength: int

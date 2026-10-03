from pydantic import BaseModel

class CreacionJugador (BaseModel):
    nombre_jugador: str
    dorsal: int
    power: int
    agility: int
    control: int
    speed: int
    strength: int

class PacssJugadorResponse(BaseModel):
    power: int
    agility: int
    control: int
    speed: int
    strength: int

class JugadorPlantelResponse(BaseModel):
    jugador_id: int
    nombre: str
    dorsal: int
    pacss: PacssJugadorResponse

class JugadoresClubResponse(BaseModel):
    jugadores: list[JugadorPlantelResponse]

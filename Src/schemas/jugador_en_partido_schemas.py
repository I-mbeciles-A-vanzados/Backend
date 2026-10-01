from pydantic import BaseModel, ConfigDict

class JugadorEnPartidoCreate(BaseModel):
    equipo_en_partido_id: int
    jugador_id: int
    comportamiento_id: int | None = None
    es_titular: bool = True
    posicion_x: int = 0
    posicion_y: int = 0

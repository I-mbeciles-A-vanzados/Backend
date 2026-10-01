from pydantic import BaseModel

class EquipoEnPartidoCreate(BaseModel):
    club_id: int
    partido_id: int
    goles: int = 0
    rol: str
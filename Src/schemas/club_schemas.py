from pydantic import BaseModel

class CrearClub(BaseModel):
    nombre_club: str
    avatar: str

class ClubDisponible(BaseModel):
    club_id: int
    nombre: str
    avatar: str

class MisClubesResponse(BaseModel):
    clubs: list[ClubDisponible]
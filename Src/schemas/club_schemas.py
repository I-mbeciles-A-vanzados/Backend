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


class ClubEnRanking(BaseModel):
    club_id: int
    nombre: str
    avatar: str | None
    puntos: int
    goles_a_favor: int
    goles_en_contra: int
    diferencia_de_goles: int


class RankingClubesResponse(BaseModel):
    clubs: list[ClubEnRanking]
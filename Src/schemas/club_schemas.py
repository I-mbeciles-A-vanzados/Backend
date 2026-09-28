from pydantic import BaseModel

class CrearClub(BaseModel):
    nombre_club: str
    avatar: str
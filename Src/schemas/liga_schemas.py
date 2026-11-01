from pydantic import BaseModel


class JugadorSeleccionRequest(BaseModel):
    id_jugador: int
    id_comportamiento: int | None = None


class SeleccionClubRequest(BaseModel):
    titulares: list[JugadorSeleccionRequest]
    suplentes: list[JugadorSeleccionRequest]


class CrearLigaRequest(BaseModel):
    nombre_liga: str
    duracion_partido: int
    min_equipos: int
    max_equipos: int
    privada: bool = False
    contrasena: str | None = None
    club_id: int
    seleccion: SeleccionClubRequest

class UnirseLigaRequest(BaseModel):
    club_id: int
    contrasena: str | None = None
    seleccion: SeleccionClubRequest

class LigaResponse(BaseModel):
    liga_id: int
    nombre_liga: str
    duracion_partido: int
    min_equipos: int
    max_equipos: int
    es_privada: bool
    contrasena: str | None = None
    creador_id: int
    estado: str

class ClubEnLigaResponse(BaseModel):
    nuevo_club_id: int
    nuevo_club_nombre: str
    avatar: str

class ClubesLigaResponse(BaseModel):
    clubes_liga: list[ClubEnLigaResponse]
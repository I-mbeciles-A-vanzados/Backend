from pydantic import BaseModel, Field


class JugadorSeleccionRequest(BaseModel):
    id_jugador: int
    id_comportamiento: int | None = None


class SeleccionClubRequest(BaseModel):
    titulares: list[JugadorSeleccionRequest]
    suplentes: list[JugadorSeleccionRequest]


class CrearLigaRequest(BaseModel):
    nombre_liga: str
    duracion_partido: int = Field(description="Minutos de juego por partido, entre 1 y 10; excluye entretiempos")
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
    duracion_partido: int = Field(description="Minutos de juego por partido, entre 1 y 10; excluye entretiempos")
    min_equipos: int
    max_equipos: int
    es_privada: bool
    contrasena: str | None = None
    creador_id: int
    estado: str
    campeon_club_id: int | None = None
    participa: bool


class ClubEnLigaResponse(BaseModel):
    id: int
    nombre: str
    avatar: str

class ClubesLigaResponse(BaseModel):
    clubes_liga: list[ClubEnLigaResponse]

class PartidoFixtureResponse(BaseModel):
    partido_id: int
    club_creador_id: int
    club_invitado_id: int
    club_creador_nombre: str
    club_creador_avatar: str | None
    club_invitado_nombre: str
    club_invitado_avatar: str | None
    estado: str
    goles_club_creador: int | None = None
    goles_club_invitado: int | None = None

class FechaFixtureResponse(BaseModel):
    numero_fecha: int
    partidos: list[PartidoFixtureResponse]

class FixtureResponse(BaseModel):
    liga_id: int
    fechas: list[FechaFixtureResponse]

class GenerarFixtureResponse(BaseModel):
    liga_id: int
    total_partidos: int
    total_fechas: int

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


class CambiarAlineacionRequest(BaseModel):
    jugador_titular_id: int
    jugador_suplente_id: int


class JugadorAlineacionResponse(BaseModel):
    jugador_id: int
    nombre_jugador: str
    id_comportamiento: int | None = None


class AlineacionResponse(BaseModel):
    liga_id: int
    club_id: int
    titulares: list[JugadorAlineacionResponse]
    suplentes: list[JugadorAlineacionResponse]

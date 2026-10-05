from pydantic import BaseModel


class JugadorSeleccionRequest(BaseModel):
    id_jugador: int
    id_comportamiento: int | None = None


class SeleccionClubRequest(BaseModel):
    titulares: list[JugadorSeleccionRequest] = []
    suplentes: list[JugadorSeleccionRequest] = []


class UnirseAmistosoRequest(SeleccionClubRequest):
    pass


class CrearAmistosoRequest(BaseModel):
    id_creador: int
    id_invitado: int
    seleccion: SeleccionClubRequest

class AmistosoResponse(BaseModel):
    amistoso_id: int
    tipo: str
    estado: str
    club_creador_id: int
    club_invitado_id: int

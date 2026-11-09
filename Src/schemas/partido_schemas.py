from pydantic import BaseModel, ConfigDict, Field

from .club_schemas import ClubDisponible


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


class AmistosoPendienteResponse(BaseModel):
    amistoso_id: int
    tipo: str
    estado: str
    club_creador: ClubDisponible
    club_invitado: ClubDisponible


class AmistososPendientesResponse(BaseModel):
    enviadas: list[AmistosoPendienteResponse]
    recibidas: list[AmistosoPendienteResponse]


class SolicitarCambioRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    titular: int = Field(strict=True, gt=0)
    suplente: int = Field(strict=True, gt=0)


class CambiarComportamientoRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    jugador: int = Field(strict=True, gt=0)
    comportamiento: int = Field(strict=True, gt=0)

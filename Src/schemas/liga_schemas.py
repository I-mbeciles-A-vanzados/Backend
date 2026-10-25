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
    club_id: int | None = None
    club_a_unirse: int | None = None
    contrasena: str | None = None
    seleccion: SeleccionClubRequest

    def model_post_init(self, __context):
        if self.club_id is None and self.club_a_unirse is not None:
            self.club_id = self.club_a_unirse
        elif self.club_a_unirse is None and self.club_id is not None:
            self.club_a_unirse = self.club_id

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

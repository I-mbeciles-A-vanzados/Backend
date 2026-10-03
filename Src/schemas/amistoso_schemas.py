from pydantic import BaseModel

class CrearAmistosoRequest(BaseModel):
    id_creador: int
    id_invitado: int

class AmistosoResponse(BaseModel):
    amistoso_id: int
    tipo: str
    estado: str
    club_creador_id: int
    club_invitado_id: int

from pydantic import BaseModel

class PartidoCreate(BaseModel):
    duracion_partido: int = 60
    estado_partido: str = "EN_ESPERA"
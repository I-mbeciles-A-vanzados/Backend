from pydantic import BaseModel, Field

class CrearComportamientoRequest(BaseModel):
    nombre_comportamiento: str = Field(..., min_length=1, max_length=100)
    codigo_python: str = Field(..., min_length=1)


class CrearComportamientoResponse(BaseModel):
    comportamiento_id: int
    id_usuario: int
    nombre_comportamiento: str
    codigo_python: str

class ActualizarComportamiento(BaseModel):
    nombre: str = Field(min_length=1, max_length=100)
    codigo: str = Field(min_length=1)
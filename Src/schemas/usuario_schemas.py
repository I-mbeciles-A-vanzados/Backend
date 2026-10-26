from pydantic import BaseModel, Field

class RegistroUsuario(BaseModel):
    nombre: str
    contrasena: str
    email: str

class LoginUsuario(BaseModel):
    email: str | None = None
    contrasena: str

    @property
    def email_normalizado(self) -> str:
        return (self.email or "").strip().lower()


class ComportamientoResponse(BaseModel):
    comportamiento_id: int
    nombre: str
    codigo: str


class ComportamientosResponse(BaseModel):
    comportamientos: list[ComportamientoResponse]

class ActualizarComportamiento(BaseModel):
    nombre: str = Field(min_length=1, max_length=100)
    codigo: str = Field(min_length=1)

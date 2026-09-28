from pydantic import BaseModel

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

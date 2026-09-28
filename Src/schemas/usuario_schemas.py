from pydantic import BaseModel

class RegistroUsuario(BaseModel):
    nombre: str
    contrasena: str
    email: str

class LoginUsuario(BaseModel):
    mail: str | None = None
    contrasena: str

    @property
    def email_normalizado(self) -> str:
        return (self.mail or "").strip().lower()

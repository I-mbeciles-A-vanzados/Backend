from pydantic import BaseModel

class RegistroUsuario(BaseModel):
    nombre: str
    contrasena: str
    email: str
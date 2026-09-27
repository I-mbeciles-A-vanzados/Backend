from pydantic import BaseModel

class RegistroUsuario(BaseModel):
    nombre: str
    contrasena: str
    email: str

class LoginUsuario(BaseModel):
    email: str
    contrasena: str

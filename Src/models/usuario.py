from ..config.bd import Base
from sqlalchemy import Column, Integer, String

class Usuario(Base):
    __tablename__ = "usuarios"

    id = Column(Integer, primary_key=True)
    nombre = Column(String(50), nullable=False)
    email = Column(String(100), nullable=False)
    hash_contrasena = Column(String(255), nullable=False, unique=True)
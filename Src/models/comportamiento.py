from sqlalchemy import Column, Integer, String, ForeignKey
from ..config.bd import Base

class Comportamiento(Base):
    __tablename__ = "comportamientos"

    id = Column(Integer, primary_key=True, unique=True, nullable=False)
    id_usuario = Column(Integer, ForeignKey("usuarios.id"), nullable=False, default=0)
    nombre = Column(String(100), nullable=False)
    codigo = Column(String, nullable=False)
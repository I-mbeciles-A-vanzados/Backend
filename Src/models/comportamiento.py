from sqlalchemy import Column, Integer, String, ForeignKey
from ..config.bd import Base

class Comportamiento(Base):
    __tablename__ = "comportamientos"

    id = Column(Integer, primary_key=True, unique=True, nullable=False)
    id_usuario = Column(Integer, ForeignKey("usuarios.id"), nullable=True, default=None)
    nombre = Column(String(100), nullable=False)
    codigo = Column(String, nullable=False)


# los defaults no pertenecen a ningún usuario => id_usuario = None
    @property
    def es_default(self) -> bool:
        return self.id_usuario is None
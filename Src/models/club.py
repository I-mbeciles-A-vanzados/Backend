from ..config.bd import Base
from sqlalchemy import Column, Integer, String
from sqlalchemy.orm import relationship

class Club(Base):
    __tablename__ = "clubes"

    id = Column(Integer, primary_key=True)
    nombre_club = Column(String(50), nullable=False)
    avatar = Column(String(200), nullable=True)
    id_usuario = Column(Integer, nullable=False)

    jugadores = relationship("Jugador", back_populates="club")
    ligas = relationship("ClubesEnLiga", back_populates="club")
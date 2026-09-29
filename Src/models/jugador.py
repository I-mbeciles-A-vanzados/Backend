from ..config.bd import Base
from sqlalchemy import Column, ForeignKey, Integer, String
from sqlalchemy.orm import relationship


class Jugador(Base):
    __tablename__ = "jugadores"

    id = Column(Integer, primary_key = True)
    nombre_jugador = Column(String, nullable = False)
    dorsal = Column(Integer, nullable = False)
    power = Column(Integer, nullable = False)
    agility = Column(Integer, nullable = False)
    control = Column(Integer, nullable = False)
    speed = Column(Integer, nullable = False)
    strength = Column(Integer, nullable = False)
    id_club = Column(Integer, ForeignKey("clubes.id"), nullable = False)

    club = relationship("Club", back_populates="jugadores")
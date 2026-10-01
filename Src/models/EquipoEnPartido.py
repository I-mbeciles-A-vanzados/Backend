import enum
from sqlalchemy import Column, Integer, ForeignKey, Enum as SAEnum, UniqueConstraint
from sqlalchemy.orm import relationship
from ..config.bd import Base


class LadoEnum(str, enum.Enum):
    IZQUIERDA = "IZQUIERDA"
    DERECHA = "DERECHA"


class EquipoEnPartido(Base):
    __tablename__ = "equipos_en_partido"
    __table_args__ = (
        UniqueConstraint("partido_id", "rol", name="uq_equipo_partido_rol"),
    )

    id = Column(Integer, primary_key=True, autoincrement=True)
    club_id = Column(Integer, ForeignKey("clubes.id"), nullable=False)
    partido_id = Column(Integer, ForeignKey("partidos.id"), nullable=False)
    goles = Column(Integer, nullable=False, default=0)
    rol = Column(SAEnum(LadoEnum), nullable=False, default=LadoEnum.IZQUIERDA)

    club = relationship("Club", foreign_keys=[club_id])
    partido = relationship("Partido", back_populates="equipos", foreign_keys=[partido_id])
    jugadores = relationship("JugadorEnPartido", back_populates="equipo_en_partido")

    @property
    def titulares(self):
        return [j for j in self.jugadores if j.es_titular]

    @property
    def suplentes(self):
        return [j for j in self.jugadores if not j.es_titular]

    def anotar_gol(self):
        self.goles += 1

    def obtener_titulares(self):
        return self.titulares

    def obtener_suplentes(self):
        return self.suplentes

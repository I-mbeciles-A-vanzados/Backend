from datetime import datetime, timezone
from sqlalchemy import Column, DateTime, ForeignKey, Integer, String
from sqlalchemy.orm import relationship
from ..config.bd import Base


class Partido(Base):
    __tablename__ = "partidos"

    id = Column(Integer, primary_key=True)
    tipo = Column(String(20), nullable=False)
    estado = Column(String(20), nullable=False)
    club_creador_id = Column(Integer, ForeignKey("clubes.id"), nullable=False,)
    club_invitado_id = Column(Integer, ForeignKey("clubes.id"), nullable=False,)
    creado_en = Column(DateTime, nullable=False, default=datetime.now(timezone.utc))
    club_creador = relationship("Club", foreign_keys=[club_creador_id])
    club_invitado = relationship("Club", foreign_keys=[club_invitado_id])
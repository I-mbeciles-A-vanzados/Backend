from sqlalchemy import JSON
from datetime import datetime, timezone
from sqlalchemy import Boolean, Column, ForeignKey, Integer, String
from sqlalchemy.orm import relationship
from ..config.bd import Base


class Partido(Base):
    __tablename__ = "partidos"

    id = Column(Integer, primary_key=True)
    tipo = Column(String(20), nullable=False)
    estado = Column(String(20), nullable=False)
    club_creador_id = Column(Integer, ForeignKey("clubes.id"), nullable=False,)
    club_invitado_id = Column(Integer, ForeignKey("clubes.id"), nullable=False,)
    club_creador = relationship("Club", foreign_keys=[club_creador_id])
    club_invitado = relationship("Club", foreign_keys=[club_invitado_id])


class SeleccionPartido(Base):
    __tablename__ = "selecciones_partido"

    id = Column(Integer, primary_key=True)
    partido_id = Column(Integer, ForeignKey("partidos.id"), nullable=False)
    club_id = Column(Integer, ForeignKey("clubes.id"), nullable=False)
    jugador_id = Column(Integer, ForeignKey("jugadores.id"), nullable=False)
    es_titular = Column(Boolean, nullable=False)
    id_comportamiento = Column(
        Integer,
        ForeignKey("comportamientos.id"),
        nullable=True,
    )


class ControlCambiosPartido(Base):
    __tablename__ = "control_cambios_partido"

    partido_id = Column(Integer, ForeignKey("partidos.id"), primary_key=True)
    ultimo_entretiempo = Column(Integer, nullable=False, default=0)
    pendientes = Column(JSON, nullable=False, default=dict)
from enum import Enum

from ..config.bd import Base
from enum import Enum
from sqlalchemy import Boolean, Column, ForeignKey, Integer, String, UniqueConstraint
from sqlalchemy.orm import relationship

class EstadoLiga(str, Enum):
    ABIERTA = "ABIERTA"
    LLENA = "LLENA"
    INICIADA = "INICIADA"
    EN_CURSO = "EN_CURSO"
    FINALIZADA = "FINALIZADA"

class Liga(Base):
    __tablename__ = "ligas"

    id = Column(Integer, primary_key=True)
    nombre_liga = Column(String(255), nullable=False)
    duracion_partido = Column(Integer, nullable=False)
    min_equipos = Column(Integer, nullable=False)
    max_equipos = Column(Integer, nullable=False)
    privada = Column(Boolean, nullable=False, default=False)
    contrasena = Column(String(255), nullable=True, default=None)
    estado = Column(String(20), nullable=False, default=EstadoLiga.ABIERTA.value)
    creador_club_id = Column(Integer, ForeignKey("clubes.id"), nullable=False)
    campeon_club_id = Column(Integer, ForeignKey("clubes.id"), nullable=True)

    # Relacion con ClubesEnLiga
    clubes = relationship("ClubesEnLiga", back_populates="liga", cascade="all, delete-orphan")
    selecciones = relationship("SeleccionLiga", back_populates="liga", cascade="all, delete-orphan")


class ClubesEnLiga(Base):
    __tablename__ = "clubes_en_liga"

    id = Column(Integer, primary_key=True)
    liga_id = Column(Integer, ForeignKey("ligas.id"), nullable=False)
    club_id = Column(Integer, ForeignKey("clubes.id"), nullable=False)
    es_creador = Column(Boolean, nullable=False, default=False)

    # Relacion con Liga
    liga = relationship("Liga", back_populates="clubes")
    club = relationship("Club", back_populates="ligas")

    __table_args__ = (UniqueConstraint("liga_id", "club_id", name="uq_liga_club"),)  # un club no puede estar en la misma liga más de una vez


class SeleccionLiga(Base):
    __tablename__ = "selecciones_liga"

    id = Column(Integer, primary_key=True)
    liga_id = Column(Integer, ForeignKey("ligas.id"), nullable=False)
    club_id = Column(Integer, ForeignKey("clubes.id"), nullable=False)
    jugador_id = Column(Integer, ForeignKey("jugadores.id"), nullable=False)
    es_titular = Column(Boolean, nullable=False)
    id_comportamiento = Column(Integer, ForeignKey("comportamientos.id"), nullable=True)

    # Relacion con Liga
    liga = relationship("Liga", back_populates="selecciones")
    club = relationship("Club")
    jugador = relationship("Jugador")
    comportamiento = relationship("Comportamiento")

    __table_args__ = (UniqueConstraint("liga_id", "club_id", "jugador_id", name="uq_liga_club_jugador"),)  # un jugador no puede estar en la misma liga más de una vez para el mismo club


class EstadisticasClub(Base):
    __tablename__ = "estadisticas_club"

    id = Column(Integer, primary_key=True)
    liga_id = Column(Integer, ForeignKey("ligas.id"), nullable=False)
    club_id = Column(Integer, ForeignKey("clubes.id"), nullable=False)

    partidos_jugados = Column(Integer, nullable=False, default=0)
    victorias = Column(Integer, nullable=False, default=0)
    empates = Column(Integer, nullable=False, default=0)
    derrotas = Column(Integer, nullable=False, default=0)
    puntos = Column(Integer, nullable=False, default=0)
    goles_a_favor = Column(Integer, nullable=False, default=0)
    goles_en_contra = Column(Integer, nullable=False, default=0)
    diferencia_gol = Column(Integer, nullable=False, default=0)

    __table_args__ = (UniqueConstraint("liga_id", "club_id", name="uq_estadisticas_liga_club"),)
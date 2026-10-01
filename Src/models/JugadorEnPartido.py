from ..config.bd import Base
from sqlalchemy import Column, ForeignKey, Integer, Boolean
from sqlalchemy.orm import relationship, reconstructor
from typing import Any

class JugadorEnPartido(Base):
    __tablename__ = "jugadores_en_partido"

    id = Column(Integer, primary_key=True, autoincrement=True)
    equipo_en_partido_id = Column(Integer, ForeignKey("equipos_en_partido.id"), nullable=False)
    jugador_id = Column(Integer, ForeignKey("jugadores.id"), nullable=False)
    comportamiento_id = Column(Integer, ForeignKey("comportamientos.id"), nullable=True)

    es_titular = Column(Boolean, nullable=False, default=False)

    posicion_x = Column(Integer, nullable=False, default=0)
    posicion_y = Column(Integer, nullable=False, default=0)

    equipo_en_partido = relationship(
        "EquipoEnPartido",
        back_populates="jugadores",
        foreign_keys=[equipo_en_partido_id],
    )
    jugador_estatico = relationship("Jugador", foreign_keys=[jugador_id])
    comportamiento = relationship("Comportamiento", foreign_keys=[comportamiento_id])

    @property
    def numero(self):
        return self.jugador_estatico.dorsal

    @property
    def speed(self):
        return self.jugador_estatico.speed

    @property
    def power(self):
        return self.jugador_estatico.power

    @property
    def control(self):
        return self.jugador_estatico.control

    @property
    def agility(self):
        return self.jugador_estatico.agility

    @property
    def strength(self):
        return self.jugador_estatico.strength

    def obtener_skills(self):
        return {
            "speed": self.speed,
            "power": self.power,
            "control": self.control,
            "agility": self.agility,
            "strength": self.strength,
        }

    @property
    def posicion(self):
        return (self.posicion_x, self.posicion_y)

    @posicion.setter
    def posicion(self, nueva_posicion):
        if not isinstance(nueva_posicion, tuple) or len(nueva_posicion) != 2:
            raise ValueError("La posición debe ser una tupla de dos elementos: (x, y)")

        x, y = nueva_posicion
        if not (0 <= x <= 100 and 0 <= y <= 100):
            raise ValueError("La posición debe estar dentro de la cancha (0, 0)-(100, 100)")

        self.posicion_x, self.posicion_y = x, y

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.siguiente_accion: tuple[Any, ...] | None = None

    @reconstructor
    def inicializar_estado_runtime(self):
        # Se ejecuta cuando SQLAlchemy carga el jugador desde la BD.
        self.siguiente_accion = None

    def resetear_accion_tick(self):
        self.siguiente_accion = None


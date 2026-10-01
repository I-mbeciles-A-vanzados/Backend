import enum
from sqlalchemy import Column, Integer, Enum as SAEnum
from sqlalchemy.orm import relationship
from ..config.bd import Base


class EstadoPartidoEnum(str, enum.Enum):
    EN_ESPERA = "EN_ESPERA"
    JUGANDO = "JUGANDO"


class Partido(Base):
    __tablename__ = "partidos"

    id = Column(Integer, primary_key=True, autoincrement=True)
    duracion_partido = Column(Integer, nullable=False, default=60)
    estado_partido = Column(
        SAEnum(EstadoPartidoEnum),
        nullable=False,
        default=EstadoPartidoEnum.EN_ESPERA
    )

    pelota_x = Column(Integer, nullable=False, default=50)
    pelota_y = Column(Integer, nullable=False, default=25)

    equipos = relationship("EquipoEnPartido", back_populates="partido")

    @property
    def equipo_izq(self):
        return self._obtener_equipo_por_rol("IZQUIERDA")

    @property
    def equipo_der(self):
        return self._obtener_equipo_por_rol("DERECHA")

    def _obtener_equipo_por_rol(self, rol: str):
        return next(
            (
                equipo
                for equipo in self.equipos
                if getattr(equipo.rol, "value", equipo.rol) == rol
            ),
            None,
        )

    @property
    def pos_pelota(self):
        return (self.pelota_x, self.pelota_y)

    @pos_pelota.setter
    def pos_pelota(self, nueva_posicion):
        if not isinstance(nueva_posicion, tuple) or len(nueva_posicion) != 2:
            raise ValueError("La posición debe ser una tupla de dos elementos: (x, y)")

        self.pelota_x, self.pelota_y = nueva_posicion

    def iniciar_partido(self):
        if self.estado_partido != EstadoPartidoEnum.EN_ESPERA:
            raise ValueError("El partido ya está en juego.")

        if self.equipo_izq is None or self.equipo_der is None:
            raise ValueError("El partido debe tener un equipo de cada lado para iniciar.")

        self.estado_partido = EstadoPartidoEnum.JUGANDO
        self.pos_pelota = (50, 25)

    def obtener_equipos(self):
        return (self.equipo_izq, self.equipo_der)

    def cambiar_posicion_pelota(self, nueva_posicion):
        if not isinstance(nueva_posicion, tuple) or len(nueva_posicion) != 2:
            raise ValueError("La nueva posición debe ser una tupla (x, y).")

        x, y = nueva_posicion

        x = max(0, min(100, x))
        y = max(0, min(50, y))

        self.pos_pelota = (x, y)
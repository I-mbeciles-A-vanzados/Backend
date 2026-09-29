from ..config.bd import Base
from sqlalchemy import Column, Integer, String

class Club(Base):
    __tablename__ = "clubes"

    id = Column(Integer, primary_key=True)
    nombre_club = Column(String(50), nullable=False)
    avatar = Column(String(200), nullable=True)
    id_usuario = Column(Integer, nullable=False)
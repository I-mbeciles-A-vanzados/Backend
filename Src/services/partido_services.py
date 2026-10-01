from sqlalchemy.orm import Session

from ..models.Partido import Partido
from ..schemas.partido_schemas import PartidoCreate

class PartidoNoEncontradoError(Exception):
    pass


def crear_partido(datos_partido: PartidoCreate, db: Session) -> Partido:
    nuevo_partido = Partido(
        duracion_partido=datos_partido.duracion_partido,
        estado_partido=datos_partido.estado_partido
    )

    db.add(nuevo_partido)
    db.commit()
    db.refresh(nuevo_partido)

    return nuevo_partido


def obtener_partido_por_id(partido_id: int, db: Session) -> Partido:
    partido = db.query(Partido).filter(Partido.id == partido_id).first()

    if not partido:
        raise PartidoNoEncontradoError

    return partido


def iniciar_partido(partido_id: int, db: Session) -> Partido:
    partido = obtener_partido_por_id(partido_id, db)

    partido.iniciar_partido()

    db.commit()
    db.refresh(partido)

    return partido


def cambiar_posicion_pelota(partido_id: int, nueva_posicion, db: Session) -> Partido:
    partido = obtener_partido_por_id(partido_id, db)

    partido.cambiar_posicion_pelota(nueva_posicion)

    db.commit()
    db.refresh(partido)

    return partido


def obtener_equipos(partido_id: int, db: Session):
    partido = obtener_partido_por_id(partido_id, db)
    return partido.obtener_equipos()
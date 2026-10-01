from sqlalchemy.orm import Session

from ..models.EquipoEnPartido import EquipoEnPartido, LadoEnum
from ..models.JugadorEnPartido import JugadorEnPartido
from ..models.Partido import Partido
from ..models.club import Club
from ..schemas.equipo_en_partido_schemas import EquipoEnPartidoCreate

class DatosEquipoEnPartidoInvalidosError(Exception):
    pass

class EquipoEnPartidoNoEncontradoError(Exception):
    pass

class ClubReferenciadoNoEncontradoError(Exception):
    pass

class PartidoReferenciadoNoEncontradoError(Exception):
    pass

class RolEquipoDuplicadoError(Exception):
    pass

def crear_equipo_en_partido(datos_equipo: EquipoEnPartidoCreate, db: Session) -> EquipoEnPartido:

    try:
        rol = LadoEnum(datos_equipo.rol)
    except ValueError as error:
        raise DatosEquipoEnPartidoInvalidosError from error

    if db.get(Club, datos_equipo.club_id) is None:
        raise ClubReferenciadoNoEncontradoError

    partido = db.get(Partido, datos_equipo.partido_id)
    if partido is None:
        raise PartidoReferenciadoNoEncontradoError

    equipo_con_mismo_rol = db.query(EquipoEnPartido).filter(
        EquipoEnPartido.partido_id == datos_equipo.partido_id,
        EquipoEnPartido.rol == rol,
    ).first()
    if equipo_con_mismo_rol is not None:
        raise RolEquipoDuplicadoError

    nuevo_equipo = EquipoEnPartido(
        club_id=datos_equipo.club_id,
        partido_id=datos_equipo.partido_id,
        goles=datos_equipo.goles,
        rol=rol
    )

    db.add(nuevo_equipo)
    db.commit()
    db.refresh(nuevo_equipo)

    return nuevo_equipo


def obtener_equipo_en_partido_por_id(equipo_id: int, db: Session) -> EquipoEnPartido:
    equipo = db.query(EquipoEnPartido).filter(EquipoEnPartido.id == equipo_id).first()

    if not equipo:
        raise EquipoEnPartidoNoEncontradoError

    return equipo


def anotar_gol(equipo_id: int, db: Session) -> EquipoEnPartido:
    equipo = obtener_equipo_en_partido_por_id(equipo_id, db)
    equipo.anotar_gol()

    db.commit()
    db.refresh(equipo)

    return equipo


def obtener_titulares(equipo_id: int, db: Session):
    equipo = obtener_equipo_en_partido_por_id(equipo_id, db)
    return equipo.titulares

def obtener_suplentes(equipo_id: int, db: Session):
    equipo = obtener_equipo_en_partido_por_id(equipo_id, db)
    return equipo.suplentes

def obtener_jugadores_por_equipo(equipo_id: int, db: Session):
    return db.query(JugadorEnPartido).filter(
        JugadorEnPartido.equipo_en_partido_id == equipo_id
    ).all()

def validar_plantel(equipo_id: int, db: Session):
    jugadores = obtener_jugadores_por_equipo(equipo_id, db)

    titulares = [j for j in jugadores if j.es_titular]
    suplentes = [j for j in jugadores if not j.es_titular]

    if len(titulares) != 3 or len(suplentes) != 3:
        raise ValueError("Debe haber exactamente 3 titulares y 3 suplentes")
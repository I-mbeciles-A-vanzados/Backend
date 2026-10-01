from sqlalchemy.orm import Session

from ..models.comportamiento import Comportamiento
from ..models.EquipoEnPartido import EquipoEnPartido
from ..models.JugadorEnPartido import JugadorEnPartido
from ..models.jugador import Jugador
from ..schemas.jugador_en_partido_schemas import JugadorEnPartidoCreate


class EquipoEnPartidoReferenciadoNoEncontradoError(Exception):
    pass


class JugadorReferenciadoNoEncontradoError(Exception):
    pass


class ComportamientoReferenciadoNoEncontradoError(Exception):
    pass


class JugadorEnPartidoNoEncontradoError(Exception):
    pass


def crear_jugador_en_partido(datos_jugador: JugadorEnPartidoCreate, db: Session) -> JugadorEnPartido:
    if db.get(EquipoEnPartido, datos_jugador.equipo_en_partido_id) is None:
        raise EquipoEnPartidoReferenciadoNoEncontradoError

    if db.get(Jugador, datos_jugador.jugador_id) is None:
        raise JugadorReferenciadoNoEncontradoError

    nuevo_jugador = JugadorEnPartido(
        equipo_en_partido_id=datos_jugador.equipo_en_partido_id,
        jugador_id=datos_jugador.jugador_id,
        comportamiento_id=datos_jugador.comportamiento_id,
        es_titular=datos_jugador.es_titular,
        posicion_x=datos_jugador.posicion_x,
        posicion_y=datos_jugador.posicion_y
    )

    db.add(nuevo_jugador)
    db.commit()
    db.refresh(nuevo_jugador)

    return nuevo_jugador


def obtener_jugador_en_partido_por_id(jugador_id: int, db: Session) -> JugadorEnPartido:
    jugador = db.query(JugadorEnPartido).filter(JugadorEnPartido.id == jugador_id).first()

    if not jugador:
        raise JugadorEnPartidoNoEncontradoError

    return jugador


def actualizar_posicion(jugador_id: int, nueva_posicion, db: Session) -> JugadorEnPartido:
    jugador = obtener_jugador_en_partido_por_id(jugador_id, db)

    jugador.posicion = nueva_posicion

    db.commit()
    db.refresh(jugador)

    return jugador


def cambiar_titularidad(jugador_id: int, es_titular: bool, db: Session) -> JugadorEnPartido:
    jugador = obtener_jugador_en_partido_por_id(jugador_id, db)
    
    jugador.es_titular = es_titular

    db.commit()
    db.refresh(jugador)

    return jugador


def asignar_comportamiento(
    jugador_id: int,
    comportamiento_id: int,
    db: Session,
) -> JugadorEnPartido:
    jugador = obtener_jugador_en_partido_por_id(jugador_id, db)
    comportamiento = db.get(Comportamiento, comportamiento_id)

    if comportamiento is None:
        raise ComportamientoReferenciadoNoEncontradoError

    jugador.comportamiento = comportamiento

    db.commit()
    db.refresh(jugador)

    return jugador

    
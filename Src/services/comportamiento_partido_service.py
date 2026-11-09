from sqlalchemy.orm import Session

from ..models.club import Club
from ..models.comportamiento import Comportamiento
from ..models.partido import (
    Partido,
    SeleccionPartido,
)
from ..partido.cerebro.comportamiento.cargador import (
    ErrorDeCargaDeComportamiento,
    cargar_comportamiento,
)
from ..partido.cerebro.comportamiento.primitivas import PRIMITIVAS
from ..partido.partidos_activos import obtener as obtener_partido_activo
from ..schemas.partido_schemas import CambiarComportamientoRequest


class PartidoNoExisteError(Exception):
    pass


class PartidoNoEnEjecucionError(Exception):
    pass


class AccesoJugadorDenegadoError(Exception):
    pass


class JugadorNoEnPartidoError(Exception):
    pass


class JugadorNoTitularError(Exception):
    pass


class ComportamientoNoDisponibleError(Exception):
    pass


class ErrorDeCargaEnPartidoError(Exception):
    pass


def cambiar_comportamiento_en_partido(
    db: Session,
    partido_id: int,
    datos: CambiarComportamientoRequest,
    usuario_id: int,
) -> dict:
    """
    Cambia el comportamiento de un jugador titular en un partido en ejecución.

    El cambio se aplica únicamente al estado en memoria del partido; no se
    modifican las tablas SeleccionPartido ni SeleccionLiga.
    """
    partido = db.get(Partido, partido_id)
    if partido is None:
        raise PartidoNoExisteError("El partido no existe")

    director = obtener_partido_activo(partido_id)
    if director is None:
        raise PartidoNoEnEjecucionError("El partido no está en ejecución")

    seleccion = (
        db.query(SeleccionPartido)
        .filter_by(
            id=datos.jugador,
            partido_id=partido_id,
        )
        .one_or_none()
    )

    if seleccion is None:
        raise JugadorNoEnPartidoError(
            "El jugador no participa en el partido"
        )

    if not seleccion.es_titular:
        raise JugadorNoTitularError("El jugador no es titular")

    club = db.get(Club, seleccion.club_id)
    if club is None or club.id_usuario != usuario_id:
        raise AccesoJugadorDenegadoError(
            "No puedes modificar este jugador"
        )

    comportamiento = (
        db.query(Comportamiento)
        .filter(
            Comportamiento.id == datos.comportamiento,
            (
                Comportamiento.id_usuario == usuario_id
            )
            |
            (
                Comportamiento.id_usuario == 0
            ),
        )
        .one_or_none()
    )

    if comportamiento is None:
        raise ComportamientoNoDisponibleError(
            "El comportamiento no existe o no está disponible"
        )

    try:
        comportamiento_cargado = cargar_comportamiento(
            datos.comportamiento,
            PRIMITIVAS,
        )
    except ErrorDeCargaDeComportamiento as error:
        raise ErrorDeCargaEnPartidoError(
            "No se pudo cargar el comportamiento solicitado"
        ) from error

    jugador_en_partido = None
    for equipo in director.estado.equipos:
        for jugador in equipo.titulares:
            if jugador.seleccion_partido_id == seleccion.id:
                jugador_en_partido = jugador
                break
        if jugador_en_partido is not None:
            break

    if jugador_en_partido is None:
        raise JugadorNoEnPartidoError(
            "El jugador no está activo en el partido"
        )

    jugador_en_partido.cambiar_comportamiento(
        datos.comportamiento,
        comportamiento_cargado,
    )

    return {
        "jugador_id": jugador_en_partido.id_jugador,
        "comportamiento_id": jugador_en_partido.id_comportamiento,
    }

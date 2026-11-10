from sqlalchemy.orm import Session

from ..models.club import Club
from ..models.partido import (
    Partido,
    SeleccionPartido,
)
from ..schemas.partido_schemas import SolicitarCambioRequest
from ..partido.partidos_activos import obtener as obtener_partido_activo


ERROR_JUGADOR_NO_EXISTE = "El jugador en partido no existe"


class CambioInvalidoError(Exception):
    pass


class JugadorEnPartidoNoExisteError(Exception):
    pass


class PartidoNoExisteError(Exception):
    pass


def _obtener_seleccion(
    db: Session,
    partido_id: int,
    seleccion_id: int,
) -> SeleccionPartido:
    seleccion = (
        db.query(SeleccionPartido)
        .filter_by(
            id=seleccion_id,
            partido_id=partido_id,
        )
        .populate_existing()
        .one_or_none()
    )

    if seleccion is None:
        raise JugadorEnPartidoNoExisteError(
            ERROR_JUGADOR_NO_EXISTE
        )

    return seleccion


def solicitar_cambio(
    db: Session,
    partido_id: int,
    datos: SolicitarCambioRequest,
    usuario_id: int,
) -> dict:
    try:
        partido = db.get(Partido, partido_id)

        if partido is None:
            raise PartidoNoExisteError("El partido no existe")

        titular = _obtener_seleccion(
            db, partido_id, datos.titular
        )
        suplente = _obtener_seleccion(
            db, partido_id, datos.suplente
        )

        if partido.estado not in {"INICIADO", "JUGANDO"}:
            raise CambioInvalidoError(
                "El partido no está en juego"
            )

        if titular.id == suplente.id:
            raise CambioInvalidoError(
                "El titular y el suplente deben ser distintos"
            )

        if titular.club_id != suplente.club_id:
            raise CambioInvalidoError(
                "Los jugadores deben pertenecer al mismo club"
            )

        if titular.club_id not in {
            partido.club_creador_id,
            partido.club_invitado_id,
        }:
            raise CambioInvalidoError(
                "El club no participa en el partido"
            )

        club = db.get(Club, titular.club_id)

        if club is None or club.id_usuario != usuario_id:
            raise CambioInvalidoError(
                "No puedes solicitar cambios para este club"
            )

        if not titular.es_titular:
            raise CambioInvalidoError(
                "El jugador indicado no es titular"
            )

        if suplente.es_titular:
            raise CambioInvalidoError(
                "El jugador indicado no es suplente"
            )

        director = obtener_partido_activo(partido_id)
        if director is None:
            raise CambioInvalidoError("El partido no está activo")

        try:
            director.solicitar_cambio_jugadores(
                titular.club_id,
                titular.jugador_id,
                suplente.jugador_id,
            )
        except ValueError as error:
            raise CambioInvalidoError(str(error)) from error

        return {
            "estado": "PENDIENTE",
            "titular": datos.titular,
            "suplente": datos.suplente,
        }

    except Exception:
        db.rollback()
        raise


def guardar_cambios_aplicados(
    db: Session,
    partido_id: int,
    cambios: list[dict],
) -> None:
    try:
        for cambio in cambios:
            titular = _obtener_seleccion(db, partido_id, cambio["sale"])
            suplente = _obtener_seleccion(db, partido_id, cambio["entra"])
            suplente.id_comportamiento = cambio.get(
                "id_comportamiento", titular.id_comportamiento
            )
            titular.id_comportamiento = None
            titular.es_titular = False
            suplente.es_titular = True
        db.commit()
    except Exception:
        db.rollback()
        raise

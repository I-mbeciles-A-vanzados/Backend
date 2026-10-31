from sqlalchemy import update
from sqlalchemy.orm import Session

from ..models.club import Club
from ..models.partido import (
    ControlCambiosPartido,
    Partido,
    SeleccionPartido,
)
from ..schemas.partido_schemas import SolicitarCambioRequest


ERROR_JUGADOR_NO_EXISTE = "El jugador en partido no existe"


class CambioInvalidoError(Exception):
    pass


class JugadorEnPartidoNoExisteError(Exception):
    pass


class PartidoNoExisteError(Exception):
    pass


def _bloquear_control(
    db: Session,
    partido_id: int,
) -> ControlCambiosPartido:
    """
    Bloquea la fila de ControlCambiosPartido para evitar condiciones de 
    carrera entre el que solicita el cambio y el que aplica el entretiempo.
    """
    resultado = db.execute(
        update(ControlCambiosPartido)
        .where(ControlCambiosPartido.partido_id == partido_id)
        .values(
            ultimo_entretiempo=(
                ControlCambiosPartido.ultimo_entretiempo
            )
        )
    )

    if resultado.rowcount != 1:
        raise CambioInvalidoError(
            "El partido no está preparado para recibir cambios"
        )

    return (
        db.query(ControlCambiosPartido)
        .filter_by(partido_id=partido_id)
        .populate_existing()
        .one()
    )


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

        control = _bloquear_control(db, partido_id)

        db.refresh(partido)

        titular = _obtener_seleccion(
            db, partido_id, datos.titular
        )
        suplente = _obtener_seleccion(
            db, partido_id, datos.suplente
        )

        if partido.estado != "INICIADO":
            raise CambioInvalidoError(
                "El partido no está en juego"
            )

        if control.ultimo_entretiempo >= 3:
            raise CambioInvalidoError(
                "No quedan entretiempos para aplicar el cambio"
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

        pendientes = dict(control.pendientes)
        pendientes[str(titular.club_id)] = {
            "titular": titular.id,
            "suplente": suplente.id,
        }
        control.pendientes = pendientes

        db.commit()

        return {
            "estado": "PENDIENTE",
            "titular": datos.titular,
            "suplente": datos.suplente,
        }

    except Exception:
        db.rollback()
        raise


def aplicar_cambios_entretiempo(
    db: Session,
    partido_id: int,
    numero_entretiempo: int,
) -> list[dict] | None:
    """
    Devuelve:
      - None si ese entretiempo ya fue procesado.
      - [] si se procesó sin cambios.
      - Una lista con los cambios aplicados en otro caso.

    Los campos jugador_sale y jugador_entra son internos:
    permiten actualizar el director sin confundir Jugador.id
    con SeleccionPartido.id.
    """
    try:
        control = _bloquear_control(db, partido_id)

        if numero_entretiempo <= control.ultimo_entretiempo:
            db.commit()
            return None

        if (
            numero_entretiempo != control.ultimo_entretiempo + 1
            or numero_entretiempo > 3
        ):
            raise CambioInvalidoError(
                "Número de entretiempo inválido"
            )

        cambios = []

        for club_id, pendiente in sorted(
            control.pendientes.items()
        ):
            titular = _obtener_seleccion(
                db, partido_id, pendiente["titular"]
            )
            suplente = _obtener_seleccion(
                db, partido_id, pendiente["suplente"]
            )

            if (
                titular.club_id != int(club_id)
                or suplente.club_id != int(club_id)
                or not titular.es_titular
                or suplente.es_titular
                or titular.id_comportamiento is None
            ):
                raise CambioInvalidoError(
                    "El cambio pendiente dejó de ser válido"
                )

            comportamiento = titular.id_comportamiento

            cambios.append({
                "sale": titular.id,
                "entra": suplente.id,
                "jugador_sale": titular.jugador_id,
                "jugador_entra": suplente.jugador_id,
                "comportamiento": comportamiento,
            })

            titular.es_titular = False
            titular.id_comportamiento = None

            suplente.es_titular = True
            suplente.id_comportamiento = comportamiento

        control.pendientes = {}
        control.ultimo_entretiempo = numero_entretiempo

        db.commit()

        return cambios

    except Exception:
        db.rollback()
        raise
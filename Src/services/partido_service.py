from sqlalchemy.orm import Session

from ..models.club import Club
from ..models.comportamiento import Comportamiento
from ..models.jugador import Jugador
from ..models.partido import Partido
from ..schemas.partido_schemas import CrearAmistosoRequest


class RequisitosAmistosoNoCumplidosError(Exception):
    pass

class AmistosoNoExisteError(Exception):
    pass

def crear_amistoso(datos: CrearAmistosoRequest, usuario_id: int, db: Session) -> Partido:
    club_creador = db.get(Club, datos.id_creador)

    if club_creador is None:
        raise RequisitosAmistosoNoCumplidosError(
            "El club creador no existe"
        )

    if club_creador.id_usuario != usuario_id:
        raise RequisitosAmistosoNoCumplidosError(
            "No tienes acceso al club creador"
        )

    club_invitado = db.get(Club, datos.id_invitado)

    if club_invitado is None:
        raise RequisitosAmistosoNoCumplidosError(
            "El club invitado no existe"
        )

    if datos.id_creador == datos.id_invitado:
        raise RequisitosAmistosoNoCumplidosError(
            "No puedes invitar al mismo club"
        )

    if club_invitado.id_usuario == usuario_id:
        raise RequisitosAmistosoNoCumplidosError(
            "El club invitado debe pertenecer a otro usuario"
        )

    cantidad_jugadores = (
        db.query(Jugador)
        .filter(Jugador.id_club == club_creador.id)
        .count()
    )

    if cantidad_jugadores < 6:
        raise RequisitosAmistosoNoCumplidosError(
            "El club creador debe tener al menos 6 jugadores"
        )

    comportamiento_propio = (
        db.query(Comportamiento)
        .filter(Comportamiento.id_usuario == usuario_id)
        .first()
    )

    comportamiento_default = (
        db.query(Comportamiento)
        .filter(Comportamiento.id_usuario == 0)
        .first()
    )

    if comportamiento_propio is None and comportamiento_default is None:
        raise RequisitosAmistosoNoCumplidosError(
            "No tienes comportamientos disponibles"
        )

    amistoso = Partido(
        tipo="AMISTOSO",
        estado="PENDIENTE",
        club_creador_id=club_creador.id,
        club_invitado_id=club_invitado.id,
    )

    db.add(amistoso)
    db.commit()
    db.refresh(amistoso)

    return amistoso

def rechazar_partido(partido_id: int, usuario_id: int, db: Session) -> dict:
    partido = db.get(Partido, partido_id)

    if partido is None:
        raise AmistosoNoExisteError("El amistoso no existe")

    if partido.club_invitado.id_usuario != usuario_id:
        raise AmistosoNoExisteError(
            "No tienes acceso a este partido amistoso"
        )

    datos_notificacion = {
        "partido_id": partido.id,
        "club_creador_id": partido.club_creador_id,
        "club_invitado_id": partido.club_invitado_id,
        "nombre_club_invitado": partido.club_invitado.nombre,
    }

    db.delete(partido)
    db.commit()

    return datos_notificacion
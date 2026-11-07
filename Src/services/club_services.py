from sqlalchemy import func
from sqlalchemy.orm import Session

from ..models.club import Club
from ..models.ligas import EstadisticasClub, Liga
from ..schemas.club_schemas import CrearClub

class DatosUsuarioInvalidosError(Exception):
    pass

class ClubExistenteError(Exception):
    pass

def crear_club(datos_club: CrearClub, id_usuario: int, db: Session) -> Club:

    if not datos_club.nombre_club or not datos_club.avatar:
        raise DatosUsuarioInvalidosError

    club_existente = db.query(Club).filter(Club.nombre_club == datos_club.nombre_club).first()

    if club_existente:
        raise ClubExistenteError

    nuevo_club = Club(
        nombre_club=datos_club.nombre_club,
        avatar=datos_club.avatar,
        id_usuario=id_usuario
    )

    db.add(nuevo_club)
    db.commit()
    db.refresh(nuevo_club)

    return nuevo_club
    
def obtener_clubes_por_usuario(id_usuario: int, db: Session) -> list[Club]:
    return (
        db.query(Club)
        .filter(Club.id_usuario == id_usuario)
        .all()
    )

def obtener_todos_los_clubes(db: Session) -> list[Club]:
    return db.query(Club).all()

def calcular_puntos(goles_a_favor: int, goles_en_contra: int) -> int:
    if goles_a_favor > goles_en_contra:
        return 3
    if goles_a_favor == goles_en_contra:
        return 2
    return 0

def obtener_ranking_clubes(db: Session) -> list[dict]:
    estadisticas_publicas = (
        db.query(
            EstadisticasClub.club_id.label("club_id"),
            func.sum(EstadisticasClub.puntos).label("puntos"),
            func.sum(EstadisticasClub.goles_a_favor).label(
                "goles_a_favor"
            ),
            func.sum(EstadisticasClub.goles_en_contra).label(
                "goles_en_contra"
            ),
            (
                func.sum(EstadisticasClub.goles_a_favor)
                - func.sum(EstadisticasClub.goles_en_contra)
            ).label("diferencia_de_goles"),
        )
        .join(Liga, Liga.id == EstadisticasClub.liga_id)
        .filter(Liga.privada.is_(False))
        .group_by(EstadisticasClub.club_id)
        .subquery()
    )

    filas = (
        db.query(
            Club,
            func.coalesce(estadisticas_publicas.c.puntos, 0),
            func.coalesce(estadisticas_publicas.c.goles_a_favor, 0),
            func.coalesce(estadisticas_publicas.c.goles_en_contra, 0),
            func.coalesce(
                estadisticas_publicas.c.diferencia_de_goles,
                0,
            ),
        )
        .outerjoin(
            estadisticas_publicas,
            estadisticas_publicas.c.club_id == Club.id,
        )
        .order_by(
            func.coalesce(estadisticas_publicas.c.puntos, 0).desc(),
            func.coalesce(
                estadisticas_publicas.c.diferencia_de_goles,
                0,
            ).desc(),
            func.coalesce(
                estadisticas_publicas.c.goles_a_favor,
                0,
            ).desc(),
            Club.nombre_club.asc(),
            Club.id.asc(),
        )
        .all()
    )

    return [
        {
            "club_id": club.id,
            "nombre": club.nombre_club,
            "avatar": club.avatar,
            "puntos": puntos,
            "goles_a_favor": goles_a_favor,
            "goles_en_contra": goles_en_contra,
            "diferencia_de_goles": diferencia_de_goles,
        }
        for club, puntos, goles_a_favor, goles_en_contra, diferencia_de_goles
        in filas
    ]
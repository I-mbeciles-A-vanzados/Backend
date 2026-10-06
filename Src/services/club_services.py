from sqlalchemy.orm import Session

from ..models.club import Club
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
from sqlalchemy.orm import Session
from ..models.jugador import Jugador
from ..schemas.jugador_schemas import CreacionJugador

class JugadorExisteError(Exception):
    pass

class DatosJugadorInvalidosError(Exception):
    pass

class PacssPuntosNegativos(Exception):
    pass

class PacssSuperanLimiteError(Exception):
    pass


def check_datos (jugador: CreacionJugador) -> bool:

    return (not jugador.nombre_jugador
            or not jugador.nombre_jugador.strip()
            or jugador.dorsal is None
            or jugador.power is None
            or jugador.agility is None
            or jugador.control is None
            or jugador.speed is None
            or jugador.strength is None)

def check_pacss_negativos (jugador: CreacionJugador) -> bool:

    pacss = (jugador.power,
        jugador.agility,
        jugador.control,
        jugador.speed,
        jugador.strength)

    return (any(pac < 0 for pac in pacss))

def check_pacss_limite (jugador: CreacionJugador)-> bool:
    pacss = (jugador.power,
        jugador.agility,
        jugador.control,
        jugador.speed,
        jugador.strength)

    return (any(pac < 20 or pac > 100 for pac in pacss)
        or (sum(pacss) != 300))


def crear_jugador (datos_jugador: CreacionJugador, club_id: int, db: Session) -> Jugador:

    dataerror = check_datos(datos_jugador)
    
    if dataerror:
        raise DatosJugadorInvalidosError
    
    jugador_existente = (db.query(Jugador).filter(Jugador.id_club==club_id,
                                                Jugador.nombre_jugador == datos_jugador.nombre_jugador,
                                                Jugador.dorsal == datos_jugador.dorsal)
                                            .first())
                                                
    if jugador_existente:
        raise JugadorExisteError

    datanegative = check_pacss_negativos(datos_jugador)

    if datanegative:
        raise PacssPuntosNegativos
    
    datalimit = check_pacss_limite(datos_jugador)

    if datalimit:
        raise PacssSuperanLimiteError

    nuevo_jugador = Jugador(
        nombre_jugador= datos_jugador.nombre_jugador,
        dorsal = datos_jugador.dorsal,
        power = datos_jugador.power,
        agility = datos_jugador.agility,
        control = datos_jugador.control,
        speed = datos_jugador.speed,
        strength = datos_jugador.strength,
        id_club=club_id
    )

    db.add(nuevo_jugador)
    db.commit()
    db.refresh(nuevo_jugador)

    return nuevo_jugador

def obtener_jugadores_por_club(club_id: int, db: Session) -> list[Jugador]:
    return (
        db.query(Jugador)
        .filter(Jugador.id_club == club_id)
        .order_by(Jugador.id)
        .all()
    )
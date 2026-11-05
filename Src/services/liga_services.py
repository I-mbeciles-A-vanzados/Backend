from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from ..models.club import Club
from ..models.comportamiento import Comportamiento
from ..models.jugador import Jugador
from ..models.partido import Partido
from ..models.ligas import ClubesEnLiga, EstadoLiga, Liga, SeleccionLiga
from ..schemas.liga_schemas import CambiarAlineacionRequest, CrearLigaRequest, UnirseLigaRequest
class DatosLigaInvalidosError(Exception):
    pass

class LigaExistenteError(Exception):
    pass

class LigaNoAbandobaleError(Exception):
    pass

class SeleccionInvalidaError(Exception):
    pass

class LigaNoExisteError(Exception):
    pass

class LigaNoDisponibleError(Exception):
    pass

class AccesoLigaDenegadoError(Exception):
    pass

class ContrasenaLigaIncorrectaError(Exception):
    pass

class LigaIniciadaError(Exception):
    pass

class LigaNoEncontradaError(Exception):
    pass

class ClubNoEncontradoError(Exception):
    pass

class ClubNoPerteneceALigaError(Exception):
    pass

class JugadorNoEncontradoError(Exception):
    pass

class CreadorNoPuedeAbandonarError(Exception):
    pass


class LigaNoDisponibleError(Exception):
    pass


class ClubYaInscriptoError(Exception):
    pass

class FixtureYaGeneradoError(Exception):
    pass

class FixtureNoValidoError(Exception):
    pass


def _validar_datos_liga(datos: CrearLigaRequest) -> None:
    if not datos.nombre_liga or not datos.nombre_liga.strip():
        raise DatosLigaInvalidosError("El nombre de la liga es obligatorio")

    if datos.duracion_partido <= 0:
        raise DatosLigaInvalidosError("La duración del partido debe ser mayor a 0")

    if datos.min_equipos < 3:
        raise DatosLigaInvalidosError("El mínimo de equipos debe ser al menos 3")

    if datos.max_equipos < datos.min_equipos:
        raise DatosLigaInvalidosError("El máximo de equipos debe ser mayor o igual al mínimo")

    if not isinstance(datos.privada, bool):
        raise DatosLigaInvalidosError("El campo privada debe ser booleano")

    if datos.privada and (not datos.contrasena or not datos.contrasena.strip()):
        raise DatosLigaInvalidosError(
            "La contraseña es obligatoria para ligas privadas"
        )


def _validar_seleccion(datos_seleccion, club_id: int, usuario_id: int, db: Session) -> None:
    
    titulares = datos_seleccion.titulares
    suplentes = datos_seleccion.suplentes

    if len(titulares) != 3:
        raise SeleccionInvalidaError("La selección debe tener exactamente 3 titulares")

    if len(suplentes) != 3:
        raise SeleccionInvalidaError("La selección debe tener exactamente 3 suplentes")

    seleccionados = titulares + suplentes
    ids_jugadores = [jugador.id_jugador for jugador in seleccionados]

    if len(set(ids_jugadores)) != len(ids_jugadores):
        raise SeleccionInvalidaError("La selección no puede tener jugadores repetidos")

    jugadores = (
        db.query(Jugador)
        .filter(Jugador.id.in_(ids_jugadores), Jugador.id_club == club_id)
        .all()
    )

    if len(jugadores) != len(ids_jugadores):
        raise SeleccionInvalidaError("Todos los jugadores deben pertenecer al club creador")

    ids_comportamientos = {
        jugador.id_comportamiento for jugador in titulares
    }

    if None in ids_comportamientos:
        raise SeleccionInvalidaError("Cada titular debe tener un comportamiento asignado")

    comportamientos = (
        db.query(Comportamiento)
        .filter(
            Comportamiento.id.in_(ids_comportamientos),
            (Comportamiento.id_usuario == usuario_id)
            | (Comportamiento.id_usuario == 0),
        )
        .all()
    )

    if len(comportamientos) != len(ids_comportamientos):
        raise SeleccionInvalidaError(
            "Los comportamientos de los titulares no están disponibles"
        )


def crear_liga(datos: CrearLigaRequest,usuario_id: int,db: Session) -> Liga:
    _validar_datos_liga(datos)

    club = db.get(Club, datos.club_id)

    if club is None:
        raise DatosLigaInvalidosError("El club no existe")

    if club.id_usuario != usuario_id:
        raise DatosLigaInvalidosError("El club no pertenece al usuario")

    _validar_seleccion(datos.seleccion, club.id, usuario_id, db)

    liga_existente = (db.query(Liga).filter(Liga.nombre_liga == datos.nombre_liga.strip()).first())

    if liga_existente:
        raise LigaExistenteError("El nombre de la liga ya existe")

    try:
        liga = Liga(
            nombre_liga=datos.nombre_liga.strip(),
            duracion_partido=datos.duracion_partido,
            min_equipos=datos.min_equipos,
            max_equipos=datos.max_equipos,
            privada=datos.privada,
            contrasena=datos.contrasena,
            estado=EstadoLiga.ABIERTA.value,
            creador_club_id=club.id,
        )
        db.add(liga)
        db.flush()

        db.add(
            ClubesEnLiga(
                liga_id=liga.id,
                club_id=club.id,
                es_creador=True,
            )
        )

        for jugador in datos.seleccion.titulares:
            db.add(
                SeleccionLiga(
                    liga_id=liga.id,
                    club_id=club.id,
                    jugador_id=jugador.id_jugador,
                    es_titular=True,
                    id_comportamiento=jugador.id_comportamiento,
                )
            )

        for jugador in datos.seleccion.suplentes:
            db.add(
                SeleccionLiga(
                    liga_id=liga.id,
                    club_id=club.id,
                    jugador_id=jugador.id_jugador,
                    es_titular=False,
                    id_comportamiento=jugador.id_comportamiento,
                )
            )

        db.commit()
        db.refresh(liga)
    except DatosLigaInvalidosError:
        db.rollback()
        raise
    except SeleccionInvalidaError:
        db.rollback()
        raise
    except LigaExistenteError:
        db.rollback()
        raise
    except SQLAlchemyError as error:
        db.rollback()
        raise DatosLigaInvalidosError("No se pudo crear la liga") from error

    return liga


def unirse_liga(
    datos: UnirseLigaRequest,
    liga_id: int,
    usuario_id: int,
    db: Session,
) -> None:
    liga = db.get(Liga, liga_id)
    if liga is None:
        raise LigaNoExisteError("La liga no existe.")

    club = db.get(Club, datos.club_id)
    if club is None or club.id_usuario != usuario_id:
        raise AccesoLigaDenegadoError(
            "El club no existe o no pertenece al usuario autenticado"
        )

    if liga.privada and datos.contrasena != liga.contrasena:
        raise ContrasenaLigaIncorrectaError("Contraseña de liga incorrecta.")

    if liga.estado == EstadoLiga.LLENA.value:
        raise LigaNoDisponibleError("La liga está llena.")

    if liga.estado != EstadoLiga.ABIERTA.value:
        raise LigaIniciadaError("La liga está iniciada.")

    if (
        db.query(ClubesEnLiga)
        .filter(
            ClubesEnLiga.liga_id == liga.id,
            ClubesEnLiga.club_id == club.id,
        )
        .first()
        is not None
    ):
        raise LigaNoDisponibleError("El club ya pertenece a la liga.")

    equipos_inscritos = (
        db.query(ClubesEnLiga).filter(ClubesEnLiga.liga_id == liga.id).count()
    )
    if equipos_inscritos >= liga.max_equipos:
        raise LigaNoDisponibleError("La liga está llena.")

    _validar_seleccion(datos.seleccion, club.id, usuario_id, db)

    try:
        db.add(
            ClubesEnLiga(
                liga_id=liga.id,
                club_id=club.id,
                es_creador=False,
            )
        )

        for jugador in datos.seleccion.titulares + datos.seleccion.suplentes:
            db.add(
                SeleccionLiga(
                    liga_id=liga.id,
                    club_id=club.id,
                    jugador_id=jugador.id_jugador,
                    es_titular=jugador in datos.seleccion.titulares,
                    id_comportamiento=jugador.id_comportamiento,
                )
            )

        if equipos_inscritos + 1 >= liga.max_equipos:
            liga.estado = EstadoLiga.LLENA.value

        db.commit()
    except SQLAlchemyError as error:
        db.rollback()
        raise DatosLigaInvalidosError(
            "No se pudo guardar la inscripción en la liga"
        ) from error

    
def obtener_todas_las_ligas(db: Session) -> list[Liga]:
    ligas = db.query(Liga).all()
    return ligas

def _generar_enfrentamientos(ids_clubes: list[int]) -> list[list[tuple[int, int]]]:
    clubes = ids_clubes.copy()

    # Si la cantidad de clubes es impar, agregamos un descanso.
    if len(clubes) % 2 != 0:
        clubes.append(None)

    cantidad_clubes = len(clubes)
    total_fechas = cantidad_clubes - 1

    fixture = []

    for _ in range(total_fechas):
        enfrentamientos = []

        # Cada club de la primera mitad juega contra uno de la segunda.
        for i in range(cantidad_clubes // 2):
            club_local = clubes[i]
            club_visitante = clubes[cantidad_clubes - 1 - i]

            # Si alguno es None, ese club tiene fecha libre.
            if club_local is not None and club_visitante is not None:
                enfrentamientos.append((club_local, club_visitante))

        fixture.append(enfrentamientos)

        # Rotamos los clubes, manteniendo fijo el primero.
        clubes = [
            clubes[0],
            clubes[-1],
            *clubes[1:-1]
        ]

    return fixture

def generar_fixture(liga_id: int, db: Session) -> dict:

    liga = db.get(Liga, liga_id)

    if liga is None:
        raise LigaNoExisteError("La liga no existe")

    if liga.estado != EstadoLiga.INICIADA.value:
        raise LigaIniciadaError(
            "Solo se puede generar el fixture de una liga iniciada"
        )

    # Evitar generar el fixture más de una vez.
    fixture_existente = (
        db.query(Partido)
        .filter(Partido.liga_id == liga_id)
        .first()
    )

    if fixture_existente is not None:
        raise FixtureYaGeneradoError(
            "El fixture de esta liga ya fue generado"
        )

    # Obtener todos los clubes inscriptos.
    clubes = (
        db.query(ClubesEnLiga.club_id)
        .filter(ClubesEnLiga.liga_id == liga_id)
        .order_by(ClubesEnLiga.club_id)
        .all()
    )

    ids_clubes = [club.club_id for club in clubes]

    if len(ids_clubes) < 2:
        raise FixtureNoValidoError(
            "Se necesitan al menos dos clubes para generar el fixture"
        )

    # Generar los enfrentamientos.
    fixture = _generar_enfrentamientos(ids_clubes)

    partidos = []

    try:
        for numero_fecha, enfrentamientos in enumerate(fixture, start=1):

            for club_creador_id, club_invitado_id in enfrentamientos:

                partido = Partido(
                    tipo="LIGA",
                    estado="PENDIENTE",
                    club_creador_id=club_creador_id,
                    club_invitado_id=club_invitado_id,
                    liga_id=liga_id,
                    numero_fecha=numero_fecha,
                )

                partidos.append(partido)

        db.add_all(partidos)
        db.commit()

    except SQLAlchemyError as error:
        db.rollback()
        raise DatosLigaInvalidosError(
            "No se pudo guardar el fixture de la liga"
        ) from error

    return {
        "liga_id": liga_id,
        "total_partidos": len(partidos),
        "total_fechas": len(fixture),
    }
def obtener_fixture(liga_id: int, db: Session) -> dict:
    liga = db.get(Liga, liga_id)

    if liga is None:
        raise LigaNoExisteError("La liga no existe")

    partidos = (
        db.query(Partido)
        .filter(Partido.liga_id == liga_id)
        .order_by(
            Partido.numero_fecha.asc(),
            Partido.id.asc(),
        )
        .all()
    )

    fechas = {}

    for partido in partidos:
        numero_fecha = partido.numero_fecha

        if numero_fecha not in fechas:
            fechas[numero_fecha] = []

        fechas[numero_fecha].append({
            "partido_id": partido.id,
            "club_creador_id": partido.club_creador_id,
            "club_invitado_id": partido.club_invitado_id,
            "estado": partido.estado,
        })

    return {
        "liga_id": liga_id,
        "fechas": [
            {
                "numero_fecha": numero_fecha,
                "partidos": partidos_fecha,
            }
            for numero_fecha, partidos_fecha in fechas.items()
        ],
    }

def abandonar_liga(liga_id: int, club_id: int, usuario_id: int, db: Session):
    liga = db.get(Liga, liga_id)
    if liga is None:
        raise LigaNoEncontradaError("La liga no existe")

    # solo se puede abandonar la liga esta ABIERTA o LLENA
    if liga.estado not in (EstadoLiga.ABIERTA.value, EstadoLiga.LLENA.value):
        raise LigaNoAbandobaleError(f"No se puede abanonar una liga en estado '{liga.estado}'")

    club = db.get(Club, club_id)
    if club is None:
        raise ClubNoEncontradoError("El club no existe")

    if liga.creador_club_id == club_id:
        raise CreadorNoPuedeAbandonarError("El creador de la liga no puede abandonarla")

    if club.id_usuario != usuario_id:
        raise DatosLigaInvalidosError("El club no pertenece al usuario")

    relacion = (
        db.query(ClubesEnLiga)
        .filter(
            ClubesEnLiga.liga_id == liga_id,
            ClubesEnLiga.club_id == club_id,
        )
        .first()
    )

    if relacion is None:
        raise ClubNoPerteneceALigaError("El club no pertenece a la liga")

    try:
        db.query(SeleccionLiga).filter(
            SeleccionLiga.liga_id == liga_id,
            SeleccionLiga.club_id == club_id,
        ).delete(synchronize_session=False)

        db.delete(relacion)
        db.flush()

    # si estaba LLENA y ahora hay lugar, vuelve a estar ABIERTA
        cantidad_clubes = (
            db.query(ClubesEnLiga)
            .filter(ClubesEnLiga.liga_id == liga_id)
            .count()
        )

        if liga.estado == EstadoLiga.LLENA.value and cantidad_clubes < liga.max_equipos:
            liga.estado = EstadoLiga.ABIERTA.value
    
        db.commit()
    except SQLAlchemyError as error:
        db.rollback()
        raise DatosLigaInvalidosError("No se pudo abandonar la liga") from error


def cambiar_alineacion(
    liga_id: int,
    club_id: int,
    datos: CambiarAlineacionRequest,
    usuario_id: int,
    db: Session,
) -> dict:
    liga = db.get(Liga, liga_id)
    if liga is None:
        raise LigaNoEncontradaError("La liga no existe")

    club = db.get(Club, club_id)
    if club is None:
        raise ClubNoEncontradoError("El club no existe")

    pertenece = (
        db.query(ClubesEnLiga)
        .filter(
            ClubesEnLiga.liga_id == liga_id,
            ClubesEnLiga.club_id == club_id,
        )
        .first()
    )
    if pertenece is None:
        raise ClubNoPerteneceALigaError("El club no pertenece a la liga")

    if club.id_usuario != usuario_id:
        raise AccesoLigaDenegadoError("El club no pertenece al usuario")

    seleccion_titular = (
        db.query(SeleccionLiga)
        .filter(
            SeleccionLiga.liga_id == liga_id,
            SeleccionLiga.club_id == club_id,
            SeleccionLiga.jugador_id == datos.jugador_titular_id,
        )
        .first()
    )
    seleccion_suplente = (
        db.query(SeleccionLiga)
        .filter(
            SeleccionLiga.liga_id == liga_id,
            SeleccionLiga.club_id == club_id,
            SeleccionLiga.jugador_id == datos.jugador_suplente_id,
        )
        .first()
    )

    if seleccion_titular is None or seleccion_suplente is None:
        raise JugadorNoEncontradoError("Jugador no encontrado en la alineación")

    if seleccion_titular.jugador_id == seleccion_suplente.jugador_id:
        raise SeleccionInvalidaError("Los jugadores seleccionados son el mismo")

    if not seleccion_titular.es_titular:
        raise SeleccionInvalidaError("El primer jugador no es titular")

    if seleccion_suplente.es_titular:
        raise SeleccionInvalidaError("El segundo jugador no es suplente")

    try:
        seleccion_titular.es_titular = False
        seleccion_suplente.es_titular = True
        db.commit()

        selecciones = (
            db.query(SeleccionLiga)
            .filter(
                SeleccionLiga.liga_id == liga_id,
                SeleccionLiga.club_id == club_id,
            )
            .all()
        )
    except SQLAlchemyError as error:
        db.rollback()
        raise DatosLigaInvalidosError("No se pudo actualizar la alineación") from error

    return _construir_respuesta_alineacion(liga_id, club_id, selecciones)


def _construir_respuesta_alineacion(
    liga_id: int, club_id: int, selecciones: list[SeleccionLiga]
) -> dict:
    titulares = []
    suplentes = []
    for seleccion in selecciones:
        item = {
            "jugador_id": seleccion.jugador_id,
            "nombre_jugador": seleccion.jugador.nombre_jugador,
            "id_comportamiento": seleccion.id_comportamiento,
        }
        if seleccion.es_titular:
            titulares.append(item)
        else:
            suplentes.append(item)

    return {
        "liga_id": liga_id,
        "club_id": club_id,
        "titulares": titulares,
        "suplentes": suplentes,
    }

def obtener_clubes_de_liga(liga_id: int, db: Session) -> dict:
    # Verificar que la liga exista.
    liga = db.get(Liga, liga_id)

    if liga is None:
        raise LigaNoExisteError("La liga no existe")

    # Obtener los clubes inscriptos en la liga.
    clubes = (
        db.query(Club)
        .join(
            ClubesEnLiga,
            ClubesEnLiga.club_id == Club.id,
        )
        .filter(ClubesEnLiga.liga_id == liga_id)
        .order_by(Club.id.asc())
        .all()
    )

    return {
        "clubes_liga": [
            {
                "id": club.id,
                "nombre": club.nombre_club,
                "avatar": club.avatar,
            }
            for club in clubes
        ]
    }

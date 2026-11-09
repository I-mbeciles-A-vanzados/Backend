import asyncio
import logging

from ..config.bd import SessionLocal
from ..models.ligas import EstadisticasClub
from ..ws.websocket_manager import websocket_manager
from .partido_service import preparar_partido_liga
from ..partido.direccion.director_del_partido import DURACION_TICK_SEGUNDOS
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session, joinedload
from sqlalchemy import func, select, update

from ..models.club import Club
from ..models.comportamiento import Comportamiento
from ..models.jugador import Jugador
from ..models.partido import Partido, SeleccionPartido
from ..models.ligas import ClubesEnLiga, EstadoLiga, Liga, SeleccionLiga
from ..schemas.liga_schemas import CrearLigaRequest, UnirseLigaRequest, SeleccionClubRequest

logger = logging.getLogger(__name__)

DURACION_PAUSA_ENTRE_FECHAS_SEGUNDOS = 10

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

class InicioLigaNoAutorizadoError(Exception):
    pass

class EstadoLigaNoPermiteInicioError(Exception):
    pass

class CancelacionLigaNoAutorizadaError(Exception):
    pass

class EstadoLigaNoPermiteCancelacionError(Exception):
    pass

class EquiposInsuficientesError(Exception):
    pass

ERROR_ESTADO_INICIO = (
    "La liga ya ha sido iniciada previamente "
    "o se encuentra finalizada"
)

ERROR_MINIMO_EQUIPOS = (
    "La liga no cuenta con el mínimo de equipos "
    "requeridos para iniciar"
)

class FixtureYaGeneradoError(Exception):
    pass

class FixtureNoValidoError(Exception):
    pass

_ligas_en_ejecucion: set[int] = set()
_ESTADO_CANCELACION_EN_CURSO = "CANCELANDO"

def _validar_datos_liga(datos: CrearLigaRequest) -> None:
    if not datos.nombre_liga or not datos.nombre_liga.strip():
        raise DatosLigaInvalidosError("El nombre de la liga es obligatorio")

    if not 1 <= datos.duracion_partido <= 10:
        raise DatosLigaInvalidosError("La duración del partido debe estar entre 1 y 10 minutos")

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


def obtener_ids_ligas_inscritas(club_id: int, db: Session) -> set[int]:
    consulta = select(ClubesEnLiga.liga_id).where(ClubesEnLiga.club_id == club_id)
    return set(db.scalars(consulta))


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
        .options(
            joinedload(Partido.club_creador),
            joinedload(Partido.club_invitado),
        )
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
            "club_creador_nombre": partido.club_creador.nombre_club,
            "club_creador_avatar": partido.club_creador.avatar,
            "club_invitado_nombre": partido.club_invitado.nombre_club,
            "club_invitado_avatar": partido.club_invitado.avatar,
            "estado": partido.estado,
            "goles_club_creador": partido.goles_club_creador,
            "goles_club_invitado": partido.goles_club_invitado,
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


def cancelar_liga(
    liga_id: int,
    usuario_id: int,
    db: Session,
) -> dict[str, int | list[int]]:
    liga = db.get(Liga, liga_id)
    if liga is None:
        raise LigaNoEncontradaError("La liga no existe")

    club_creador = db.get(Club, liga.creador_club_id)
    if club_creador is None or club_creador.id_usuario != usuario_id:
        raise CancelacionLigaNoAutorizadaError(
            "Solo el creador de la liga puede cancelarla"
        )

    estados_permitidos = (
        EstadoLiga.ABIERTA.value,
        EstadoLiga.LLENA.value,
    )
    if liga.estado not in estados_permitidos:
        raise EstadoLigaNoPermiteCancelacionError(
            f"No se puede cancelar una liga en estado '{liga.estado}'"
        )

    club_creador_id = liga.creador_club_id
    try:
        # Reclamar la liga con una transición condicional. Si iniciar_liga ganó
        # la carrera, esta actualización no modifica filas y no se borra nada.
        reclamo = db.execute(
            update(Liga)
            .where(
                Liga.id == liga_id,
                Liga.estado.in_(estados_permitidos),
            )
            .values(estado=_ESTADO_CANCELACION_EN_CURSO)
            .execution_options(synchronize_session=False)
        )
        if reclamo.rowcount != 1:
            db.rollback()
            liga_actual = db.get(Liga, liga_id)
            if liga_actual is None:
                raise LigaNoEncontradaError("La liga no existe")
            raise EstadoLigaNoPermiteCancelacionError(
                f"No se puede cancelar una liga en estado '{liga_actual.estado}'"
            )

        clubes_inscriptos = [
            club_id
            for (club_id,) in (
                db.query(ClubesEnLiga.club_id)
                .filter(ClubesEnLiga.liga_id == liga_id)
                .order_by(ClubesEnLiga.club_id)
                .all()
            )
        ]
        db.query(SeleccionPartido).filter(
            SeleccionPartido.partido_id.in_(
                db.query(Partido.id).filter(Partido.liga_id == liga_id)
            )
        ).delete(synchronize_session=False)
        db.query(Partido).filter(Partido.liga_id == liga_id).delete(
            synchronize_session=False
        )
        db.query(EstadisticasClub).filter(
            EstadisticasClub.liga_id == liga_id
        ).delete(synchronize_session=False)
        db.query(SeleccionLiga).filter(
            SeleccionLiga.liga_id == liga_id
        ).delete(synchronize_session=False)
        db.query(ClubesEnLiga).filter(
            ClubesEnLiga.liga_id == liga_id
        ).delete(synchronize_session=False)
        db.delete(liga)
        db.commit()

    except SQLAlchemyError as error:
        db.rollback()
        try:
            liga_actual = db.get(Liga, liga_id)
        except SQLAlchemyError:
            liga_actual = None

        if liga_actual is not None and liga_actual.estado not in estados_permitidos:
            raise EstadoLigaNoPermiteCancelacionError(
                f"No se puede cancelar una liga en estado '{liga_actual.estado}'"
            ) from error

        raise DatosLigaInvalidosError(
            "No se pudo cancelar la liga"
        ) from error

    return {
        "clubes_inscriptos": clubes_inscriptos,
        "club_creador_id": club_creador_id,
    }


def cambiar_alineacion(
    liga_id: int,
    club_id: int,
    datos: SeleccionClubRequest,
    usuario_id: int,
    db: Session,
) -> None:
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

    _validar_seleccion(datos, club_id, usuario_id, db)

    try:
        db.query(SeleccionLiga).filter(
            SeleccionLiga.liga_id == liga_id,
            SeleccionLiga.club_id == club_id,
        ).delete(synchronize_session=False)

        for jugador in datos.titulares:
            db.add(
                SeleccionLiga(
                    liga_id=liga_id,
                    club_id=club_id,
                    jugador_id=jugador.id_jugador,
                    es_titular=True,
                    id_comportamiento=jugador.id_comportamiento,
                )
            )

        for jugador in datos.suplentes:
            db.add(
                SeleccionLiga(
                    liga_id=liga_id,
                    club_id=club_id,
                    jugador_id=jugador.id_jugador,
                    es_titular=False,
                    id_comportamiento=jugador.id_comportamiento,
                )
            )

        db.commit()
    except SQLAlchemyError as error:
        db.rollback()
        raise DatosLigaInvalidosError("No se pudo actualizar la alineación") from error

def iniciar_liga(
    liga_id: int,
    usuario_id: int,
    db: Session,
) -> dict:
    try:
        liga = db.get(Liga, liga_id)

        if liga is None:
            raise LigaNoExisteError("La liga no existe")

        club_creador = db.get(Club, liga.creador_club_id)

        if (
            club_creador is None
            or club_creador.id_usuario != usuario_id
        ):
            raise InicioLigaNoAutorizadoError(
                "Solo el creador de la liga puede iniciarla"
            )

        estados_permitidos = (
            EstadoLiga.ABIERTA.value,
            EstadoLiga.LLENA.value,
        )

        if liga.estado not in estados_permitidos:
            raise EstadoLigaNoPermiteInicioError(
                ERROR_ESTADO_INICIO
            )

        cantidad_clubes = (
            select(func.count(ClubesEnLiga.id))
            .where(ClubesEnLiga.liga_id == liga_id)
            .scalar_subquery()
        )

        resultado = db.execute(
            update(Liga)
            .where(
                Liga.id == liga_id,
                Liga.estado.in_(estados_permitidos),
                cantidad_clubes >= Liga.min_equipos,
            )
            .values(estado=EstadoLiga.INICIADA.value)
            .execution_options(synchronize_session=False)
        )

        if resultado.rowcount != 1:
            db.refresh(liga)

            if liga.estado not in estados_permitidos:
                raise EstadoLigaNoPermiteInicioError(
                    ERROR_ESTADO_INICIO
                )

            raise EquiposInsuficientesError(
                ERROR_MINIMO_EQUIPOS
            )

        db.commit()

        return {
            "mensaje": "Liga iniciada exitosamente",
            "liga_id": liga_id,
            "estado": EstadoLiga.INICIADA.value,
        }

    except Exception:
        db.rollback()
        raise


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
   

def _datos_club_torneo(club: Club) -> dict:
    return {
        "club_id": club.id,
        "nombre": club.nombre_club,
        "avatar": club.avatar,
    }


def _datos_partido_torneo(partido: Partido) -> dict:
    return {
        "partido_id": partido.id,
        "numero_fecha": partido.numero_fecha,
        "estado": partido.estado,
        "club_creador": _datos_club_torneo(partido.club_creador),
        "club_invitado": _datos_club_torneo(partido.club_invitado),
    }

# construye la tabla de posiciones a partir de los clubes y sus estadisticas
def _datos_posicion(
    club: Club,
    posicion: int,
    estadisticas: EstadisticasClub | None = None,
) -> dict:
    return {
        "posicion": posicion,
        **_datos_club_torneo(club),
        **{
            campo: getattr(estadisticas, campo) if estadisticas is not None else 0
            for campo in (
                "puntos", "partidos_jugados", "victorias", "empates", "derrotas",
                "goles_a_favor", "goles_en_contra", "diferencia_gol",
            )
        },
    }


# tabla en 0, sin estadisticas, solo con los clubes inscriptos
def obtener_clasificacion_inicial(db: Session, liga_id: int) -> list[dict]:
    """Arma la tabla en cero desde los inscriptos, sin crear estadísticas."""
    if db.get(Liga, liga_id) is None:
        raise LigaNoExisteError("La liga no existe")

    clubes = (
        db.query(Club)
        .join(ClubesEnLiga, ClubesEnLiga.club_id == Club.id)
        .filter(ClubesEnLiga.liga_id == liga_id)
        .order_by(Club.id)
        .all()
    )
    return [
        _datos_posicion(club, posicion)
        for posicion, club in enumerate(clubes, start=1)
    ]


def _obtener_clasificacion(db: Session, liga_id: int) -> list[dict]:
    filas = (
        db.query(EstadisticasClub, Club)
        .join(Club, Club.id == EstadisticasClub.club_id)
        .filter(EstadisticasClub.liga_id == liga_id)
        .order_by(
            EstadisticasClub.puntos.desc(),
            EstadisticasClub.diferencia_gol.desc(),
            EstadisticasClub.goles_a_favor.desc(),
            EstadisticasClub.club_id.asc(),
        )
        .all()
    )
    return [
        _datos_posicion(club, posicion, estadisticas)
        for posicion, (estadisticas, club) in enumerate(filas, start=1)
    ]


async def _notificar_torneo(liga_id: int, mensaje: dict) -> None:
    try:
        await websocket_manager.broadcast_a_liga(
            liga_id,
            mensaje,
        )
    except Exception:
        logger.exception(
            "No se pudo publicar %s para la liga %s",
            mensaje.get("event"),
            liga_id,
        )

    if mensaje.get("event") == "liga_finalizada":
        try:
            await websocket_manager.broadcast(mensaje)
        except Exception:
            logger.exception(
                "No se pudo publicar el cierre global de la liga %s",
                liga_id,
            )


def _duracion_liga_en_ticks(minutos: int) -> int:
    """Convierte los minutos de juego de la liga; las pausas se suman aparte."""
    if not 1 <= minutos <= 10:
        raise DatosLigaInvalidosError("La duración del partido debe estar entre 1 y 10 minutos")
    return round(minutos * 60 / DURACION_TICK_SEGUNDOS)


def _preparar_siguiente_fecha(liga_id: int) -> dict:
    with SessionLocal() as db:
        try:
            db.execute(  
                update(Liga)
                .where(Liga.id == liga_id)
                .values(estado=Liga.estado)
                .execution_options(synchronize_session=False)
            )

            liga = db.get(Liga, liga_id)

            if liga is None:
                raise ValueError("La liga no existe")

            if liga.estado == EstadoLiga.FINALIZADA.value:
                db.rollback()
                return {"accion": "nada"}

            if liga.estado != EstadoLiga.INICIADA.value:
                raise ValueError("La liga no está iniciada")

            partidos = (
                db.query(Partido)
                .options(
                    joinedload(Partido.club_creador),
                    joinedload(Partido.club_invitado),
                )
                .filter_by(liga_id=liga_id)
                .order_by(Partido.numero_fecha, Partido.id)
                .all()
            )

            if not partidos:
                raise ValueError("La liga no tiene fixture")

            if any( 
                # rechaza un partido sin fecha o con fecha < a 1
                p.numero_fecha is None or p.numero_fecha < 1
                for p in partidos
            ):
                raise ValueError("El fixture contiene fechas inválidas")

            if any(p.estado == "JUGANDO" for p in partidos):
                raise ValueError(
                    "La liga tiene partidos en ejecución "
                    "o interrumpidos"
                )

            if any(
                p.estado not in {"PENDIENTE", "FINALIZADO"}
                for p in partidos
            ):
                raise ValueError(
                    "El fixture contiene estados no reconocidos"
                )

            # obtener clubes participantes
            clubes = [
                registro.club_id
                for registro in (
                    db.query(ClubesEnLiga)
                    .filter_by(liga_id=liga_id)
                    .all()
                )
            ]

            # qué clubes ya tienen estadisticas
            existentes = {
                registro.club_id
                for registro in (
                    db.query(EstadisticasClub)
                    .filter_by(liga_id=liga_id)
                    .all()
                )
            }

            for club_id in clubes:
                if club_id not in existentes:
                    db.add(
                        EstadisticasClub(
                            liga_id=liga_id,
                            club_id=club_id,
                        )
                    )

            db.flush()

            pendientes = [
                p for p in partidos
                if p.estado == "PENDIENTE"
            ]

            # si no hay partidos pendientes, se busca al campeon
            if not pendientes:
                clasificacion = _obtener_clasificacion(db, liga_id)
                if not clasificacion:
                    raise ValueError(
                        "No hay estadísticas para determinar el campeón"
                    )

                campeon = clasificacion[0]
                liga.estado = EstadoLiga.FINALIZADA.value
                liga.campeon_club_id = campeon["club_id"]
                nombre_liga = liga.nombre_liga

                db.commit()

                return {
                    "accion": "finalizar",
                    "nombre_liga": nombre_liga,
                    "campeon_club_id": campeon["club_id"],
                    "campeon": campeon,
                    "clasificacion": clasificacion,
                }

            # si quedan pendientes, elegir fecha
            numero_fecha = pendientes[0].numero_fecha
            partidos_fecha = [
                p for p in pendientes
                if p.numero_fecha == numero_fecha
            ]

            # comprobar que el club no juegue dos veces
            clubes_fecha = [
                club_id
                for partido in partidos_fecha
                for club_id in (
                    partido.club_creador_id,
                    partido.club_invitado_id,
                )
            ]

            if len(clubes_fecha) != len(set(clubes_fecha)):
                raise ValueError(
                    "Un club aparece más de una vez en la fecha"
                )

            # Prepara los directores
            directores = [] 

            for partido in partidos_fecha:
                partido.estado = "JUGANDO"

                director = preparar_partido_liga(
                    partido,
                    db,
                    _duracion_liga_en_ticks(liga.duracion_partido),
                )
                directores.append(director)

            partidos_publicos = [
                _datos_partido_torneo(partido)
                for partido in partidos_fecha
            ]
            db.commit()

            return {
                "accion": "jugar",
                "numero_fecha": numero_fecha,
                "directores": directores,
                "partidos": partidos_publicos,
            }

        except Exception:
            db.rollback()
            raise


async def _ejecutar_partido_liga(
    liga_id: int,
    director,
) -> None:
    partido_id = director.estado.partido_id

    try:
        await director.jugar() # ejecutar el encuentro
    except Exception:
        with SessionLocal() as db:
            partido = db.get(Partido, partido_id)
            guardado = (
                partido is not None
                and partido.estado == "FINALIZADO"
            )

        if not guardado:
            raise

        logger.exception(
            "El partido %s terminó, pero falló una operación posterior",
            partido_id,
        )

    with SessionLocal() as db:
        partido = db.get(Partido, partido_id)

        if (
            not director.finalizado
            or partido is None
            or partido.estado != "FINALIZADO"
        ):
            raise RuntimeError(
                f"El partido {partido_id} no terminó correctamente"
            )

        resultado = {
            "club_creador_id": partido.club_creador_id,
            "club_invitado_id": partido.club_invitado_id,
            "goles_club_creador": partido.goles_club_creador,
            "goles_club_invitado": partido.goles_club_invitado,
            "club_creador": {
                **_datos_club_torneo(partido.club_creador),
                "goles": partido.goles_club_creador,
            },
            "club_invitado": {
                **_datos_club_torneo(partido.club_invitado),
                "goles": partido.goles_club_invitado,
            },
            "empate": partido.goles_club_creador == partido.goles_club_invitado,
            "ganador_club_id": (
                None
                if partido.goles_club_creador == partido.goles_club_invitado
                else partido.club_creador_id
                if partido.goles_club_creador > partido.goles_club_invitado
                else partido.club_invitado_id
            ),
        }
        numero_fecha = partido.numero_fecha
        clasificacion = _obtener_clasificacion(db, liga_id)

    websocket_manager.eliminar_inicio_partido_liga(partido_id)

    await _notificar_torneo(
        liga_id,
        {
            "event": "fin_partido",
            "liga_id": liga_id,
            "partido_id": partido_id,
            "numero_fecha": numero_fecha,
            "estado": "FINALIZADO",
            "resultado": resultado,
            "clasificacion": clasificacion,
        },
    )


async def ejecutar_liga(liga_id: int) -> None:
    if liga_id in _ligas_en_ejecucion:
        return

    _ligas_en_ejecucion.add(liga_id)

    try:
        while True:
            # cada vuelta consulta qué corresponde hacer
            paso = _preparar_siguiente_fecha(liga_id)

            if paso["accion"] == "nada":
                return

            if paso["accion"] == "finalizar":
                await _notificar_torneo(
                    liga_id,
                    {
                        "event": "liga_finalizada",
                        "liga_id": liga_id,
                        "nombre_liga": paso["nombre_liga"],
                        "estado": EstadoLiga.FINALIZADA.value,
                        "campeon_club_id": paso["campeon_club_id"],
                        "campeon": paso["campeon"],
                        "clasificacion": paso["clasificacion"],
                    },
                )
                return

            await _notificar_torneo(
                liga_id,
                {
                    "event": "inicio_fecha",
                    "liga_id": liga_id,
                    "numero_fecha": paso["numero_fecha"],
                    "partidos": paso["partidos"],
                },
            )

            for partido in paso["partidos"]:
                aviso = {
                    "event": "partido_liga_iniciado",
                    "liga_id": liga_id,
                    **partido,
                }
                for lado in ("club_creador", "club_invitado"):
                    try:
                        await websocket_manager.broadcast_a_club(
                            partido[lado]["club_id"], aviso,
                        )
                    except Exception:
                        logger.exception("No se pudo avisar al club del partido %s", partido["partido_id"])

            resultados = await asyncio.gather(
                *[
                    _ejecutar_partido_liga(liga_id, director)
                    for director in paso["directores"]
                ],
                return_exceptions=True,
            )

            errores = [
                resultado
                for resultado in resultados
                if isinstance(resultado, BaseException)
            ]

            # si hubo algún encuentro fallido, 
            # registra los problemas y detiene el avance
            if errores:
                for error in errores:
                    logger.error(
                        "La liga %s se detuvo: %s",
                        liga_id,
                        error,
                    )
                return

            # La siguiente fecha sigue pendiente durante toda la pausa.
            # Sin partidos pendientes, el cierre de la liga es inmediato.
            with SessionLocal() as db:
                hay_siguiente_fecha = (
                    db.query(Partido.id)
                    .filter_by(liga_id=liga_id, estado="PENDIENTE")
                    .first()
                    is not None
                )

            if hay_siguiente_fecha:
                await asyncio.sleep(DURACION_PAUSA_ENTRE_FECHAS_SEGUNDOS)

    except Exception:
        logger.exception(
            "No se pudo continuar la liga %s",
            liga_id,
        )

    finally:
        _ligas_en_ejecucion.discard(liga_id)


def _generar_fixture_con_sesion(liga_id: int) -> dict:
    with SessionLocal() as db:
        return generar_fixture(liga_id, db)


async def generar_fixture_tras_inicio(liga_id: int) -> None:
    """Guarda el fixture y después ejecuta sus fechas en orden."""
    try:
        resultado = await asyncio.to_thread(_generar_fixture_con_sesion, liga_id)

        logger.info(
            "Fixture generado para la liga %s: %s partidos y %s fechas",
            liga_id,
            resultado["total_partidos"],
            resultado["total_fechas"],
        )

    except FixtureYaGeneradoError:
        logger.info(
            "El fixture de la liga %s ya estaba generado",
            liga_id,
        )
        return

    except Exception:
        logger.exception(
            "No se pudo generar el fixture de la liga %s",
            liga_id,
        )
        return

    await ejecutar_liga(liga_id)

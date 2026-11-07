from sqlalchemy import update
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session, joinedload
from ..config.bd import SessionLocal

from ..models.club import Club
from ..models.comportamiento import Comportamiento
from ..models.jugador import Jugador
from ..models.partido import Partido, SeleccionPartido
from ..schemas.club_schemas import ClubDisponible
from ..schemas.partido_schemas import (
    AmistosoPendienteResponse,
    AmistososPendientesResponse,
    CrearAmistosoRequest,
    UnirseAmistosoRequest,
)
from ..partido.cerebro.cerebro_jugador import CerebroLocal
from ..partido.cerebro.comportamiento.cargador import (
    ErrorDeCargaDeComportamiento,
    cargar_comportamiento,
)
from ..partido.cerebro.comportamiento.primitivas import PRIMITIVAS
from ..partido.direccion.director_del_partido import DirectorDelPartido
from ..partido.engine.motor_de_juego import MotorDeJuego
from ..partido.modelos.cancha import Cancha
from ..partido.modelos.equipo_en_partido import EquipoEnPartido
from ..partido.modelos.estado_partido import EstadoPartido
from ..partido.modelos.jugador_en_partido import (
    JugadorEnPartido,
    Pacss,
)
from .cambio_partido_service import guardar_cambios_aplicados


class RequisitosAmistosoNoCumplidosError(Exception):
    pass


class AmistosoNoExisteError(Exception):
    pass


class AmistosoNoDisponibleError(Exception):
    pass


class AccesoAmistosoDenegadoError(Exception):
    pass


class ErrorDeCargaEnPartidoError(Exception):
    pass


class ClubNoExisteError(Exception):
    pass


def obtener_amistosos_pendientes(
    club_id: int,
    usuario_id: int,
    db: Session,
) -> AmistososPendientesResponse:
    club = db.get(Club, club_id)
    if club is None:
        raise ClubNoExisteError("El club no existe")

    if club.id_usuario != usuario_id:
        raise AccesoAmistosoDenegadoError("No tienes acceso a este club")

    partidos = (
        db.query(Partido)
        .options(
            joinedload(Partido.club_creador),
            joinedload(Partido.club_invitado),
        )
        .filter(
            Partido.tipo == "AMISTOSO",
            Partido.estado == "PENDIENTE",
            (Partido.club_creador_id == club_id)
            | (Partido.club_invitado_id == club_id),
        )
        .order_by(Partido.id.asc())
        .all()
    )

    respuesta = AmistososPendientesResponse(enviadas=[], recibidas=[])
    for partido in partidos:
        invitacion = AmistosoPendienteResponse(
            amistoso_id=partido.id,
            tipo=partido.tipo,
            estado=partido.estado,
            club_creador=ClubDisponible(
                club_id=partido.club_creador.id,
                nombre=partido.club_creador.nombre_club,
                avatar=partido.club_creador.avatar or "",
            ),
            club_invitado=ClubDisponible(
                club_id=partido.club_invitado.id,
                nombre=partido.club_invitado.nombre_club,
                avatar=partido.club_invitado.avatar or "",
            ),
        )
        if partido.club_creador_id == club_id:
            respuesta.enviadas.append(invitacion)
        else:
            respuesta.recibidas.append(invitacion)

    return respuesta


def crear_amistoso(
    datos: CrearAmistosoRequest,
    usuario_id: int,
    db: Session,
) -> Partido:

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

    comportamiento_propio = (
        db.query(Comportamiento)
        .filter(
            Comportamiento.id_usuario == usuario_id
        )
        .first()
    )

    comportamiento_default = (
        db.query(Comportamiento)
        .filter(
            Comportamiento.id_usuario == 0
        )
        .first()
    )

    if (
        comportamiento_propio is None
        and comportamiento_default is None
    ):
        raise RequisitosAmistosoNoCumplidosError(
            "No tienes comportamientos disponibles"
        )

    amistoso = Partido(
        tipo="AMISTOSO",
        estado="PENDIENTE",
        club_creador_id=club_creador.id,
        club_invitado_id=club_invitado.id,
    )

    try:
        db.add(amistoso)
        db.flush()

        jugadores_seleccionados = (
            datos.seleccion.titulares
            + datos.seleccion.suplentes
        )

        if len(datos.seleccion.titulares) != 3:
            raise RequisitosAmistosoNoCumplidosError(
                "La selección debe tener exactamente 3 titulares"
            )

        if len(datos.seleccion.suplentes) != 3:
            raise RequisitosAmistosoNoCumplidosError(
                "La selección debe tener exactamente 3 suplentes"
            )

        ids_jugadores = [
            jugador.id_jugador
            for jugador in jugadores_seleccionados
        ]

        if len(set(ids_jugadores)) != len(ids_jugadores):
            raise RequisitosAmistosoNoCumplidosError(
                "La selección no puede tener jugadores repetidos"
            )

        jugadores = (
            db.query(Jugador)
            .filter(
                Jugador.id.in_(ids_jugadores),
                Jugador.id_club == club_creador.id,
            )
            .all()
        )

        if len(jugadores) != len(ids_jugadores):
            raise RequisitosAmistosoNoCumplidosError(
                "Todos los jugadores deben pertenecer al club creador"
            )

        ids_comportamientos = {
            jugador.id_comportamiento
            for jugador in datos.seleccion.titulares
        }

        if any(
            id_comportamiento is None
            for id_comportamiento in ids_comportamientos
        ):
            raise RequisitosAmistosoNoCumplidosError(
                "Cada titular debe tener un comportamiento asignado"
            )

        comportamientos = (
            db.query(Comportamiento)
            .filter(
                Comportamiento.id.in_(ids_comportamientos),
                (
                    Comportamiento.id_usuario == usuario_id
                )
                | (
                    Comportamiento.id_usuario == 0
                ),
            )
            .all()
        )

        if len(comportamientos) != len(ids_comportamientos):
            raise RequisitosAmistosoNoCumplidosError(
                "Los comportamientos de los titulares "
                "no están disponibles"
            )

        for jugador in jugadores_seleccionados:
            db.add(
                SeleccionPartido(
                    partido_id=amistoso.id,
                    club_id=club_creador.id,
                    jugador_id=jugador.id_jugador,
                    es_titular=(
                        jugador in datos.seleccion.titulares
                    ),
                    id_comportamiento=jugador.id_comportamiento,
                )
            )

        db.commit()
        db.refresh(amistoso)

    except RequisitosAmistosoNoCumplidosError:
        db.rollback()
        raise

    except SQLAlchemyError as error:
        db.rollback()

        raise RequisitosAmistosoNoCumplidosError(
            "No se pudo guardar la selección del amistoso"
        ) from error

    return amistoso


def rechazar_partido(
    partido_id: int,
    usuario_id: int,
    db: Session,
) -> dict:

    partido = db.get(Partido, partido_id)

    if partido is None:
        raise AmistosoNoExisteError(
            "El amistoso no existe"
        )

    if partido.club_invitado.id_usuario != usuario_id:
        raise AmistosoNoExisteError(
            "No tienes acceso a este partido amistoso"
        )

    datos_notificacion = {
        "amistoso_id": partido.id,
        "estado": "RECHAZADO",
        "club_creador_id": partido.club_creador_id,
        "club_invitado_id": partido.club_invitado_id,
    }

    db.delete(partido)
    db.commit()

    return datos_notificacion


def unirse_amistoso(
    partido_id: int,
    datos: UnirseAmistosoRequest,
    usuario_id: int,
    db: Session,
) -> DirectorDelPartido:

    partido = db.get(Partido, partido_id)

    if partido is None:
        raise AmistosoNoExisteError(
            "El amistoso no existe"
        )

    if partido.club_invitado.id_usuario != usuario_id:
        raise AccesoAmistosoDenegadoError(
            "No tienes acceso al club invitado de este amistoso"
        )

    if partido.estado != "PENDIENTE":
        raise AmistosoNoDisponibleError(
            "El amistoso ya fue aceptado o finalizó"
        )

    _validar_seleccion(
        datos,
        partido.club_invitado_id,
        usuario_id,
        db,
    )

    try:
        reservada = db.execute(
            update(Partido)
            .where(
                Partido.id == partido_id,
                Partido.estado == "PENDIENTE",
            )
            .values(estado="INICIADO")
        )

        if reservada.rowcount != 1:
            db.rollback()

            raise AmistosoNoDisponibleError(
                "El amistoso ya fue aceptado o finalizó"
            )

        for jugador in datos.titulares + datos.suplentes:
            db.add(
                SeleccionPartido(
                    partido_id=partido_id,
                    club_id=partido.club_invitado_id,
                    jugador_id=jugador.id_jugador,
                    es_titular=(
                        jugador in datos.titulares
                    ),
                    id_comportamiento=(
                        jugador.id_comportamiento
                    ),
                )
            )

        db.flush()

        director = _crear_director(partido, db)

    except AmistosoNoDisponibleError:
        raise

    except ErrorDeCargaDeComportamiento as error:
        db.rollback()

        raise ErrorDeCargaEnPartidoError(
            "No se pudo cargar uno de los comportamientos del partido"
        ) from error

    except SQLAlchemyError as error:
        db.rollback()

        raise RequisitosAmistosoNoCumplidosError(
            "No se pudo guardar la selección del amistoso"
        ) from error

    db.commit()
    db.refresh(partido)

    return director


def _validar_seleccion(
    datos: UnirseAmistosoRequest,
    club_id: int,
    usuario_id: int,
    db: Session,
) -> None:

    if len(datos.titulares) != 3:
        raise RequisitosAmistosoNoCumplidosError(
            "La selección debe tener exactamente 3 titulares"
        )

    if len(datos.suplentes) != 3:
        raise RequisitosAmistosoNoCumplidosError(
            "La selección debe tener exactamente 3 suplentes"
        )

    seleccionados = datos.titulares + datos.suplentes

    ids_jugadores = [
        jugador.id_jugador
        for jugador in seleccionados
    ]

    if len(set(ids_jugadores)) != len(ids_jugadores):
        raise RequisitosAmistosoNoCumplidosError(
            "La selección no puede tener jugadores repetidos"
        )

    jugadores = (
        db.query(Jugador)
        .filter(
            Jugador.id.in_(ids_jugadores),
            Jugador.id_club == club_id,
        )
        .all()
    )

    if len(jugadores) != len(ids_jugadores):
        raise RequisitosAmistosoNoCumplidosError(
            "Todos los jugadores deben pertenecer al club invitado"
        )

    ids_comportamientos = {
        jugador.id_comportamiento
        for jugador in datos.titulares
    }

    if None in ids_comportamientos:
        raise RequisitosAmistosoNoCumplidosError(
            "Cada titular debe tener un comportamiento asignado"
        )

    comportamientos = (
        db.query(Comportamiento)
        .filter(
            Comportamiento.id.in_(ids_comportamientos),
            (
                Comportamiento.id_usuario == usuario_id
            )
            | (
                Comportamiento.id_usuario == 0
            ),
        )
        .all()
    )

    if len(comportamientos) != len(ids_comportamientos):
        raise RequisitosAmistosoNoCumplidosError(
            "Los comportamientos de los titulares "
            "no están disponibles"
        )


def _crear_director(
    partido: Partido,
    db: Session,
) -> DirectorDelPartido:
    """
    Construye el estado del partido y carga los comportamientos
    de los titulares en cada JugadorEnPartido.

    El director obtiene los comportamientos directamente desde
    los jugadores; no mantiene una asignación separada.
    """

    selecciones = (
        db.query(SeleccionPartido)
        .filter(
            SeleccionPartido.partido_id == partido.id
        )
        .all()
    )

    jugadores = {
        jugador.id: jugador
        for jugador in (
            db.query(Jugador)
            .filter(
                Jugador.id.in_([
                    seleccion.jugador_id
                    for seleccion in selecciones
                ])
            )
            .all()
        )
    }

    equipos = []

    for club_id, arco_propio, arco_contrincante in (
        (
            partido.club_creador_id,
            Cancha.arco_izquierdo,
            Cancha.arco_derecho,
        ),
        (
            partido.club_invitado_id,
            Cancha.arco_derecho,
            Cancha.arco_izquierdo,
        ),
    ):

        jugadores_del_club = [
            seleccion
            for seleccion in selecciones
            if seleccion.club_id == club_id
        ]

        en_partido = []
        indice_titular = 0

        for seleccion in jugadores_del_club:

            jugador = jugadores[seleccion.jugador_id]

            if seleccion.es_titular:

                profundidad = (10, 20, 30)[indice_titular]
                indice_titular += 1

                posicion_inicial = (
                    (
                        profundidad
                        if club_id == partido.club_creador_id
                        else 100 - profundidad
                    ),
                    25,
                )

                comportamiento_cargado = cargar_comportamiento(
                    seleccion.id_comportamiento,
                    PRIMITIVAS,
                )

            else:
                # Los suplentes no participan en la ejecución actual.
                posicion_inicial = (0, 0)
                comportamiento_cargado = None

            en_partido.append(
                JugadorEnPartido(
                    id_jugador=jugador.id,
                    pacss=Pacss(
                        jugador.power,
                        jugador.agility,
                        jugador.control,
                        jugador.speed,
                        jugador.strength,
                    ),
                    posicion_inicial=posicion_inicial,
                    es_titular=seleccion.es_titular,
                    id_comportamiento=seleccion.id_comportamiento,
                    comportamiento_cargado=comportamiento_cargado,
                    dorsal=jugador.dorsal,
                    nombre_jugador=jugador.nombre_jugador,
                    seleccion_partido_id=seleccion.id,
                )
            )

        club = db.get(Club, club_id)

        if club is None:
            raise RequisitosAmistosoNoCumplidosError(
                f"El club con id {club_id} no existe"
            )

        equipos.append(
            EquipoEnPartido(
                club_id,
                en_partido,
                arco_propio,
                arco_contrincante,
                nombre_club=club.nombre_club,
                avatar=club.avatar,
            )
        )

    estado = EstadoPartido(
        equipos[0],
        equipos[1],
        Cancha.mediocampo,
        partido.id,
    )

    posiciones_saque = {
        jugador.id_jugador: jugador.posicion_tick
        for equipo in equipos
        for jugador in equipo.jugadores
    }

    partido_id = partido.id

    def guardar_cambios(cambios):
        with SessionLocal() as sesion:
            guardar_cambios_aplicados(sesion, partido_id, cambios)

    director = DirectorDelPartido(
        estado=estado,
        cerebro=CerebroLocal(),
        motor=MotorDeJuego(),
        total_ticks_partido=600,
        posicion_pelota_saque=Cancha.mediocampo,
        posiciones_jugadores_saque=posiciones_saque,
        selecciones_por_jugador={
            seleccion.jugador_id: seleccion.id
            for seleccion in selecciones
        },
        guardar_cambios=guardar_cambios,
    )
    return director

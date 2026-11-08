from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import pytest

from Src.models.ligas import ClubesEnLiga  # noqa: F401
from Src.models.partido import Partido
from Src.schemas.partido_schemas import (
    CrearAmistosoRequest,
    JugadorSeleccionRequest,
    SeleccionClubRequest,
    UnirseAmistosoRequest,
)
from Src.partido.cerebro.comportamiento.cargador import (
    ErrorDeCargaDeComportamiento,
)
from Src.services.partido_service import (
    ErrorDeCargaEnPartidoError,
    RequisitosAmistosoNoCumplidosError,
    TICKS_PARTIDO_AMISTOSO,
    _crear_director,
    _posicion_inicial_titular,
    unirse_amistoso,
    crear_amistoso,
    AmistosoNoExisteError,
    rechazar_partido,
)
from Src.models.partido import (
    Partido,
    SeleccionPartido,
)


@pytest.fixture
def datos_amistoso():
    return CrearAmistosoRequest(
        id_creador=10,
        id_invitado=20,
        seleccion=SeleccionClubRequest(
            titulares=[
                JugadorSeleccionRequest(
                    id_jugador=jugador_id,
                    id_comportamiento=1,
                )
                for jugador_id in (1, 2, 3)
            ],
            suplentes=[
                JugadorSeleccionRequest(id_jugador=jugador_id)
                for jugador_id in (4, 5, 6)
            ],
        ),
    )


@pytest.mark.parametrize(
    ("es_creador", "posiciones"),
    [
        (True, ((10, 15), (20, 25), (10, 35))),
        (False, ((90, 15), (80, 25), (90, 35))),
    ],
)
def test_formacion_inicial_de_titulares_es_triangular(es_creador, posiciones):
    obtenidas = tuple(
        _posicion_inicial_titular(indice, es_creador)
        for indice in range(3)
    )

    assert obtenidas == posiciones


def test_director_de_amistoso_recibe_duracion_y_callback_de_cierre():
    partido = SimpleNamespace(
        id=1,
        tipo="AMISTOSO",
        club_creador_id=10,
        club_invitado_id=20,
    )
    selecciones = []
    jugadores = []
    for club_id, primer_id in ((10, 1), (20, 7)):
        for indice in range(6):
            id_jugador = primer_id + indice
            es_titular = indice < 3
            selecciones.append(SimpleNamespace(
                id=len(selecciones) + 1,
                jugador_id=id_jugador,
                club_id=club_id,
                es_titular=es_titular,
                id_comportamiento=1 if es_titular else None,
            ))
            jugadores.append(SimpleNamespace(
                id=id_jugador,
                power=60,
                agility=60,
                control=60,
                speed=60,
                strength=60,
                dorsal=indice + 1,
                nombre_jugador=f"Jugador {id_jugador}",
            ))

    consulta_selecciones = MagicMock()
    consulta_selecciones.filter.return_value.all.return_value = selecciones
    consulta_jugadores = MagicMock()
    consulta_jugadores.filter.return_value.all.return_value = jugadores
    db = MagicMock()
    db.query.side_effect = [consulta_selecciones, consulta_jugadores]
    db.get.side_effect = [
        SimpleNamespace(id=10, nombre_club="Creador", avatar=""),
        SimpleNamespace(id=20, nombre_club="Invitado", avatar=""),
    ]
    db_finalizacion = MagicMock()
    db_finalizacion.__enter__.return_value = db_finalizacion
    db_finalizacion.execute.return_value.rowcount = 1

    with patch(
        "Src.services.partido_service.cargar_comportamiento",
        return_value=MagicMock(),
    ), patch(
        "Src.services.partido_service.MotorDeJuego",
    ), patch(
        "Src.services.partido_service.DirectorDelPartido",
    ) as crear_director, patch(
        "Src.services.partido_service.SessionLocal",
        return_value=db_finalizacion,
    ):
        _crear_director(partido, db)
        actualizar_estado = crear_director.call_args.kwargs[
            "actualizar_estado_partido"
        ]
        actualizar_estado("FINALIZADO")

    assert crear_director.call_args.kwargs["tipo_partido"] == "AMISTOSO"
    assert crear_director.call_args.kwargs["liga_id"] is None
    assert crear_director.call_args.kwargs["total_ticks_partido"] == (
        TICKS_PARTIDO_AMISTOSO
    )
    db_finalizacion.execute.assert_called_once()
    db_finalizacion.commit.assert_called_once_with()


def preparar_db_valida():
    db = MagicMock()

    club_creador = SimpleNamespace(
        id=10,
        id_usuario=1,
    )
    club_invitado = SimpleNamespace(
        id=20,
        id_usuario=2,
    )

    db.get.side_effect = [
        club_creador,
        club_invitado,
    ]

    consulta_jugadores = MagicMock()
    consulta_jugadores.filter.return_value.count.return_value = 6

    consulta_comportamiento_propio = MagicMock()
    consulta_comportamiento_propio.filter.return_value.first.return_value = (
        MagicMock()
    )

    db.query.side_effect = [
        consulta_jugadores,
        consulta_comportamiento_propio,
    ]

    return db, club_creador, club_invitado


def test_crear_amistoso_falla_si_el_club_creador_no_existe(
    datos_amistoso,
):
    db = MagicMock()
    db.get.return_value = None

    with pytest.raises(
        RequisitosAmistosoNoCumplidosError,
        match="El club creador no existe",
    ):
        crear_amistoso(datos_amistoso, 1, db)

    db.add.assert_not_called()
    db.commit.assert_not_called()


def test_crear_amistoso_falla_si_el_club_invitado_no_existe(
    datos_amistoso,
):
    db = MagicMock()

    db.get.side_effect = [
        SimpleNamespace(id=10, id_usuario=1),
        None,
    ]

    with pytest.raises(
        RequisitosAmistosoNoCumplidosError,
        match="El club invitado no existe",
    ):
        crear_amistoso(datos_amistoso, 1, db)


def test_crear_amistoso_falla_si_se_invita_al_mismo_club():
    db = MagicMock()

    datos = CrearAmistosoRequest(
        id_creador=10,
        id_invitado=10,
        seleccion=SeleccionClubRequest(),
    )

    db.get.side_effect = [
        SimpleNamespace(id=10, id_usuario=1),
        SimpleNamespace(id=10, id_usuario=2),
    ]

    with pytest.raises(
        RequisitosAmistosoNoCumplidosError,
        match="No puedes invitar al mismo club",
    ):
        crear_amistoso(datos, 1, db)


def test_crear_amistoso_falla_si_la_seleccion_no_tiene_tres_titulares(
    datos_amistoso,
):
    db = MagicMock()

    db.get.side_effect = [
        SimpleNamespace(id=10, id_usuario=1),
        SimpleNamespace(id=20, id_usuario=2),
    ]

    datos_amistoso.seleccion.titulares = []

    with pytest.raises(
        RequisitosAmistosoNoCumplidosError,
        match="exactamente 3 titulares",
    ):
        crear_amistoso(datos_amistoso, 1, db)


def test_crear_amistoso_falla_si_no_hay_comportamientos_disponibles(
    datos_amistoso,
):
    db = MagicMock()

    db.get.side_effect = [
        SimpleNamespace(id=10, id_usuario=1),
        SimpleNamespace(id=20, id_usuario=2),
    ]

    consulta_comportamiento_propio = MagicMock()
    consulta_comportamiento_propio.filter.return_value.first.return_value = None

    consulta_comportamiento_default = MagicMock()
    consulta_comportamiento_default.filter.return_value.first.return_value = None

    db.query.side_effect = [
        consulta_comportamiento_propio,
        consulta_comportamiento_default,
    ]

    with pytest.raises(
        RequisitosAmistosoNoCumplidosError,
        match="No tienes comportamientos disponibles",
    ):
        crear_amistoso(datos_amistoso, 1, db)


def test_rechazar_amistoso_elimina_el_amistoso_y_devuelve_datos_correctos():
    db = MagicMock()

    club_creador = SimpleNamespace(id=10, id_usuario=1, nombre="FC Barcelona")
    club_invitado = SimpleNamespace(id=20, id_usuario=2, nombre="Real Madrid")

    partido = SimpleNamespace(
        id=7,
        tipo="AMISTOSO",
        estado="PENDIENTE",
        club_creador_id=10,
        club_invitado_id=20,
        club_creador=club_creador,
        club_invitado=club_invitado,
    )

    db.get.return_value = partido

    resultado = rechazar_partido(partido_id=7, usuario_id=2, db=db)

    db.delete.assert_called_once_with(partido)
    db.commit.assert_called_once()

    assert resultado == {
        "amistoso_id": 7,
        "estado": "RECHAZADO",
        "club_creador_id": 10,
        "club_invitado_id": 20,
    }


def test_rechazar_partido_falla_si_no_existe():
    db = MagicMock()
    db.get.return_value = None

    with pytest.raises(
        AmistosoNoExisteError,
        match="no existe",
    ):
        rechazar_partido(
            partido_id=999,
            usuario_id=2,
            db=db,
        )

    db.delete.assert_not_called()
    db.commit.assert_not_called()


def test_unirse_amistoso_guarda_la_seleccion_y_cambia_el_estado():
    db = MagicMock()
    club_invitado = SimpleNamespace(id_usuario=2)
    partido = SimpleNamespace(
        id=7,
        estado="PENDIENTE",
        club_creador_id=10,
        club_invitado_id=20,
        club_invitado=club_invitado,
    )
    datos = UnirseAmistosoRequest(
        titulares=[
            JugadorSeleccionRequest(
                id_jugador=jugador_id,
                id_comportamiento=1,
            )
            for jugador_id in (11, 12, 13)
        ],
        suplentes=[
            JugadorSeleccionRequest(id_jugador=jugador_id)
            for jugador_id in (14, 15, 16)
        ],
    )
    reserva = MagicMock(rowcount=1)
    director = MagicMock()
    db.get.return_value = partido
    db.execute.return_value = reserva

    with patch(
        "Src.services.partido_service._validar_seleccion"
    ) as validar_mock, patch(
        "Src.services.partido_service._crear_director",
        return_value=director,
    ) as crear_director_mock:
        resultado = unirse_amistoso(7, datos, 2, db)

    validar_mock.assert_called_once_with(datos, 20, 2, db)
    assert db.add.call_count == 6
    db.flush.assert_called_once()
    crear_director_mock.assert_called_once_with(partido, db)
    db.commit.assert_called_once()
    db.refresh.assert_called_once_with(partido)
    assert resultado is director


def test_unirse_amistoso_hace_rollback_si_falla_carga_de_comportamiento():
    db = MagicMock()
    club_invitado = SimpleNamespace(id_usuario=2)
    partido = SimpleNamespace(
        id=7,
        estado="PENDIENTE",
        club_creador_id=10,
        club_invitado_id=20,
        club_invitado=club_invitado,
    )
    datos = UnirseAmistosoRequest(
        titulares=[
            JugadorSeleccionRequest(
                id_jugador=jugador_id,
                id_comportamiento=1,
            )
            for jugador_id in (11, 12, 13)
        ],
        suplentes=[
            JugadorSeleccionRequest(id_jugador=jugador_id)
            for jugador_id in (14, 15, 16)
        ],
    )
    reserva = MagicMock(rowcount=1)
    db.get.return_value = partido
    db.execute.return_value = reserva

    with patch(
        "Src.services.partido_service._validar_seleccion"
    ) as validar_mock, patch(
        "Src.services.partido_service._crear_director",
        side_effect=ErrorDeCargaDeComportamiento(
            1, "Comportamiento 1", "código inválido"
        ),
    ) as crear_director_mock:
        with pytest.raises(
            ErrorDeCargaEnPartidoError,
            match="No se pudo cargar uno de los comportamientos del partido",
        ):
            unirse_amistoso(7, datos, 2, db)

    validar_mock.assert_called_once_with(datos, 20, 2, db)
    assert db.add.call_count == 6
    db.flush.assert_called_once()
    crear_director_mock.assert_called_once_with(partido, db)
    db.rollback.assert_called_once()
    db.commit.assert_not_called()

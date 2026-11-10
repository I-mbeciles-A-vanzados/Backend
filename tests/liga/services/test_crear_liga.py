# tests/liga/services/test_crear_liga.py
from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest
from sqlalchemy.exc import SQLAlchemyError

from Src.schemas.liga_schemas import (
	CrearLigaRequest,
	JugadorSeleccionRequest,
	SeleccionClubRequest,
	UnirseLigaRequest,
)
from Src.models.ligas import ClubesEnLiga, EstadoLiga, SeleccionLiga
from Src.services.liga_services import (
	AccesoLigaDenegadoError,
	ContrasenaLigaIncorrectaError,
	DatosLigaInvalidosError,
	LigaExistenteError,
	LigaIniciadaError,
	LigaNoExisteError,
	LigaNoDisponibleError,
	SeleccionInvalidaError,
	LigaNoEncontradaError,
	ClubNoEncontradoError,
	LigaNoAbandobaleError,
	CreadorNoPuedeAbandonarError,
	ClubNoPerteneceALigaError,
	crear_liga,
	unirse_liga,
	obtener_todas_las_ligas,
	abandonar_liga,
)


def crear_datos_liga():
	return CrearLigaRequest(
		nombre_liga=" Liga Apertura ",
		duracion_partido=5,
		min_equipos=3,
		max_equipos=8,
		privada=False,
		club_id=10,
		seleccion={
			"titulares": [
				{"id_jugador": jugador_id, "id_comportamiento": 1}
				for jugador_id in (1, 2, 3)
			],
			"suplentes": [
				{"id_jugador": jugador_id}
				for jugador_id in (4, 5, 6)
			],
		},
	)


def preparar_db_valida():
	db = MagicMock()
	db.get.return_value = SimpleNamespace(id=10, id_usuario=1)

	consulta_jugadores = MagicMock()
	consulta_jugadores.filter.return_value.all.return_value = [
		SimpleNamespace(id=jugador_id, id_club=10)
		for jugador_id in range(1, 7)
	]

	consulta_comportamientos = MagicMock()
	consulta_comportamientos.filter.return_value.all.return_value = [
		SimpleNamespace(id=1, id_usuario=1)
	]

	consulta_liga = MagicMock()
	consulta_liga.filter.return_value.first.return_value = None

	db.consulta_jugadores = consulta_jugadores
	db.consulta_comportamientos = consulta_comportamientos
	db.consulta_liga = consulta_liga
	db.query.side_effect = [
		consulta_jugadores,
		consulta_comportamientos,
		consulta_liga,
	]
	return db


def preparar_db_abandono(
    estado="ABIERTA",
    usuario_club=1,
    creador_club_id=10,
    relacion_existente=True,
    cantidad_clubes=2,
):
    db = MagicMock()

    liga = SimpleNamespace(
        id=1,
        estado=estado,
        creador_club_id=creador_club_id,
        max_equipos=8,
    )

    club = SimpleNamespace(
        id=20,
        id_usuario=usuario_club,
    )

    relacion = (
        SimpleNamespace(liga_id=1, club_id=20)
        if relacion_existente
        else None
    )

    db.get.side_effect = [liga, club]

    consulta_relacion = MagicMock()
    consulta_relacion.filter.return_value.first.return_value = relacion

    consulta_seleccion = MagicMock()
    consulta_seleccion.filter.return_value.delete.return_value = 1

    consulta_cantidad = MagicMock()
    consulta_cantidad.filter.return_value.count.return_value = cantidad_clubes

    db.query.side_effect = [
        consulta_relacion,
        consulta_seleccion,
        consulta_cantidad,
    ]

    return db, liga, relacion


def crear_datos_union(club_id=20, contrasena=None):
	return UnirseLigaRequest(
		club_id=club_id,
		contrasena=contrasena,
		seleccion={
			"titulares": [
				{"id_jugador": jugador_id, "id_comportamiento": 1}
				for jugador_id in (1, 2, 3)
			],
			"suplentes": [
				{"id_jugador": jugador_id}
				for jugador_id in (4, 5, 6)
			]
		}
	)


def preparar_db_union(privada=False, contrasena=None):
	db = MagicMock()
	liga = SimpleNamespace(
		id=7,
		privada=privada,
		contrasena=contrasena,
		estado="ABIERTA",
		max_equipos=8
	)
	club = SimpleNamespace(id=20, id_usuario=1)
	db.get.side_effect = [liga, club]

	membresias = MagicMock()
	membresias.filter.return_value.first.return_value = None
	membresias.filter.return_value.count.return_value = 1
	consulta_jugadores = MagicMock()
	consulta_jugadores.filter.return_value.all.return_value = [
		SimpleNamespace(id=jugador_id, id_club=20)
		for jugador_id in range(1, 7)
	]
	consulta_comportamientos = MagicMock()
	consulta_comportamientos.filter.return_value.all.return_value = [
		SimpleNamespace(id=1, id_usuario=1)
	]
	db.query.side_effect = [
		membresias,
		membresias,
		consulta_jugadores,
		consulta_comportamientos
	]
	return db, liga


# ---------------------------------------------------------------------------
# Tests de crear_liga
# ---------------------------------------------------------------------------

def test_crear_liga_guarda_liga_y_seleccion_correctamente():
	db = preparar_db_valida()

	resultado = crear_liga(crear_datos_liga(), 1, db)

	assert resultado.nombre_liga == "Liga Apertura"
	assert resultado.estado == "ABIERTA"
	assert resultado.creador_club_id == 10
	db.commit.assert_called_once_with()
	db.refresh.assert_called_once_with(resultado)

	registros = [llamada.args[0] for llamada in db.add.call_args_list]
	assert sum(isinstance(registro, ClubesEnLiga) for registro in registros) == 1
	selecciones = [
		registro
		for registro in registros
		if isinstance(registro, SeleccionLiga)
	]
	assert len(selecciones) == 6
	assert sum(seleccion.es_titular for seleccion in selecciones) == 3
	assert sum(not seleccion.es_titular for seleccion in selecciones) == 3


@pytest.mark.parametrize(
	("campo", "valor", "mensaje"),
	[
		("nombre_liga", "   ", "El nombre de la liga es obligatorio"),
		("duracion_partido", 0, "La duración del partido debe estar entre 1 y 10 minutos"),
		("duracion_partido", 11, "La duración del partido debe estar entre 1 y 10 minutos"),
		("min_equipos", 2, "El mínimo de equipos debe ser al menos 3"),
		("max_equipos", 2, "El máximo de equipos debe ser mayor o igual al mínimo"),
	],
)
def test_crear_liga_rechaza_datos_basicos_invalidos(campo, valor, mensaje):
	datos = crear_datos_liga()
	setattr(datos, campo, valor)

	with pytest.raises(DatosLigaInvalidosError, match=mensaje):
		crear_liga(datos, 1, MagicMock())


def test_crear_liga_rechaza_liga_privada_sin_contrasena():
	datos = crear_datos_liga()
	datos.privada = True
	datos.contrasena = "  "

	with pytest.raises(
		DatosLigaInvalidosError,
		match="La contraseña es obligatoria para ligas privadas",
	):
		crear_liga(datos, 1, MagicMock())


@pytest.mark.parametrize(
	"club",
	[None, SimpleNamespace(id=10, id_usuario=2)],
)
def test_crear_liga_rechaza_club_inexistente_o_de_otro_usuario(club):
	db = MagicMock()
	db.get.return_value = club

	with pytest.raises(DatosLigaInvalidosError):
		crear_liga(crear_datos_liga(), 1, db)


@pytest.mark.parametrize(
	("titulares", "suplentes", "mensaje"),
	[
		([], [4, 5, 6], "exactamente 3 titulares"),
		([1, 2, 3], [], "exactamente 3 suplentes"),
		([1, 2, 3], [3, 4, 5], "jugadores repetidos"),
	],
)
def test_crear_liga_rechaza_selecciones_invalidas(
	titulares,
	suplentes,
	mensaje,
):
	datos = crear_datos_liga()
	datos.seleccion = SeleccionClubRequest(
		titulares=[
			JugadorSeleccionRequest(
				id_jugador=jugador_id,
				id_comportamiento=1,
			)
			for jugador_id in titulares
		],
		suplentes=[
			JugadorSeleccionRequest(id_jugador=jugador_id)
			for jugador_id in suplentes
		],
	)

	with pytest.raises(SeleccionInvalidaError, match=mensaje):
		crear_liga(datos, 1, preparar_db_valida())


def test_crear_liga_rechaza_jugador_de_otro_club():
	db = preparar_db_valida()
	db.consulta_jugadores.filter.return_value.all.return_value.pop()

	with pytest.raises(SeleccionInvalidaError, match="pertenecer al club creador"):
		crear_liga(crear_datos_liga(), 1, db)


def test_crear_liga_rechaza_titular_sin_comportamiento():
	datos = crear_datos_liga()
	datos.seleccion.titulares[0].id_comportamiento = None

	with pytest.raises(SeleccionInvalidaError, match="comportamiento asignado"):
		crear_liga(datos, 1, preparar_db_valida())


def test_crear_liga_rechaza_comportamiento_no_disponible():
	db = preparar_db_valida()
	db.consulta_comportamientos.filter.return_value.all.return_value = []

	with pytest.raises(SeleccionInvalidaError, match="no están disponibles"):
		crear_liga(crear_datos_liga(), 1, db)


def test_crear_liga_acepta_comportamiento_del_usuario_sistema():
	db = preparar_db_valida()
	db.consulta_comportamientos.filter.return_value.all.return_value = [
		SimpleNamespace(id=1, id_usuario=0)
	]

	crear_liga(crear_datos_liga(), 1, db)

	db.commit.assert_called_once()


def test_crear_liga_rechaza_nombre_duplicado():
	db = preparar_db_valida()
	db.consulta_liga.filter.return_value.first.return_value = SimpleNamespace(id=99)

	with pytest.raises(LigaExistenteError, match="El nombre de la liga ya existe"):
		crear_liga(crear_datos_liga(), 1, db)

	db.rollback.assert_not_called()
	db.commit.assert_not_called()


def test_crear_liga_hace_rollback_si_falla_la_persistencia():
	db = preparar_db_valida()
	db.commit.side_effect = SQLAlchemyError("fallo de base de datos")

	with pytest.raises(DatosLigaInvalidosError, match="No se pudo crear la liga"):
		crear_liga(crear_datos_liga(), 1, db)

	db.rollback.assert_called_once()


# ---------------------------------------------------------------------------
# Tests de unirse_liga
# ---------------------------------------------------------------------------

def test_unirse_liga_verifica_contrasena_de_liga_privada():
	db, _ = preparar_db_union(privada=True, contrasena="secreta")

	with pytest.raises(
		ContrasenaLigaIncorrectaError,
		match="Contraseña de liga incorrecta",
	):
		unirse_liga(crear_datos_union(contrasena="incorrecta"), 7, 1, db)

	db.commit.assert_not_called()


def test_unirse_liga_rechaza_liga_inexistente():
	db = MagicMock()
	db.get.return_value = None

	with pytest.raises(LigaNoExisteError, match="La liga no existe"):
		unirse_liga(crear_datos_union(), 7, 1, db)


@pytest.mark.parametrize(
	"club",
	[None, SimpleNamespace(id=20, id_usuario=2)],
)
def test_unirse_liga_rechaza_club_inexistente_o_de_otro_usuario(club):
	db, _ = preparar_db_union()
	db.get.side_effect = [SimpleNamespace(
		id=7,
		privada=False,
		contrasena=None,
		estado="ABIERTA",
		max_equipos=8,
	), club]

	with pytest.raises(AccesoLigaDenegadoError, match="no existe o no pertenece"):
		unirse_liga(crear_datos_union(), 7, 1, db)


def test_unirse_liga_rechaza_liga_iniciada():
	db, liga = preparar_db_union()
	liga.estado = "EN_CURSO"

	with pytest.raises(LigaIniciadaError, match="La liga está iniciada"):
		unirse_liga(crear_datos_union(), 7, 1, db)


def test_unirse_liga_rechaza_liga_llena():
	db, liga = preparar_db_union()
	db.query.side_effect = None
	membresias = MagicMock()
	membresias.filter.return_value.first.return_value = None
	membresias.filter.return_value.count.return_value = liga.max_equipos
	db.query.return_value = membresias

	with pytest.raises(LigaNoDisponibleError, match="La liga está llena"):
		unirse_liga(crear_datos_union(), 7, 1, db)


def test_unirse_liga_rechaza_liga_en_estado_llena():
	db, liga = preparar_db_union()
	liga.estado = EstadoLiga.LLENA.value

	with pytest.raises(LigaNoDisponibleError, match="La liga está llena"):
		unirse_liga(crear_datos_union(), 7, 1, db)

	db.commit.assert_not_called()


def test_unirse_liga_marca_la_liga_como_llena_al_completar_el_cupo():
	db, liga = preparar_db_union()
	liga.max_equipos = 2  # la fixture cuenta 1 equipo inscrito

	unirse_liga(crear_datos_union(), 7, 1, db)

	assert liga.estado == EstadoLiga.LLENA.value
	db.commit.assert_called_once_with()


def test_unirse_liga_mantiene_la_liga_abierta_si_queda_cupo():
	db, liga = preparar_db_union()

	unirse_liga(crear_datos_union(), 7, 1, db)

	assert liga.estado == EstadoLiga.ABIERTA.value


def test_unirse_liga_guarda_club_y_seleccion():
	db, liga = preparar_db_union()

	resultado = unirse_liga(crear_datos_union(), 7, 1, db)

	assert resultado is None
	db.commit.assert_called_once_with()
	registros = [llamada.args[0] for llamada in db.add.call_args_list]
	assert sum(isinstance(registro, ClubesEnLiga) for registro in registros) == 1
	assert sum(isinstance(registro, SeleccionLiga) for registro in registros) == 6


def test_unirse_liga_rechaza_club_ya_inscrito():
	db, _ = preparar_db_union()
	db.query.side_effect = None
	db.query.return_value.filter.return_value.first.return_value = SimpleNamespace(id=1)

	with pytest.raises(LigaNoDisponibleError, match="ya pertenece a la liga"):
		unirse_liga(crear_datos_union(), 7, 1, db)


def test_unirse_liga_hace_rollback_si_falla_la_persistencia():
	db, _ = preparar_db_union()
	db.commit.side_effect = SQLAlchemyError("fallo de base de datos")

	with pytest.raises(
		DatosLigaInvalidosError,
		match="No se pudo guardar la inscripción en la liga",
	):
		unirse_liga(crear_datos_union(), 7, 1, db)

	db.rollback.assert_called_once()


# ---------------------------------------------------------------------------
# Tests de obtener_todas_las_ligas
# ---------------------------------------------------------------------------

def test_obtener_todas_las_ligas_devuelve_lista_de_ligas():
	db = MagicMock()
	db.query.return_value.all.return_value = [
		SimpleNamespace(
			id=1,
			nombre_liga="Liga 1",
			duracion_partidos=90,
			min_equipos=3,
			max_equipos=8,
			privada=False,
			contrasena=None,
			creador_club_id=10,
			estado="ABIERTA",
		),
		SimpleNamespace(
			id=2,
			nombre_liga="Liga 2",
			duracion_partidos=60,
			min_equipos=4,
			max_equipos=10,
			privada=True,
			contrasena="secreta",
			creador_club_id=20,
			estado="ABIERTA",
		),
	]

	ligas = obtener_todas_las_ligas(db)

	assert len(ligas) == 2
	assert ligas[0].nombre_liga == "Liga 1"
	assert ligas[1].nombre_liga == "Liga 2"
	assert ligas[0].duracion_partidos == 90
	assert ligas[1].duracion_partidos == 60
	assert ligas[0].min_equipos == 3
	assert ligas[1].min_equipos == 4
	assert ligas[0].max_equipos == 8
	assert ligas[1].max_equipos == 10
	assert ligas[0].privada is False
	assert ligas[1].privada is True
	assert ligas[0].contrasena is None
	assert ligas[1].contrasena == "secreta"
	assert ligas[0].creador_club_id == 10
	assert ligas[1].creador_club_id == 20
	assert ligas[0].estado == "ABIERTA"
	assert ligas[1].estado == "ABIERTA"


# ---------------------------------------------------------------------------
# Tests de abandonar_liga
# ---------------------------------------------------------------------------

def test_abandonar_liga_elimina_relacion_y_seleccion():
    db, liga, relacion = preparar_db_abandono()

    abandonar_liga(1, 20, 1, db)

    db.delete.assert_called_once_with(relacion)
    db.flush.assert_called_once_with()
    db.commit.assert_called_once_with()
    db.rollback.assert_not_called()


def test_abandonar_liga_rechaza_liga_inexistente():
    db = MagicMock()
    db.get.return_value = None

    with pytest.raises(
        LigaNoEncontradaError,
        match="La liga no existe",
    ):
        abandonar_liga(1, 20, 1, db)

    db.query.assert_not_called()
    db.commit.assert_not_called()


def test_abandonar_liga_rechaza_estado_no_permitido():
    db = MagicMock()
    db.get.return_value = SimpleNamespace(
        id=1,
        estado="FINALIZADA",
        creador_club_id=10,
        max_equipos=8,
    )

    with pytest.raises(LigaNoAbandobaleError):
        abandonar_liga(1, 20, 1, db)

    db.query.assert_not_called()
    db.commit.assert_not_called()


def test_abandonar_liga_rechaza_al_club_creador():
    db = MagicMock()

    liga = SimpleNamespace(
        id=1,
        estado="ABIERTA",
        creador_club_id=20,
        max_equipos=8,
    )

    club = SimpleNamespace(id=20, id_usuario=1)
    db.get.side_effect = [liga, club]

    with pytest.raises(CreadorNoPuedeAbandonarError):
        abandonar_liga(1, 20, 1, db)

    db.query.assert_not_called()
    db.commit.assert_not_called()


def test_abandonar_liga_reabre_liga_llena_si_queda_lugar():
    db, liga, _ = preparar_db_abandono(
        estado="LLENA",
        cantidad_clubes=7,
    )

    abandonar_liga(1, 20, 1, db)

    assert liga.estado == "ABIERTA"
    db.commit.assert_called_once_with()


def test_abandonar_liga_hace_rollback_si_falla_el_commit():
    db, _, _ = preparar_db_abandono()
    db.commit.side_effect = SQLAlchemyError(
        "Fallo de base de datos"
    )

    with pytest.raises(
        DatosLigaInvalidosError,
        match="No se pudo abandonar la liga",
    ):
        abandonar_liga(1, 20, 1, db)

    db.rollback.assert_called_once_with()

import pytest

from Src.models.ligas import Liga, EstadoLiga, ClubesEnLiga
from Src.models.club import Club
from Src.models.partido import Partido
from Src.models.usuario import Usuario

from Src.services.liga_services import (
    generar_fixture,
    obtener_fixture,
    LigaNoExisteError,
    LigaIniciadaError,
    FixtureYaGeneradoError,
    FixtureNoValidoError,
)

from Src.config.bd import Base

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

@pytest.fixture
def db():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )

    TestingSessionLocal = sessionmaker(
        autocommit=False,
        autoflush=False,
        bind=engine,
    )

    Base.metadata.create_all(bind=engine)

    session = TestingSessionLocal()

    try:
        yield session
    finally:
        session.close()
        Base.metadata.drop_all(bind=engine)
        engine.dispose()

def crear_liga_con_clubes(db, cantidad_clubes, estado=EstadoLiga.INICIADA.value):
    clubes = []

    for i in range(cantidad_clubes):
        club = Club(
            nombre_club=f"Club {i + 1}",
            id_usuario=i + 1,
        )
        db.add(club)
        clubes.append(club)

    db.flush()

    liga = Liga(
        nombre_liga="Liga de prueba",
        duracion_partido=10,
        min_equipos=2,
        max_equipos=10,
        privada=False,
        estado=estado,
        creador_club_id=clubes[0].id,
    )

    db.add(liga)
    db.flush()

    for club in clubes:
        db.add(
            ClubesEnLiga(
                liga_id=liga.id,
                club_id=club.id,
                es_creador=(club.id == clubes[0].id),
            )
        )

    db.commit()

    return liga, clubes


def test_generar_fixture_con_cuatro_clubes(db):
    liga, clubes = crear_liga_con_clubes(db, 4)

    resultado = generar_fixture(liga.id, db)

    partidos = (
        db.query(Partido)
        .filter(Partido.liga_id == liga.id)
        .order_by(Partido.numero_fecha)
        .all()
    )

    assert resultado["liga_id"] == liga.id
    assert resultado["total_partidos"] == 6
    assert resultado["total_fechas"] == 3

    assert len(partidos) == 6


def test_generar_fixture_enfrenta_todos_los_clubes_una_vez(db):
    liga, clubes = crear_liga_con_clubes(db, 4)

    generar_fixture(liga.id, db)

    partidos = (
        db.query(Partido)
        .filter(Partido.liga_id == liga.id)
        .all()
    )

    enfrentamientos = {
        frozenset((p.club_creador_id, p.club_invitado_id))
        for p in partidos
    }

    enfrentamientos_esperados = {
        frozenset((clubes[i].id, clubes[j].id))
        for i in range(4)
        for j in range(i + 1, 4)
    }

    assert enfrentamientos == enfrentamientos_esperados


def test_generar_fixture_no_repite_enfrentamientos(db):
    liga, _ = crear_liga_con_clubes(db, 4)

    generar_fixture(liga.id, db)

    partidos = (
        db.query(Partido)
        .filter(Partido.liga_id == liga.id)
        .all()
    )

    enfrentamientos = [
        frozenset((p.club_creador_id, p.club_invitado_id))
        for p in partidos
    ]

    assert len(enfrentamientos) == len(set(enfrentamientos))


def test_generar_fixture_no_repite_clubes_en_una_fecha(db):
    liga, _ = crear_liga_con_clubes(db, 4)

    generar_fixture(liga.id, db)

    partidos = (
        db.query(Partido)
        .filter(Partido.liga_id == liga.id)
        .all()
    )

    fechas = {}

    for partido in partidos:
        fechas.setdefault(partido.numero_fecha, []).append(partido)

    for partidos_fecha in fechas.values():
        clubes_fecha = []

        for partido in partidos_fecha:
            clubes_fecha.extend([
                partido.club_creador_id,
                partido.club_invitado_id,
            ])

        assert len(clubes_fecha) == len(set(clubes_fecha))


def test_generar_fixture_con_cantidad_impar_de_clubes(db):
    liga, _ = crear_liga_con_clubes(db, 3)

    resultado = generar_fixture(liga.id, db)

    partidos = (
        db.query(Partido)
        .filter(Partido.liga_id == liga.id)
        .all()
    )

    assert resultado["total_partidos"] == 3
    assert resultado["total_fechas"] == 3
    assert len(partidos) == 3

def test_generar_fixture_no_permite_liga_inexistente(db):
    with pytest.raises(LigaNoExisteError):
        generar_fixture(9999, db)

def test_generar_fixture_no_permite_liga_no_iniciada(db):
    liga, _ = crear_liga_con_clubes(
        db,
        4,
        estado=EstadoLiga.ABIERTA.value,
    )

    with pytest.raises(LigaIniciadaError):
        generar_fixture(liga.id, db)

def test_generar_fixture_no_permite_generarlo_dos_veces(db):
    liga, _ = crear_liga_con_clubes(db, 4)

    generar_fixture(liga.id, db)

    with pytest.raises(FixtureYaGeneradoError):
        generar_fixture(liga.id, db)

def test_generar_fixture_no_permite_menos_de_dos_clubes(db):
    liga, _ = crear_liga_con_clubes(db, 1)

    with pytest.raises(FixtureNoValidoError):
        generar_fixture(liga.id, db)

def test_obtener_fixture_devuelve_todos_los_partidos_agrupados_por_fecha(db):
    liga, clubes = crear_liga_con_clubes(db, 4)

    generar_fixture(liga.id, db)

    resultado = obtener_fixture(liga.id, db)

    assert resultado["liga_id"] == liga.id
    assert len(resultado["fechas"]) == 3

    cantidad_partidos = 0

    for numero, fecha in enumerate(resultado["fechas"], start=1):
        assert fecha["numero_fecha"] == numero

        for partido in fecha["partidos"]:
            assert partido["partido_id"] is not None
            assert partido["club_creador_id"] in [c.id for c in clubes]
            assert partido["club_invitado_id"] in [c.id for c in clubes]
            assert partido["club_creador_id"] != partido["club_invitado_id"]
            assert partido["estado"] == "PENDIENTE"

            cantidad_partidos += 1

    assert cantidad_partidos == 6

def test_obtener_fixture_devuelve_fechas_con_dos_partidos_cada_una(db):
    liga, _ = crear_liga_con_clubes(db, 4)

    generar_fixture(liga.id, db)

    resultado = obtener_fixture(liga.id, db)

    for fecha in resultado["fechas"]:
        assert len(fecha["partidos"]) == 2

def test_obtener_fixture_devuelve_lista_vacia_si_no_fue_generado(db):
    liga, _ = crear_liga_con_clubes(db, 4)

    resultado = obtener_fixture(liga.id, db)

    assert resultado == {
        "liga_id": liga.id,
        "fechas": [],
    }

def test_obtener_fixture_no_permite_liga_inexistente(db):
    with pytest.raises(LigaNoExisteError):
        obtener_fixture(9999, db)

def test_obtener_fixture_incluye_nombre_y_avatar_de_cada_club(db):
    liga, clubes = crear_liga_con_clubes(db, 4)
    esperados = {}
    for indice, club in enumerate(clubes):
        club.avatar = f"avatar-{club.id}.png" if indice else None
        esperados[club.id] = (club.nombre_club, club.avatar)
    db.commit()
    generar_fixture(liga.id, db)

    resultado = obtener_fixture(liga.id, db)

    for fecha in resultado["fechas"]:
        for partido in fecha["partidos"]:
            for lado in ("creador", "invitado"):
                nombre, avatar = esperados[partido[f"club_{lado}_id"]]
                assert partido[f"club_{lado}_nombre"] == nombre
                assert partido[f"club_{lado}_avatar"] == avatar

def test_clasificacion_inicial_no_necesita_fixture_ni_estadisticas(db):
    from Src.models.ligas import EstadisticasClub
    from Src.services.liga_services import (
        obtener_clasificacion_inicial, _obtener_clasificacion,
    )

    liga, clubes = crear_liga_con_clubes(db, 3)
    clubes[0].avatar = "primero.png"
    clubes[1].avatar = None
    db.commit()
    # Otro club que no está inscripto no debe aparecer en la tabla.
    db.add(Club(nombre_club="No inscripto", id_usuario=99))
    db.commit()

    tabla = obtener_clasificacion_inicial(db, liga.id)

    assert len(tabla) == 3
    assert [fila["club_id"] for fila in tabla] == [club.id for club in clubes]
    assert [fila["posicion"] for fila in tabla] == [1, 2, 3]
    assert tabla[0]["nombre"] == clubes[0].nombre_club
    assert tabla[0]["avatar"] == "primero.png"
    assert tabla[1]["avatar"] is None
    for fila in tabla:
        assert fila["puntos"] == 0
        assert fila["partidos_jugados"] == 0
        assert fila["victorias"] == fila["empates"] == fila["derrotas"] == 0
        assert fila["goles_a_favor"] == fila["goles_en_contra"] == fila["diferencia_gol"] == 0
    assert db.query(Partido).filter_by(liga_id=liga.id).count() == 0
    assert db.query(EstadisticasClub).filter_by(liga_id=liga.id).count() == 0

    # cuando se creen las estadísticas, la tabla debe conservar el formato.
    for club in clubes:
        db.add(EstadisticasClub(liga_id=liga.id, club_id=club.id))
    db.flush()
    assert _obtener_clasificacion(db, liga.id) == tabla
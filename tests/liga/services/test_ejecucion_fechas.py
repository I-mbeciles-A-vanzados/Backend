import asyncio
import json
from unittest.mock import AsyncMock, Mock

import pytest
from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker

from Src.config.bd import Base
from Src.models.club import Club
from Src.models.comportamiento import Comportamiento
from Src.models.jugador import Jugador
from Src.models.ligas import ClubesEnLiga, EstadisticasClub, Liga, SeleccionLiga
from Src.models.partido import Partido, SeleccionPartido
from Src.models.usuario import Usuario
from Src.partido.cerebro.comportamiento.cargador import ComportamientoCargado
from Src.partido.direccion import director_del_partido as modulo_director
from Src.partido.partidos_activos import obtener
from Src.services import liga_services, partido_service


@pytest.fixture
def torneo(tmp_path, monkeypatch):
    engine = create_engine(
        f"sqlite:///{tmp_path / 'torneo.sqlite'}",
        connect_args={"check_same_thread": False},
    )

    @event.listens_for(engine, "connect")
    def activar_claves_foraneas(conexion, _):
        conexion.execute("PRAGMA foreign_keys=ON")

    Base.metadata.create_all(engine)
    sesiones = sessionmaker(bind=engine, autoflush=False)
    monkeypatch.setattr(liga_services, "SessionLocal", sesiones)
    monkeypatch.setattr(liga_services, "DURACION_PAUSA_ENTRE_FECHAS_SEGUNDOS", 0)
    monkeypatch.setattr(partido_service, "SessionLocal", sesiones)
    monkeypatch.setattr(
        partido_service, "cargar_comportamiento",
        lambda comportamiento_id, _: ComportamientoCargado(
            comportamiento_id, "Quieto", lambda: None,
        ),
    )
    monkeypatch.setattr(modulo_director, "DURACION_TICK_SEGUNDOS", 0)
    monkeypatch.setattr(modulo_director, "DURACION_ENTRETIEMPO_SEGUNDOS", 0)
    monkeypatch.setattr(
        modulo_director.websocket_manager, "broadcast_a_partido", AsyncMock(),
    )
    avisos = AsyncMock()
    monkeypatch.setattr(liga_services.websocket_manager, "broadcast_a_liga", avisos)
    yield sesiones, avisos
    engine.dispose()


def crear_liga(sesiones, cantidad=4, fixture=True):
    with sesiones() as db:
        for club_id in range(1, cantidad + 1):
            db.add(Usuario(id=club_id, nombre=f"Usuario {club_id}",
                           email=f"u{club_id}@test.com", hash_contrasena="hash"))
            db.add(Club(id=club_id, nombre_club=f"Club {club_id}",
                        avatar=f"club{club_id}.png", id_usuario=club_id))
        db.flush()
        db.add(Comportamiento(id=1, id_usuario=1, nombre="Quieto",
                              codigo="def comportamiento():\n    pass\n"))
        liga = Liga(nombre_liga="Torneo", duracion_partido=4,
                    min_equipos=3, max_equipos=cantidad, estado="INICIADA",
                    creador_club_id=1)
        db.add(liga)
        db.flush()
        for club_id in range(1, cantidad + 1):
            db.add(ClubesEnLiga(liga_id=liga.id, club_id=club_id,
                               es_creador=club_id == 1))
            for indice in range(6):
                jugador_id = club_id * 100 + indice
                db.add(Jugador(id=jugador_id, id_club=club_id,
                               nombre_jugador=f"Jugador {jugador_id}",
                               dorsal=indice + 1, power=60, agility=60,
                               control=60, speed=60, strength=60))
            db.flush()
            for indice in range(6):
                db.add(SeleccionLiga(
                    liga_id=liga.id, club_id=club_id,
                    jugador_id=club_id * 100 + indice,
                    es_titular=indice < 3,
                    id_comportamiento=1 if indice < 3 else None,
                ))
        db.commit()
        liga_id = liga.id
        if fixture:
            liga_services.generar_fixture(liga_id, db)
        return liga_id


def mensajes(avisos, nombre):
    return [llamada.args[1] for llamada in avisos.await_args_list
            if llamada.args[1]["event"] == nombre]


@pytest.mark.parametrize("cantidad", [3, 4])
def test_torneo_completo_persiste_y_envia_datos_publicos(torneo, cantidad):
    sesiones, avisos = torneo
    liga_id = crear_liga(sesiones, cantidad)

    async def comprobar_datos_guardados(id_liga, mensaje):
        assert id_liga == liga_id
        json.dumps(mensaje)  
        assert mensaje["liga_id"] == liga_id
        with sesiones() as db:
            partidos = db.query(Partido).filter_by(liga_id=liga_id).all()
            if mensaje["event"] == "inicio_fecha":
                numero = mensaje["numero_fecha"]
                assert all(p.estado == "FINALIZADO" for p in partidos
                           if p.numero_fecha < numero)
                assert all(p.estado == "JUGANDO" for p in partidos
                           if p.numero_fecha == numero)
                assert all(p.estado == "PENDIENTE" for p in partidos
                           if p.numero_fecha > numero)
                assert len(mensaje["partidos"]) == cantidad // 2
                for partido in mensaje["partidos"]:
                    assert partido["estado"] == "JUGANDO"
                    for lado in ("club_creador", "club_invitado"):
                        club = partido[lado]
                        assert club["nombre"] == f"Club {club['club_id']}"
                        assert club["avatar"] == f"club{club['club_id']}.png"
            elif mensaje["event"] == "fin_partido":
                partido = db.get(Partido, mensaje["partido_id"])
                assert partido.estado == "FINALIZADO"
                assert mensaje["resultado"]["empate"] is True
                assert mensaje["resultado"]["ganador_club_id"] is None
                assert mensaje["resultado"]["club_creador"]["goles"] == 0
                assert mensaje["resultado"]["club_invitado"]["avatar"]
                terminados = sum(p.estado == "FINALIZADO" for p in partidos)
                assert sum(e["partidos_jugados"] for e in mensaje["clasificacion"]) == 2 * terminados
            else:
                assert db.get(Liga, liga_id).estado == "FINALIZADA"
                assert all(p.estado == "FINALIZADO" for p in partidos)
                assert mensaje["nombre_liga"] == "Torneo"
                assert mensaje["campeon"] == mensaje["clasificacion"][0]

    avisos.side_effect = comprobar_datos_guardados
    asyncio.run(liga_services.ejecutar_liga(liga_id))

    assert [m["numero_fecha"] for m in mensajes(avisos, "inicio_fecha")] == [1, 2, 3]
    assert len(mensajes(avisos, "fin_partido")) == cantidad * (cantidad - 1) // 2
    cierre = mensajes(avisos, "liga_finalizada")
    assert len(cierre) == 1
    assert cierre[0]["campeon_club_id"] == 1
    assert len(cierre[0]["clasificacion"]) == cantidad
    for fila in cierre[0]["clasificacion"]:
        assert fila["partidos_jugados"] == cantidad - 1
        assert fila["puntos"] == 2 * (cantidad - 1)
        assert fila["empates"] == cantidad - 1
        assert fila["victorias"] == fila["derrotas"] == 0
        assert fila["goles_a_favor"] == fila["goles_en_contra"] == fila["diferencia_gol"] == 0
    assert liga_id not in liga_services._ligas_en_ejecucion
    with sesiones() as db:
        assert db.query(SeleccionPartido).count() == 12 * cantidad * (cantidad - 1) // 2
        for partido in db.query(Partido).all():
            assert obtener(partido.id) is None
    avisos.reset_mock()
    asyncio.run(liga_services.ejecutar_liga(liga_id))
    avisos.assert_not_awaited()


def test_partidos_de_una_fecha_son_concurrentes(torneo, monkeypatch):
    sesiones, _ = torneo
    liga_id = crear_liga(sesiones)
    original = liga_services._ejecutar_partido_liga
    dentro = set()
    iniciados = {}
    barreras = {}

    async def ejecutar(id_liga, director):
        with sesiones() as db:
            fecha = db.get(Partido, director.estado.partido_id).numero_fecha
        assert not dentro or {f for _, f in dentro} == {fecha}
        clave = (director.estado.partido_id, fecha)
        dentro.add(clave)
        iniciados[fecha] = iniciados.get(fecha, 0) + 1
        barrera = barreras.setdefault(fecha, asyncio.Event())
        if iniciados[fecha] == 2:
            barrera.set()
        await asyncio.wait_for(barrera.wait(), timeout=2)
        try:
            await original(id_liga, director)
        finally:
            dentro.remove(clave)

    monkeypatch.setattr(liga_services, "_ejecutar_partido_liga", ejecutar)
    asyncio.run(liga_services.ejecutar_liga(liga_id))
    assert iniciados == {1: 2, 2: 2, 3: 2}
    with sesiones() as db:
        assert db.get(Liga, liga_id).estado == "FINALIZADA"


def test_fixture_fallido_no_inicia_la_ejecucion(torneo, monkeypatch, caplog):
    sesiones, _ = torneo
    liga_id = crear_liga(sesiones, fixture=False)
    ejecutar = AsyncMock()
    monkeypatch.setattr(liga_services, "ejecutar_liga", ejecutar)
    monkeypatch.setattr(liga_services, "generar_fixture", Mock(side_effect=ValueError("Fixture fallido")))
    asyncio.run(liga_services.generar_fixture_tras_inicio(liga_id))
    ejecutar.assert_not_awaited()
    assert "Fixture fallido" in caplog.text


def test_inicio_automatico_genera_y_ejecuta_el_torneo(torneo):
    sesiones, avisos = torneo
    liga_id = crear_liga(sesiones, fixture=False)
    asyncio.run(liga_services.generar_fixture_tras_inicio(liga_id))
    assert len(mensajes(avisos, "fin_partido")) == 6
    with sesiones() as db:
        assert db.get(Liga, liga_id).estado == "FINALIZADA"


def test_avisa_a_cada_club_antes_de_jugar(torneo, monkeypatch):
    sesiones, _ = torneo
    liga_id = crear_liga(sesiones)
    avisos = []
    async def avisar(club_id, mensaje):
        avisos.append((club_id, mensaje))
    monkeypatch.setattr(liga_services.websocket_manager, "broadcast_a_club", avisar)
    original = liga_services._ejecutar_partido_liga
    comprobaciones = []
    async def jugar(id_liga, director):
        comprobaciones.append(len(avisos))
        await original(id_liga, director)
    monkeypatch.setattr(liga_services, "_ejecutar_partido_liga", jugar)
    asyncio.run(liga_services.ejecutar_liga(liga_id))
    assert comprobaciones and comprobaciones[0] == 4
    assert len(avisos) == 12
    for club_id, mensaje in avisos:
        assert mensaje["event"] == "partido_liga_iniciado"
        assert mensaje["liga_id"] == liga_id
        assert club_id in (mensaje["club_creador"]["club_id"], mensaje["club_invitado"]["club_id"])
        assert mensaje["partido_id"]


@pytest.mark.parametrize("falla_lobby", [False, True])
def test_cierre_se_envia_globalmente_aunque_falle_el_lobby(monkeypatch, falla_lobby):
    lobby = AsyncMock(side_effect=RuntimeError("Desconectado") if falla_lobby else None)
    globales = AsyncMock()
    monkeypatch.setattr(liga_services.websocket_manager, "broadcast_a_liga", lobby)
    monkeypatch.setattr(liga_services.websocket_manager, "broadcast", globales)
    mensaje = {"event": "liga_finalizada", "liga_id": 1, "campeon_club_id": 2}

    asyncio.run(liga_services._notificar_torneo(1, mensaje))

    lobby.assert_awaited_once_with(1, mensaje)
    globales.assert_awaited_once_with(mensaje)


def test_inicio_fecha_no_se_envia_globalmente(monkeypatch):
    monkeypatch.setattr(liga_services.websocket_manager, "broadcast_a_liga", AsyncMock())
    globales = AsyncMock()
    monkeypatch.setattr(liga_services.websocket_manager, "broadcast", globales)

    asyncio.run(liga_services._notificar_torneo(1, {"event": "inicio_fecha"}))

    globales.assert_not_awaited()


@pytest.mark.parametrize("minutos,ticks", [(1, 600), (5, 3000), (10, 6000)])
def test_duracion_liga_convierte_minutos_a_ticks(minutos, ticks):
    assert liga_services._duracion_liga_en_ticks(minutos) == ticks


@pytest.mark.parametrize("minutos", [0, -1, 11])
def test_duracion_liga_rechaza_fuera_de_rango(minutos):
    with pytest.raises(liga_services.DatosLigaInvalidosError):
        liga_services._duracion_liga_en_ticks(minutos)


def test_partidos_de_fecha_usan_los_minutos_configurados(torneo):
    sesiones, _ = torneo
    liga_id = crear_liga(sesiones)
    with sesiones() as db:
        db.get(Liga, liga_id).duracion_partido = 2
        db.commit()

    paso = liga_services._preparar_siguiente_fecha(liga_id)

    assert paso["directores"]
    assert all(director._total_ticks_partido == 1200 for director in paso["directores"])
    assert all(director._tipo_partido == "LIGA" for director in paso["directores"])
    assert all(director._liga_id == liga_id for director in paso["directores"])


@pytest.mark.parametrize("cantidad", [3, 4])
def test_pausa_diez_segundos_solo_entre_fechas(torneo, monkeypatch, cantidad):
    sesiones, avisos = torneo
    liga_id = crear_liga(sesiones, cantidad)
    monkeypatch.setattr(liga_services, "DURACION_PAUSA_ENTRE_FECHAS_SEGUNDOS", 10)
    dormir_original = asyncio.sleep
    pausas = []

    async def dormir(segundos):
        if segundos == 10:
            with sesiones() as db:
                partidos = db.query(Partido).filter_by(liga_id=liga_id).all()
                pausas.append({
                    "finalizadas": sorted({p.numero_fecha for p in partidos if p.estado == "FINALIZADO"}),
                    "pendientes": sorted({p.numero_fecha for p in partidos if p.estado == "PENDIENTE"}),
                    "jugando": [p.id for p in partidos if p.estado == "JUGANDO"],
                    "avisos_inicio": len(mensajes(avisos, "inicio_fecha")),
                    "estado_liga": db.get(Liga, liga_id).estado,
                })
        await dormir_original(0)

    monkeypatch.setattr(liga_services.asyncio, "sleep", dormir)
    asyncio.run(liga_services.ejecutar_liga(liga_id))

    assert pausas == [
        {"finalizadas": [1], "pendientes": [2, 3], "jugando": [],
         "avisos_inicio": 1, "estado_liga": "INICIADA"},
        {"finalizadas": [1, 2], "pendientes": [3], "jugando": [],
         "avisos_inicio": 2, "estado_liga": "INICIADA"},
    ]
    assert len(mensajes(avisos, "liga_finalizada")) == 1

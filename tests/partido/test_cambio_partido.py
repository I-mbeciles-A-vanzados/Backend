import asyncio
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock

import pytest

from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from Src.config.bd import Base, get_db
from Src.config.security import obtener_id_usuario_actual
from Src.endpoints.partido_endpoints import router

from Src.models.usuario import Usuario
from Src.models.ligas import Liga, ClubesEnLiga, SeleccionLiga
from Src.models.club import Club
from Src.models.comportamiento import Comportamiento
from Src.models.jugador import Jugador
from Src.models.partido import (
    Partido,
    SeleccionPartido,
)

from Src.services.cambio_partido_service import (
    ERROR_JUGADOR_NO_EXISTE,
    guardar_cambios_aplicados,
)

from Src.services import partido_service
from Src.ws.websocket_partido_mensajes import (
        crear_mensaje_inicio_partido,
        crear_mensaje_tick,
    )

from Src.partido.partidos_activos import eliminar, obtener, registrar
from Src.partido.direccion.director_del_partido import DirectorDelPartido
from Src.partido.direccion import director_del_partido as modulo
from Src.partido.modelos.jugador_en_partido import JugadorEnPartido, Pacss


@pytest.fixture
def entorno(monkeypatch):
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    sesiones = sessionmaker(bind=engine)

    with sesiones() as db:
        db.add(
            Usuario(
                id=1,
                nombre="Usuario",
                email="usuario@test.com",
                hash_contrasena="hash",
            )
        )
        db.flush()

        db.add_all([
            Club(
                id=10,
                nombre_club="clubcito1",
                id_usuario=1,
            ),
            Club(
                id=20,
                nombre_club="visi1",
                id_usuario=2,
            ),
            Comportamiento(
                id=7,
                id_usuario=1,
                nombre="Prueba",
                codigo="PRUEBA",
            ),
        ])
        db.flush()

        for jugador_id, club_id in [
            (1, 10),
            (2, 10),
            (3, 20),
        ]:
            db.add(
                Jugador(
                    id=jugador_id,
                    nombre_jugador=f"Jugador {jugador_id}",
                    dorsal=jugador_id,
                    power=60,
                    agility=60,
                    control=60,
                    speed=60,
                    strength=60,
                    id_club=club_id,
                )
            )

        db.add(
            Partido(
                id=100,
                tipo="AMISTOSO",
                estado="INICIADO",
                club_creador_id=10,
                club_invitado_id=20,
            )
        )
        db.flush()

        db.add_all([
            SeleccionPartido(
                id=123,
                partido_id=100,
                club_id=10,
                jugador_id=1,
                es_titular=True,
                id_comportamiento=7,
            ),
            SeleccionPartido(
                id=456,
                partido_id=100,
                club_id=10,
                jugador_id=2,
                es_titular=False,
            ),
            SeleccionPartido(
                id=789,
                partido_id=100,
                club_id=20,
                jugador_id=3,
                es_titular=False,
            ),
        ])
        db.commit()

    jugadores = [
        JugadorEnPartido(1, Pacss(60, 60, 60, 60, 60), (10, 25), True, 7, comportamiento_cargado=Mock(), dorsal=1, nombre_jugador="Jugador 1"),
        JugadorEnPartido(2, Pacss(60, 60, 60, 60, 60), (0, 0), False, dorsal=2, nombre_jugador="Jugador 2"),
        JugadorEnPartido(3, Pacss(60, 60, 60, 60, 60), (0, 0), False),
    ]
    equipos = []
    for club_id, grupo in [(10, jugadores[:2]), (20, jugadores[2:])]:
        por_id = {j.id_jugador: j for j in grupo}
        equipos.append(SimpleNamespace(
            id_club=club_id,
            jugadores=grupo,
            titulares=[j for j in grupo if j.es_titular],
            jugador=por_id.__getitem__,
        ))

    def guardar(cambios):
        with sesiones() as db:
            guardar_cambios_aplicados(db, 100, cambios)

    estado = SimpleNamespace(
        partido_id=100,
        equipos=equipos,
        posicion_pelota=(50, 25),
    )

    def reposicionar(posicion_pelota, posiciones_jugadores):
        estado.posicion_pelota = posicion_pelota
        jugadores_por_id = {
            jugador.id_jugador: jugador
            for equipo in equipos
            for jugador in equipo.jugadores
        }
        for id_jugador, posicion in posiciones_jugadores.items():
            jugadores_por_id[id_jugador].mover_a(posicion)

    estado.reposicionar = reposicionar

    director = DirectorDelPartido(
        estado=estado,
        cerebro=Mock(), motor=Mock(), total_ticks_partido=4,
        posicion_pelota_saque=(50, 25),
        posiciones_jugadores_saque={1: (10, 25), 2: (0, 0), 3: (0, 0)},
        selecciones_por_jugador={1: 123, 2: 456, 3: 789},
        guardar_cambios=guardar,
    )
    registrar(100, director)
    monkeypatch.setattr(modulo, "DURACION_ENTRETIEMPO_SEGUNDOS", 0)
    monkeypatch.setattr(modulo.websocket_manager, "broadcast_a_partido", AsyncMock())

    app = FastAPI()
    app.include_router(router)

    def obtener_db():
        with sesiones() as db:
            yield db

    app.dependency_overrides[get_db] = obtener_db
    app.dependency_overrides[
        obtener_id_usuario_actual
    ] = lambda: 1

    try:
        with TestClient(app) as cliente:
            yield cliente, sesiones
    finally:
        eliminar(100)
        engine.dispose()


@pytest.mark.parametrize("tipo,estado", [("AMISTOSO", "INICIADO"), ("LIGA", "JUGANDO")])
def test_solicitud_queda_en_memoria_sin_aplicar(entorno, tipo, estado):
    cliente, sesiones = entorno
    with sesiones() as db:
        partido = db.get(Partido, 100)
        partido.tipo = tipo
        partido.estado = estado
        db.commit()

    respuesta = cliente.put(
        "/partidos/100/cambio",
        json={"titular": 123, "suplente": 456},
    )

    assert respuesta.status_code == 202
    assert respuesta.json()["estado"] == "PENDIENTE"

    with sesiones() as db:
        assert db.get(SeleccionPartido, 123).es_titular
        assert not db.get(SeleccionPartido, 456).es_titular

    assert obtener(100)._cambios_pendientes[10] == (1, 2)



@pytest.mark.parametrize(
    "body",
    [
        {"titular": 999, "suplente": 456},
        {"titular": 123, "suplente": 999},
    ],
)
def test_jugador_no_existente_devuelve_404(entorno, body):
    cliente, _ = entorno

    respuesta = cliente.put(
        "/partidos/100/cambio",
        json=body,
    )

    assert respuesta.status_code == 404
    assert respuesta.json() == {
        "detail": ERROR_JUGADOR_NO_EXISTE
    }


@pytest.mark.parametrize(
    "body",
    [
        {"titular": 123, "suplente": 789}, 
        {"titular": 456, "suplente": 123},  
        {"titular": 123, "suplente": 123}, 
        {"titular": "123", "suplente": 456},
        {"titular": True, "suplente": 456},
        {"titular": -1, "suplente": 456},
        {"titular": 123},                   
        {"titular": 123, "suplente": 456, "otro": 1},
        [],
        None,
    ],
)
def test_datos_invalidos_devuelven_400(entorno, body):
    cliente, sesiones = entorno

    respuesta = cliente.put(
        "/partidos/100/cambio",
        json=body,
    )

    assert respuesta.status_code == 400

    assert obtener(100)._cambios_pendientes[10] is None


def test_entretiempo_aplica_y_no_repite(entorno):
    cliente, sesiones = entorno
    respuesta = cliente.put(
        "/partidos/100/cambio",
        json={"titular": 123, "suplente": 456},
    )
    assert respuesta.status_code == 202, respuesta.text
    director = obtener(100)

    async def ejecutar():
        await director.entretiempo(1)
        await director.entretiempo(1)

    asyncio.run(ejecutar())
    modulo.websocket_manager.broadcast_a_partido.assert_awaited_once_with(
        100, {"evento": "entretiempo", "cambios": [{"sale": 123, "entra": 456, "club_id": 10,
            "sale_dorsal": 1, "sale_nombre": "Jugador 1",
            "entra_dorsal": 2, "entra_nombre": "Jugador 2"}]}
    )
    with sesiones() as db:
        sale = db.get(SeleccionPartido, 123)
        entra = db.get(SeleccionPartido, 456)
        assert sale.es_titular is False
        assert sale.id_comportamiento is None
        assert entra.es_titular is True
        assert entra.id_comportamiento == 7
    assert director._cambios_pendientes[10] is None


def test_entretiempo_sin_cambios_publica_lista_vacia(entorno):
    asyncio.run(obtener(100).entretiempo(1))
    modulo.websocket_manager.broadcast_a_partido.assert_awaited_once_with(
        100, {"evento": "entretiempo", "cambios": []}
    )


def test_nuevo_cambio_usa_los_roles_actualizados(entorno):
    cliente, _ = entorno
    assert cliente.put(
        "/partidos/100/cambio", json={"titular": 123, "suplente": 456}
    ).status_code == 202
    asyncio.run(obtener(100).entretiempo(1))
    assert cliente.put(
        "/partidos/100/cambio", json={"titular": 456, "suplente": 123}
    ).status_code == 202
    assert obtener(100)._cambios_pendientes[10] == (2, 1)


def test_ids_del_mensaje_inicial_permiten_solicitar_y_aplicar_el_cambio(
    entorno, monkeypatch,
):

    cliente, sesiones = entorno

    with sesiones() as db:
        for jugador_id, club_id, es_titular in [
            (4, 10, True), (5, 10, True),
            (6, 10, False), (7, 10, False),
            (8, 20, True), (9, 20, True), (10, 20, True),
            (11, 20, False), (12, 20, False),
        ]:
            db.add(Jugador(
                id=jugador_id,
                nombre_jugador=f"Jugador {jugador_id}",
                dorsal=jugador_id,
                power=60, agility=60, control=60, speed=60, strength=60,
                id_club=club_id,
            ))
            db.flush()
            db.add(SeleccionPartido(
                id=1000 + jugador_id,
                partido_id=100,
                club_id=club_id,
                jugador_id=jugador_id,
                es_titular=es_titular,
                id_comportamiento=7 if es_titular else None,
            ))
        db.commit()
        ids_esperados = {
            seleccion.jugador_id: seleccion.id
            for seleccion in db.query(SeleccionPartido).filter_by(partido_id=100)
        }

    monkeypatch.setattr(partido_service, "cargar_comportamiento", Mock(return_value=Mock()))
    monkeypatch.setattr(partido_service, "SessionLocal", sesiones)
    director_anterior = obtener(100)
    with sesiones() as db:
        director = partido_service._crear_director(db.get(Partido, 100), db)

    # Construir un director no debe reemplazar al partido que está activo.
    assert obtener(100) is director_anterior
    registrar(100, director)

    mensaje = crear_mensaje_inicio_partido(director._estado)
    jugadores_publicados = [
        jugador
        for lado in ("club_izquierda", "club_derecha")
        for rol in ("titulares", "suplentes")
        for jugador in mensaje[lado][rol]
    ]
    assert len(jugadores_publicados) == 12
    assert {
        jugador["id"]: jugador["seleccion_partido_id"]
        for jugador in jugadores_publicados
    } == ids_esperados
    assert all(
        jugador["id"] != jugador["seleccion_partido_id"]
        for jugador in jugadores_publicados
    )

    club_local = mensaje["club_izquierda"]
    titular = next(j for j in club_local["titulares"] if j["id"] == 1)
    suplente = next(j for j in club_local["suplentes"] if j["id"] == 2)
    assert titular["seleccion_partido_id"] == 123
    assert suplente["seleccion_partido_id"] == 456

    respuesta = cliente.put(
        "/partidos/100/cambio",
        json={
            "titular": titular["seleccion_partido_id"],
            "suplente": suplente["seleccion_partido_id"],
        },
    )
    assert respuesta.status_code == 202, respuesta.text
    assert director._cambios_pendientes[10] == (1, 2)
    with sesiones() as db:
        assert db.get(SeleccionPartido, 123).es_titular is True
        assert db.get(SeleccionPartido, 456).es_titular is False

    asyncio.run(director.entretiempo(1))
    modulo.websocket_manager.broadcast_a_partido.assert_awaited_once_with(
        100,
        {"evento": "entretiempo", "cambios": [{"sale": 123, "entra": 456, "club_id": 10,
            "sale_dorsal": 1, "sale_nombre": "Jugador 1",
            "entra_dorsal": 2, "entra_nombre": "Jugador 2"}]},
    )
    with sesiones() as db:
        assert db.get(SeleccionPartido, 123).es_titular is False
        assert db.get(SeleccionPartido, 456).es_titular is True

    ids_tick = {j["id"] for j in crear_mensaje_tick(director._estado)["Jugadores"]}
    assert ids_tick == set(ids_esperados)


def test_ids_de_jugador_no_reemplazan_ids_de_seleccion(entorno):
    cliente, _ = entorno
    respuesta = cliente.put(
        "/partidos/100/cambio",
        json={"titular": 1, "suplente": 2},
    )
    assert respuesta.status_code == 404
    assert respuesta.json() == {"detail": ERROR_JUGADOR_NO_EXISTE}
    assert obtener(100)._cambios_pendientes[10] is None


def test_persiste_el_comportamiento_actual_al_aplicar_la_sustitucion(entorno):
    cliente, sesiones = entorno
    with sesiones() as db:
        db.add(Comportamiento(
            id=88, id_usuario=1, nombre="Nuevo", codigo="def comportamiento():\n    pass\n",
        ))
        db.commit()
    director = obtener(100)
    titular = director._estado.equipos[0].jugador(1)
    nuevo = Mock()
    titular.cambiar_comportamiento(88, nuevo)
    respuesta = cliente.put(
        "/partidos/100/cambio", json={"titular": 123, "suplente": 456},
    )
    assert respuesta.status_code == 202, respuesta.text
    asyncio.run(director.entretiempo(1))
    with sesiones() as db:
        assert db.get(SeleccionPartido, 456).id_comportamiento == 88
        assert db.get(SeleccionPartido, 123).id_comportamiento is None
    assert director._estado.equipos[0].jugador(2).comportamiento_cargado is nuevo

@pytest.mark.parametrize("estado", ["PENDIENTE", "FINALIZADO"])
def test_rechaza_cambio_fuera_de_juego_aunque_exista_director(entorno, estado):
    cliente, sesiones = entorno
    with sesiones() as db:
        db.get(Partido, 100).estado = estado
        db.commit()
    respuesta = cliente.put("/partidos/100/cambio", json={"titular": 123, "suplente": 456})
    assert respuesta.status_code == 400
    assert respuesta.json() == {"detail": "El partido no está en juego"}


def test_liga_jugando_sin_director_no_acepta_cambios(entorno):
    cliente, sesiones = entorno
    with sesiones() as db:
        db.get(Partido, 100).estado = "JUGANDO"
        db.commit()
    eliminar(100)
    respuesta = cliente.put("/partidos/100/cambio", json={"titular": 123, "suplente": 456})
    assert respuesta.status_code == 400
    assert respuesta.json() == {"detail": "El partido no está activo"}

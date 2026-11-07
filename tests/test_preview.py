import asyncio
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from Src.config.bd import get_db
from Src.config.security import obtener_id_usuario_actual
from Src.endpoints import comportamiento_endpoints as endpoints
from Src.partido import pruebas_pendientes as pendientes
from Src.partido.cerebro.comportamiento.cargador import ComportamientoCargado
from Src.partido.cerebro.comportamiento.errores_de_comportamiento import ErrorDeCargaDeComportamiento
from Src.partido.direccion import director_del_partido as direccion
from Src.services import preview_service as service
from Src.ws import websocket_endpoints as ws
from Src.ws.websocket_manager import WebSocketManager


@pytest.fixture
def escenario(monkeypatch):
    db = MagicMock()
    db.get.return_value = SimpleNamespace(id_usuario=7)
    cargado = ComportamientoCargado(9, 'Prueba', lambda: None)
    monkeypatch.setattr(service, 'cargar_comportamiento', MagicMock(return_value=cargado))
    pendientes.pruebas_pendientes.clear()
    yield db
    pendientes.pruebas_pendientes.clear()


@pytest.fixture
def cliente(escenario, monkeypatch):
    app = FastAPI()
    app.include_router(endpoints.router)
    app.include_router(ws.router)
    app.dependency_overrides[get_db] = lambda: escenario
    app.dependency_overrides[obtener_id_usuario_actual] = lambda: 7
    monkeypatch.setattr(ws, 'obtener_user_id_desde_token', lambda token: int(token))
    manager = WebSocketManager()
    monkeypatch.setattr(ws, 'websocket_manager', manager)
    monkeypatch.setattr(direccion, 'websocket_manager', manager)
    monkeypatch.setattr(direccion, 'DURACION_TICK_SEGUNDOS', 0)
    with TestClient(app) as client:
        yield client, manager


def test_endpoint_y_ws_ejecutan_preview_completa(cliente, escenario, monkeypatch):
    client, manager = cliente
    entretiempo = AsyncMock(side_effect=AssertionError('No debe haber pausas'))
    monkeypatch.setattr(direccion.DirectorDelPartido, 'entretiempo', entretiempo)
    respuesta = client.post('/usuario/comportamientos/9/prueba')
    assert respuesta.status_code == 201
    datos = respuesta.json()
    prueba_id = datos['prueba_id']
    assert prueba_id < 0
    director = pendientes.pruebas_pendientes[prueba_id].director
    with client.websocket_connect(datos['websocket_url'] + '?token=7') as socket:
        mensajes = []
        while True:
            mensaje = socket.receive_json()
            mensajes.append(mensaje)
            if mensaje['evento'] == 'partido_finalizado':
                break
    assert mensajes[0]['evento'] == 'inicio_partido'
    assert director.estado.tick_actual == service.TICKS_PRUEBA
    assert director._finalizado
    entretiempo.assert_not_awaited()
    assert prueba_id not in pendientes.pruebas_pendientes
    assert prueba_id not in manager.partido_connections
    assert prueba_id not in manager.inicios_partido
    for metodo in ('add', 'flush', 'commit', 'delete', 'rollback'):
        getattr(escenario, metodo).assert_not_called()


@pytest.mark.parametrize('error,codigo', [
    (service.ComportamientoNoExisteError('No existe'), 404),
    (service.AccesoComportamientoDenegadoError('Sin acceso'), 403),
    (ErrorDeCargaDeComportamiento(9, 'Prueba', 'inválido'), 422),
])
def test_endpoint_traduce_errores(cliente, monkeypatch, error, codigo):
    monkeypatch.setattr(endpoints, 'iniciar_prueba_comportamiento', MagicMock(side_effect=error))
    assert cliente[0].post('/usuario/comportamientos/9/prueba').status_code == codigo
    assert not pendientes.pruebas_pendientes


@pytest.mark.parametrize('token', ['8', 'invalido'])
def test_ws_rechaza_ajenos_sin_consumir_prueba(cliente, token):
    from starlette.websockets import WebSocketDisconnect
    client, _ = cliente
    datos = client.post('/usuario/comportamientos/9/prueba').json()
    with pytest.raises(WebSocketDisconnect):
        with client.websocket_connect(datos['websocket_url'] + '?token=' + token):
            pass
    assert datos['prueba_id'] in pendientes.pruebas_pendientes


def test_ws_generico_rechaza_previews(cliente):
    from starlette.websockets import WebSocketDisconnect
    with pytest.raises(WebSocketDisconnect):
        with cliente[0].websocket_connect('/ws/partido/-1'):
            pass


def test_planteles_y_patrullas(escenario, monkeypatch):
    identificador, director = service.iniciar_prueba_comportamiento(9, 7, escenario)
    otro_id, _ = service.iniciar_prueba_comportamiento(9, 7, escenario)
    assert identificador != otro_id < 0
    estado = director.estado
    assert estado.posicion_pelota == (50, 25)
    assert len({e.id_club for e in estado.equipos}) == 2
    assert len({j.id_jugador for e in estado.equipos for j in e.jugadores}) == 12
    for equipo in estado.equipos:
        assert len(equipo.titulares) == len(equipo.suplentes) == 3
        assert all(j.comportamiento_cargado is None for j in equipo.suplentes)
    titulares = [j for e in estado.equipos for j in e.titulares]
    assert sum(j.id_comportamiento == 9 for j in titulares) == 1
    patrullas = [j for j in titulares if j.id_comportamiento != 9]
    iniciales = {j.id_jugador: j.posicion_tick for j in patrullas}
    monkeypatch.setattr(direccion.websocket_manager, 'broadcast_a_partido', AsyncMock())

    se_movieron = set()

    async def ejecutar():
        for _ in range(100):
            await director.ejecutar_tick()
            for jugador in patrullas:
                assert 22 <= jugador.posicion_tick.y <= 28
                if jugador.posicion_tick != iniciales[jugador.id_jugador]:
                    se_movieron.add(jugador.id_jugador)
    asyncio.run(ejecutar())
    assert all(j.posicion_tick.x == iniciales[j.id_jugador].x for j in patrullas)
    assert se_movieron == {j.id_jugador for j in patrullas}


def test_validacion_antes_de_cargar(escenario):
    escenario.get.return_value = None
    with pytest.raises(service.ComportamientoNoExisteError):
        service.iniciar_prueba_comportamiento(9, 7, escenario)
    escenario.get.return_value = SimpleNamespace(id_usuario=8)
    with pytest.raises(service.AccesoComportamientoDenegadoError):
        service.iniciar_prueba_comportamiento(9, 7, escenario)
    service.cargar_comportamiento.assert_not_called()


def test_error_carga_se_propaga(escenario):
    error = ErrorDeCargaDeComportamiento(9, 'Prueba', 'inválido')
    service.cargar_comportamiento.side_effect = error
    with pytest.raises(ErrorDeCargaDeComportamiento) as resultado:
        service.iniciar_prueba_comportamiento(9, 7, escenario)
    assert resultado.value is error


def test_prueba_expirada_y_reclamo_unico(escenario, monkeypatch):
    prueba_id, director = service.iniciar_prueba_comportamiento(9, 7, escenario)
    pendientes.registrar(prueba_id, 7, director)
    assert pendientes.reclamar(prueba_id, 7) is director
    assert pendientes.reclamar(prueba_id, 7) is None
    pendientes.registrar(prueba_id, 7, director)
    monkeypatch.setattr(pendientes, 'monotonic', lambda: float('inf'))
    assert pendientes.reclamar(prueba_id, 7) is None

import pytest
import pymunk
from Src.partido.engine.motor_de_juego import MotorDeJuego, Gol
from Src.partido.cerebro.contexto_ejecucion import Intencion
from Src.partido.modelos.cancha import LARGO_ARCOS

# ==========================================
# MOCKS Y CLASES AUXILIARES PARA LAS PRUEBAS
# ==========================================

class MockPacss:
    def __init__(self, speed=10.0, power=20.0):
        self.speed = speed
        self.power = power

class MockJugador:
    def __init__(self, id_jugador, posicion_tick=(10.0, 10.0)):
        self.id_jugador = id_jugador
        self.posicion_tick = posicion_tick
        self.pacss = MockPacss()
        self._puede_patear = True

    def puede_patear_en_tick(self, tick):
        return self._puede_patear

    def registrar_patada(self, tick):
        pass

class MockEquipo:
    def __init__(self, id_club, arco_contrincante, jugadores):
        self.id_club = id_club
        self.arco_contrincante = arco_contrincante
        self.jugadores = jugadores

class MockEstadoPartido:
    def __init__(self, equipos, posicion_pelota=(50.0, 25.0), tick_actual=1):
        self.equipos = equipos
        self._posicion_pelota = posicion_pelota
        self.tick_actual = tick_actual
        self._jugadores_dict = {j.id_jugador: j for e in equipos for j in e.jugadores}

    @property
    def posicion_pelota(self):
        return self._posicion_pelota

    def jugador(self, id_jugador):
        return self._jugadores_dict[id_jugador]

    def reposicionar(self, pos_pelota, dic_pos_jugadores):
        self._posicion_pelota = pos_pelota


# ==========================================
# TESTS UNITARIOS Y DE INTEGRACIÓN
# ==========================================

def test_inicializacion_motor():
    """Verifica que el motor cree correctamente el espacio, paredes y cuerpos."""
    jugador = MockJugador(id_jugador=1, posicion_tick=(10, 10))
    equipo = MockEquipo(id_club=1, arco_contrincante=(100, 25), jugadores=[jugador])
    estado = MockEstadoPartido(equipos=[equipo], posicion_pelota=(50, 25))

    motor = MotorDeJuego(estado)

    assert motor.espacio is not None
    assert motor.cuerpo_pelota is not None
    assert 1 in motor.cuerpos_jugadores
    # El espacio debe contener las 4 paredes + pelota + 1 jugador = 6 formas mínimamente
    assert len(motor.espacio.shapes) >= 6


def test_resolver_movimiento_jugador():
    """Verifica que una intención de tipo 'mover' modifique la velocidad del cuerpo del jugador."""
    jugador = MockJugador(id_jugador=1, posicion_tick=(10, 10))
    equipo = MockEquipo(id_club=1, arco_contrincante=(100, 25), jugadores=[jugador])
    estado = MockEstadoPartido(equipos=[equipo])

    motor = MotorDeJuego(estado)
    
    intenciones = {1: Intencion(tipo="mover", detalle="arriba", porcentaje=100)}
    
    goles = motor.resolver(estado, intenciones)
    
    cuerpo_jugador = motor.cuerpos_jugadores[1]
    # La velocidad en Y debería ser distinta de 0 debido al movimiento
    assert cuerpo_jugador.velocity != (0, 0)
    assert goles == []


def test_resolver_jugador_sin_intencion_se_detiene():
    """Verifica que un jugador sin intenciones o con intención inválida se quede quieto."""
    jugador = MockJugador(id_jugador=1, posicion_tick=(10, 10))
    equipo = MockEquipo(id_club=1, arco_contrincante=(100, 25), jugadores=[jugador])
    estado = MockEstadoPartido(equipos=[equipo])

    motor = MotorDeJuego(estado)
    
    # Enviar intención vacía o desconocida
    intenciones = {1: Intencion(tipo="desconocido", detalle="nada", porcentaje=0)}
    
    motor.resolver(estado, intenciones)
    
    cuerpo_jugador = motor.cuerpos_jugadores[1]
    assert cuerpo_jugador.velocity == (0, 0)


def test_deteccion_de_gol():
    """Verifica que se detecte un gol correctamente cuando la pelota cruza la coordenada del arco."""
    jugador = MockJugador(id_jugador=1, posicion_tick=(10, 10))
    # Arco contrincante ubicado en x=100, y=25
    equipo = MockEquipo(id_club=1, arco_contrincante=(100, 25), jugadores=[jugador])
    estado = MockEstadoPartido(equipos=[equipo], posicion_pelota=(100, 25))

    motor = MotorDeJuego(estado)
    
    # Forzamos físicamente la posición de la pelota exactamente en la línea de gol
    motor.cuerpo_pelota.position = (100, 25)

    goles = motor.resolver(estado, {})

    assert len(goles) == 1
    assert goles[0] == Gol(id_club=1)


def test_rebote_con_paredes():
    """Verifica que la pelota interactúe con el espacio y mantenga la simulación sin errores."""
    jugador = MockJugador(id_jugador=1, posicion_tick=(50, 25))
    equipo = MockEquipo(id_club=1, arco_contrincante=(100, 25), jugadores=[jugador])
    estado = MockEstadoPartido(equipos=[equipo], posicion_pelota=(50, 25))

    motor = MotorDeJuego(estado)
    
    # Posicionar la pelota muy cerca de la pared izquierda (x=0) y darle velocidad hacia allá
    motor.cuerpo_pelota.position = (2.5, 25)
    motor.cuerpo_pelota.velocity = (-50, 0)

    # Ejecutamos varios ticks para que choque y rebote
    for _ in range(5):
        motor.resolver(estado, {})

    # La pelota debería haber rebotado (su velocidad en X debería volverse positiva)
    assert motor.cuerpo_pelota.velocity.x > 0
import pytest
import pymunk
from Src.partido.engine.motor_de_juego import (
    Gol,
    MASA_JUGADOR,
    MASA_POR_PUNTO_STRENGTH,
    MotorDeJuego,
    RADIO_JUGADOR,
    RADIO_PARED,
    VELOCIDAD_MAXIMA_PELOTA,
)
from Src.partido.cerebro.contexto_ejecucion import Intencion
from Src.partido.modelos.cancha import LARGO_ARCOS

# ==========================================
# MOCKS Y CLASES AUXILIARES PARA LAS PRUEBAS
# ==========================================

class MockPacss:
    def __init__(self, speed=10.0, power=20.0, strength=60.0):
        self.speed = speed
        self.power = power
        self.strength = strength

class MockJugador:
    def __init__(
        self,
        id_jugador,
        posicion_tick=(10.0, 10.0),
        strength=60.0,
    ):
        self.id_jugador = id_jugador
        self.posicion_tick = posicion_tick
        self.pacss = MockPacss(strength=strength)
        self.es_titular = True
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


def test_masa_del_jugador_aumenta_segun_su_strength():
    jugador_fuerte = MockJugador(1, strength=100)
    jugador_debil = MockJugador(2, strength=20)
    equipo = MockEquipo(
        1,
        (100, 25),
        [jugador_fuerte, jugador_debil],
    )
    motor = MotorDeJuego(MockEstadoPartido([equipo]))

    assert motor.cuerpos_jugadores[1].mass == pytest.approx(
        MASA_JUGADOR + 100 * MASA_POR_PUNTO_STRENGTH
    )
    assert motor.cuerpos_jugadores[2].mass == pytest.approx(
        MASA_JUGADOR + 20 * MASA_POR_PUNTO_STRENGTH
    )
    assert (
        motor.cuerpos_jugadores[1].mass
        > motor.cuerpos_jugadores[2].mass
    )


def test_sincronizar_estado_activa_colisiones_y_posicion_del_suplente(
    estado_partido,
):
    motor = MotorDeJuego(estado_partido)
    titular = estado_partido.jugador(1)
    suplente = estado_partido.jugador(4)
    posicion_entrada = tuple(titular.posicion_tick)

    titular.reemplazar_por(suplente)
    motor.sincronizar_estado(estado_partido)

    forma_titular = next(iter(motor.cuerpos_jugadores[1].shapes))
    forma_suplente = next(iter(motor.cuerpos_jugadores[4].shapes))
    assert tuple(motor.cuerpos_jugadores[4].position) == posicion_entrada
    assert forma_titular.filter.mask == 0
    assert forma_suplente.filter.mask != 0


def test_sincronizar_estado_recrea_cuerpo_de_suplente_con_sus_datos(
    estado_partido,
):
    motor = MotorDeJuego(estado_partido)
    suplente = estado_partido.jugador(4)
    cuerpo_anterior = motor.cuerpos_jugadores[4]
    titular = estado_partido.jugador(1)
    titular.reemplazar_por(suplente)
    suplente.mover_a((10, 15))

    motor.sincronizar_estado(
        estado_partido,
        jugadores_a_recrear=(suplente.id_jugador,),
    )

    cuerpo_nuevo = motor.cuerpos_jugadores[4]
    forma_nueva = next(iter(cuerpo_nuevo.shapes))
    assert cuerpo_nuevo is not cuerpo_anterior
    assert cuerpo_anterior not in motor.espacio.bodies
    assert cuerpo_nuevo in motor.espacio.bodies
    assert cuerpo_nuevo.mass == pytest.approx(
        MASA_JUGADOR
        + suplente.pacss.strength * MASA_POR_PUNTO_STRENGTH
    )
    assert tuple(cuerpo_nuevo.position) == (10, 15)
    assert forma_nueva.filter.mask != 0


def test_sincronizar_estado_reinicia_la_pelota_desde_el_estado(
    estado_partido,
):
    motor = MotorDeJuego(estado_partido)
    estado_partido.mover_pelota((60, 30))
    motor.cuerpo_pelota.position = (70, 40)
    motor.cuerpo_pelota.velocity = (5, 3)

    motor.sincronizar_estado(estado_partido)

    assert tuple(motor.cuerpo_pelota.position) == (60, 30)
    assert tuple(motor.cuerpo_pelota.velocity) == (0, 0)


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


def test_motor_ejecuta_patada_si_el_alcance_que_ve_el_comportamiento_es_valido(
    estado_partido,
):
    motor = MotorDeJuego(estado_partido)
    estado_partido.mover_pelota((12, 10))
    motor.cuerpos_jugadores[1].position = (10.49, 10)
    motor.cuerpo_pelota.position = (12.49, 10.49)

    motor.resolver(
        estado_partido,
        {1: Intencion(tipo="patear", detalle="adelante", porcentaje=100)},
    )

    assert motor.cuerpo_pelota.velocity.x > 0


def test_resolver_actualiza_estado_con_coordenadas_enteras(estado_partido):
    """Las coordenadas decimales de Pymunk deben ser compatibles con EstadoPartido."""
    motor = MotorDeJuego(estado_partido)

    motor.resolver(
        estado_partido,
        {1: Intencion(tipo="mover", detalle="adelante", porcentaje=100)},
    )

    assert type(estado_partido.posicion_pelota.x) is int
    assert type(estado_partido.posicion_pelota.y) is int
    assert type(estado_partido.jugador(1).posicion_tick.x) is int
    assert type(estado_partido.jugador(1).posicion_tick.y) is int
    assert estado_partido.jugador(1).posicion_tick.x > 10


def test_jugadores_no_se_superponen_al_chocar(estado_partido):
    motor = MotorDeJuego(estado_partido)
    jugador_izq = motor.cuerpos_jugadores[1]
    jugador_der = motor.cuerpos_jugadores[2]
    jugador_izq.position = (40, 25)
    jugador_der.position = (44, 25)
    motor.espacio.reindex_shapes_for_body(jugador_izq)
    motor.espacio.reindex_shapes_for_body(jugador_der)

    for _ in range(15):
        motor.resolver(
            estado_partido,
            {
                1: Intencion(tipo="mover", detalle="adelante", porcentaje=100),
                2: Intencion(tipo="mover", detalle="atrás", porcentaje=100),
            },
        )

    assert (jugador_izq.position - jugador_der.position).length >= 2 * RADIO_JUGADOR - 0.1


@pytest.mark.parametrize(
    ("posicion", "direccion", "componente", "signo_esperado"),
    [
        ((2.3, 10), "atrás", "x", 1),
        ((97.7, 10), "adelante", "x", -1),
        ((50, 2.3), "arriba", "y", 1),
        ((50, 47.7), "abajo", "y", -1),
    ],
)
def test_jugador_no_rebota_al_tocar_una_pared(
    estado_partido,
    posicion,
    direccion,
    componente,
    signo_esperado,
):
    motor = MotorDeJuego(estado_partido)
    jugador = motor.cuerpos_jugadores[1]
    jugador.position = posicion
    motor.espacio.reindex_shapes_for_body(jugador)

    motor.resolver(
        estado_partido,
        {1: Intencion(tipo="mover", detalle=direccion, porcentaje=100)},
    )

    velocidad_normal = getattr(jugador.velocity, componente) * signo_esperado
    assert velocidad_normal <= 1e-6
    assert jugador.velocity.length <= estado_partido.jugador(1).pacss.speed


def test_jugador_no_rebota_en_el_arco_y_la_pelota_puede_cruzarlo(estado_partido):
    motor = MotorDeJuego(estado_partido)
    jugador = motor.cuerpos_jugadores[1]
    jugador.position = (97.7, 30)
    motor.espacio.reindex_shapes_for_body(jugador)

    motor.resolver(
        estado_partido,
        {1: Intencion(tipo="mover", detalle="adelante", porcentaje=100)},
    )
    assert jugador.velocity.x <= 0
    assert jugador.velocity.length <= estado_partido.jugador(1).pacss.speed

    pelota = motor.cuerpo_pelota
    pelota.position = (98, 25)
    pelota.velocity = (20, 0)
    for _ in range(8):
        motor.resolver(estado_partido, {})

    assert pelota.position.x > 100
    assert pelota.velocity.x > 0


def test_jugadores_no_rebotan_al_chocar_y_no_se_superponen(estado_partido):
    motor = MotorDeJuego(estado_partido)
    jugador_izq = motor.cuerpos_jugadores[1]
    jugador_der = motor.cuerpos_jugadores[2]
    jugador_der.mass = jugador_izq.mass
    jugador_izq.position = (40, 25)
    jugador_der.position = (42.2, 25)
    jugador_izq.velocity = (80, 0)
    jugador_der.velocity = (-80, 0)
    motor.espacio.reindex_shapes_for_body(jugador_izq)
    motor.espacio.reindex_shapes_for_body(jugador_der)

    for _ in range(15):
        motor.resolver(estado_partido, {})

    assert jugador_izq.velocity.x >= 0
    assert jugador_der.velocity.x <= 0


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
    estado = MockEstadoPartido(equipos=[equipo], posicion_pelota=(102, 25))

    motor = MotorDeJuego(estado)
    
    # La pelota debe cruzar el espesor de la pared, no solo llegar a su eje.
    motor.cuerpo_pelota.position = (102, 25)

    goles = motor.resolver(estado, {})

    assert len(goles) == 1
    assert goles[0] == Gol(id_club=1)


@pytest.mark.parametrize(
    ("posicion", "espera_gol"),
    [
        ((101.7, 25), False),
        ((101.8, 25), True),
        ((102, 21.7), False),
        ((102, 21.8), True),
        ((-1.7, 25), False),
        ((-1.8, 25), True),
    ],
)
def test_deteccion_de_gol_considera_pared_pelota_y_ancho_del_arco(
    estado_partido,
    posicion,
    espera_gol,
):
    motor = MotorDeJuego(estado_partido)

    goles = motor._detectar_goles(estado_partido, pymunk.Vec2d(*posicion))

    assert bool(goles) is espera_gol


def test_pelota_cruza_el_arco_sin_rebotar_en_los_postes(estado_partido):
    motor = MotorDeJuego(estado_partido)
    pelota = motor.cuerpo_pelota
    pelota.position = (2.5, 25)
    pelota.velocity = (-50, 0)

    goles = []
    for _ in range(10):
        goles = motor.resolver(estado_partido, {})
        if goles:
            break

    assert goles == [Gol(id_club=2)]
    assert pelota.velocity.x < 0


def test_rebote_con_paredes():
    """Verifica que la pelota interactúe con el espacio y mantenga la simulación sin errores."""
    jugador = MockJugador(id_jugador=1, posicion_tick=(50, 25))
    equipo = MockEquipo(id_club=1, arco_contrincante=(100, 25), jugadores=[jugador])
    estado = MockEstadoPartido(equipos=[equipo], posicion_pelota=(50, 25))

    motor = MotorDeJuego(estado)
    
    # Posicionar la pelota muy cerca de la pared izquierda (x=0) y darle velocidad hacia allá
    motor.cuerpo_pelota.position = (2.5, 10)
    motor.cuerpo_pelota.velocity = (-50, 0)

    # Ejecutamos varios ticks para que choque y rebote
    for _ in range(5):
        motor.resolver(estado, {})

    # La pelota debería haber rebotado (su velocidad en X debería volverse positiva)
    assert motor.cuerpo_pelota.velocity.x > 0


@pytest.mark.parametrize(
    ("posicion", "velocidad", "componente", "signo_esperado"),
    [
        ((2.5, 10), (-50, 0), "x", 1),
        ((97.5, 10), (50, 0), "x", -1),
        ((50, 2.5), (0, -50), "y", 1),
        ((50, 47.5), (0, 50), "y", -1),
    ],
)
def test_pelota_rebota_con_fuerza_en_cualquier_pared(
    estado_partido,
    posicion,
    velocidad,
    componente,
    signo_esperado,
):
    motor = MotorDeJuego(estado_partido)
    pelota = motor.cuerpo_pelota
    pelota.position = posicion
    pelota.velocity = velocidad

    for _ in range(4):
        motor.resolver(estado_partido, {})

    velocidad_salida = getattr(pelota.velocity, componente) * signo_esperado
    assert velocidad_salida > abs(getattr(pymunk.Vec2d(*velocidad), componente)) * 0.86


def test_pelota_rebota_con_impulso_intenso_en_esquina(estado_partido):
    motor = MotorDeJuego(estado_partido)
    pelota = motor.cuerpo_pelota
    pelota.position = (2.5, 2.5)
    pelota.velocity = (-20, -20)
    velocidad_entrada = pelota.velocity.length

    for _ in range(3):
        motor.resolver(estado_partido, {})

    assert pelota.velocity.x > 0
    assert pelota.velocity.y > 0
    assert pelota.velocity.length > velocidad_entrada * 1.1
    assert pelota.velocity.length <= VELOCIDAD_MAXIMA_PELOTA
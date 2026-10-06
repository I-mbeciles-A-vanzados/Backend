import pytest

from Src.partido.cerebro.contexto_ejecucion import Intencion
from Src.partido.engine.motor_de_juego import (
    Casilla,
    Gol,
    MotorDeJuego,
)
from Src.partido.modelos.cancha import Posicion
from Src.partido.modelos.jugador_en_partido import Pacss, ticks_recuperacion_pateo


IDS_TITULARES = (1, 2, 3, 11, 12, 13)


def intenciones(cambios=None):
    resultado = {id_jugador: Intencion("quieto") for id_jugador in IDS_TITULARES}
    resultado.update(cambios or {})
    return resultado


def test_resolver_mueve_al_jugador_segun_su_intencion(estado_partido):
    motor = MotorDeJuego()
    estado_partido.avanzar_tick()

    goles = motor.resolver(
        estado_partido,
        intenciones({1: Intencion("mover", "adelante", 100)}),
    )

    assert estado_partido.jugador(1).posicion_tick == Posicion(11, 10)
    assert goles == []


def test_resolver_no_mueve_al_jugador_fuera_de_la_cancha(estado_partido):
    jugador = estado_partido.jugador(1)
    jugador.mover_a((100, 10))

    MotorDeJuego().resolver(
        estado_partido,
        intenciones({1: Intencion("mover", "adelante", 100)}),
    )

    assert jugador.posicion_tick == Posicion(100, 10)


@pytest.mark.parametrize(
    ("tick", "esperado"),
    [(0, False), (1, False), (2, True), (3, False), (4, True)],
)
def test_resolver_reparte_los_ticks_de_movimiento_segun_speed(
    estado_partido, tick, esperado
):
    jugador = estado_partido.jugador(1)
    for _ in range(tick):
        estado_partido.avanzar_tick()

    MotorDeJuego().resolver(
        estado_partido,
        intenciones({1: Intencion("mover", "adelante", 50)}),
    )

    assert jugador.posicion_tick == Posicion(11 if esperado else 10, 10)


def test_resolver_el_jugador_de_mayor_fuerza_gana_una_celda_compartida(
    estado_partido,
):
    primero = estado_partido.jugador(1)
    segundo = estado_partido.jugador(2)
    primero.mover_a((10, 10))
    segundo.mover_a((12, 10))
    estado_partido.avanzar_tick()

    MotorDeJuego().resolver(
        estado_partido,
        intenciones(
            {
                1: Intencion("mover", "adelante", 100),
                2: Intencion("mover", "atrás", 100),
            }
        ),
    )

    assert primero.posicion_tick == Posicion(10, 10)
    assert segundo.posicion_tick == Posicion(11, 10)


def test_resolver_no_deja_entrar_a_una_celda_ocupada_por_un_jugador_quieto(
    estado_partido,
):
    primero = estado_partido.jugador(1)
    segundo = estado_partido.jugador(2)
    primero.mover_a((10, 10))
    segundo.mover_a((11, 10))
    estado_partido.avanzar_tick()

    MotorDeJuego().resolver(
        estado_partido,
        intenciones({1: Intencion("mover", "adelante", 100)}),
    )

    assert primero.posicion_tick == Posicion(10, 10)
    assert segundo.posicion_tick == Posicion(11, 10)


def test_resolver_lleva_la_pelota_con_el_jugador_que_la_conduce(estado_partido):
    jugador = estado_partido.jugador(1)
    jugador.mover_a((30, 25))
    estado_partido.mover_pelota((30, 25))
    estado_partido.avanzar_tick()

    MotorDeJuego().resolver(
        estado_partido,
        intenciones({1: Intencion("mover", "adelante", 100)}),
    )

    assert jugador.posicion_tick == Posicion(31, 25)
    assert estado_partido.posicion_pelota == Posicion(31, 25)
    assert estado_partido.movimiento_pelota == (0, 0, 0)


def test_resolver_una_patada_valida_mueve_la_pelota_y_actualiza_su_velocidad(
    estado_partido,
):
    jugador = estado_partido.jugador(1)
    jugador.mover_a((19, 10))
    estado_partido.mover_pelota((20, 10))

    MotorDeJuego().resolver(
        estado_partido,
        intenciones({1: Intencion("patear", "adelante", 100)}),
    )

    assert estado_partido.posicion_pelota == Posicion(25, 10)
    assert estado_partido.movimiento_pelota == (1, 0, 4)


def test_gana_la_patada_el_jugador_con_mas_power_no_mas_strength(estado_partido):
    estado_partido.mover_pelota((20, 10))
    primero = estado_partido.jugador(1)
    segundo = estado_partido.jugador(2)
    primero._pacss = Pacss(power=100, agility=60, control=70, speed=80, strength=50)
    segundo._pacss = Pacss(power=80, agility=60, control=70, speed=80, strength=100)
    actuales = {1: Posicion(19, 10), 2: Posicion(20, 11)}
    tiros = intenciones(
        {
            1: Intencion("patear", "adelante", 100),
            2: Intencion("patear", "abajo", 100),
        }
    )

    patada = MotorDeJuego._buscar_patada(estado_partido, tiros, actuales)

    assert patada == (1, 1, 0, 10)


@pytest.mark.parametrize(
    ("agility", "esperado"),
    [(20, 10), (60, 6), (100, 1)],
)
def test_recuperacion_de_patada_depende_de_agility(agility, esperado):
    assert ticks_recuperacion_pateo(agility) == esperado


def test_motor_bloquea_otra_patada_hasta_terminar_la_recuperacion(estado_partido):
    jugador = estado_partido.jugador(1)
    jugador.mover_a((19, 10))
    estado_partido.mover_pelota((20, 10))
    intento = intenciones({1: Intencion("patear", "adelante", 100)})
    motor = MotorDeJuego()

    motor.resolver(estado_partido, intento)

    for _ in range(5):
        estado_partido.avanzar_tick()
        estado_partido.mover_pelota((20, 10))
        estado_partido.fijar_movimiento_pelota(0, 0, 0)
        motor.resolver(estado_partido, intento)
        assert estado_partido.movimiento_pelota == (0, 0, 0)

    estado_partido.avanzar_tick()
    estado_partido.mover_pelota((20, 10))
    motor.resolver(estado_partido, intento)

    assert estado_partido.movimiento_pelota == (1, 0, 4)


@pytest.mark.parametrize(
    ("pelota", "movimiento", "esperado", "movimiento_final"),
    [
        ((50, 10), (1, 0, 4), (54, 10), (1, 0, 3)),
        ((99, 10), (1, 0, 4), (98, 10), (-1, 0, 2)),
        ((50, 10), (1, 0, 0), (50, 10), (0, 0, 0)),
    ],
)
def test_avanzar_pelota_avanza_frena_y_rebota(
    estado_partido, pelota, movimiento, esperado, movimiento_final
):
    posicion, velocidad = MotorDeJuego._avanzar_pelota(
        estado_partido, Posicion(*pelota), movimiento, set()
    )

    assert posicion == Posicion(*esperado)
    assert velocidad == movimiento_final


def test_avanzar_pelota_se_detiene_al_entrar_en_la_zona_del_arco(estado_partido):
    posicion, movimiento = MotorDeJuego._avanzar_pelota(
        estado_partido, Posicion(99, 25), (1, 0, 3), set()
    )

    assert posicion == Posicion(100, 25)
    assert movimiento == (0, 0, 0)


@pytest.mark.parametrize(
    ("celda", "ocupadas", "esperado"),
    [
        (Posicion(101, 25), set(), Casilla.PARED),
        (Posicion(100, 25), {Posicion(100, 25)}, Casilla.PARED),
        (Posicion(100, 22), set(), Casilla.ARCO),
        (Posicion(99, 25), set(), Casilla.LIBRE),
    ],
)
def test_clasificar_casilla_prioriza_pared_sobre_arco(
    estado_partido, celda, ocupadas, esperado
):
    arcos = [equipo.arco_propio for equipo in estado_partido.equipos]

    assert MotorDeJuego._clasificar_casilla(celda, ocupadas, arcos) is esperado


@pytest.mark.parametrize(
    ("posicion_pelota", "goles_esperados"),
    [
        (Posicion(100, 25), [Gol(1)]),
        (Posicion(100, 28), [Gol(1)]),
        (Posicion(100, 29), []),
        (Posicion(0, 25), [Gol(2)]),
    ],
)
def test_detectar_goles_reconoce_las_zonas_del_arco(
    estado_partido, posicion_pelota, goles_esperados
):
    estado_partido.mover_pelota(posicion_pelota)

    assert MotorDeJuego._detectar_goles(estado_partido) == goles_esperados

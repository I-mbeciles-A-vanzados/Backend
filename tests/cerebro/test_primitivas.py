import copy
from types import MappingProxyType, SimpleNamespace

import pytest

from Src.partido.cerebro.comportamiento.primitivas import (
    PASOS,
    PRIMITIVAS,
    moverse_hacia,
    obtener_mi_posicion,
    obtener_posicion_companeros,
    obtener_posicion_contrincantes,
    obtener_posicion_pelota,
    patear_pelota,
    puede_patear,
    puedo_patear_pelota,
)
from Src.partido.cerebro.contexto_ejecucion import (
    INTENCION_POR_DEFECTO,
    ContextoDeEjecucion,
    Intencion,
    activar_contexto,
    desactivar_contexto,
)

# Las primitivas solo leen control y agility: no hace falta el tipo real Pacss.
PACSS = SimpleNamespace(power=60, agility=60, control=100, speed=60, strength=60)  # alcance = 2
DIRECCIONES = ("adelante", "atrás", "arriba", "abajo")


def percepcion(**cambios):
    datos = {
        "mi_posicion": (10, 10),
        "posicion_pelota": (20, 10),
        "posicion_companeros": ((5, 5), (15, 15)),
        "posicion_contrincantes": ((80, 5), (80, 25), (80, 45)),
        "mi_pacss": PACSS,
        "puede_patear_por_recuperacion": True,
    }
    datos.update(cambios)
    return MappingProxyType(datos)


@pytest.fixture
def activar():
    """Activa un contexto para el test y lo desactiva siempre al terminar."""
    tokens = []

    def _activar(**cambios):
        contexto = ContextoDeEjecucion(percepcion(**cambios), MappingProxyType({}))
        tokens.append(activar_contexto(contexto))
        return contexto

    yield _activar
    for token in reversed(tokens):
        desactivar_contexto(token)


# ---------------------------------------------------------------- consultas
def test_las_consultas_devuelven_los_datos_de_la_percepcion(activar):
    activar()
    assert obtener_mi_posicion() == (10, 10)
    assert obtener_posicion_pelota() == (20, 10)
    assert obtener_posicion_companeros() == ((5, 5), (15, 15))
    assert obtener_posicion_contrincantes() == ((80, 5), (80, 25), (80, 45))


def test_el_mismo_codigo_ve_cosas_distintas_segun_el_jugador_activo(activar):
    activar(mi_posicion=(1, 1))
    assert obtener_mi_posicion() == (1, 1)


def test_dos_jugadores_consecutivos_ven_su_propia_posicion():
    primero = ContextoDeEjecucion(percepcion(mi_posicion=(1, 1)), MappingProxyType({}))
    segundo = ContextoDeEjecucion(percepcion(mi_posicion=(90, 40)), MappingProxyType({}))
    vistas = []
    for contexto in (primero, segundo):
        token = activar_contexto(contexto)
        try:
            vistas.append(obtener_mi_posicion())
        finally:
            desactivar_contexto(token)
    assert vistas == [(1, 1), (90, 40)]


# ---------------------------------------------------------------- puede_patear / puedo_patear_pelota
@pytest.mark.parametrize("jugador, pelota, esperado", [
    ((0, 0), (0, 0), True),     # encima de la pelota
    ((0, 0), (2, 0), True),     # justo en el límite (alcance 2)
    ((0, 0), (1, 1), True),     # límite en diagonal (1 + 1 = 2)
    ((0, 0), (3, 0), False),    # un paso más allá
    ((0, 0), (2, 1), False),    # 3 pasos
])
def test_puede_patear_con_alcance_2(jugador, pelota, esperado):
    assert puede_patear(jugador, pelota, PACSS) is esperado


def test_la_agilidad_no_aumenta_el_alcance_de_pateo():
    pacss = SimpleNamespace(power=60, agility=100, control=60, speed=60, strength=60)
    assert puede_patear((0, 0), (1, 0), pacss) is True
    assert puede_patear((0, 0), (2, 0), pacss) is False


def test_puedo_patear_pelota_usa_la_percepcion_del_jugador(activar):
    activar(mi_posicion=(10, 10), posicion_pelota=(12, 10))
    assert puedo_patear_pelota() is True
    activar(mi_posicion=(10, 10), posicion_pelota=(13, 10))
    assert puedo_patear_pelota() is False


def test_puedo_patear_pelota_respeta_la_recuperacion(activar):
    activar(
        mi_posicion=(10, 10),
        posicion_pelota=(11, 10),
        puede_patear_por_recuperacion=False,
    )
    assert puedo_patear_pelota() is False


# acciones
@pytest.mark.parametrize("direccion", DIRECCIONES)
def test_moverse_hacia_registra_la_intencion(activar, direccion):
    contexto = activar()
    moverse_hacia(direccion, 70)
    assert contexto.intencion_final() == Intencion("mover", direccion, 70)


@pytest.mark.parametrize("direccion", DIRECCIONES)
def test_patear_pelota_registra_la_intencion(activar, direccion):
    contexto = activar(posicion_pelota=(11, 10))
    patear_pelota(40, direccion)
    assert contexto.intencion_final() == Intencion("patear", direccion, 40)


def test_las_direcciones_validas_son_exactamente_cuatro():
    assert set(PASOS) == set(DIRECCIONES)


def test_los_pasos_respetan_los_ejes_de_la_cancha():
    assert PASOS["adelante"] == (1, 0)
    assert PASOS["atrás"] == (-1, 0)
    assert PASOS["abajo"] == (0, 1)
    assert PASOS["arriba"] == (0, -1)


@pytest.mark.parametrize("accion", [moverse_hacia, patear_pelota], ids=["mover", "patear"])
@pytest.mark.parametrize("invalida", ["izquierda", "ADELANTE", "", None, 5])
def test_una_direccion_invalida_lanza_value_error(activar, accion, invalida):
    contexto = activar(posicion_pelota=(11, 10))
    argumentos = (invalida, 50) if accion is moverse_hacia else (50, invalida)
    with pytest.raises(ValueError, match="dirección inválida"):
        accion(*argumentos)
    assert contexto.intencion_final() == INTENCION_POR_DEFECTO     # no registró nada


@pytest.mark.parametrize("pedido, esperado", [(150, 100), (100, 100), (0, 0), (-20, 0), (50, 50)])
def test_el_porcentaje_se_limita_entre_0_y_100(activar, pedido, esperado):
    contexto = activar(posicion_pelota=(11, 10))
    moverse_hacia("adelante", pedido)
    assert contexto.intencion_final().porcentaje == esperado
    patear_pelota(pedido, "adelante")
    assert contexto.intencion_final().porcentaje == esperado


def test_gana_la_ultima_accion_llamada(activar):
    contexto = activar()
    moverse_hacia("adelante", 100)
    patear_pelota(100, "atrás")
    moverse_hacia("arriba", 30)
    assert contexto.intencion_final() == Intencion("mover", "arriba", 30)


def test_sin_ninguna_accion_el_jugador_queda_quieto(activar):
    contexto = activar()
    obtener_mi_posicion()          
    assert contexto.intencion_final() == INTENCION_POR_DEFECTO

LLAMADAS = [
    obtener_posicion_pelota,
    obtener_posicion_companeros,
    obtener_mi_posicion,
    obtener_posicion_contrincantes,
    puedo_patear_pelota,
    lambda: moverse_hacia("adelante", 100),
    lambda: patear_pelota(100, "adelante"),
]


@pytest.mark.parametrize("llamada", LLAMADAS)
def test_toda_primitiva_sin_contexto_activo_lanza_runtime_error(llamada):
    with pytest.raises(RuntimeError, match="fuera de la ejecución"):
        llamada()

def test_ninguna_primitiva_modifica_la_percepcion(activar):
    contexto = activar()
    antes = copy.deepcopy(dict(contexto.percepcion))
    for llamada in LLAMADAS:
        llamada()
    assert dict(contexto.percepcion) == antes


def test_la_percepcion_es_de_solo_lectura(activar):
    contexto = activar()
    with pytest.raises(TypeError):
        contexto.percepcion["mi_posicion"] = (0, 0)

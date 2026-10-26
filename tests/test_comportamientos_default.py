from itertools import product
from types import MappingProxyType, SimpleNamespace

import pytest

from Src.config.comportamientos_default import COMPORTAMIENTOS_DEFAULT

from Src.partido.cerebro.comportamiento.cargador import cargar_comportamiento
from Src.partido.cerebro.comportamiento.primitivas import PRIMITIVAS
from Src.partido.cerebro.contexto_ejecucion import ContextoDeEjecucion, Intencion

PACSS = SimpleNamespace(power=60, agility=60, control=60, speed=60, strength=60) 
CODIGOS = dict(COMPORTAMIENTOS_DEFAULT)

# equipo de la derecha
CONSTANTES = MappingProxyType({
    "POSICION_ARCO_PROPIO": (0, 25),
    "POSICION_ARCO_CONTRINCANTE": (100, 25),
    "POSICION_MEDIOCAMPO": (50, 25),
})
# equipo de la izquierda
CONSTANTES_INVERTIDAS = MappingProxyType({
    "POSICION_ARCO_PROPIO": (100, 25),
    "POSICION_ARCO_CONTRINCANTE": (0, 25),
    "POSICION_MEDIOCAMPO": (50, 25),
})

ID_COMPORTAMIENTOS = {
    "Buscar la pelota y patear": 1,
    "Ir al arco": 2,
    "Ir al mediocampo": 3,
}


def decidir(nombre, mi=(10, 10), pelota=(50, 25), companeros=((5, 5), (6, 6)),
            contrincantes=((90, 5), (90, 25), (90, 45)), constantes=CONSTANTES):
    """Ejecuta el comportamiento una vez y devuelve la Intencion que registró."""
    percepcion = MappingProxyType({
        "mi_posicion": mi,
        "posicion_pelota": pelota,
        "posicion_companeros": companeros,
        "posicion_contrincantes": contrincantes,
        "mi_pacss": PACSS,
        "puede_patear_por_recuperacion": True,
    })
    cargado = cargar_comportamiento(ID_COMPORTAMIENTOS[nombre], PRIMITIVAS)
    return cargado.ejecutar(ContextoDeEjecucion(percepcion, constantes))


@pytest.mark.parametrize("pelota, esperado", [
    ((30, 10), "adelante"),
    ((2, 10), "atrás"),
    ((10, 30), "abajo"),
    ((10, 2), "arriba"),
])
def test_buscar_la_pelota_camina_hacia_ella(pelota, esperado):
    assert decidir("Buscar la pelota y patear", mi=(10, 10), pelota=pelota) == Intencion("mover", esperado, 100)


def test_buscar_la_pelota_patea_hacia_el_arco_rival_cuando_puede():
    assert decidir("Buscar la pelota y patear", mi=(10, 10), pelota=(11, 10)) == Intencion("patear", "adelante", 100)
    assert decidir("Buscar la pelota y patear", mi=(90, 10), pelota=(89, 10),
                   constantes=CONSTANTES_INVERTIDAS) == Intencion("patear", "atrás", 100)


@pytest.mark.parametrize("mi, esperado", [
    ((10, 10), "adelante"),
    ((100, 10), "abajo"),
    ((100, 40), "arriba"),
])
def test_ir_al_arco(mi, esperado):
    assert decidir("Ir al arco", mi=mi) == Intencion("mover", esperado, 100)


def test_ir_al_arco_invertido_y_ya_en_el_arco():
    assert decidir("Ir al arco", mi=(90, 25), constantes=CONSTANTES_INVERTIDAS) == Intencion("mover", "atrás", 100)
    assert decidir("Ir al arco", mi=(100, 25)).tipo == "quieto"


@pytest.mark.parametrize("mi, esperado", [
    ((10, 10), "adelante"),
    ((80, 10), "atrás"),
    ((50, 5), "abajo"),
    ((50, 45), "arriba"),
])
def test_ir_al_mediocampo(mi, esperado):
    assert decidir("Ir al mediocampo", mi=mi) == Intencion("mover", esperado, 100)

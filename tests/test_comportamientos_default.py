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


def test_defender_el_arco_se_ubica_entre_el_arco_y_el_rival_mas_peligroso():
    assert decidir(
        "Defender el arco",
        mi=(10, 10),
        companeros=((5, 5), (6, 6)),
        contrincantes=((30, 15), (60, 25), (80, 40)),
    ) == Intencion("mover", "adelante", 100)


def test_defender_el_arco_funciona_con_el_equipo_invertido():
    assert decidir(
        "Defender el arco",
        mi=(90, 20),
        companeros=((70, 15), (75, 15)),
        contrincantes=((70, 15), (50, 25), (20, 40)),
        constantes=CONSTANTES_INVERTIDAS,
    ) == Intencion("mover", "atrás", 100)


def test_defender_el_arco_se_desplaza_si_un_companero_ya_cubre_el_objetivo():
    assert decidir(
        "Defender el arco",
        mi=(15, 20),
        companeros=((15, 20), (5, 5)),
        contrincantes=((30, 15), (60, 25), (80, 40)),
    ) == Intencion("mover", "abajo", 100)


def test_desmarcarse_se_separa_del_companero_mas_cercano_a_la_pelota():
    assert decidir(
        "Desmarcarse para recibir",
        mi=(40, 20),
        pelota=(50, 25),
        companeros=((51, 25), (10, 10)),
    ) == Intencion("mover", "adelante", 100)

def test_desmarcarse_funciona_con_el_equipo_invertido_y_en_el_otro_costado():
    assert decidir(
        "Desmarcarse para recibir",
        mi=(41, 30),
        pelota=(50, 25),
        companeros=((49, 25), (10, 10)),
        constantes=CONSTANTES_INVERTIDAS,
    ) == Intencion("mover", "abajo", 100)


def test_desmarcarse_sale_de_la_posicion_del_companero_para_evitar_superponerse():
    assert decidir(
        "Desmarcarse para recibir",
        mi=(40, 20),
        pelota=(50, 25),
        companeros=((51, 25), (10, 10)),
    ) == Intencion("mover", "adelante", 100)


def test_desmarcarse_busca_la_pelota_al_llegar_a_la_posicion_libre():
    assert decidir(
        "Desmarcarse para recibir",
        mi=(48, 28),
        pelota=(60, 28),
        companeros=((40, 20), (10, 10)),
    ) == Intencion("mover", "adelante", 100)


def test_desmarcarse_patea_al_tener_la_pelota_al_alcance():
    assert decidir(
        "Desmarcarse para recibir",
        mi=(48, 28),
        pelota=(49, 28),
        companeros=((40, 20), (10, 10)),
    ) == Intencion("patear", "adelante", 100)

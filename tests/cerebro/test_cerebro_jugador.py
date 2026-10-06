from types import MappingProxyType, SimpleNamespace

import pytest

from Src.partido.cerebro.cerebro_jugador import CerebroLocal
from Src.partido.cerebro.comportamiento.cargador import cargar_comportamiento
from Src.partido.cerebro.comportamiento.errores_de_comportamiento import ErrorDeEjecucionDeComportamiento
from Src.partido.cerebro.comportamiento.primitivas import PRIMITIVAS
from Src.partido.cerebro.contexto_ejecucion import INTENCION_POR_DEFECTO, Intencion

PACSS = SimpleNamespace(power=60, agility=60, control=60, speed=60, strength=60)
CONSTANTES = MappingProxyType({"POSICION_ARCO_CONTRINCANTE": (100, 25)})

AVANZAR = "def comportamiento():\n    moverse_hacia('adelante', 100)\n"
ROTO = "def comportamiento():\n    x = 1 / 0\n"
CONDICIONAL = (
    "def comportamiento():\n"
    "    x, y = obtener_mi_posicion()\n"
    "    if x < 5:\n"
    "        moverse_hacia('adelante', 100)\n"
)


def cargar(texto, id_comportamiento=1, nombre="t"):
    return cargar_comportamiento(texto, id_comportamiento, nombre, PRIMITIVAS)


def percepcion(mi=(0, 0), pelota=(50, 25)):
    return MappingProxyType({
        "mi_posicion": mi, "posicion_pelota": pelota, "posicion_companeros": (),
        "posicion_contrincantes": (), "mi_pacss": PACSS,
        "puede_patear_por_recuperacion": True,
    })


def test_decide_con_el_comportamiento_asignado_al_jugador():
    cerebro = CerebroLocal({10: cargar(AVANZAR)})
    assert cerebro.decidir(10, percepcion(), CONSTANTES) == Intencion("mover", "adelante", 100)


def test_cada_jugador_usa_su_propio_comportamiento():
    cerebro = CerebroLocal({
        1: cargar(AVANZAR, 1, "avanzar"),
        2: cargar("def comportamiento():\n    patear_pelota(80, 'atrás')\n", 2, "patear"),
    })
    assert cerebro.decidir(1, percepcion(), CONSTANTES) == Intencion("mover", "adelante", 100)
    assert cerebro.decidir(2, percepcion(pelota=(1, 0)), CONSTANTES) == Intencion("patear", "atrás", 80)


def test_le_entrega_al_comportamiento_la_percepcion_y_las_constantes_recibidas():
    texto = (
        "def comportamiento():\n"
        "    x, y = obtener_mi_posicion()\n"
        "    arco_x, arco_y = obtener_posicion_arco_contrincante()\n"
        "    moverse_hacia('adelante' if x < arco_x else 'atrás', 100)\n"
    )
    cerebro = CerebroLocal({1: cargar(texto)})
    assert cerebro.decidir(1, percepcion(mi=(10, 10)), CONSTANTES).detalle == "adelante"
    assert cerebro.decidir(1, percepcion(mi=(100, 10)), CONSTANTES).detalle == "atrás"


def test_un_comportamiento_puede_estar_asignado_a_varios_jugadores():
    compartido = cargar(CONDICIONAL)
    cerebro = CerebroLocal({1: compartido, 2: compartido, 3: compartido})
    assert cerebro.decidir(1, percepcion(mi=(1, 0)), CONSTANTES) == Intencion("mover", "adelante", 100)
    assert cerebro.decidir(2, percepcion(mi=(9, 0)), CONSTANTES) == INTENCION_POR_DEFECTO
    assert cerebro.decidir(3, percepcion(mi=(2, 0)), CONSTANTES) == Intencion("mover", "adelante", 100)


def test_cada_decision_arranca_con_un_contexto_nuevo():
    cerebro = CerebroLocal({1: cargar(CONDICIONAL)})
    assert cerebro.decidir(1, percepcion(mi=(1, 0)), CONSTANTES) == Intencion("mover", "adelante", 100)
    assert cerebro.decidir(1, percepcion(mi=(9, 0)), CONSTANTES) == INTENCION_POR_DEFECTO


def test_un_comportamiento_roto_devuelve_quieto_y_no_rompe_al_cerebelo():
    cerebro = CerebroLocal({1: cargar(ROTO)})
    assert cerebro.decidir(1, percepcion(), CONSTANTES) == INTENCION_POR_DEFECTO


def test_un_jugador_sin_comportamiento_lanza_value_error():
    cerebro = CerebroLocal({1: cargar(AVANZAR)})
    with pytest.raises(ValueError, match="99"):
        cerebro.decidir(99, percepcion(), CONSTANTES)
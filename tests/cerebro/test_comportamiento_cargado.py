from concurrent.futures import ThreadPoolExecutor
from dataclasses import FrozenInstanceError
from threading import Barrier
from types import MappingProxyType, SimpleNamespace

import pytest

from Src.partido.cerebro.comportamiento.cargador import cargar_comportamiento
from Src.partido.cerebro.comportamiento.errores_de_comportamiento import ErrorDeEjecucionDeComportamiento
from Src.partido.cerebro.comportamiento.primitivas import PRIMITIVAS
from Src.partido.cerebro.contexto_ejecucion import (
    INTENCION_POR_DEFECTO,
    ContextoDeEjecucion,
    Intencion,
    contexto_actual,
)

PACSS = SimpleNamespace(power=60, agility=60, control=60, speed=60, strength=60)


def cargar(texto, id_comportamiento=1, nombre="t"):
    return cargar_comportamiento(texto, id_comportamiento, nombre, PRIMITIVAS)


def contexto(mi=(0, 0), constantes=None):
    percepcion = MappingProxyType({
        "mi_posicion": mi, "posicion_pelota": (50, 25), "posicion_companeros": (),
        "posicion_contrincantes": (), "mi_pacss": PACSS,
        "puede_patear_por_recuperacion": True,
    })
    return ContextoDeEjecucion(percepcion, MappingProxyType(constantes or {}))


def assert_sin_contexto_activo():
    with pytest.raises(RuntimeError):
        contexto_actual()


def test_devuelve_la_intencion_registrada():
    cargado = cargar("def comportamiento():\n    moverse_hacia('abajo', 70)\n")
    assert cargado.ejecutar(contexto()) == Intencion("mover", "abajo", 70)
    assert_sin_contexto_activo()


def test_si_no_llama_a_ninguna_accion_devuelve_quieto():
    cargado = cargar("def comportamiento():\n    pass\n")
    assert cargado.ejecutar(contexto()) == INTENCION_POR_DEFECTO


def test_un_error_del_codigo_del_usuario_se_convierte_en_error_de_ejecucion():
    cargado = cargar("def comportamiento():\n    x = 1 / 0\n", 4, "dividir")
    with pytest.raises(ErrorDeEjecucionDeComportamiento) as info:
        cargado.ejecutar(contexto())
    error = info.value
    assert (error.id_comportamiento, error.nombre) == (4, "dividir")
    assert isinstance(error.causa, ZeroDivisionError)
    assert error.__cause__ is error.causa
    assert_sin_contexto_activo()


def test_un_error_dentro_de_una_primitiva_tambien_se_convierte():
    cargado = cargar("def comportamiento():\n    moverse_hacia('izquierda', 10)\n")
    with pytest.raises(ErrorDeEjecucionDeComportamiento) as info:
        cargado.ejecutar(contexto())
    assert isinstance(info.value.causa, ValueError)
    assert_sin_contexto_activo()


def test_dos_hilos_ejecutan_el_mismo_comportamiento_con_contextos_aislados():
    barrera = Barrier(2)
    primitivas = {**PRIMITIVAS, "esperar_al_otro_hilo": lambda: barrera.wait(timeout=3)}
    cargado = cargar_comportamiento(
        "def comportamiento():\n"
        "    esperar_al_otro_hilo()\n"
        "    x, y = obtener_mi_posicion()\n"
        "    moverse_hacia('adelante' if x == 10 else 'atrás', x)\n",
        1,
        "compartido",
        primitivas,
    )
    contextos = (contexto(mi=(10, 0)), contexto(mi=(20, 0)))

    with ThreadPoolExecutor(max_workers=2) as executor:
        intenciones = list(executor.map(cargado.ejecutar, contextos))

    assert intenciones == [
        Intencion("mover", "adelante", 10),
        Intencion("mover", "atrás", 20),
    ]


def test_el_comportamiento_cargado_es_inmutable():
    cargado = cargar("def comportamiento():\n    pass\n")
    with pytest.raises(FrozenInstanceError):
        cargado.nombre = "otro"
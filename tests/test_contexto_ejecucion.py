import threading
from dataclasses import FrozenInstanceError
from types import MappingProxyType

import pytest

from Src.cerebro.contexto_ejecucion import (
    INTENCION_POR_DEFECTO,
    ContextoDeEjecucion,
    Intencion,
    activar_contexto,
    contexto_actual,
    desactivar_contexto,
)


def nuevo_contexto(percepcion=None):
    return ContextoDeEjecucion(MappingProxyType(percepcion or {}), MappingProxyType({}))


# ---------------------------------------------------------------- Intencion
def test_la_intencion_por_defecto_es_quieto():
    assert INTENCION_POR_DEFECTO == Intencion("quieto")
    assert INTENCION_POR_DEFECTO.detalle is None
    assert INTENCION_POR_DEFECTO.porcentaje == 100


def test_la_intencion_es_inmutable():
    intencion = Intencion("mover", "adelante", 50)
    with pytest.raises(FrozenInstanceError):
        intencion.tipo = "patear"


def test_dos_intenciones_iguales_se_comparan_por_valor():
    assert Intencion("mover", "arriba", 10) == Intencion("mover", "arriba", 10)
    assert Intencion("mover", "arriba", 10) != Intencion("mover", "abajo", 10)


# ---------------------------------------------------------------- ContextoDeEjecucion
def test_un_contexto_nuevo_no_tiene_intencion_registrada():
    assert nuevo_contexto().intencion_final() == INTENCION_POR_DEFECTO


def test_el_contexto_guarda_la_percepcion_y_las_constantes_tal_cual():
    percepcion = MappingProxyType({"mi_posicion": (1, 2)})
    constantes = MappingProxyType({"POSICION_MEDIOCAMPO": (50, 25)})
    contexto = ContextoDeEjecucion(percepcion, constantes)
    assert contexto.percepcion is percepcion
    assert contexto.constantes is constantes


def test_registrar_guarda_la_intencion():
    contexto = nuevo_contexto()
    contexto.registrar(Intencion("patear", "adelante", 80))
    assert contexto.intencion_final() == Intencion("patear", "adelante", 80)


def test_gana_la_ultima_intencion_registrada():
    contexto = nuevo_contexto()
    contexto.registrar(Intencion("mover", "adelante", 100))
    contexto.registrar(Intencion("patear", "atrás", 50))
    assert contexto.intencion_final() == Intencion("patear", "atrás", 50)


@pytest.mark.parametrize("basura", [None, ("mover", "adelante", 100), "mover", 5])
def test_registrar_rechaza_lo_que_no_es_una_intencion(basura):
    contexto = nuevo_contexto()
    with pytest.raises(TypeError):
        contexto.registrar(basura)
    assert contexto.intencion_final() == INTENCION_POR_DEFECTO   # no quedó a medias


def test_dos_contextos_no_comparten_intencion():
    a, b = nuevo_contexto(), nuevo_contexto()
    a.registrar(Intencion("mover", "adelante", 100))
    assert b.intencion_final() == INTENCION_POR_DEFECTO


# ---------------------------------------------------------------- el casillero
def test_sin_contexto_activo_falla_con_un_mensaje_claro():
    with pytest.raises(RuntimeError, match="fuera de la ejecución"):
        contexto_actual()


def test_activar_y_desactivar():
    contexto = nuevo_contexto()
    token = activar_contexto(contexto)
    try:
        assert contexto_actual() is contexto
    finally:
        desactivar_contexto(token)
    with pytest.raises(RuntimeError):
        contexto_actual()


def test_los_contextos_anidados_se_restauran_en_orden():
    a, b = nuevo_contexto(), nuevo_contexto()
    token_a = activar_contexto(a)
    token_b = activar_contexto(b)
    assert contexto_actual() is b
    desactivar_contexto(token_b)
    assert contexto_actual() is a          # volvió el anterior, no quedó vacío
    desactivar_contexto(token_a)
    with pytest.raises(RuntimeError):
        contexto_actual()


def test_el_contexto_activo_no_se_filtra_a_otro_hilo():
    token = activar_contexto(nuevo_contexto())
    resultado = []

    def en_otro_hilo():
        try:
            contexto_actual()
            resultado.append("lo vio")
        except RuntimeError:
            resultado.append("no lo vio")

    try:
        hilo = threading.Thread(target=en_otro_hilo)
        hilo.start()
        hilo.join()
    finally:
        desactivar_contexto(token)
    assert resultado == ["no lo vio"]
from types import MappingProxyType

import pytest

from Src.cerebro.comportamiento.ejecutar_comportamiento import (
    INTENCION_POR_DEFECTO,
    ComportamientoCargado,
    ContextoDeEjecucion,
    Intencion,
    activar_contexto,
    contexto_actual,
    desactivar_contexto,
)
from Src.cerebro.comportamiento.errores_de_comportamiento import (
    ErrorDeEjecucionDeComportamiento,
)
from Src.cerebro.comportamiento.primitivas import moverse_hacia, patear_pelota


def crear_contexto(constantes=None, percepcion=None):
    return ContextoDeEjecucion(
        MappingProxyType(percepcion or {}),
        MappingProxyType(constantes or {}),
    )


def comportamiento_sin_acciones():
    pass


def comportamiento_con_varias_acciones():
    moverse_hacia("adelante", 60)
    patear_pelota(35, "arriba")


def comportamiento_con_error():
    raise ValueError("falló la estrategia")


def test_ejecutar_sin_acciones_devuelve_intencion_por_defecto():
    comportamiento = ComportamientoCargado(1, "sin acción", comportamiento_sin_acciones)

    resultado = comportamiento.ejecutar(crear_contexto())

    assert resultado is INTENCION_POR_DEFECTO


def test_ejecutar_devuelve_la_ultima_intencion_registrada():
    comportamiento = ComportamientoCargado(
        2, "varias acciones", comportamiento_con_varias_acciones
    )

    resultado = comportamiento.ejecutar(crear_contexto())

    assert resultado == Intencion("patear", "arriba", 35)


def test_el_contexto_se_desactiva_al_finalizar_correctamente():
    comportamiento = ComportamientoCargado(3, "sin acción", comportamiento_sin_acciones)

    comportamiento.ejecutar(crear_contexto())

    with pytest.raises(RuntimeError, match="fuera de la ejecución"):
        contexto_actual()


def test_los_errores_del_comportamiento_se_envuelven_y_desactivan_el_contexto():
    comportamiento = ComportamientoCargado(4, "comportamiento roto", comportamiento_con_error)

    with pytest.raises(ErrorDeEjecucionDeComportamiento) as error:
        comportamiento.ejecutar(crear_contexto())

    assert error.value.id_comportamiento == 4
    assert error.value.nombre == "comportamiento roto"
    assert isinstance(error.value.causa, ValueError)
    assert str(error.value.causa) == "falló la estrategia"
    assert isinstance(error.value.__cause__, ValueError)
    with pytest.raises(RuntimeError, match="fuera de la ejecución"):
        contexto_actual()


def test_la_ejecucion_anidada_restaura_el_contexto_exterior():
    exterior = crear_contexto()
    interior = crear_contexto()
    comportamiento = ComportamientoCargado(5, "anidado", comportamiento_sin_acciones)
    token = activar_contexto(exterior)
    try:
        assert comportamiento.ejecutar(interior) is INTENCION_POR_DEFECTO
        assert contexto_actual() is exterior
    finally:
        desactivar_contexto(token)


def test_las_constantes_se_inyectan_sin_modificar_los_globals_originales():
    namespace = {
        "__builtins__": {},
        "moverse_hacia": moverse_hacia,
        "VELOCIDAD": 10,
    }
    exec(
        "def comportamiento():\n"
        "    moverse_hacia('adelante', VELOCIDAD)\n",
        namespace,
    )
    comportamiento = ComportamientoCargado(6, "usa constantes", namespace["comportamiento"])

    resultado = comportamiento.ejecutar(crear_contexto(constantes={"VELOCIDAD": 75}))

    assert resultado == Intencion("mover", "adelante", 75)
    assert namespace["VELOCIDAD"] == 10


def test_el_mismo_comportamiento_usa_las_constantes_de_cada_ejecucion():
    namespace = {
        "__builtins__": {},
        "moverse_hacia": moverse_hacia,
        "VELOCIDAD": 10,
    }
    exec(
        "def comportamiento():\n"
        "    moverse_hacia('adelante', VELOCIDAD)\n",
        namespace,
    )
    comportamiento = ComportamientoCargado(7, "compartido", namespace["comportamiento"])

    primera = comportamiento.ejecutar(crear_contexto(constantes={"VELOCIDAD": 20}))
    segunda = comportamiento.ejecutar(crear_contexto(constantes={"VELOCIDAD": 90}))

    assert primera == Intencion("mover", "adelante", 20)
    assert segunda == Intencion("mover", "adelante", 90)

import subprocess
from types import MappingProxyType, SimpleNamespace

import pytest

from Src.partido.cerebro.comportamiento import validador_dinamico as validador
from Src.partido.cerebro.comportamiento.errores_de_comportamiento import (
    ErrorDeValidacionDeComportamiento,
    Violacion,
)
from Src.partido.cerebro.comportamiento.escenarios_de_prueba import Escenario


def escenario(nombre, constantes=None):
    return Escenario(nombre, MappingProxyType({}), MappingProxyType(constantes or {}))


def test_ejecutar_en_escenarios_acepta_comportamiento_valido():
    violaciones = validador.ejecutar_en_escenarios(
        "def comportamiento():\n    moverse_hacia('adelante', 70)\n"
    )

    assert violaciones == []


def test_ejecutar_en_escenarios_informa_error_de_carga_como_d1():
    violaciones = validador.ejecutar_en_escenarios("def comportamiento(:\n")

    assert len(violaciones) == 1
    assert violaciones[0].regla == "D1"
    assert "no se pudo cargar" in violaciones[0].mensaje


def test_ejecutar_en_escenarios_informa_error_del_usuario_y_escenarios():
    violaciones = validador.ejecutar_en_escenarios(
        "def comportamiento():\n    x = 1 / 0\n",
        [escenario("prueba A"), escenario("prueba B")],
    )

    assert violaciones == [
        Violacion(
            "D2",
            2,
            "ZeroDivisionError: division by zero (escenarios: prueba A, prueba B)",
        )
    ]


def test_ejecutar_en_escenarios_informa_timeout_y_detiene_la_prueba(monkeypatch):
    class ComportamientoLento:
        def ejecutar(self, contexto):
            while True:
                pass

    monkeypatch.setattr(validador, "cargar_comportamiento", lambda *args: ComportamientoLento())

    violaciones = validador.ejecutar_en_escenarios(
        "def comportamiento():\n    pass\n",
        [escenario("lento"), escenario("no debe ejecutarse")],
        limite_s=0.01,
    )

    assert len(violaciones) == 1
    assert violaciones[0].regla == "D3"
    assert "lento" in violaciones[0].mensaje


def test_ejecutar_en_escenarios_informa_memoria_agotada_y_detiene_la_prueba(monkeypatch):
    class ComportamientoSinMemoria:
        def ejecutar(self, contexto):
            raise validador.ErrorDeEjecucionDeComportamiento(
                0, "validacion_dinamica", MemoryError()
            )

    monkeypatch.setattr(
        validador,
        "cargar_comportamiento",
        lambda *args: ComportamientoSinMemoria(),
    )

    violaciones = validador.ejecutar_en_escenarios(
        "def comportamiento():\n    pass\n",
        [escenario("sin memoria"), escenario("no debe ejecutarse")],
    )

    assert len(violaciones) == 1
    assert violaciones[0].regla == "D4"
    assert "sin memoria" in violaciones[0].mensaje


def test_encontrar_violaciones_dinamicas_ejecuta_el_comportamiento_en_subproceso():
    violaciones = validador.encontrar_violaciones_dinamicas(
        "def comportamiento():\n    moverse_hacia('abajo', 50)\n"
    )

    assert violaciones == []


def test_encontrar_violaciones_dinamicas_no_lanza_codigo_rechazado_estaticamente(monkeypatch):
    def subproceso_inesperado(texto):
        pytest.fail("No debe iniciar un subproceso si la validación estática falla")

    monkeypatch.setattr(validador, "_correr_en_subproceso", subproceso_inesperado)

    violaciones = validador.encontrar_violaciones_dinamicas(
        "def comportamiento():\n    open('archivo')\n"
    )

    assert [violacion.regla for violacion in violaciones] == ["R7"]


def test_validar_dinamico_lanza_error_con_violaciones():
    with pytest.raises(ErrorDeValidacionDeComportamiento) as info:
        validador.validar_dinamico(
            "def comportamiento():\n    moverse_hacia('diagonal', 50)\n"
        )

    assert [violacion.regla for violacion in info.value.violaciones] == ["R8"]


def test_timeout_total_del_subproceso_se_informa_como_d3(monkeypatch):
    def expirar(*args, **kwargs):
        raise subprocess.TimeoutExpired("python", validador.TIMEOUT_TOTAL_S)

    monkeypatch.setattr(validador.subprocess, "run", expirar)

    violaciones = validador._correr_en_subproceso("def comportamiento():\n    pass\n")

    assert violaciones == [
        Violacion(
            "D3",
            None,
            f"superó el tiempo máximo de {validador.TIMEOUT_TOTAL_S} s y fue detenido",
        )
    ]


def test_fallo_interno_del_subproceso_no_se_confunde_con_fallo_del_usuario(monkeypatch):
    monkeypatch.setattr(
        validador.subprocess,
        "run",
        lambda *args, **kwargs: SimpleNamespace(returncode=1, stderr="fallo del hijo"),
    )

    with pytest.raises(validador.ErrorInternoDelValidadorDinamico, match="fallo del hijo"):
        validador._correr_en_subproceso("def comportamiento():\n    pass\n")


def test_respuesta_ilegible_del_subproceso_lanza_error_interno(monkeypatch):
    monkeypatch.setattr(
        validador.subprocess,
        "run",
        lambda *args, **kwargs: SimpleNamespace(returncode=0, stdout="no es json\n"),
    )

    with pytest.raises(validador.ErrorInternoDelValidadorDinamico, match="respuesta ilegible"):
        validador._correr_en_subproceso("def comportamiento():\n    pass\n")

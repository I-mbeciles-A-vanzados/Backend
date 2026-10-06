import pytest

from Src.partido.cerebro.comportamiento.cargador import NOMBRE_FUNCION_ENTRADA, cargar_comportamiento
from Src.partido.cerebro.comportamiento.comportamiento_cargado import ComportamientoCargado
from Src.partido.cerebro.comportamiento.errores_de_comportamiento import (
    ErrorDeCargaDeComportamiento,
    ErrorDeComportamiento,
    ErrorDeEjecucionDeComportamiento,
)
from Src.partido.cerebro.comportamiento.primitivas import PRIMITIVAS
from Src.partido.cerebro.contexto_ejecucion import ContextoDeEjecucion, Intencion
from types import MappingProxyType, SimpleNamespace

PACSS = SimpleNamespace(power=60, agility=60, control=60, speed=60, strength=60)
VALIDO = "def comportamiento():\n    moverse_hacia('adelante', 100)\n"


def cargar(texto, id_comportamiento=7, nombre="mi comportamiento", primitivas=PRIMITIVAS):
    return cargar_comportamiento(texto, id_comportamiento, nombre, primitivas)


def correr(cargado):
    percepcion = MappingProxyType({
        "mi_posicion": (0, 0), "posicion_pelota": (5, 5), "posicion_companeros": (),
        "posicion_contrincantes": (), "mi_pacss": PACSS,
        "puede_patear_por_recuperacion": True,
    })
    return cargado.ejecutar(ContextoDeEjecucion(percepcion, MappingProxyType({})))


# casos exitosos
def test_un_texto_valido_se_carga_y_conserva_id_y_nombre():
    cargado = cargar(VALIDO, 7, "Ir adelante")
    assert isinstance(cargado, ComportamientoCargado)
    assert (cargado.id_comportamiento, cargado.nombre) == (7, "Ir adelante")


def test_la_funcion_de_entrada_se_llama_comportamiento():
    assert NOMBRE_FUNCION_ENTRADA == "comportamiento"


def test_un_comportamiento_cargado_se_puede_ejecutar():
    assert correr(cargar(VALIDO)) == Intencion("mover", "adelante", 100)


def test_cargar_solo_define_la_funcion_no_ejecuta_su_cuerpo():
    llamadas = []
    catalogo = {"marcar": lambda: llamadas.append("ejecutado")}
    cargado = cargar("def comportamiento():\n    marcar()\n", primitivas=catalogo)
    assert llamadas == []                       # cargar no corrió nada
    correr(cargado)
    assert llamadas == ["ejecutado"]            # recién ejecutar corre el cuerpo


def test_un_error_de_sintaxis_lanza_error_de_carga():
    with pytest.raises(ErrorDeCargaDeComportamiento) as info:
        cargar("def comportamiento(:\n    pass", 3, "roto")
    error = info.value
    assert (error.id_comportamiento, error.nombre) == (3, "roto")
    assert "no se pudo cargar" in error.motivo
    assert isinstance(error.__cause__, SyntaxError)      
    assert "roto" in str(error) and "3" in str(error)    


def test_un_texto_sin_la_funcion_comportamiento_lanza_error_de_carga():
    with pytest.raises(ErrorDeCargaDeComportamiento, match="comportamiento"):
        cargar("def otra_cosa():\n    pass")


def test_un_texto_vacio_lanza_error_de_carga():
    with pytest.raises(ErrorDeCargaDeComportamiento):
        cargar("")


def test_un_error_al_definir_el_texto_lanza_error_de_carga():
    with pytest.raises(ErrorDeCargaDeComportamiento):
        cargar("x = 1 / 0\ndef comportamiento():\n    pass")


def test_funcion_con_parametros_carga_pero_falla_al_ejecutar():
    cargado = cargar("def comportamiento(x):\n    pass")
    with pytest.raises(ErrorDeEjecucionDeComportamiento) as info:
        correr(cargado)
    assert isinstance(info.value.causa, TypeError)
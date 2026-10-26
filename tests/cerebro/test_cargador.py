import pytest

from types import MappingProxyType, SimpleNamespace
from unittest.mock import MagicMock

from Src.partido.cerebro.comportamiento import cargador
from Src.partido.cerebro.comportamiento.cargador import (
    NOMBRE_FUNCION_ENTRADA,
    ComportamientoCargado,
    cargar_comportamiento,
)
from Src.partido.cerebro.comportamiento.errores_de_comportamiento import (
    ErrorDeCargaDeComportamiento,
    ErrorDeEjecucionDeComportamiento,
)
from Src.partido.cerebro.comportamiento.primitivas import PRIMITIVAS
from Src.partido.cerebro.contexto_ejecucion import (
    ContextoDeEjecucion,
    Intencion,
)


PACSS = SimpleNamespace(
    power=60,
    agility=60,
    control=60,
    speed=60,
    strength=60,
)

VALIDO = (
    "def comportamiento():\n"
    "    moverse_hacia('adelante', 100)\n"
)


@pytest.fixture
def db_mock(monkeypatch):
    """
    Simula la sesión y la consulta a la base de datos.
    No requiere una base de datos real.
    """
    db = MagicMock()

    session_factory = MagicMock()
    session_factory.return_value.__enter__.return_value = db

    monkeypatch.setattr(
        cargador,
        "SessionLocal",
        session_factory,
    )

    return db


def cargar(
    codigo=VALIDO,
    id_comportamiento=7,
    nombre="Ir adelante",
    primitivas=None,
    db_mock=None,
):
    """
    Prepara un registro simulado y llama a la nueva interfaz
    de cargar_comportamiento.
    """
    if primitivas is None:
        primitivas = PRIMITIVAS

    if db_mock is not None:
        db_mock.get.return_value = SimpleNamespace(
            id=id_comportamiento,
            nombre=nombre,
            codigo=codigo,
        )

    return cargar_comportamiento(
        id_comportamiento=id_comportamiento,
        primitivas=primitivas,
    )


def correr(cargado):
    percepcion = MappingProxyType({
        "mi_posicion": (0, 0),
        "posicion_pelota": (5, 5),
        "posicion_companeros": (),
        "posicion_contrincantes": (),
        "mi_pacss": PACSS,
        "puede_patear_por_recuperacion": True,
    })

    contexto = ContextoDeEjecucion(
        percepcion,
        MappingProxyType({}),
    )

    return cargado.ejecutar(contexto)


# ============================================================
# Casos exitosos
# ============================================================

def test_un_comportamiento_valido_se_carga_y_conserva_id_y_nombre(
    db_mock,
):
    cargado = cargar(
        codigo=VALIDO,
        id_comportamiento=7,
        nombre="Ir adelante",
        db_mock=db_mock,
    )

    assert isinstance(cargado, ComportamientoCargado)
    assert cargado.id_comportamiento == 7
    assert cargado.nombre == "Ir adelante"

    db_mock.get.assert_called_once_with(
        cargador.Comportamiento,
        7,
    )


def test_la_funcion_de_entrada_se_llama_comportamiento():
    assert NOMBRE_FUNCION_ENTRADA == "comportamiento"


def test_un_comportamiento_cargado_se_puede_ejecutar(db_mock):
    cargado = cargar(db_mock=db_mock)

    assert correr(cargado) == Intencion(
        "mover",
        "adelante",
        100,
    )


def test_cargar_solo_define_la_funcion_no_ejecuta_su_cuerpo(
    db_mock,
):
    llamadas = []

    catalogo = {
        "marcar": lambda: llamadas.append("ejecutado"),
    }

    codigo = (
        "def comportamiento():\n"
        "    marcar()\n"
    )

    cargado = cargar(
        codigo=codigo,
        primitivas=catalogo,
        db_mock=db_mock,
    )

    assert llamadas == []

    correr(cargado)

    assert llamadas == ["ejecutado"]


# ============================================================
# Errores durante la carga
# ============================================================

def test_un_id_inexistente_lanza_error_de_carga(db_mock):
    db_mock.get.return_value = None

    with pytest.raises(ErrorDeCargaDeComportamiento) as info:
        cargar_comportamiento(
            id_comportamiento=999,
            primitivas=PRIMITIVAS,
        )

    error = info.value

    assert error.id_comportamiento == 999
    assert "no existe" in error.motivo.lower()

    db_mock.get.assert_called_once_with(
        cargador.Comportamiento,
        999,
    )


def test_un_error_de_sintaxis_lanza_error_de_carga(db_mock):
    with pytest.raises(ErrorDeCargaDeComportamiento) as info:
        cargar(
            codigo="def comportamiento(:\n    pass",
            id_comportamiento=3,
            nombre="roto",
            db_mock=db_mock,
        )

    error = info.value

    assert error.id_comportamiento == 3
    assert error.nombre == "roto"
    assert "no se pudo cargar" in error.motivo.lower()
    assert isinstance(error.__cause__, SyntaxError)
    assert "roto" in str(error)
    assert "3" in str(error)


def test_un_codigo_sin_la_funcion_comportamiento_lanza_error(
    db_mock,
):
    with pytest.raises(
        ErrorDeCargaDeComportamiento,
        match="comportamiento",
    ):
        cargar(
            codigo="def otra_cosa():\n    pass",
            db_mock=db_mock,
        )


def test_un_codigo_vacio_lanza_error_de_carga(db_mock):
    with pytest.raises(ErrorDeCargaDeComportamiento):
        cargar(
            codigo="",
            db_mock=db_mock,
        )


def test_un_error_al_definir_el_codigo_lanza_error_de_carga(
    db_mock,
):
    codigo = (
        "x = 1 / 0\n"
        "def comportamiento():\n"
        "    pass\n"
    )

    with pytest.raises(ErrorDeCargaDeComportamiento):
        cargar(
            codigo=codigo,
            db_mock=db_mock,
        )


# ============================================================
# Errores durante la ejecución
# ============================================================

def test_funcion_con_parametros_falla_al_ejecutarse(db_mock):
    codigo = (
        "def comportamiento(x):\n"
        "    pass\n"
    )

    cargado = cargar(
        codigo=codigo,
        db_mock=db_mock,
    )

    with pytest.raises(ErrorDeEjecucionDeComportamiento) as info:
        correr(cargado)

    assert isinstance(info.value.causa, TypeError)


# ============================================================
# Interacción con la base de datos
# ============================================================

def test_se_busca_el_comportamiento_por_su_id(db_mock):
    cargar(
        id_comportamiento=42,
        nombre="Comportamiento de prueba",
        db_mock=db_mock,
    )

    db_mock.get.assert_called_once_with(
        cargador.Comportamiento,
        42,
    )


def test_se_cierra_la_sesion_despues_de_la_consulta(db_mock):
    cargar(db_mock=db_mock)

    # SessionLocal() devuelve un gestor de contexto.
    # Al salir del bloque with, se invoca __exit__.
    cargador.SessionLocal.return_value.__exit__.assert_called_once()
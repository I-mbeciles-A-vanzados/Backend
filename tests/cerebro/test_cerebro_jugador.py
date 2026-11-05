from types import MappingProxyType, SimpleNamespace

import pytest

from Src.partido.cerebro.comportamiento.cargador import cargar_comportamiento
from Src.partido.cerebro.comportamiento.primitivas import PRIMITIVAS
from Src.partido.cerebro.cerebro_jugador import CerebroLocal
from Src.partido.cerebro.contexto_ejecucion import (
    INTENCION_POR_DEFECTO,
    Intencion,
    contexto_actual,
)
from Src.partido.modelos.jugador_en_partido import JugadorEnPartido, Pacss


PACSS = Pacss(60, 60, 60, 60, 60)

CONSTANTES = MappingProxyType({
    "POSICION_ARCO_CONTRINCANTE": (100, 25),
})

AVANZAR = (
    "def comportamiento():\n"
    "    moverse_hacia('adelante', 100)\n"
)

ROTO = (
    "def comportamiento():\n"
    "    x = 1 / 0\n"
)

CONDICIONAL = (
    "def comportamiento():\n"
    "    x, y = obtener_mi_posicion()\n"
    "    if x < 5:\n"
    "        moverse_hacia('adelante', 100)\n"
)

PATEAR = (
    "def comportamiento():\n"
    "    patear_pelota(80, 'atrás')\n"
)


def percepcion(mi=(0, 0), pelota=(50, 25)):
    return MappingProxyType({
        "mi_posicion": mi,
        "posicion_pelota": pelota,
        "posicion_companeros": (),
        "posicion_contrincantes": (),
        "mi_pacss": PACSS,
        "puede_patear_por_recuperacion": True,
    })


def registro(id_comportamiento, codigo, nombre="t"):
    """Simula un registro de la tabla Comportamiento."""
    return SimpleNamespace(
        id=id_comportamiento,
        codigo=codigo,
        nombre=nombre,
    )


@pytest.fixture
def preparar_bd(monkeypatch):
    registros = {}
    db = SimpleNamespace()

    def obtener_registro(modelo, id_comportamiento):
        return registros.get(id_comportamiento)

    db.get = obtener_registro

    class SesionSimulada:
        def __enter__(self):
            return db

        def __exit__(self, exc_type, exc_value, traceback):
            return False

    import Src.partido.cerebro.comportamiento.cargador as modulo_cargador
    monkeypatch.setattr(
        modulo_cargador,
        "SessionLocal",
        SesionSimulada,
    )

    return registros


def crear_jugador_con_comportamiento(id_jugador, id_comportamiento, preparar_bd):
    cargado = cargar_comportamiento(id_comportamiento, PRIMITIVAS)
    return JugadorEnPartido(
        id_jugador=id_jugador,
        pacss=PACSS,
        posicion_inicial=(0, 0),
        es_titular=True,
        id_comportamiento=id_comportamiento,
        comportamiento_cargado=cargado,
    )


def decidir(cerebro, jugador, mi=(0, 0)):
    return cerebro.decidir(
        jugador,
        percepcion(mi=mi),
        CONSTANTES,
    )


def test_decide_con_el_comportamiento_asignado_al_jugador(preparar_bd):
    preparar_bd[10] = registro(10, AVANZAR, "avanzar")

    cerebro = CerebroLocal()
    jugador = crear_jugador_con_comportamiento(1, 10, preparar_bd)

    resultado = decidir(cerebro, jugador)

    assert resultado == Intencion("mover", "adelante", 100)
    assert cerebro.incidentes == []


def test_cada_jugador_puede_usar_un_comportamiento_distinto(preparar_bd):
    preparar_bd[10] = registro(10, AVANZAR, "avanzar")
    preparar_bd[20] = registro(20, PATEAR, "patear")

    cerebro = CerebroLocal()
    jugador_1 = crear_jugador_con_comportamiento(1, 10, preparar_bd)
    jugador_2 = crear_jugador_con_comportamiento(2, 20, preparar_bd)

    assert decidir(cerebro, jugador_1) == Intencion(
        "mover", "adelante", 100
    )

    assert decidir(cerebro, jugador_2) == Intencion(
        "patear", "atrás", 80
    )


def test_entrega_al_comportamiento_la_percepcion_y_constantes_recibidas(
    preparar_bd,
):
    codigo = (
        "def comportamiento():\n"
        "    x, y = obtener_mi_posicion()\n"
        "    arco_x, arco_y = obtener_posicion_arco_contrincante()\n"
        "    moverse_hacia('adelante' if x < arco_x else 'atrás', 100)\n"
    )

    preparar_bd[10] = registro(10, codigo)

    cerebro = CerebroLocal()
    jugador = crear_jugador_con_comportamiento(1, 10, preparar_bd)

    assert decidir(cerebro, jugador, mi=(10, 10)).detalle == "adelante"
    assert decidir(cerebro, jugador, mi=(100, 10)).detalle == "atrás"


def test_un_comportamiento_puede_ser_compartido_por_varios_jugadores(
    preparar_bd,
):
    preparar_bd[10] = registro(10, CONDICIONAL, "condicional")

    cerebro = CerebroLocal()
    jugador_1 = crear_jugador_con_comportamiento(1, 10, preparar_bd)
    jugador_2 = crear_jugador_con_comportamiento(2, 10, preparar_bd)
    jugador_3 = crear_jugador_con_comportamiento(3, 10, preparar_bd)

    assert decidir(cerebro, jugador_1, mi=(1, 0)) == Intencion(
        "mover", "adelante", 100
    )

    assert decidir(cerebro, jugador_2, mi=(9, 0)) == INTENCION_POR_DEFECTO

    assert decidir(cerebro, jugador_3, mi=(2, 0)) == Intencion(
        "mover", "adelante", 100
    )


def test_cada_decision_usa_un_contexto_nuevo(preparar_bd):
    preparar_bd[10] = registro(10, CONDICIONAL)

    cerebro = CerebroLocal()
    jugador = crear_jugador_con_comportamiento(1, 10, preparar_bd)

    assert decidir(cerebro, jugador, mi=(1, 0)) == Intencion(
        "mover", "adelante", 100
    )

    assert decidir(cerebro, jugador, mi=(9, 0)) == INTENCION_POR_DEFECTO


def test_un_comportamiento_roto_no_interrumpe_el_partido(preparar_bd):
    preparar_bd[10] = registro(10, ROTO, "roto")

    cerebro = CerebroLocal()
    jugador = crear_jugador_con_comportamiento(7, 10, preparar_bd)

    assert decidir(cerebro, jugador) == INTENCION_POR_DEFECTO

    assert len(cerebro.incidentes) == 1
    assert cerebro.incidentes[0]["id_jugador"] == 7
    assert cerebro.incidentes[0]["id_comportamiento"] == 10
    assert cerebro.incidentes[0]["error"]


def test_el_contexto_se_desactiva_aunque_falle_la_ejecucion(
    preparar_bd,
):
    preparar_bd[10] = registro(10, ROTO, "roto")

    cerebro = CerebroLocal()
    jugador = crear_jugador_con_comportamiento(1, 10, preparar_bd)

    assert decidir(cerebro, jugador) == INTENCION_POR_DEFECTO

    with pytest.raises(RuntimeError):
        PRIMITIVAS["obtener_mi_posicion"]()
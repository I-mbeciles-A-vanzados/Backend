from types import MappingProxyType, SimpleNamespace
from unittest.mock import Mock, call

import pytest

from Src.partido.cerebro import cerebro_jugador as modulo_cerebro
from Src.partido.cerebro.cerebro_jugador import CerebroLocal
from Src.partido.cerebro.contexto_ejecucion import (
    INTENCION_POR_DEFECTO,
    Intencion,
)


PACSS = SimpleNamespace(
    power=60,
    agility=60,
    control=60,
    speed=60,
    strength=60,
)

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
    """
    Simula SessionLocal y las consultas a la base de datos.

    Devuelve un diccionario de registros y el mock de db.get
    para poder comprobar las consultas realizadas.
    """
    registros = {}

    db = Mock()

    def obtener_registro(modelo, id_comportamiento):
        return registros.get(id_comportamiento)

    db.get.side_effect = obtener_registro

    class SesionSimulada:
        def __enter__(self):
            return db

        def __exit__(self, exc_type, exc_value, traceback):
            return False

    session_local = Mock(side_effect=SesionSimulada)

    monkeypatch.setattr(
        modulo_cerebro,
        "SessionLocal",
        session_local,
    )

    return registros, db, session_local


def decidir(cerebro, id_jugador, id_comportamiento, mi=(0, 0)):
    return cerebro.decidir(
        id_jugador,
        id_comportamiento,
        percepcion(mi=mi),
        CONSTANTES,
    )


def test_decide_con_el_comportamiento_asignado_al_jugador(preparar_bd):
    registros, _, _ = preparar_bd

    registros[10] = registro(10, AVANZAR, "avanzar")

    cerebro = CerebroLocal()

    resultado = decidir(cerebro, 1, 10)

    assert resultado == Intencion("mover", "adelante", 100)
    assert cerebro.incidentes == []


def test_cada_jugador_puede_usar_un_comportamiento_distinto(preparar_bd):
    registros, _, _ = preparar_bd

    registros[10] = registro(10, AVANZAR, "avanzar")
    registros[20] = registro(20, PATEAR, "patear")

    cerebro = CerebroLocal()

    assert decidir(cerebro, 1, 10) == Intencion(
        "mover", "adelante", 100
    )

    assert decidir(cerebro, 2, 20) == Intencion(
        "patear", "atrás", 80
    )


def test_entrega_al_comportamiento_la_percepcion_y_constantes_recibidas(
    preparar_bd,
):
    registros, _, _ = preparar_bd

    codigo = (
        "def comportamiento():\n"
        "    x, y = obtener_mi_posicion()\n"
        "    arco_x, arco_y = obtener_posicion_arco_contrincante()\n"
        "    moverse_hacia('adelante' if x < arco_x else 'atrás', 100)\n"
    )

    registros[10] = registro(10, codigo)

    cerebro = CerebroLocal()

    assert decidir(cerebro, 1, 10, mi=(10, 10)).detalle == "adelante"
    assert decidir(cerebro, 1, 10, mi=(100, 10)).detalle == "atrás"


def test_un_comportamiento_puede_ser_compartido_por_varios_jugadores(
    preparar_bd,
):
    registros, _, _ = preparar_bd

    registros[10] = registro(10, CONDICIONAL, "condicional")

    cerebro = CerebroLocal()

    assert decidir(cerebro, 1, 10, mi=(1, 0)) == Intencion(
        "mover", "adelante", 100
    )

    assert decidir(cerebro, 2, 10, mi=(9, 0)) == INTENCION_POR_DEFECTO

    assert decidir(cerebro, 3, 10, mi=(2, 0)) == Intencion(
        "mover", "adelante", 100
    )


def test_cada_decision_usa_un_contexto_nuevo(preparar_bd):
    registros, _, _ = preparar_bd

    registros[10] = registro(10, CONDICIONAL)

    cerebro = CerebroLocal()

    assert decidir(cerebro, 1, 10, mi=(1, 0)) == Intencion(
        "mover", "adelante", 100
    )

    assert decidir(cerebro, 1, 10, mi=(9, 0)) == INTENCION_POR_DEFECTO


def test_un_comportamiento_roto_no_interrumpe_el_partido(preparar_bd):
    registros, _, _ = preparar_bd

    registros[10] = registro(10, ROTO, "roto")

    cerebro = CerebroLocal()

    assert decidir(cerebro, 7, 10) == INTENCION_POR_DEFECTO

    assert len(cerebro.incidentes) == 1
    assert cerebro.incidentes[0]["id_jugador"] == 7
    assert cerebro.incidentes[0]["id_comportamiento"] == 10
    assert cerebro.incidentes[0]["error"]


def test_comportamiento_inexistente_devuelve_intencion_por_defecto(
    preparar_bd,
):
    _, db, _ = preparar_bd

    cerebro = CerebroLocal()

    resultado = decidir(cerebro, 7, 999)

    assert resultado == INTENCION_POR_DEFECTO

    assert cerebro.incidentes == [{
        "id_jugador": 7,
        "id_comportamiento": 999,
        "error": "No existe el comportamiento 999",
    }]

    db.get.assert_called_once_with(
        modulo_cerebro.Comportamiento,
        999,
    )


def test_error_de_carga_se_registra_y_no_interrumpe_el_partido(
    preparar_bd,
):
    registros, _, _ = preparar_bd

    # El código no define la función de entrada requerida.
    registros[10] = registro(
        10,
        "x = 1\n",
        "sin_funcion",
    )

    cerebro = CerebroLocal()

    resultado = decidir(cerebro, 7, 10)

    assert resultado == INTENCION_POR_DEFECTO

    assert len(cerebro.incidentes) == 1
    assert cerebro.incidentes[0]["id_jugador"] == 7
    assert cerebro.incidentes[0]["id_comportamiento"] == 10
    assert "sin_funcion" in cerebro.incidentes[0]["error"]


def test_comportamiento_cargado_se_reutiliza_desde_la_cache(
    preparar_bd,
):
    registros, db, session_local = preparar_bd

    registros[10] = registro(10, AVANZAR, "avanzar")

    cerebro = CerebroLocal()

    primera = decidir(cerebro, 1, 10)
    segunda = decidir(cerebro, 2, 10)

    assert primera == segunda == Intencion(
        "mover", "adelante", 100
    )

    # La base de datos se consulta una sola vez para ese ID.
    db.get.assert_called_once_with(
        modulo_cerebro.Comportamiento,
        10,
    )

    assert session_local.call_count == 1


def test_un_error_de_carga_no_se_guarda_en_la_cache(preparar_bd):
    registros, db, _ = preparar_bd

    registros[10] = registro(10, "x = 1\n", "invalido")

    cerebro = CerebroLocal()

    assert decidir(cerebro, 1, 10) == INTENCION_POR_DEFECTO
    assert decidir(cerebro, 1, 10) == INTENCION_POR_DEFECTO

    # Como la carga falló, se intenta cargar de nuevo en la siguiente
    # decisión. Solo los comportamientos cargados correctamente se cachean.
    assert db.get.call_args_list == [
        call(modulo_cerebro.Comportamiento, 10),
        call(modulo_cerebro.Comportamiento, 10),
    ]

    assert 10 not in cerebro._cache
    assert len(cerebro.incidentes) == 2


def test_un_error_de_ejecucion_no_invalida_el_comportamiento_cacheado(
    preparar_bd,
):
    registros, db, _ = preparar_bd

    registros[10] = registro(10, ROTO, "roto")

    cerebro = CerebroLocal()

    assert decidir(cerebro, 1, 10) == INTENCION_POR_DEFECTO
    assert decidir(cerebro, 2, 10) == INTENCION_POR_DEFECTO

    # La carga fue correcta; lo que falla es la ejecución.
    # Por tanto, el comportamiento sigue en caché.
    assert 10 in cerebro._cache

    db.get.assert_called_once_with(
        modulo_cerebro.Comportamiento,
        10,
    )

    assert [i["id_jugador"] for i in cerebro.incidentes] == [1, 2]


def test_el_contexto_se_desactiva_aunque_falle_la_ejecucion(
    preparar_bd,
):
    registros, _, _ = preparar_bd

    registros[10] = registro(10, ROTO, "roto")

    cerebro = CerebroLocal()

    assert decidir(cerebro, 1, 10) == INTENCION_POR_DEFECTO

    # Después de la excepción, no debe quedar activo el contexto
    # de la decisión anterior.
    with pytest.raises(
        RuntimeError,
        match="Una primitiva se usó fuera de la ejecución de un comportamiento",
    ):
        modulo_cerebro.PRIMITIVAS["obtener_mi_posicion"]()
import pytest

from Src.partido.cerebro.comportamiento.errores_de_comportamiento import (
    ErrorValidacionComportamiento,
)
from Src.partido.cerebro.comportamiento.validar_comportamiento import (
    ValidadorComportamiento,
)


@pytest.fixture
def validador():
    return ValidadorComportamiento()


def test_acepta_comportamiento_correcto(validador):
    codigo = 'def comportamiento():\n    moverse_hacia("adelante", 50)\n'

    assert validador.validar_modulo(codigo) is None


def test_acepta_docstring_antes_de_comportamiento(validador):
    codigo = (
        '"""Decisión del jugador."""\n'
        'def comportamiento():\n'
        '    moverse_hacia("adelante", 50)\n'
    )

    assert validador.validar_modulo(codigo) is None


@pytest.mark.parametrize(
    ("codigo", "mensaje"),
    [
        ("", "Debe haber exactamente una función"),
        (
            "def comportamiento():\n    pass\n"
            "def comportamiento():\n    pass\n",
            "Debe haber exactamente una función",
        ),
        (
            "def comportamiento(objetivo):\n    pass\n",
            "no debe recibir argumentos",
        ),
        (
            "valor = 1\ndef comportamiento():\n    pass\n",
            "debe ser la primera instrucción",
        ),
        (
            "import os\ndef comportamiento():\n    pass\n",
            "Import",
        ),
        (
            "class Estrategia:\n    pass\n"
            "def comportamiento():\n    pass\n",
            "ClassDef",
        ),
        (
            "def comportamiento():\n    funcion_inexistente()\n",
            "Llamada no permitida",
        ),
        (
            'def comportamiento():\n    moverse_hacia("adelante")\n',
            "no coincide con sus argumentos requeridos",
        ),
        (
            'def comportamiento():\n    moverse_hacia("adelante", 50, 10)\n',
            "no coincide con sus argumentos requeridos",
        ),
        (
            'def comportamiento():\n'
            '    moverse_hacia(direccion="adelante", rapidez=50)\n',
            "no coincide con sus argumentos requeridos",
        ),
        (
            "def comportamiento():\n    moverse_hacia(*valores)\n",
            "No se permite desempaquetar argumentos",
        ),
        (
            "def comportamiento():\n    moverse_hacia(**opciones)\n",
            "No se permite desempaquetar argumentos",
        ),
        (
            "async def comportamiento():\n    pass\n",
            "Estructura no permitida",
        ),
        (
            "def comportamiento(:\n    pass\n",
            "Error de sintaxis",
        ),
    ],
    ids=[
        "sin-definicion",
        "definicion-duplicada",
        "comportamiento-con-argumentos",
        "otra-instruccion-antes",
        "import-no-permitido",
        "clase-no-permitida",
        "primitiva-inexistente",
        "faltan-argumentos",
        "sobran-argumentos",
        "nombre-de-argumento-invalido",
        "desempaquetado-posicional",
        "desempaquetado-con-nombre",
        "funcion-asincrona",
        "sintaxis-invalida",
    ],
)
def test_rechaza_codigo_que_incumple_reglas(validador, codigo, mensaje):
    with pytest.raises(ErrorValidacionComportamiento, match=mensaje):
        validador.validar_modulo(codigo)


@pytest.mark.parametrize(
    "bucle",
    [
        "for objetivo in []:\n        moverse_hacia('adelante', 50)",
        "while False:\n        moverse_hacia('adelante', 50)",
        "async for objetivo in []:\n        moverse_hacia('adelante', 50)",
        "resultado = [objetivo for objetivo in []]",
        "resultado = {objetivo for objetivo in []}",
        "resultado = {objetivo: objetivo for objetivo in []}",
        "resultado = (objetivo for objetivo in [])",
    ],
    ids=[
        "for",
        "while",
        "async-for",
        "comprension-lista",
        "comprension-conjunto",
        "comprension-diccionario",
        "expresion-generadora",
    ],
)
def test_rechaza_bucles_y_comprensiones(validador, bucle):
    codigo = f"def comportamiento():\n    {bucle}\n"

    with pytest.raises(
        ErrorValidacionComportamiento,
        match="Estructura de bucle no permitida",
    ):
        validador.validar_modulo(codigo)


def test_acepta_primitiva_con_argumentos_con_nombre(validador):
    codigo = (
        "def comportamiento():\n"
        '    moverse_hacia(direccion="adelante", speed=50)\n'
    )

    assert validador.validar_modulo(codigo) is None


def test_acepta_max_con_argumentos(validador):
    codigo = "def comportamiento():\n    resultado = max(1, 2)\n"

    assert validador.validar_modulo(codigo) is None


def test_rechaza_max_sin_argumentos(validador):
    codigo = "def comportamiento():\n    resultado = max()\n"

    with pytest.raises(ErrorValidacionComportamiento, match="max.*al menos un argumento"):
        validador.validar_modulo(codigo)


def test_rechaza_argumentos_con_nombre_repetidos(validador):
    codigo = (
        "def comportamiento():\n"
        '    moverse_hacia(direccion="adelante", '
        'direccion="atras", speed=50)\n'
    )

    with pytest.raises(ErrorValidacionComportamiento, match="Argumento repetido"):
        validador.validar_modulo(codigo)

def test_acepta_acceso_a_coordenadas_con_subindice(validador):
    codigo = (
        "def comportamiento():\n"
        "    pos = obtener_mi_posicion()\n"
        "    pelota = obtener_posicion_pelota()\n"
        "    distancia_x = abs(pos[0] - pelota[0])\n"
        "    distancia_y = abs(pos[1] - pelota[1])\n"
    )

    # Si ast.Subscript fue agregado correctamente a _NODOS_PERMITIDOS,
    # la validación debe pasar sin levantar excepciones.
    assert validador.validar_modulo(codigo) is None


def test_acepta_sintaxis_flexible_sin_bucles(validador):
    codigo = (
        "def comportamiento():\n"
        "    posicion = obtener_mi_posicion()\n"
        "    x = posicion[0] // 2\n"
        '    direccion = "adelante" if x in (1, 2) else ("atras" if x is not None else "quieto")\n'
        "    coordenadas = posicion[:2]\n"
        "    if x is None or x is not None:\n"
        "        pass\n"
    )

    assert validador.validar_modulo(codigo) is None


def test_acepta_funciones_auxiliares_antes_y_despues_de_comportamiento(validador):
    codigo = (
        "def calcular(valor, /, incremento=1):\n"
        "    return valor + incremento\n"
        "\n"
        "def comportamiento():\n"
        "    resultado = calcular(2, incremento=3)\n"
        "\n"
        "def direccion():\n"
        '    return "adelante"\n'
    )

    assert validador.validar_modulo(codigo) is None


@pytest.mark.parametrize(
    "codigo",
    [
        (
            "def velocidad():\n"
            "    return 10\n"
            "def comportamiento():\n"
            "    velocidad = 40\n"
            "    moverse_hacia('adelante', velocidad)\n"
        ),
        (
            "def velocidad():\n"
            "    return 10\n"
            "def usar(velocidad):\n"
            "    return velocidad\n"
            "def comportamiento():\n"
            "    moverse_hacia('adelante', usar(40))\n"
        ),
    ],
    ids=["variable-local", "parametro"],
)
def test_acepta_variables_locales_con_nombre_de_helper(validador, codigo):
    assert validador.validar_modulo(codigo) is None


def test_no_confunde_el_ambito_de_dos_funciones(validador):
    codigo = (
        "def velocidad():\n"
        "    return 10\n"
        "def usar(velocidad):\n"
        "    return velocidad\n"
        "def comportamiento():\n"
        "    moverse_hacia('adelante', velocidad)\n"
    )

    with pytest.raises(
        ErrorValidacionComportamiento,
        match="pasar funciones auxiliares como valores",
    ):
        validador.validar_modulo(codigo)


@pytest.mark.parametrize(
    "cuerpo",
    [
        "aceptar(auxiliar)",
        "variable = auxiliar\naceptar(variable)",
    ],
    ids=["funcion-directa", "alias-de-funcion"],
)
def test_rechaza_pasar_funciones_auxiliares_como_argumentos(validador, cuerpo):
    cuerpo_indentado = "\n".join(f"    {linea}" for linea in cuerpo.splitlines())
    codigo = (
        "def auxiliar():\n"
        "    pass\n"
        "def aceptar(callback):\n"
        "    pass\n"
        "def comportamiento():\n"
        f"{cuerpo_indentado}\n"
    )

    with pytest.raises(ErrorValidacionComportamiento, match="pasar funciones auxiliares"):
        validador.validar_modulo(codigo)


@pytest.mark.parametrize(
    "llamada",
    [
        "calcular(valor=2)",
        "calcular()",
        "calcular(2, desconocido=3)",
    ],
    ids=["posicional-only-por-nombre", "argumento-requerido-ausente", "nombre-invalido"],
)
def test_rechaza_llamadas_a_auxiliares_con_argumentos_incompatibles(
    validador, llamada
):
    codigo = (
        "def calcular(valor, /):\n"
        "    return valor\n"
        "def comportamiento():\n"
        f"    {llamada}\n"
    )

    with pytest.raises(
        ErrorValidacionComportamiento,
        match="no coincide con sus argumentos requeridos",
    ):
        validador.validar_modulo(codigo)


@pytest.mark.parametrize(
    "funciones",
    [
        (
            "def auxiliar():\n"
            "    auxiliar()\n"
        ),
        (
            "def auxiliar():\n"
            "    otra()\n"
            "def otra():\n"
            "    auxiliar()\n"
        ),
    ],
    ids=["recursion-directa", "recursion-mutua"],
)
def test_rechaza_recursion_en_funciones_auxiliares(validador, funciones):
    codigo = f"def comportamiento():\n    auxiliar()\n{funciones}"

    with pytest.raises(ErrorValidacionComportamiento, match="recurs"):
        validador.validar_modulo(codigo)


@pytest.mark.parametrize(
    "funciones",
    [
        (
            "def abs(valor):\n"
            "    return abs(valor)\n"
            "def comportamiento():\n"
            "    abs(1)\n"
        ),
        (
            "def moverse_hacia(direccion, speed):\n"
            "    moverse_hacia(direccion, speed)\n"
            "def comportamiento():\n"
            '    moverse_hacia("adelante", 50)\n'
        ),
    ],
    ids=["primitiva-builtin", "operacion-permitida"],
)
def test_rechaza_auxiliares_con_nombres_de_primitivas(validador, funciones):
    with pytest.raises(
        ErrorValidacionComportamiento, match="reservado para una primitiva"
    ):
        validador.validar_modulo(funciones)


def test_rechaza_funciones_auxiliares_anidadas(validador):
    codigo = (
        "def comportamiento():\n"
        "    def auxiliar():\n"
        "        pass\n"
        "    auxiliar()\n"
    )

    with pytest.raises(
        ErrorValidacionComportamiento,
        match="deben definirse a nivel de módulo",
    ):
        validador.validar_modulo(codigo)


@pytest.mark.parametrize(
    ("cuerpo", "mensaje"),
    [
        ("from math import floor", "Importación no permitida"),
        ("try:\n        pass\n    except Exception:\n        pass", "Try"),
        ("with contexto:\n        pass", "With"),
        ("global estado", "Global"),
        (
            "estado = 1\n"
            "    def auxiliar():\n"
            "        nonlocal estado",
            "Nonlocal",
        ),
    ],
    ids=["from-import", "try-except", "with", "global", "nonlocal"],
)
def test_rechaza_estructuras_no_permitidas(validador, cuerpo, mensaje):
    codigo = f"def comportamiento():\n    {cuerpo}\n"

    with pytest.raises(ErrorValidacionComportamiento, match=mensaje):
        validador.validar_modulo(codigo)

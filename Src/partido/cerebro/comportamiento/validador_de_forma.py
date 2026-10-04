"""
validador_de_forma.py

Valida el TEXTO de un comportamiento ANTES de guardarlo y de cargarlo.
Es validación ESTÁTICA: lee el código como un árbol (ast) y NUNCA lo ejecuta.

Reglas:
  R1  El texto es una cadena no vacía y no demasiado larga.
  R2  Tiene sintaxis de Python válida.
  R3  Define exactamente una 'def comportamiento():' sin parámetros y nada
      más a nivel módulo (salvo un docstring inicial).
  R4  No usa 'import' ni 'from ... import'.
  R5  No usa construcciones prohibidas (class, lambda, while, try, with, ...).
  R6  No accede a nombres/atributos "dunder" (__algo__) ni a str.format.
  R7  Solo usa nombres conocidos: primitivas, constantes del equipo o
      variables que el propio usuario asignó.
  R8  Llama a las primitivas con la cantidad de argumentos correcta y con
      una dirección válida cuando ésta es un literal.

Cada regla es una función pura: recibe el árbol y devuelve sus Violaciones.
Ninguna lanza excepciones; el validador las junta todas.

API pública:
  encontrar_violaciones(texto) -> List[Violacion]   (lista vacía = válido)
  validar_forma(texto)         -> None | lanza ErrorDeValidacionDeComportamiento
"""
import ast
import difflib
import inspect
from typing import Callable, List, Optional, Tuple

from .errores_de_comportamiento import ErrorDeValidacionDeComportamiento, Violacion
from .primitivas import PASOS, PRIMITIVAS

NOMBRE_FUNCION_ENTRADA = "comportamiento"   # el mismo que espera cargador.py
MAX_CARACTERES = 10_000

# Constantes que el Cerebro inyecta en cada ejecución (ver percepcion.constantes_de).
CONSTANTES_DEL_EQUIPO = frozenset({
    "POSICION_ARCO_PROPIO",
    "POSICION_ARCO_CONTRINCANTE",
    "POSICION_MEDIOCAMPO",
    "jugador",
})

# Todo lo que el usuario puede nombrar sin haberlo definido él.
NOMBRES_PERMITIDOS = frozenset(PRIMITIVAS) | CONSTANTES_DEL_EQUIPO

# Firmas de las primitivas escritas en Python: nombre -> lista de parámetros.
# (abs/min/max son builtins sin firma inspeccionable: no se les revisa la aridad.)
_FIRMAS = {
    nombre: list(inspect.signature(funcion).parameters)
    for nombre, funcion in PRIMITIVAS.items()
    if inspect.isfunction(funcion)
}

# Construcciones de R5: tipo de nodo -> cómo se le muestra al usuario.
_PROHIBIDAS = {
    ast.ClassDef: "definir clases",
    ast.Lambda: "usar 'lambda'",
    ast.While: "usar 'while' (un bucle infinito cuelga el partido)",
    ast.Try: "usar 'try/except'",
    ast.With: "usar 'with'",
    ast.AsyncWith: "usar 'async with'",
    ast.AsyncFor: "usar 'async for'",
    ast.AsyncFunctionDef: "definir funciones 'async'",
    ast.Await: "usar 'await'",
    ast.Yield: "usar 'yield'",
    ast.YieldFrom: "usar 'yield from'",
    ast.Global: "usar 'global'",
    ast.Nonlocal: "usar 'nonlocal'",
    ast.Delete: "usar 'del'",
}
if hasattr(ast, "TryStar"):  # Python 3.11+
    _PROHIBIDAS[ast.TryStar] = "usar 'try/except*'"

_ATRIBUTOS_PROHIBIDOS = {"format", "format_map"}  # str.format permite leer __atributos__


def _violacion(regla: str, nodo: Optional[ast.AST], mensaje: str) -> Violacion:
    return Violacion(regla, getattr(nodo, "lineno", None), mensaje)


# =============================================================================
# R1 y R2: trabajan con el texto (todavía no hay árbol)
# =============================================================================
def _r1_texto_aceptable(texto) -> List[Violacion]:
    if not isinstance(texto, str):
        return [Violacion("R1", None, "el código debe ser un texto")]
    if not texto.strip():
        return [Violacion("R1", None, "el código está vacío")]
    if len(texto) > MAX_CARACTERES:
        return [Violacion("R1", None,
                          f"el código tiene {len(texto)} caracteres; el máximo es {MAX_CARACTERES}")]
    return []


def _r2_parsear(texto: str) -> Tuple[Optional[ast.Module], List[Violacion]]:
    """Devuelve (árbol, []) si parsea; (None, [violación]) si no."""
    try:
        return ast.parse(texto), []
    except SyntaxError as error:
        return None, [Violacion("R2", error.lineno, f"error de sintaxis: {error.msg}")]
    except (ValueError, RecursionError, MemoryError) as error:
        # ValueError: p. ej. bytes nulos. RecursionError: anidamiento absurdo.
        return None, [Violacion("R2", None, f"el código no se pudo analizar: {type(error).__name__}")]


# =============================================================================
# R3 a R8: trabajan con el árbol
# =============================================================================
def _es_docstring(indice: int, nodo: ast.stmt) -> bool:
    return (indice == 0 and isinstance(nodo, ast.Expr)
            and isinstance(nodo.value, ast.Constant) and isinstance(nodo.value.value, str))


def _r3_estructura(arbol: ast.Module) -> List[Violacion]:
    violaciones = []
    entradas = []
    for indice, nodo in enumerate(arbol.body):
        if _es_docstring(indice, nodo) or isinstance(nodo, (ast.Import, ast.ImportFrom)):
            continue  # los import los reporta R4
        if isinstance(nodo, ast.FunctionDef) and nodo.name == NOMBRE_FUNCION_ENTRADA:
            entradas.append(nodo)
        else:
            violaciones.append(_violacion(
                "R3", nodo,
                f"fuera de 'def {NOMBRE_FUNCION_ENTRADA}():' no se permite código "
                f"({type(nodo).__name__})"))

    if not entradas:
        violaciones.append(Violacion(
            "R3", None, f"falta definir 'def {NOMBRE_FUNCION_ENTRADA}():'"))
    for repetida in entradas[1:]:
        violaciones.append(_violacion(
            "R3", repetida, f"'{NOMBRE_FUNCION_ENTRADA}' está definida más de una vez"))
    for funcion in entradas:
        a = funcion.args
        if any([a.posonlyargs, a.args, a.vararg, a.kwonlyargs, a.kwarg]):
            violaciones.append(_violacion(
                "R3", funcion, f"'{NOMBRE_FUNCION_ENTRADA}' no debe recibir parámetros"))
    return violaciones


def _r4_sin_imports(arbol: ast.Module) -> List[Violacion]:
    return [_violacion("R4", n, "no se permite 'import'; las primitivas ya están disponibles")
            for n in ast.walk(arbol) if isinstance(n, (ast.Import, ast.ImportFrom))]


def _r5_construcciones_prohibidas(arbol: ast.Module) -> List[Violacion]:
    violaciones = []
    for nodo in ast.walk(arbol):
        for tipo, descripcion in _PROHIBIDAS.items():
            if isinstance(nodo, tipo):
                violaciones.append(_violacion("R5", nodo, f"no se permite {descripcion}"))
        if isinstance(nodo, ast.FunctionDef):
            if nodo not in arbol.body:
                violaciones.append(_violacion("R5", nodo, "no se permiten funciones anidadas"))
            if nodo.decorator_list:
                violaciones.append(_violacion("R5", nodo, "no se permiten decoradores"))
    return violaciones


def _r6_sin_dunder(arbol: ast.Module) -> List[Violacion]:
    violaciones = []
    for nodo in ast.walk(arbol):
        if isinstance(nodo, ast.Name) and nodo.id.startswith("__"):
            violaciones.append(_violacion("R6", nodo, f"nombre prohibido '{nodo.id}'"))
        elif isinstance(nodo, ast.Attribute):
            if nodo.attr.startswith("__"):
                violaciones.append(_violacion("R6", nodo, f"atributo prohibido '{nodo.attr}'"))
            elif nodo.attr in _ATRIBUTOS_PROHIBIDOS:
                violaciones.append(_violacion("R6", nodo, f"método prohibido '.{nodo.attr}'"))
        elif isinstance(nodo, ast.Constant) and isinstance(nodo.value, str) and "__" in nodo.value:
            violaciones.append(_violacion("R6", nodo, "no se permiten textos que contengan '__'"))
    return violaciones


def _r7_nombres_conocidos(arbol: ast.Module) -> List[Violacion]:
    # Locales = todo nombre que el usuario asigna en algún lugar (=, for, :=, ...).
    # Es una aproximación a propósito: no vigila el ORDEN de las asignaciones.
    locales = {n.id for n in ast.walk(arbol)
               if isinstance(n, ast.Name) and isinstance(n.ctx, (ast.Store, ast.Del))}
    conocidos = NOMBRES_PERMITIDOS | locales

    violaciones = []
    for nodo in ast.walk(arbol):
        if (isinstance(nodo, ast.Name) and isinstance(nodo.ctx, ast.Load)
                and nodo.id not in conocidos and not nodo.id.startswith("__")):  # dunder: R6
            sugerencia = difflib.get_close_matches(nodo.id, conocidos, n=1)
            ayuda = f" ¿quisiste decir '{sugerencia[0]}'?" if sugerencia else ""
            violaciones.append(_violacion("R7", nodo, f"el nombre '{nodo.id}' no existe.{ayuda}"))
    return violaciones


def _r8_llamadas_a_primitivas(arbol: ast.Module) -> List[Violacion]:
    violaciones = []
    for nodo in ast.walk(arbol):
        if not (isinstance(nodo, ast.Call) and isinstance(nodo.func, ast.Name)):
            continue
        nombre = nodo.func.id
        parametros = _FIRMAS.get(nombre)
        if parametros is None:
            continue  # no es una primitiva con firma conocida

        if any(isinstance(a, ast.Starred) for a in nodo.args) or any(k.arg is None for k in nodo.keywords):
            violaciones.append(_violacion("R8", nodo, f"'{nombre}' no admite '*' ni '**' en la llamada"))
            continue
        recibidos = len(nodo.args) + len(nodo.keywords)
        if recibidos != len(parametros):
            violaciones.append(_violacion(
                "R8", nodo,
                f"'{nombre}' espera {len(parametros)} argumento(s) ({', '.join(parametros)}) "
                f"pero recibe {recibidos}"))
            continue
        libres = parametros[len(nodo.args):]
        for clave in nodo.keywords:
            if clave.arg not in libres:
                violaciones.append(_violacion("R8", nodo, f"'{nombre}' no tiene el parámetro '{clave.arg}'"))

        violaciones.extend(_revisar_direccion(nodo, nombre, parametros))
    return violaciones


def _revisar_direccion(llamada: ast.Call, nombre: str, parametros: List[str]) -> List[Violacion]:
    """Si la dirección es un literal, debe ser una de PASOS. Si es variable, no se puede saber."""
    if "direccion" not in parametros:
        return []
    posicion = parametros.index("direccion")
    if posicion < len(llamada.args):
        expresion = llamada.args[posicion]
    else:
        expresion = next((k.value for k in llamada.keywords if k.arg == "direccion"), None)
    if isinstance(expresion, ast.Constant) and expresion.value not in PASOS:
        return [_violacion("R8", llamada,
                           f"dirección inválida {expresion.value!r} en '{nombre}'; use {list(PASOS)}")]
    return []


_REGLAS_SOBRE_ARBOL: Tuple[Callable[[ast.Module], List[Violacion]], ...] = (
    _r3_estructura,
    _r4_sin_imports,
    _r5_construcciones_prohibidas,
    _r6_sin_dunder,
    _r7_nombres_conocidos,
    _r8_llamadas_a_primitivas,
)


# =============================================================================
# API pública
# =============================================================================
def encontrar_violaciones(texto) -> List[Violacion]:
    """
    PRE:  ninguna (acepta cualquier valor: R1 revisa que sea un texto).
    POST: devuelve TODAS las violaciones, ordenadas por línea. Lista vacía = válido.
          Nunca ejecuta el código del usuario ni lanza excepciones.
          Si falla R1 o R2 devuelve solo esa violación: sin texto o sin árbol
          no tiene sentido revisar el resto.
    """
    violaciones = _r1_texto_aceptable(texto)
    if violaciones:
        return violaciones
    arbol, violaciones = _r2_parsear(texto)
    if arbol is None:
        return violaciones

    for regla in _REGLAS_SOBRE_ARBOL:
        violaciones.extend(regla(arbol))
    return sorted(violaciones, key=lambda v: (v.linea or 0, v.regla))


def validar_forma(texto) -> None:
    """
    PRE:  ninguna.
    POST: no devuelve nada si el texto cumple R1..R8.
          Si no, lanza ErrorDeValidacionDeComportamiento con todas las violaciones.
    """
    violaciones = encontrar_violaciones(texto)
    if violaciones:
        raise ErrorDeValidacionDeComportamiento(violaciones)

"""
Valida estáticamente el código fuente de un módulo de comportamiento del bot.

El módulo debe definir una única función síncrona llamada `comportamiento`
sin argumentos obligatorios. Se permiten además definiciones de funciones
auxiliares (síncronas).

A nivel de módulo solo se permiten definiciones de funciones, opcionalmente
precedidas por una cadena de documentación.

El código se limita a las estructuras incluidas en `_NODOS_PERMITIDOS`.
Se rechazan explícitamente los bucles (`for`, `while` y `async for`), las
comprensiones y las importaciones (`import`, `from ... import ...`), además
de las clases, las funciones asíncronas, las excepciones y los administradores
de contexto.

Las llamadas solo pueden dirigirse a las primitivas expuestas por
`PRIMITIVAS` o a las funciones auxiliares definidas por el usuario.
Se comprueba que sus argumentos coincidan en cantidad y nombre con la firma
correspondiente; no se permite desempaquetar argumentos con `*` ni `**`.
Se prohíben llamadas recursivas directas o mutuas para prevenir bucles infinitos.
Para `min` y `max` se exige además al menos un argumento posicional.

La validación comprueba la estructura y las llamadas, pero no garantiza que
los valores de los argumentos sean válidos durante la ejecución.

Si se encuentra algún problema, se lanza `ErrorValidacionComportamiento` con
los errores detectados.
"""

import ast
from inspect import Parameter, Signature, signature
from typing import Dict, List, Set, Tuple

from .errores_de_comportamiento import ErrorValidacionComportamiento
from .primitivas import PRIMITIVAS


# ---------------------------------------------------------------------------
# Nodos del árbol sintáctico permitidos y estructuras no permitidas
# ---------------------------------------------------------------------------
_NODOS_PERMITIDOS = {
    # estructuras de programa
    ast.Module,
    ast.FunctionDef,
    ast.arguments,
    ast.arg,
    # sentencias
    ast.Return,
    ast.Assign,
    ast.AugAssign,
    ast.AnnAssign,
    ast.Expr,
    ast.If,
    ast.Pass,
    # expresiones
    ast.Call,
    ast.keyword,
    ast.Name,
    ast.Load,
    ast.Store,
    ast.Constant,
    ast.Compare,
    ast.BoolOp,
    ast.BinOp,
    ast.UnaryOp,
    ast.Subscript,
    ast.IfExp,
    ast.Slice,
    # operadores aritméticos y binarios
    ast.Add,
    ast.Sub,
    ast.Mult,
    ast.Div,
    ast.FloorDiv,
    ast.Mod,
    ast.Pow,
    ast.BitAnd,
    ast.BitOr,
    ast.BitXor,
    ast.Invert,
    ast.LShift,
    ast.RShift,
    # operadores de comparación
    ast.Lt,
    ast.Gt,
    ast.LtE,
    ast.GtE,
    ast.Eq,
    ast.NotEq,
    ast.In,
    ast.NotIn,
    ast.Is,
    ast.IsNot,
    # operadores lógicos y unarios
    ast.And,
    ast.Or,
    ast.Not,
    ast.UAdd,
    ast.USub,
    # contenedores simples
    ast.Tuple,
    ast.List,
    ast.Dict,
}

_ESTRUCTURAS_DE_BUCLE = {
    ast.For,
    ast.While,
    ast.AsyncFor,
    ast.ListComp,
    ast.SetComp,
    ast.DictComp,
    ast.GeneratorExp,
}

_ESTRUCTURAS_IMPORT = {
    ast.Import,
    ast.ImportFrom,
}


def _construir_firma_funcion_usuario(def_nodo: ast.FunctionDef) -> Signature:
    params = []
    nodo_args = def_nodo.args
    num_defaults = len(nodo_args.defaults)
    argumentos_posicionales = nodo_args.posonlyargs + nodo_args.args
    first_default_idx = len(argumentos_posicionales) - num_defaults

    # Argumentos posicionales o por nombre
    for i, arg_node in enumerate(argumentos_posicionales):
        default = Parameter.empty if i < first_default_idx else None
        kind = (
            Parameter.POSITIONAL_ONLY
            if i < len(nodo_args.posonlyargs)
            else Parameter.POSITIONAL_OR_KEYWORD
        )
        params.append(
            Parameter(arg_node.arg, kind, default=default)
        )

    # *vararg
    if nodo_args.vararg:
        params.append(
            Parameter(nodo_args.vararg.arg, Parameter.VAR_POSITIONAL)
        )

    # Argumentos keyword-only
    for i, kw_node in enumerate(nodo_args.kwonlyargs):
        kw_default = nodo_args.kw_defaults[i]
        default = Parameter.empty if kw_default is None else None
        params.append(
            Parameter(kw_node.arg, Parameter.KEYWORD_ONLY, default=default)
        )

    # **kwargs
    if nodo_args.kwarg:
        params.append(
            Parameter(nodo_args.kwarg.arg, Parameter.VAR_KEYWORD)
        )

    return Signature(params)


def _detectar_ciclos(grafo: Dict[str, Set[Tuple[str, int]]]) -> List[str]:
    errores: List[str] = []
    visitados: Set[str] = set()
    en_pila: List[str] = []
    ciclos_reportados: Set[str] = set()

    def dfs(nodo: str):
        visitados.add(nodo)
        en_pila.append(nodo)

        for vecino, linea in sorted(grafo.get(nodo, set())):
            if vecino in en_pila:
                idx = en_pila.index(vecino)
                ciclo = en_pila[idx:] + [vecino]
                ciclo_str = " -> ".join(ciclo)
                if ciclo_str not in ciclos_reportados:
                    ciclos_reportados.add(ciclo_str)
                    if nodo == vecino:
                        errores.append(
                            f"No se permite recursión: la función '{nodo}' se llama a sí misma (línea {linea})"
                        )
                    else:
                        errores.append(
                            f"No se permiten llamadas recursivas cíclicas ({ciclo_str}) (línea {linea})"
                        )
            elif vecino not in visitados:
                dfs(vecino)

        en_pila.pop()

    for func in sorted(grafo.keys()):
        if func not in visitados:
            dfs(func)

    return errores


class ValidadorComportamiento:
    """
    Centraliza la validación de módulos de comportamiento.
    """

    def validar_modulo(self, codigo: str) -> None:
        """
        Valida todo el módulo recibido como texto.

        Lanza :class:`ErrorValidacionComportamiento` si se incumple alguna
        regla, incluidos los bucles, comprensiones e importaciones, que no se
        permiten para evitar ejecuciones potencialmente inseguras. Si el módulo
        pasa todas las comprobaciones, devuelve ``None``.
        """
        errores: List[str] = []

        # Comprobar que se hayan cargado las primitivas.
        if not PRIMITIVAS:
            raise ErrorValidacionComportamiento(
                ["No se pudieron cargar las primitivas."]
            )

        # Analizar el código y construir su árbol sintáctico.
        try:
            arbol = ast.parse(codigo, mode="exec")
        except SyntaxError as error:
            raise ErrorValidacionComportamiento(
                [f"Error de sintaxis: {error.msg} (línea {error.lineno})"]
            ) from None

        # Comprobar la estructura de instrucciones del módulo y las funciones.
        errores_estructura, funciones_usuario = self._comprobar_estructura_modulo(arbol)
        errores.extend(errores_estructura)

        # Recorrer el árbol con el visitante que aplica las reglas sintácticas.
        visitante = _VisitanteComportamiento(funciones_usuario)
        visitante.visit(arbol)
        errores.extend(visitante.errores)

        # Detectar recursión o ciclos de llamadas entre funciones
        errores.extend(_detectar_ciclos(visitante.grafo_llamadas))

        # Informar todos los errores encontrados.
        if errores:
            raise ErrorValidacionComportamiento(errores)

        return None

    @staticmethod
    def _comprobar_estructura_modulo(
        arbol: ast.Module,
    ) -> Tuple[List[str], Dict[str, ast.FunctionDef]]:
        """Comprueba que todas las instrucciones de nivel superior sean funciones y que exista comportamiento."""
        errores: List[str] = []
        funciones_usuario: Dict[str, ast.FunctionDef] = {}

        # Me dijo si hay docstring, si lo hay avanzo de posicion
        cuerpo = arbol.body
        posicion_inicio = 0
        if (
            cuerpo
            and isinstance(cuerpo[0], ast.Expr)
            and isinstance(cuerpo[0].value, ast.Constant)
            and isinstance(cuerpo[0].value.value, str)
        ):
            posicion_inicio = 1

        # Si no hay cuerpo (o sea codigo completamente vacio) o solo hay docstring, el codigo esta mal
        # se rechaza
        if not cuerpo or posicion_inicio >= len(cuerpo):
            errores.append(
                "Debe haber exactamente una función llamada `comportamiento`."
            )
            return errores, funciones_usuario

        # Validar que todas las instrucciones de nivel superior (cuerpo del archivo) sean definiciones de funciones

        for i, instruccion in enumerate(cuerpo[posicion_inicio:], start=posicion_inicio):
            if not isinstance(instruccion, ast.FunctionDef):
                # Encontramos error -> lo guardamos en la lista de errores
                linea = getattr(instruccion, "lineno", "?")
                if i == posicion_inicio:
                    errores.append(
                        "La definición de una función debe ser la primera instrucción "
                        "del módulo, opcionalmente precedida por una cadena de documentación."
                    )
                else:
                    errores.append(
                        f"Solo se permiten definiciones de funciones a nivel de módulo (línea {linea})."
                    )

        # Solo las funciones de nivel superior pueden ser comportamiento o auxiliares.
        funciones_nivel_modulo = [
            nodo for nodo in cuerpo if isinstance(nodo, ast.FunctionDef)
        ]
        nombres_vistos = set()
        for funcion in funciones_nivel_modulo:
            if funcion.name in PRIMITIVAS:
                errores.append(
                    f"El nombre de función auxiliar '{funcion.name}' está reservado "
                    f"para una primitiva (línea {funcion.lineno})."
                )
            if funcion.name in nombres_vistos:
                errores.append(
                    f"Definición duplicada de función: '{funcion.name}' (línea {funcion.lineno})"
                )
            else:
                nombres_vistos.add(funcion.name)
                funciones_usuario[funcion.name] = funcion

        # Comprobar la función comportamiento
        funciones_comportamiento = [
            funcion
            for funcion in funciones_nivel_modulo
            if funcion.name == "comportamiento"
        ]
        if len(funciones_comportamiento) != 1:
            errores.append(
                "Debe haber exactamente una función llamada `comportamiento`."
            )
        else:
            comp_nodo = funciones_comportamiento[0]
            if (
                comp_nodo.args.posonlyargs
                or comp_nodo.args.args
                or comp_nodo.args.vararg
                or comp_nodo.args.kwonlyargs
                or comp_nodo.args.kwarg
            ):
                errores.append(
                    "La función `comportamiento` no debe recibir argumentos."
                )

        return errores, funciones_usuario


# ----------------------------------------------------------------------
# Visitante interno que aplica las reglas del árbol sintáctico.
# ----------------------------------------------------------------------
class _VisitanteComportamiento(ast.NodeVisitor):
    """Detecta nodos prohibidos, estructuras de bucles, importaciones, llamadas a funciones no permitidas y
    llamadas con argumentos incorrectos."""

    def __init__(self, funciones_usuario: Dict[str, ast.FunctionDef]) -> None:
        self.funciones_usuario = funciones_usuario
        self.errores: List[str] = []
        self.funcion_actual: str = ""
        self.grafo_llamadas: Dict[str, Set[Tuple[str, int]]] = {}
        self.funciones_llamadas: Set[int] = set()
        self.aliases_funcion: Dict[str, Set[str]] = {}
        self.funciones_asignadas: Set[int] = set()

    def visit_Name(self, nodo):
        es_funcion = nodo.id in self.funciones_usuario
        es_alias = nodo.id in self.aliases_funcion.get(self.funcion_actual, set())
        if (isinstance(nodo.ctx, ast.Load) and (es_funcion or es_alias)
                and id(nodo) not in self.funciones_llamadas | self.funciones_asignadas):
            self.errores.append(
                f"No se permite pasar funciones auxiliares como valores o argumentos (línea {nodo.lineno})"
            )

    def visit_Assign(self, nodo):
        alias_directo = isinstance(nodo.value, ast.Name) and nodo.value.id in self.funciones_usuario
        if alias_directo:
            self.funciones_asignadas.add(id(nodo.value))
            self.aliases_funcion.setdefault(self.funcion_actual, set()).update(
                objetivo.id for objetivo in nodo.targets if isinstance(objetivo, ast.Name)
            )
        self.generic_visit(nodo)
        if alias_directo:
            self.funciones_asignadas.discard(id(nodo.value))

    def visit_FunctionDef(self, nodo):
        funcion_anterior = self.funcion_actual
        if funcion_anterior:
            self.errores.append(
                "Las funciones auxiliares deben definirse a nivel de módulo "
                f"(línea {nodo.lineno})"
            )
        self.funcion_actual = nodo.name
        self.generic_visit(nodo)
        self.funcion_actual = funcion_anterior

    # Comprueba que todo nodo sea permitido.
    def generic_visit(self, nodo):
        linea = getattr(nodo, "lineno", "?")
        if type(nodo) in _ESTRUCTURAS_DE_BUCLE:
            self.errores.append(
                f"Estructura de bucle no permitida: {type(nodo).__name__} "
                f"(línea {linea})"
            )
        elif type(nodo) in _ESTRUCTURAS_IMPORT:
            self.errores.append(
                f"Importación no permitida: {type(nodo).__name__} "
                f"(línea {linea})"
            )
        elif type(nodo) not in _NODOS_PERMITIDOS:
            self.errores.append(
                f"Estructura no permitida: {type(nodo).__name__} "
                f"(línea {linea})"
            )
        # Continuar con el recorrido en profundidad
        super().generic_visit(nodo)

    def visit_Call(self, nodo):
        funcion = nodo.func
        if isinstance(funcion, ast.Name):
            nombre = funcion.id

            # 1. No permitir llamar a comportamiento
            if nombre == "comportamiento":
                self.errores.append(
                    f"No se permite llamar a la función 'comportamiento' (línea {nodo.lineno})"
                )

            # 2. Llamada a primitiva
            elif nombre in PRIMITIVAS:
                primitiva = PRIMITIVAS[nombre]
                if any(isinstance(argumento, ast.Starred) for argumento in nodo.args) or any(
                    clave.arg is None for clave in nodo.keywords
                ):
                    self.errores.append(
                        f"No se permite desempaquetar argumentos en la llamada "
                        f"a '{nombre}' (línea {nodo.lineno})"
                    )
                elif nombre in {"min", "max"} and not nodo.args:
                    self.errores.append(
                        f"'{nombre}' requiere al menos un argumento posicional "
                        f"(línea {nodo.lineno})"
                    )
                else:
                    nombres_clave = [
                        clave.arg for clave in nodo.keywords if clave.arg is not None
                    ]
                    claves_repetidas = {
                        nombre_clave
                        for nombre_clave in nombres_clave
                        if nombres_clave.count(nombre_clave) > 1
                    }
                    if claves_repetidas:
                        self.errores.append(
                            f"Argumento repetido al llamar '{nombre}': "
                            f"{', '.join(sorted(claves_repetidas))} "
                            f"(línea {nodo.lineno})"
                        )
                    elif nombre not in {"min", "max"}:
                        try:
                            signature(primitiva).bind(
                                *([None] * len(nodo.args)),
                                **{
                                    clave.arg: None
                                    for clave in nodo.keywords
                                    if clave.arg is not None
                                },
                            )
                        except TypeError:
                            self.errores.append(
                                f"La llamada a '{nombre}' no coincide con "
                                f"sus argumentos requeridos (línea {nodo.lineno})"
                            )

            # 3. Llamada a función auxiliar de usuario
            elif nombre in self.funciones_usuario:
                if self.funcion_actual:
                    self.grafo_llamadas.setdefault(self.funcion_actual, set()).add(
                        (nombre, nodo.lineno)
                    )

                if any(isinstance(argumento, ast.Starred) for argumento in nodo.args) or any(
                    clave.arg is None for clave in nodo.keywords
                ):
                    self.errores.append(
                        f"No se permite desempaquetar argumentos en la llamada "
                        f"a '{nombre}' (línea {nodo.lineno})"
                    )
                else:
                    nombres_clave = [
                        clave.arg for clave in nodo.keywords if clave.arg is not None
                    ]
                    claves_repetidas = {
                        nombre_clave
                        for nombre_clave in nombres_clave
                        if nombres_clave.count(nombre_clave) > 1
                    }
                    if claves_repetidas:
                        self.errores.append(
                            f"Argumento repetido al llamar '{nombre}': "
                            f"{', '.join(sorted(claves_repetidas))} "
                            f"(línea {nodo.lineno})"
                        )
                    else:
                        def_nodo = self.funciones_usuario[nombre]
                        sig = _construir_firma_funcion_usuario(def_nodo)
                        try:
                            sig.bind(
                                *([None] * len(nodo.args)),
                                **{
                                    clave.arg: None
                                    for clave in nodo.keywords
                                    if clave.arg is not None
                                },
                            )
                        except TypeError:
                            self.errores.append(
                                f"La llamada a '{nombre}' no coincide con "
                                f"sus argumentos requeridos (línea {nodo.lineno})"
                            )

            # 4. Llamada no permitida
            else:
                self.errores.append(
                    f"Llamada no permitida: '{nombre}' (línea {nodo.lineno})"
                )
        else:
            self.errores.append(
                f"Llamada no permitida (línea {nodo.lineno})"
            )

        if isinstance(funcion, ast.Name):
            self.funciones_llamadas.add(id(funcion))
        self.generic_visit(nodo)
        if isinstance(funcion, ast.Name):
            self.funciones_llamadas.discard(id(funcion))

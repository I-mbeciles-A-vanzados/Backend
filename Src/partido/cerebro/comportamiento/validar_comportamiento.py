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
    default_nodes = nodo_args.defaults

    # Argumentos posicionales o por nombre
    for i, arg_node in enumerate(argumentos_posicionales):
        if i < first_default_idx:
            default = Parameter.empty
        else:
            default_node = default_nodes[i - first_default_idx]
            default = ast.literal_eval(default_node)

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
        default = (
            Parameter.empty
            if kw_default is None
            else ast.literal_eval(kw_default)
        )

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
No se permiten alias de funciones auxiliares ni pasarlas como argumentos/valores.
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
# Lista blanca de piezas del lenguaje Python que el bot tiene permitido usar.
# Si un nodo de código no está aquí, generic_visit lo rechazará.
_NODOS_PERMITIDOS = {
    # Estructuras de programa
    ast.Module,
    ast.FunctionDef,
    ast.arguments,
    ast.arg,
    # Sentencias
    ast.Return,
    ast.Assign,
    ast.AugAssign,
    ast.AnnAssign,
    ast.Expr,
    ast.If,
    ast.Pass,
    # Expresiones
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
    # Operadores aritméticos y binarios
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
    # Operadores de comparación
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
    # Operadores lógicos y unarios
    ast.And,
    ast.Or,
    ast.Not,
    ast.UAdd,
    ast.USub,
    # Contenedores simples
    ast.Tuple,
    ast.List,
    ast.Dict,
}

# Estructuras de bucle prohibidas para evitar bloqueos del servidor.
_ESTRUCTURAS_DE_BUCLE = {
    ast.For,
    ast.While,
    ast.AsyncFor,
    ast.ListComp,
    ast.SetComp,
    ast.DictComp,
    ast.GeneratorExp,
}

# Importaciones prohibidas por seguridad.
_ESTRUCTURAS_IMPORT = {
    ast.Import,
    ast.ImportFrom,
}


def _construir_firma_funcion_usuario(def_nodo: ast.FunctionDef) -> Signature:
    """
    Lee la definición AST de una función creada por el usuario (sus parámetros)
    y construye un objeto Signature estándar de Python.
    Esto permite validar llamadas con 'sig.bind(...)' como si fuera una función real.
    """
    params = []
    nodo_args = def_nodo.args
    num_defaults = len(nodo_args.defaults)
    argumentos_posicionales = nodo_args.posonlyargs + nodo_args.args
    first_default_idx = len(argumentos_posicionales) - num_defaults

    # Procesar parámetros posicionales y parámetros por clave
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

    # Procesar *args si existiera
    if nodo_args.vararg:
        params.append(
            Parameter(nodo_args.vararg.arg, Parameter.VAR_POSITIONAL)
        )

    # Procesar argumentos exclusivos por nombre (keyword-only)
    for i, kw_node in enumerate(nodo_args.kwonlyargs):
        kw_default = nodo_args.kw_defaults[i]
        default = Parameter.empty if kw_default is None else None
        params.append(
            Parameter(kw_node.arg, Parameter.KEYWORD_ONLY, default=default)
        )

    # Procesar **kwargs si existiera
    if nodo_args.kwarg:
        params.append(
            Parameter(nodo_args.kwarg.arg, Parameter.VAR_KEYWORD)
        )

    return Signature(params)


def _detectar_ciclos(grafo: Dict[str, Set[Tuple[str, int]]]) -> List[str]:
    """
    Recorre el mapa de llamadas entre funciones (grafo) para encontrar recursión.
    Si una función se llama a sí misma directa o indirectamente (ej: A -> B -> A),
    genera un mensaje de error para evitar bucles infinitos.
    """
    errores: List[str] = []
    # Conjunto para recordar qué funciones ya exploramos totalmente.
    visitados: Set[str] = set()
    # Pila para saber el camino actual de llamadas (la cadena A -> B -> C).
    en_pila: List[str] = []
    # Conjunto para evitar reportar el mismo ciclo más de una vez.
    ciclos_reportados: Set[str] = set()

    def dfs(nodo: str):
        visitados.add(nodo)
        en_pila.append(nodo)

        # Revisar a quién llama la función actual
        for vecino, linea in sorted(grafo.get(nodo, set())):
            if vecino in en_pila:
                # Si el vecino ya estaba en la pila actual, encontramos un ciclo/bucle.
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
    Centraliza la validación estática de módulos de comportamiento.
    """

    def validar_modulo(self, codigo: str) -> None:
        """
        Punto de entrada principal: valida el código Python recibido en texto plano.
        Si hay alguna infracción, levanta ErrorValidacionComportamiento con la lista
        completa de errores encontrados.
        """
        errores: List[str] = []

        # 1. Comprobar que el catálogo de primitivas esté cargado.
        if not PRIMITIVAS:
            raise ErrorValidacionComportamiento(
                ["No se pudieron cargar las primitivas."]
            )

        # 2. Convertir texto a árbol sintáctico (AST).
        try:
            arbol = ast.parse(codigo, mode="exec")
        except SyntaxError as error:
            raise ErrorValidacionComportamiento(
                [f"Error de sintaxis: {error.msg} (línea {error.lineno})"]
            ) from None

        # 3. Comprobar la estructura superior del módulo (funciones, docstring, etc.).
        errores_estructura, funciones_usuario = self._comprobar_estructura_modulo(arbol)
        errores.extend(errores_estructura)

        # 4. Inspeccionar el cuerpo de cada función con el visitante.
        visitante = _VisitanteComportamiento(funciones_usuario)
        visitante.visit(arbol)
        errores.extend(visitante.errores)

        # 5. Comprobar si existen ciclos de recursión entre funciones.
        errores.extend(_detectar_ciclos(visitante.grafo_llamadas))

        # Si se detectó algún error en cualquier etapa, lanzamos la excepción.
        if errores:
            raise ErrorValidacionComportamiento(errores)

        return None

    @staticmethod
    def _comprobar_estructura_modulo(
        arbol: ast.Module,
    ) -> Tuple[List[str], Dict[str, ast.FunctionDef]]:
        """
        Comprueba que:
        - Lo primero sea una cadena de texto (docstring opcional) o directamente una función.
        - Todo lo que esté a nivel de archivo sean definiciones de funciones (`def`).
        - Exista exactamente una función obligatoria llamada `comportamiento` sin parámetros.
        - Los nombres de las funciones no colisionen con las primitivas ni estén duplicados.
        """
        errores: List[str] = []
        # Diccionario que almacena {nombre_funcion: nodo_ast} para las funciones del usuario.
        funciones_usuario: Dict[str, ast.FunctionDef] = {}

        cuerpo = arbol.body
        posicion_inicio = 0

        # Si la primera instrucción es un docstring ("""texto"""), lo ignoramos e iniciamos en 1.
        if (
            cuerpo
            and isinstance(cuerpo[0], ast.Expr)
            and isinstance(cuerpo[0].value, ast.Constant)
            and isinstance(cuerpo[0].value.value, str)
        ):
            posicion_inicio = 1

        # Si el archivo está vacío o solo tiene el docstring, falta la función obligatoria.
        if not cuerpo or posicion_inicio >= len(cuerpo):
            errores.append(
                "Debe haber exactamente una función llamada `comportamiento`."
            )
            return errores, funciones_usuario

        # Validar que no haya sentencias sueltas fuera de funciones (ej: `x = 5` en el archivo).
        for i, instruccion in enumerate(cuerpo[posicion_inicio:], start=posicion_inicio):
            if not isinstance(instruccion, ast.FunctionDef):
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

        # Obtener todas las funciones declaradas en el nivel raíz.
        funciones_nivel_modulo = [
            nodo for nodo in cuerpo if isinstance(nodo, ast.FunctionDef)
        ]
        nombres_vistos = set()

        for funcion in funciones_nivel_modulo:
            # Una función auxiliar no puede llamarse igual a una primitiva del juego.
            if funcion.name in PRIMITIVAS:
                errores.append(
                    f"El nombre de función auxiliar '{funcion.name}' está reservado "
                    f"para una primitiva (línea {funcion.lineno})."
                )
            # Tampoco puede haber dos funciones con el mismo nombre.
            if funcion.name in nombres_vistos:
                errores.append(
                    f"Definición duplicada de función: '{funcion.name}' (línea {funcion.lineno})"
                )
            else:
                nombres_vistos.add(funcion.name)
                funciones_usuario[funcion.name] = funcion

        # Comprobar la existencia y firma de la función `comportamiento`.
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
            # La función `comportamiento` no debe requerir ni admitir argumentos.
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
    """
    Inspecciona cada nodo del código sintáctico para reportar:
    - Uso de bucles (`for`, `while`, comprensiones).
    - Importaciones (`import`, `from`).
    - Nodos no permitidos.
    - Llamadas inválidas o con argumentos incorrectos.
    - Intento de crear alias o pasar funciones auxiliares como valores.
    """

    def __init__(self, funciones_usuario: Dict[str, ast.FunctionDef]) -> None:
        # Diccionario con las funciones definidas por el usuario {nombre: ast.FunctionDef}
        self.funciones_usuario = funciones_usuario

        # Lista de mensajes de error acumulados durante la visita
        self.errores: List[str] = []

        # Guarda el nombre de la función en la que el visitante está parado actualmente
        self.funcion_actual: str = ""

        # Grafo de llamadas: { "funcion_origen": { ("funcion_destino", linea_de_llamada), ... } }
        # Se utiliza luego para detectar si hay recursión o ciclos infinitos.
        self.grafo_llamadas: Dict[str, Set[Tuple[str, int]]] = {}

        # Conjunto con los identificadores únicos (id en memoria) de los nodos Name
        # que corresponden directamente al nombre de la función que se está invocando en un Call.
        # Sirve para diferenciar: 'mi_funcion()' (permitido) de 'x = mi_funcion' (alias prohibido).
        self.llamadas_directas_activas: Set[int] = set()

    def generic_visit(self, nodo):
        """
        Filtro de seguridad base para todo nodo que no tenga un método 'visit_*' exclusivo.
        Rechaza bucles, importaciones o estructuras prohibidas en el código.
        """
        linea = getattr(nodo, "lineno", "?")

        # 1. Bloqueo de bucles
        if type(nodo) in _ESTRUCTURAS_DE_BUCLE:
            self.errores.append(
                f"Estructura de bucle no permitida: {type(nodo).__name__} (línea {linea})"
            )
        # 2. Bloqueo de importaciones
        elif type(nodo) in _ESTRUCTURAS_IMPORT:
            self.errores.append(
                f"Importación no permitida: {type(nodo).__name__} (línea {linea})"
            )
        # 3. Bloqueo de cualquier otro nodo fuera de la lista blanca
        elif type(nodo) not in _NODOS_PERMITIDOS:
            self.errores.append(
                f"Estructura no permitida: {type(nodo).__name__} (línea {linea})"
            )

        # Continuar la revisión con los nodos hijos
        super().generic_visit(nodo)

    def visit_FunctionDef(self, nodo):
        """
        Inspecciona definiciones de funciones. Prohíbe que se definan funciones
        adentro de otras funciones (funciones anidadas).
        """
        funcion_anterior = self.funcion_actual
        if funcion_anterior:
            self.errores.append(
                "Las funciones auxiliares deben definirse a nivel de módulo "
                f"(línea {nodo.lineno})"
            )

        # Actualizamos la función actual para saber dónde estamos parados
        self.funcion_actual = nodo.name
        self.generic_visit(nodo)
        self.funcion_actual = funcion_anterior

    def visit_Name(self, nodo):
        """
        Inspecciona el uso de nombres y variables.
        No permite usar funciones auxiliares como valores, argumentos o para crear alias.
        La función auxiliar SOLO puede usarse para ser llamada directamente: `mi_auxiliar(...)`.
        """
        # Verificamos si este identificador corresponde a una función creada por el usuario
        if nodo.id in self.funciones_usuario:
            # Si se está leyendo el nombre (ast.Load) y NO es el nodo func de una llamada activa:
            if isinstance(nodo.ctx, ast.Load) and id(nodo) not in self.llamadas_directas_activas:
                self.errores.append(
                    f"No se permite crear alias ni pasar funciones auxiliares como valores (línea {nodo.lineno})"
                )

        self.generic_visit(nodo)

    def visit_Call(self, nodo):
        """
        Inspecciona cualquier invocación o llamada `objeto(...)`.
        Comprueba que la función llamada sea legal y que sus argumentos sean correctos.
        """
        funcion = nodo.func

        # Validamos llamadas a nombres directos (ej: 'mi_funcion(...)', no 'obj.metodo(...)')
        if isinstance(funcion, ast.Name):
            nombre = funcion.id

            # 1. La función principal `comportamiento` no puede ser llamada desde el código
            if nombre == "comportamiento":
                self.errores.append(
                    f"No se permite llamar a la función 'comportamiento' (línea {nodo.lineno})"
                )

            # 2. Llamada a una primitiva provista por el motor de juego
            elif nombre in PRIMITIVAS:
                self._validar_llamada_a_primitiva(nodo, nombre)

            # 3. Llamada a una función auxiliar definida por el usuario
            elif nombre in self.funciones_usuario:
                self._validar_llamada_a_auxiliar(nodo, nombre)

            # 4. Cualquier otra función no autorizada (ej: print, eval, open, etc.)
            else:
                self.errores.append(
                    f"Llamada no permitida: '{nombre}' (línea {nodo.lineno})"
                )
        else:
            # Llamadas indirectas o complejas (ej: 'lista[0]()') están prohibidas
            self.errores.append(
                f"Llamada no permitida (línea {nodo.lineno})"
            )

        # Marcamos temporalmente el nombre de la función como "en llamada directa"
        # para que visit_Name sepa que es una llamada válida y no un alias prohibido.
        if isinstance(funcion, ast.Name):
            self.llamadas_directas_activas.add(id(funcion))

        self.generic_visit(nodo)

        if isinstance(funcion, ast.Name):
            self.llamadas_directas_activas.discard(id(funcion))

    def _validar_llamada_a_primitiva(self, nodo: ast.Call, nombre: str) -> None:
        """Comprueba que los argumentos pasados a una primitiva sean correctos."""
        primitiva = PRIMITIVAS[nombre]

        # No se permite desempaquetar con * o **
        if any(isinstance(arg, ast.Starred) for arg in nodo.args) or any(
            clave.arg is None for clave in nodo.keywords
        ):
            self.errores.append(
                f"No se permite desempaquetar argumentos en la llamada a '{nombre}' (línea {nodo.lineno})"
            )
            return

        # min() y max() requieren al menos un argumento posicional
        if nombre in {"min", "max"} and not nodo.args:
            self.errores.append(
                f"'{nombre}' requiere al menos un argumento posicional (línea {nodo.lineno})"
            )
            return

        # Detectar argumentos nombrados repetidos (ej: func(x=1, x=2))
        if self._hay_claves_repetidas(nodo, nombre):
            return

        # Validar la cantidad y nombre de argumentos con la firma real de la primitiva
        if nombre not in {"min", "max"}:
            try:
                signature(primitiva).bind(
                    *([None] * len(nodo.args)),
                    **{clave.arg: None for clave in nodo.keywords if clave.arg is not None},
                )
            except TypeError:
                self.errores.append(
                    f"La llamada a '{nombre}' no coincide con sus argumentos requeridos (línea {nodo.lineno})"
                )

    def _validar_llamada_a_auxiliar(self, nodo: ast.Call, nombre: str) -> None:
        """Comprueba argumentos de funciones auxiliares y registra el grafo de llamadas."""
        # Anotar quién llamó a quién para el detector de recursión posterior
        if self.funcion_actual:
            self.grafo_llamadas.setdefault(self.funcion_actual, set()).add(
                (nombre, nodo.lineno)
            )

        # No se permite desempaquetar con * o **
        if any(isinstance(arg, ast.Starred) for arg in nodo.args) or any(
            clave.arg is None for clave in nodo.keywords
        ):
            self.errores.append(
                f"No se permite desempaquetar argumentos en la llamada a '{nombre}' (línea {nodo.lineno})"
            )
            return

        # Detectar argumentos nombrados repetidos
        if self._hay_claves_repetidas(nodo, nombre):
            return

        # Validar la firma contra los parámetros declarados en el def de la función auxiliar
        def_nodo = self.funciones_usuario[nombre]
        sig = _construir_firma_funcion_usuario(def_nodo)
        try:
            sig.bind(
                *([None] * len(nodo.args)),
                **{clave.arg: None for clave in nodo.keywords if clave.arg is not None},
            )
        except TypeError:
            self.errores.append(
                f"La llamada a '{nombre}' no coincide con sus argumentos requeridos (línea {nodo.lineno})"
            )

    def _hay_claves_repetidas(self, nodo: ast.Call, nombre: str) -> bool:
        """Helper para verificar si en una llamada hay argumentos con nombre duplicados."""
        nombres_clave = [
            clave.arg for clave in nodo.keywords if clave.arg is not None
        ]
        claves_repetidas = {
            nom for nom in nombres_clave if nombres_clave.count(nom) > 1
        }
        if claves_repetidas:
            self.errores.append(
                f"Argumento repetido al llamar '{nombre}': "
                f"{', '.join(sorted(claves_repetidas))} (línea {nodo.lineno})"
            )
            return True
        return False

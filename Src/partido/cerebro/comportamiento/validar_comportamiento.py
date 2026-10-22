"""
Valida estáticamente el código fuente de un módulo de comportamiento del bot.

El módulo debe definir una única función síncrona llamada `comportamiento`.
Esta debe ser la primera instrucción del módulo; se permite únicamente una
cadena de documentación antes de ella. No se permiten otras definiciones de
funciones.

El código se limita a las estructuras incluidas en `_NODOS_PERMITIDOS`.
Se rechazan explícitamente los bucles (`for`, `while` y `async for`) y las
comprensiones, además de las clases, las funciones asíncronas, las funciones
anónimas, las excepciones y los administradores de contexto.

Las llamadas solo pueden dirigirse a las primitivas expuestas por
`PRIMITIVAS`. Se comprueba que sus argumentos coincidan en cantidad y nombre
con la firma de la primitiva; no se permite desempaquetar argumentos con `*`
ni `**`. Para `min` y `max` se exige además al menos un argumento posicional.

La validación comprueba la estructura y las llamadas, pero no garantiza que
los valores de los argumentos sean válidos durante la ejecución.

Si se encuentra algún problema, se lanza `ErrorValidacionComportamiento` con
los errores detectados.
"""

import ast
from inspect import signature
from typing import List

from .errores_de_comportamiento import ErrorValidacionComportamiento
from .primitivas import PRIMITIVAS


# ---------------------------------------------------------------------------
# Nodos del árbol sintáctico permitidos y Estructuras de Bucle no permitidas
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
    # operadores
    ast.Add,
    ast.Sub,
    ast.Mult,
    ast.Div,
    ast.Mod,
    ast.Pow,
    ast.Lt,
    ast.Gt,
    ast.LtE,
    ast.GtE,
    ast.Eq,
    ast.NotEq,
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

class ValidadorComportamiento:
    """
    Centraliza la validación de módulos de comportamiento.
    """
    
    def validar_modulo(self, codigo: str) -> None:
        """
        Valida todo el módulo recibido como texto.

        Lanza :class:`ErrorValidacionComportamiento` si se incumple alguna
        regla, incluidos los bucles y las comprensiones, que no se permiten
        para evitar ejecuciones potencialmente inseguras. Si el módulo pasa
        todas las comprobaciones, devuelve ``None``.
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

        # Comprobar la existencia y la posición de la función comportamiento.
        errores.extend(self._comprobar_definicion_comportamiento(arbol))

        # Recorrer el árbol con el visitante que aplica las reglas sintácticas.
        visitante = _VisitanteComportamiento()
        visitante.visit(arbol)
        errores.extend(visitante.errores)

        # Informar todos los errores encontrados.
        if errores:
            raise ErrorValidacionComportamiento(errores)

        return None

    @staticmethod
    def _comprobar_definicion_comportamiento(arbol: ast.Module) -> List[str]:
        """Comprueba que comportamiento sea la primera instrucción y única definición con cero parametros."""
        errores: List[str] = []

        # Comprobar que exista una única función llamada comportamiento.
        funciones = [
            nodo
            for nodo in ast.walk(arbol)
            if isinstance(nodo, ast.FunctionDef)
            and nodo.name == "comportamiento"
        ]

        if len(funciones) != 1:
            errores.append(
                "Debe haber exactamente una función llamada `comportamiento`."
            )
        # Comprobar que comportamiento no tenga parametros
        elif (
            funciones[0].args.posonlyargs
            or funciones[0].args.args
            or funciones[0].args.vararg
            or funciones[0].args.kwonlyargs
            or funciones[0].args.kwarg
        ):
            errores.append(
                "La función `comportamiento` no debe recibir argumentos."
            )

        # Comprobar que sea la primera instrucción, salvo un docstring.
        cuerpo = arbol.body
        posicion_funcion = 0
        if (
            cuerpo
            and isinstance(cuerpo[0], ast.Expr)
            and isinstance(cuerpo[0].value, ast.Constant)
            and isinstance(cuerpo[0].value.value, str)
        ):
            posicion_funcion = 1

        if (
            posicion_funcion >= len(cuerpo)
            or not isinstance(cuerpo[posicion_funcion], ast.FunctionDef)
            or cuerpo[posicion_funcion].name != "comportamiento"
        ):
            errores.append(
                "La función `comportamiento` debe ser la primera instrucción "
                "del módulo, opcionalmente precedida por una cadena de documentación."
            )

        return errores

# ----------------------------------------------------------------------
# Visitante interno que aplica las reglas del árbol sintáctico.
# ----------------------------------------------------------------------
class _VisitanteComportamiento(ast.NodeVisitor):
    """Detecta nodos prohibidos, estructuras de bucles, llamadas a funciones no permitidas y
        llamadas a funciones con cantidad de argumentos incorrectos o
        argumentos repetidos nombrados."""

    def __init__(self) -> None:
        self.errores: List[str] = []

    # Comprueba que todo nodo sea permitido.
    def generic_visit(self, nodo):
        if type(nodo) in _ESTRUCTURAS_DE_BUCLE:
            # Generar error bucle no permitido
            linea = getattr(nodo, "lineno", "?")
            self.errores.append(
                f"Estructura de bucle no permitida: {type(nodo).__name__} "
                f"(línea {linea})"
            )
        elif type(nodo) not in _NODOS_PERMITIDOS:
            # Generar error de nodo no permitido
            linea = getattr(nodo, "lineno", "?")
            self.errores.append(
                f"Estructura no permitida: {type(nodo).__name__} "
                f"(línea {linea})"
            )
        # Continuar con el recorrido en profundidad
        super().generic_visit(nodo)

    def visit_Call(self, nodo):
        # Comprobar que las llamadas sean a funciones primitivas
        funcion = nodo.func
        if isinstance(funcion, ast.Name):
            primitiva = PRIMITIVAS.get(funcion.id)
            if primitiva is None:
                self.errores.append(
                    f"Llamada no permitida: '{funcion.id}' (línea {nodo.lineno})"
                )

            # Comprobar que no haya argumentos desempaquetados en la función,
            # para poder comparar su firma con las firmas de las primitivas.
            elif (
                any(
                    # Argumentos que comiencen con *.
                    isinstance(argumento, ast.Starred)
                    for argumento in nodo.args
                )
                or any(
                    # Argumentos con **.
                    clave.arg is None
                    for clave in nodo.keywords
                )
            ):
                self.errores.append(
                    f"No se permite desempaquetar argumentos en la llamada "
                    f"a '{funcion.id}' (línea {nodo.lineno})"
                )

            # Verificacion especial para el min y el max.
            elif funcion.id in {"min", "max"} and not nodo.args:
                self.errores.append(
                    f"'{funcion.id}' requiere al menos un argumento posicional "
                    f"(línea {nodo.lineno})"
                )

            else:
                # Verificar de que no se pasen argumentos nombrados repetidos en las llamadas
                nombres_clave = [
                    clave.arg
                    for clave in nodo.keywords
                    if clave.arg is not None
                ]
                claves_repetidas = {
                    nombre
                    for nombre in nombres_clave
                    if nombres_clave.count(nombre) > 1
                }
                if claves_repetidas:
                    self.errores.append(
                        f"Argumento repetido al llamar '{funcion.id}': "
                        f"{', '.join(sorted(claves_repetidas))} "
                        f"(línea {nodo.lineno})"
                    )
                elif funcion.id not in {"min", "max"}:
                    # Verificar que los argumentos de la primitiva llamada 
                    # sean los correctos en cantidad y nombres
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
                            f"La llamada a '{funcion.id}' no coincide con "
                            f"sus argumentos requeridos (línea {nodo.lineno})"
                        )

        # Continuar con recorrido en profundidad
        self.generic_visit(nodo)

    # Verificar que no haya otra definicion de funcion aparte de comportamiento.
    def visit_FunctionDef(self, nodo):
        if nodo.name != "comportamiento":
            self.errores.append(
                f"Definicion de funcion no permitida: '{nodo.name}' (línea {nodo.lineno})"
            )
        self.generic_visit(nodo)

"""Tests de validador_de_forma. Ejecutar desde la raíz del proyecto:  python -m unittest -v"""
import unittest

from Src.partido.cerebro.comportamiento.cargador import cargar_comportamiento
from Src.partido.cerebro.comportamiento.errores_de_comportamiento import ErrorDeValidacionDeComportamiento
from Src.partido.cerebro.comportamiento.primitivas import PRIMITIVAS
from Src.partido.cerebro.comportamiento.validador_de_forma import (
    CONSTANTES_DEL_EQUIPO, MAX_CARACTERES, encontrar_violaciones, validar_forma,
)

VALIDO = '''
def comportamiento():
    mi_x, mi_y = obtener_mi_posicion()
    pelota_x, pelota_y = obtener_posicion_pelota()
    if puedo_patear_pelota():
        patear_pelota(100, "adelante")
    elif mi_x < pelota_x:
        moverse_hacia("adelante", 100)
    elif mi_y < pelota_y:
        moverse_hacia("abajo", jugador.speed)
    for rival in obtener_posicion_contrincantes():
        if abs(rival[0] - mi_x) < 2:
            moverse_hacia("atrás", 50)
'''


def reglas(texto):
    return {v.regla for v in encontrar_violaciones(texto)}


def envolver(cuerpo):
    return "def comportamiento():\n" + "".join(f"    {l}\n" for l in cuerpo.splitlines())


class TestValidos(unittest.TestCase):
    def test_comportamiento_completo_es_valido(self):
        self.assertEqual(encontrar_violaciones(VALIDO), [])
        validar_forma(VALIDO)  # no lanza

    def test_vacio_y_docstring_son_validos(self):
        self.assertEqual(encontrar_violaciones('"""doc"""\ndef comportamiento():\n    pass\n'), [])

    def test_un_valido_realmente_se_puede_cargar(self):
        cargar_comportamiento(VALIDO, 1, "ok", PRIMITIVAS)  # la validación es coherente con el Cargador


class TestRegla1y2(unittest.TestCase):
    def test_no_es_texto(self):
        for valor in (None, 123, b"def comportamiento(): pass"):
            self.assertEqual(reglas(valor), {"R1"})

    def test_vacio(self):
        self.assertEqual(reglas("   \n "), {"R1"})

    def test_demasiado_largo(self):
        self.assertEqual(reglas("x = 1\n" * MAX_CARACTERES), {"R1"})

    def test_sintaxis_con_linea(self):
        (v,) = encontrar_violaciones("def comportamiento():\n    if :\n")
        self.assertEqual((v.regla, v.linea), ("R2", 2))

    def test_bytes_nulos(self):
        self.assertEqual(reglas("def comportamiento():\n    pass\x00"), {"R2"})

    def test_anidamiento_absurdo_no_rompe(self):
        self.assertEqual(reglas("x = " + "(" * 3000 + ")" * 3000), {"R2"})


class TestRegla3(unittest.TestCase):
    def test_falta_la_funcion(self):
        self.assertEqual(reglas("# solo un comentario\n"), {"R3"})
        self.assertEqual(reglas("def otra():\n    pass\n"), {"R3"})

    def test_con_parametros(self):
        for firma in ("(x)", "(*a)", "(**k)", "(*, x)"):
            self.assertEqual(reglas(f"def comportamiento{firma}:\n    pass\n"), {"R3"}, firma)

    def test_duplicada(self):
        self.assertEqual(reglas("def comportamiento():\n    pass\ndef comportamiento():\n    pass\n"), {"R3"})

    def test_codigo_suelto_a_nivel_modulo(self):
        self.assertEqual(reglas("x = 5\ndef comportamiento():\n    pass\n"), {"R3"})


class TestRegla4a6(unittest.TestCase):
    def test_imports(self):
        for linea in ("import os", "from os import path", "import os as o"):
            self.assertEqual(reglas(envolver(linea)), {"R4"}, linea)
        self.assertEqual(reglas("import os\ndef comportamiento():\n    pass\n"), {"R4"})

    def test_construcciones_prohibidas(self):
        casos = {
            "while True:\n    pass": "R5", "x = lambda: 1": "R5", "try:\n    pass\nexcept:\n    pass": "R5",
            "with x:\n    pass": "R5", "class A:\n    pass": "R5", "def f():\n    pass": "R5",
            "global x": "R5", "del x": "R5", "yield 1": "R5",
        }
        for codigo, regla in casos.items():
            self.assertIn(regla, reglas(envolver(codigo)), codigo)

    def test_decorador(self):
        self.assertIn("R5", reglas("@algo\ndef comportamiento():\n    pass\n"))

    def test_dunder(self):
        for codigo in ("x = ().__class__", "x = __builtins__", 'x = "__class__"',
                       'x = "{0.__class__}".format(())', 'x = "{0._" + "_class__}"\ny = x.format(())'):
            self.assertIn("R6", reglas(envolver(codigo)), codigo)


class TestRegla7(unittest.TestCase):
    def test_nombre_desconocido_con_sugerencia(self):
        (v,) = encontrar_violaciones(envolver("moverse_hasia('adelante', 10)"))
        self.assertEqual(v.regla, "R7")
        self.assertIn("moverse_hacia", v.mensaje)

    def test_builtins_no_disponibles(self):
        self.assertEqual(reglas(envolver("x = len(obtener_posicion_contrincantes())")), {"R7"})
        self.assertEqual(reglas(envolver("open('x')")), {"R7"})

    def test_constantes_y_locales_validas(self):
        self.assertEqual(reglas(envolver(
            "a = POSICION_ARCO_PROPIO\nb = POSICION_MEDIOCAMPO\nc = POSICION_ARCO_CONTRINCANTE\nd = jugador.power")), set())

    def test_todas_las_constantes_del_equipo_estan_declaradas(self):
        self.assertEqual(CONSTANTES_DEL_EQUIPO,
                         {"POSICION_ARCO_PROPIO", "POSICION_ARCO_CONTRINCANTE", "POSICION_MEDIOCAMPO", "jugador"})


class TestRegla8(unittest.TestCase):
    def test_cantidad_de_argumentos(self):
        self.assertEqual(reglas(envolver('moverse_hacia("adelante")')), {"R8"})
        self.assertEqual(reglas(envolver("obtener_mi_posicion(1)")), {"R8"})
        self.assertEqual(reglas(envolver("patear_pelota(1, 'adelante', 3)")), {"R8"})

    def test_direccion_literal_invalida(self):
        self.assertEqual(reglas(envolver('moverse_hacia("diagonal", 50)')), {"R8"})
        self.assertEqual(reglas(envolver('patear_pelota(50, "izquierda")')), {"R8"})
        self.assertEqual(reglas(envolver("moverse_hacia(5, 50)")), {"R8"})

    def test_direccion_variable_no_se_juzga(self):
        self.assertEqual(reglas(envolver('d = "adelante"\nmoverse_hacia(d, 50)')), set())

    def test_keywords(self):
        self.assertEqual(reglas(envolver('moverse_hacia(direccion="atrás", speed=10)')), set())
        self.assertEqual(reglas(envolver('moverse_hacia("atrás", direccion="atrás")')), {"R8"})
        self.assertEqual(reglas(envolver('moverse_hacia(**{})')), {"R8"})


class TestAcumulacionYApi(unittest.TestCase):
    def test_acumula_todas_y_ordena_por_linea(self):
        texto = "import os\ndef comportamiento():\n    while True:\n        moverse_hasia('x', 1)\n"
        vs = encontrar_violaciones(texto)
        self.assertEqual([v.regla for v in vs], ["R4", "R5", "R7"])
        self.assertEqual([v.linea for v in vs], [1, 3, 4])

    def test_validar_forma_lanza_con_todas(self):
        with self.assertRaises(ErrorDeValidacionDeComportamiento) as ctx:
            validar_forma("import os\ndef comportamiento():\n    x = ().__class__\n")
        self.assertEqual({v.regla for v in ctx.exception.violaciones}, {"R4", "R6"})
        self.assertIn("línea 1", str(ctx.exception))

    def test_no_ejecuta_el_codigo(self):
        efecto = []
        validar_forma(envolver("x = 1"))  # sin efectos: solo se analiza
        encontrar_violaciones("import os\nos.system('echo no')\n")
        self.assertEqual(efecto, [])


if __name__ == "__main__":
    unittest.main()

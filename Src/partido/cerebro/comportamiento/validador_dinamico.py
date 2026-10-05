"""
validador_dinamico.py  (M2 + M3 del validador dinámico)

EJECUTA el comportamiento en varios escenarios de prueba para encontrar errores
que el validador estático no puede ver. Es la parte más delicada del sistema:
corre código NO confiable, así que se hace en un SUBPROCESO con límites.

Reglas:
  D1  El texto se carga sin error (cargar_comportamiento).
  D2  Se ejecuta sin excepciones en todos los escenarios.
  D3  Cada ejecución termina a tiempo (por tick, y en total).
  D4  No agota la memoria permitida.

Dos partes en este archivo:
  M2 NÚCLEO      ejecutar_en_escenarios(texto)   -> corre en ESTE proceso (testeable)
  M3 SUPERVISOR  encontrar_violaciones_dinamicas -> lanza el núcleo en un subproceso,
                                                     lo vigila y lo mata si hace falta.

Capas de defensa contra el código lento o pesado (de la más fina a la más gruesa):
  1. Alarma por ejecución (SIGALRM) dentro del hijo: corta bucles de Python y dice
     QUÉ escenario y QUÉ línea. No interrumpe una operación gigante de C (9**9**9).
  2. Límites del sistema operativo en el hijo (CPU y memoria, módulo resource).
  3. Timeout total del padre: mata al hijo pase lo que pase.
En Windows no existen resource ni SIGALRM: queda solo la capa 3.

INVARIANTE: nunca se ejecuta código que no haya pasado antes el validador estático.
"""
import contextlib
import json
import os
import signal
import subprocess
import sys
import threading
import traceback
from dataclasses import asdict
from typing import Dict, Iterable, List, Optional, Sequence, Tuple

from .cargador import cargar_comportamiento
from .ejecutar_comportamiento import ContextoDeEjecucion
from .errores_de_comportamiento import (
    ErrorDeCargaDeComportamiento,
    ErrorDeEjecucionDeComportamiento,
    ErrorDeValidacionDeComportamiento,
    Violacion,
)
from .escenarios_de_prueba import Escenario, crear_escenarios
from .primitivas import PRIMITIVAS
from .validador_de_forma import encontrar_violaciones

try:
    import resource  # solo existe en Unix
except ImportError:
    resource = None

# --- Parámetros ajustables ---------------------------------------------------
LIMITE_POR_EJECUCION_S = 0.5     # tiempo máximo para UN comportamiento en UN tick
LIMITE_CPU_S = 5                 # CPU total del subproceso (capa 2)
TIMEOUT_TOTAL_S = 8              # tiempo de pared total que espera el padre (capa 3)
MEMORIA_EXTRA_MB = 256           # memoria que puede sumar el código del usuario
MAX_VALIDACIONES_SIMULTANEAS = 2  # subprocesos a la vez (evita saturar el servidor)
MAX_LARGO_MENSAJE = 200

_SEMAFORO = threading.BoundedSemaphore(MAX_VALIDACIONES_SIMULTANEAS)
_SENALES_DE_RECURSOS = {
    -numero for numero in (getattr(signal, "SIGXCPU", None), getattr(signal, "SIGKILL", None))
    if numero
}


class _TiempoAgotado(BaseException):
    """Hereda de BaseException a propósito: ningún `except Exception` del camino la traga."""


class ErrorInternoDelValidadorDinamico(RuntimeError):
    """Falló el validador (no el código del usuario). El servidor debería responder 500."""


# =============================================================================
# M2 · NÚCLEO (corre en el proceso actual; el supervisor lo ejecuta en el hijo)
# =============================================================================
@contextlib.contextmanager
def _limite_de_tiempo(segundos: float):
    """Lanza _TiempoAgotado dentro del código en ejecución si pasan `segundos`."""
    usable = hasattr(signal, "setitimer") and threading.current_thread() is threading.main_thread()
    if not usable:  # Windows, o fuera del hilo principal: sin esta capa
        yield
        return

    def al_vencer(numero, marco):
        raise _TiempoAgotado()

    anterior = signal.signal(signal.SIGALRM, al_vencer)
    signal.setitimer(signal.ITIMER_REAL, segundos)
    try:
        yield
    finally:
        signal.setitimer(signal.ITIMER_REAL, 0)
        signal.signal(signal.SIGALRM, anterior)


def _linea_de_usuario(error: BaseException) -> Optional[int]:
    """Última línea del traceback que pertenece al texto del usuario (exec => '<string>')."""
    linea = None
    for marco in traceback.extract_tb(error.__traceback__):
        if marco.filename == "<string>":
            linea = marco.lineno
    return linea


def _acortar(texto: str) -> str:
    return texto if len(texto) <= MAX_LARGO_MENSAJE else texto[: MAX_LARGO_MENSAJE - 1] + "…"


def _armar_violaciones(fallos: Dict[Tuple[str, Optional[int], str], List[str]]) -> List[Violacion]:
    """Agrupa: el mismo error en varios escenarios es UNA violación que los nombra."""
    violaciones = []
    for (regla, linea, descripcion), nombres in fallos.items():
        visibles = ", ".join(nombres[:3]) + (f" y {len(nombres) - 3} más" if len(nombres) > 3 else "")
        plural = "escenarios" if len(nombres) > 1 else "escenario"
        violaciones.append(Violacion(regla, linea, f"{descripcion} ({plural}: {visibles})"))
    return sorted(violaciones, key=lambda v: (v.linea or 0, v.regla))


def ejecutar_en_escenarios(
    texto: str,
    escenarios: Optional[Iterable[Escenario]] = None,
    limite_s: Optional[float] = None,
) -> List[Violacion]:
    """
    PRE:  texto es una cadena. NO se revisa con el validador estático acá:
          quien llame debe hacerlo antes (lo hace el supervisor).
          Debe llamarse desde el hilo principal para tener la alarma por ejecución.
    POST: devuelve las violaciones D1..D4 (lista vacía = se comportó bien).
          Tras un D3 o D4 se detiene: no tiene sentido seguir probando.
          Un D2 no detiene la prueba: se siguen revisando los demás escenarios.
    """
    escenarios = crear_escenarios() if escenarios is None else escenarios
    limite_s = LIMITE_POR_EJECUCION_S if limite_s is None else limite_s
    fallos: Dict[Tuple[str, Optional[int], str], List[str]] = {}

    # D1 (y D3 en la carga): convertir el texto en un comportamiento ejecutable.
    try:
        with _limite_de_tiempo(limite_s):
            comportamiento = cargar_comportamiento(texto, 0, "validacion_dinamica", PRIMITIVAS)
    except ErrorDeCargaDeComportamiento as error:
        return [Violacion("D1", None, _acortar(error.motivo))]
    except _TiempoAgotado as vencido:
        return [Violacion("D3", _linea_de_usuario(vencido),
                          f"tardó más de {limite_s} s en cargarse")]

    for escenario in escenarios:
        contexto = ContextoDeEjecucion(escenario.percepcion, escenario.constantes)  # siempre nuevo
        try:
            with _limite_de_tiempo(limite_s):
                comportamiento.ejecutar(contexto)
        except _TiempoAgotado as vencido:
            clave = ("D3", _linea_de_usuario(vencido), f"tardó más de {limite_s} s en un solo tick")
            fallos.setdefault(clave, []).append(escenario.nombre)
            break
        except ErrorDeEjecucionDeComportamiento as error:
            causa = error.causa
            if isinstance(causa, MemoryError):
                clave = ("D4", _linea_de_usuario(causa), "agotó la memoria permitida")
                fallos.setdefault(clave, []).append(escenario.nombre)
                break
            clave = ("D2", _linea_de_usuario(causa), _acortar(f"{type(causa).__name__}: {causa}"))
            fallos.setdefault(clave, []).append(escenario.nombre)

    return _armar_violaciones(fallos)


# =============================================================================
# M3 · SUPERVISOR (corre en el servidor; lanza y vigila al hijo)
# =============================================================================
def encontrar_violaciones_dinamicas(texto) -> List[Violacion]:
    """
    PRE:  ninguna.
    POST: si el validador estático encuentra violaciones, las devuelve SIN ejecutar nada.
          Si no, ejecuta el comportamiento en un subproceso y devuelve D1..D4.
          Lista vacía = pasó las pruebas (no prueba que sea correcto, solo que no falló).
    Lanza ErrorInternoDelValidadorDinamico si falla la maquinaria (no el usuario).
    """
    estaticas = encontrar_violaciones(texto)
    if estaticas:
        return estaticas
    with _SEMAFORO:
        return _correr_en_subproceso(texto)


def validar_dinamico(texto) -> None:
    """POST: None si pasó; si no, lanza ErrorDeValidacionDeComportamiento."""
    violaciones = encontrar_violaciones_dinamicas(texto)
    if violaciones:
        raise ErrorDeValidacionDeComportamiento(violaciones)


def _entorno_minimo() -> Dict[str, str]:
    """El hijo NO hereda el entorno del servidor: ahí viven claves y URLs de la BD."""
    entorno = {"PYTHONPATH": os.pathsep.join(os.path.abspath(p) for p in sys.path)}
    if "SYSTEMROOT" in os.environ:  # Windows lo necesita para arrancar Python
        entorno["SYSTEMROOT"] = os.environ["SYSTEMROOT"]
    return entorno


def _correr_en_subproceso(texto: str) -> List[Violacion]:
    try:
        proceso = subprocess.run(
            [sys.executable, "-m", __name__],
            input=json.dumps({"texto": texto}),
            capture_output=True,
            text=True,
            timeout=TIMEOUT_TOTAL_S,   # al vencer, subprocess.run mata al hijo
            env=_entorno_minimo(),
        )
    except subprocess.TimeoutExpired:
        return [Violacion("D3", None,
                          f"superó el tiempo máximo de {TIMEOUT_TOTAL_S} s y fue detenido")]

    if proceso.returncode in _SENALES_DE_RECURSOS:  # lo mató el sistema operativo
        return [Violacion("D3", None, "consumió demasiada CPU o memoria y el sistema lo detuvo")]
    if proceso.returncode != 0:
        raise ErrorInternoDelValidadorDinamico(
            f"el subproceso terminó con código {proceso.returncode}: {proceso.stderr[-500:]}")
    try:
        ultima_linea = proceso.stdout.strip().splitlines()[-1]
        return [Violacion(**datos) for datos in json.loads(ultima_linea)]
    except (IndexError, ValueError, TypeError) as error:
        raise ErrorInternoDelValidadorDinamico(
            f"respuesta ilegible del subproceso: {proceso.stdout[-200:]!r}") from error


# =============================================================================
# Lado del HIJO (se ejecuta con:  python -m <este módulo>)
# =============================================================================
def _memoria_virtual_actual_bytes() -> int:
    try:
        with open("/proc/self/status") as archivo:
            for linea in archivo:
                if linea.startswith("VmSize:"):
                    return int(linea.split()[1]) * 1024
    except OSError:
        pass
    return 0


def _aplicar_limites_del_proceso() -> None:
    """Falla cerrado: si no se pueden poner los límites, el hijo termina con error."""
    if resource is None:
        return
    resource.setrlimit(resource.RLIMIT_CPU, (LIMITE_CPU_S, LIMITE_CPU_S + 1))
    base = _memoria_virtual_actual_bytes()
    if base:  # tope = lo que ya usa Python + lo que se le permite al usuario
        tope = base + MEMORIA_EXTRA_MB * 1024 * 1024
        resource.setrlimit(resource.RLIMIT_AS, (tope, tope))


def _main() -> int:
    texto = json.load(sys.stdin)["texto"]
    _aplicar_limites_del_proceso()   # después de importar todo, antes de tocar código del usuario
    violaciones = ejecutar_en_escenarios(texto)
    sys.stdout.write(json.dumps([asdict(v) for v in violaciones]) + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(_main())

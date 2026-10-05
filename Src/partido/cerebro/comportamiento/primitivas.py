from ..contexto_ejecucion import Intencion, contexto_actual

PASOS = {"adelante": (1, 0), "atrás": (-1, 0), "arriba": (0, -1), "abajo": (0, 1)}


def puede_patear(pos_jugador, pos_pelota, pacss) -> bool:
    alcance = 1 + (pacss.control - 20) // 40
    distancia = abs(pos_jugador[0] - pos_pelota[0]) + abs(pos_jugador[1] - pos_pelota[1])
    return distancia <= alcance


def _percepcion():
    return contexto_actual().percepcion


def _constantes():
    return contexto_actual().constantes


def _registrar(tipo, direccion, porcentaje):
    if direccion not in PASOS:
        raise ValueError(f"dirección inválida {direccion!r}; use {list(PASOS)}")
    contexto_actual().registrar(Intencion(tipo, direccion, max(0, min(100, int(porcentaje)))))


# --- Percepción ------------------------------------------------------------
def obtener_posicion_pelota(): return _percepcion()["posicion_pelota"]
def obtener_posicion_companeros(): return _percepcion()["posicion_companeros"]
def obtener_mi_posicion(): return _percepcion()["mi_posicion"]
def obtener_posicion_contrincantes(): return _percepcion()["posicion_contrincantes"]


def puedo_patear_pelota() -> bool:
    p = _percepcion()
    return (
        p["puede_patear_por_recuperacion"]
        and puede_patear(p["mi_posicion"], p["posicion_pelota"], p["mi_pacss"])
    )


# --- Constantes del equipo -------------------------------------------------
# Antes eran variables globales inyectadas en __globals__; ahora son primitivas
# que leen del ContextVar activo, igual que el resto. Así la ejecución es
# thread-safe: cada hilo ve sus propias constantes sin pisarse con otros.
def obtener_posicion_arco_propio(): return _constantes()["POSICION_ARCO_PROPIO"]
def obtener_posicion_arco_contrincante(): return _constantes()["POSICION_ARCO_CONTRINCANTE"]
def obtener_posicion_mediocampo(): return _constantes()["POSICION_MEDIOCAMPO"]


# --- Acción (sin ejecutar) ------------------------------------------------
def moverse_hacia(direccion, speed): _registrar("mover", direccion, speed)
def patear_pelota(fuerza, direccion):
    if not puedo_patear_pelota():
        return
    _registrar("patear", direccion, fuerza)


PRIMITIVAS = {
    f.__name__: f for f in (
        obtener_posicion_pelota, obtener_posicion_companeros, obtener_mi_posicion,
        obtener_posicion_contrincantes, puedo_patear_pelota,
        obtener_posicion_arco_propio, obtener_posicion_arco_contrincante,
        obtener_posicion_mediocampo,
        moverse_hacia, patear_pelota,
    )
}
PRIMITIVAS.update(abs=abs, min=min, max=max)
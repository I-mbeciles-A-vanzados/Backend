from Src.partido.modelos.estado_partido import EstadoPartido


partidos_activos: dict[int, EstadoPartido] = {}


def registrar(partido_id: int, estado: EstadoPartido) -> None:
    """Registra el estado de un partido que está en ejecución."""
    partidos_activos[partido_id] = estado


def obtener(partido_id: int) -> EstadoPartido | None:
    """Devuelve el EstadoPartido activo de un partido, o None si no está en ejecución."""
    return partidos_activos.get(partido_id)


def eliminar(partido_id: int) -> None:
    """Elimina el estado de un partido del registro de activos."""
    partidos_activos.pop(partido_id, None)


def esta_activo(partido_id: int) -> bool:
    """Indica si hay un partido en ejecución con el identificador dado."""
    return partido_id in partidos_activos

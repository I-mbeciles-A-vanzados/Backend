from __future__ import annotations

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from Src.partido.direccion.director_del_partido import DirectorDelPartido


partidos_activos: dict[int, "DirectorDelPartido"] = {}


def registrar(partido_id: int, director: "DirectorDelPartido") -> None:
    """Registra el director de un partido que está en ejecución."""
    partidos_activos[partido_id] = director


def obtener(partido_id: int) -> "DirectorDelPartido | None":
    """Devuelve el DirectorDelPartido activo de un partido, o None si no está en ejecución."""
    return partidos_activos.get(partido_id)


def eliminar(partido_id: int) -> None:
    """Elimina el director de un partido del registro de activos."""
    partidos_activos.pop(partido_id, None)


def esta_activo(partido_id: int) -> bool:
    """Indica si hay un partido en ejecución con el identificador dado."""
    return partido_id in partidos_activos

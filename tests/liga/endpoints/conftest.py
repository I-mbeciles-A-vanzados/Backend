# tests/liga/endpoints/conftest.py
"""
Configuración compartida y fixtures para los tests de endpoints de Ligas.

Incluye:
- `limpiar_datos`: Limpieza automática de tablas antes y después de cada test.
- `cliente`: TestClient de FastAPI listo para hacer peticiones HTTP.
- `headers_con_token`: Generador de headers JWT de autenticación.
- `preparar_club_con_seleccion`: Carga rápida de un usuario con su club y 6 jugadores.
- `datos_liga`: Diccionario base para crear una liga válida con titulares y suplentes.
"""

import pytest
from fastapi.testclient import TestClient

from Src.app import app
from Src.config.bd import SessionLocal
from Src.config.security import crear_token_de_acceso
from Src.models.club import Club
from Src.models.comportamiento import Comportamiento
from Src.models.jugador import Jugador
from Src.models.ligas import (
    ClubesEnLiga,
    EstadisticasClub,
    Liga,
    SeleccionLiga,
)
from Src.models.usuario import Usuario
from Src.models.partido import Partido, SeleccionPartido

@pytest.fixture(autouse=True)
def limpiar_datos():
    """
    Se ejecuta automáticamente en CADA test (autouse=True).
    Limpia la base de datos antes de empezar y después de terminar,
    evitando que registros de un test interfieran con los siguientes.
    (Preserva el usuario del sistema id=0 y comportamientos por defecto).
    """
    db = SessionLocal()
    try:
        db.query(SeleccionPartido).delete()
        db.query(Partido).delete()
        db.query(EstadisticasClub).delete()
        db.query(SeleccionLiga).delete()
        db.query(ClubesEnLiga).delete()
        db.query(Liga).delete()
        db.query(Jugador).delete()
        db.query(Comportamiento).filter(Comportamiento.id_usuario != 0).delete()
        db.query(Club).delete()
        db.query(Usuario).filter(Usuario.id != 0).delete()
        db.commit()
    finally:
        db.close()

    yield  # Aquí corre el test

    # Teardown posterior al test
    db = SessionLocal()
    try:
        db.query(SeleccionPartido).delete()
        db.query(Partido).delete()
        db.query(EstadisticasClub).delete()
        db.query(SeleccionLiga).delete()
        db.query(ClubesEnLiga).delete()
        db.query(Liga).delete()
        db.query(Jugador).delete()
        db.query(Comportamiento).filter(Comportamiento.id_usuario != 0).delete()
        db.query(Club).delete()
        db.query(Usuario).filter(Usuario.id != 0).delete()
        db.commit()
    finally:
        db.close()


@pytest.fixture
def cliente():
    """Retorna un cliente HTTP simulado para enviar peticiones a FastAPI."""
    return TestClient(app)


def headers_con_token(usuario_id):
    """Genera el header 'Authorization: Bearer <token>' firmado para el usuario dado."""
    token = crear_token_de_acceso(
        usuario_id,
        f"usuario{usuario_id}@prueba.com",
    )
    return {"Authorization": f"Bearer {token}"}


def preparar_club_con_seleccion(usuario_id=1):
    """
    Inserta en la BD:
    1. Un Usuario con el id indicado.
    2. Un Club vinculado a ese usuario.
    3. 6 Jugadores asignados a ese Club.
    4. Consulta el comportamiento por defecto del sistema (id_usuario=0).

    Retorna: (club.id, [lista_ids_jugadores], comportamiento.id)
    """
    db = SessionLocal()
    try:
        db.add(
            Usuario(
                id=usuario_id,
                nombre=f"Usuario {usuario_id}",
                email=f"usuario{usuario_id}@prueba.com",
                hash_contrasena="hash",
            )
        )
        club = Club(
            nombre_club=f"Club {usuario_id}",
            avatar="club.png",
            id_usuario=usuario_id,
        )
        db.add(club)
        db.flush()

        jugadores = [
            Jugador(
                nombre_jugador=f"Jugador {dorsal}",
                dorsal=dorsal,
                power=60,
                agility=60,
                control=60,
                speed=60,
                strength=60,
                id_club=club.id,
            )
            for dorsal in range(1, 7)
        ]
        db.add_all(jugadores)
        db.commit()
        db.refresh(club)

        # Buscamos un comportamiento táctico del sistema para los titulares
        comportamiento = db.query(Comportamiento).filter(
            Comportamiento.id_usuario == 0
        ).first()

        return club.id, [jugador.id for jugador in jugadores], comportamiento.id
    finally:
        db.close()


def datos_liga(club_id, ids_jugadores, comportamiento_id):
    """
    Crea el diccionario con el formato válido para POST /Ligas:
    - 3 titulares con comportamiento asignado.
    - 3 suplentes sin comportamiento.
    """
    return {
        "nombre_liga": "Liga Apertura",
        "duracion_partido": 90,
        "min_equipos": 3,
        "max_equipos": 8,
        "privada": False,
        "club_id": club_id,
        "seleccion": {
            "titulares": [
                {
                    "id_jugador": jugador_id,
                    "id_comportamiento": comportamiento_id,
                }
                for jugador_id in ids_jugadores[:3]
            ],
            "suplentes": [
                {"id_jugador": jugador_id}
                for jugador_id in ids_jugadores[3:]
            ],
        },
    }


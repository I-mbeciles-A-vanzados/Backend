# tests/liga/services/test_unir_club_a_liga.py
"""
Pruebas unitarias para la función de servicio: `unir_club_a_liga`

Estrategia:
- Tests de Caja Negra Unitarios utilizando Mocks (sin tocar la base de datos real).
- Se simula la sesión de SQLAlchemy (`db = MagicMock()`) y los modelos con `SimpleNamespace`.
- Se comprueba cada regla de negocio de forma aislada:
    1. Camino feliz: inserción y persistencia correcta del club en la liga.
    2. Validación de propiedad: el club debe pertenecer al usuario autenticado.
    3. Validación de estado: la liga debe estar en estado 'ABIERTA'.
    4. Validación de cupo: la liga no debe haber alcanzado 'max_equipos'.
    5. Validación de duplicados: el club no puede inscribirse dos veces en la misma liga.
"""

from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest

from Src.models.ligas import ClubesEnLiga
from Src.services.liga_services import (
	ClubYaInscriptoError,
	DatosLigaInvalidosError,
	LigaNoDisponibleError,
	unir_club_a_liga,
)


def preparar_db_para_unir_club():
	"""
	Helper para construir el entorno simulado del 'Camino Feliz' (Happy Path).

	Configura un `MagicMock` de base de datos (`db`) para responder a las 4 operaciones
	que realiza `unir_club_a_liga`:
	1. `db.get(Liga, 1)` -> Devuelve la liga con id=1, estado 'ABIERTA' y max_equipos=8.
	2. `db.get(Club, 10)` -> Devuelve el club con id=10, perteneciente al usuario_id=1.
	3. `db.query(ClubesEnLiga).filter(...).count()` -> Devuelve 2 (hay cupo disponible).
	4. `db.query(ClubesEnLiga).filter(...).first()` -> Devuelve None (el club aún no está inscripto).

	Retorna:
	    (db, liga, club) para que los tests puedan modificar atributos específicos
	    al probar condiciones de error (ej: cambiar el estado o el dueño del club).
	"""
	db = MagicMock()

	# Entidades simuladas
	liga = SimpleNamespace(id=1, estado="ABIERTA", max_equipos=8)
	club = SimpleNamespace(id=10, id_usuario=1)

	# Simular db.get: responde la liga si le piden el id 1, o el club si piden el id 10
	db.get.side_effect = lambda modelo, id_obj: liga if id_obj == 1 else club

	# Mock específico para las consultas sobre la tabla ClubesEnLiga
	consulta_clubes_en_liga = MagicMock()
	# Por defecto: 2 clubes inscriptos actualmente
	consulta_clubes_en_liga.filter.return_value.count.return_value = 2
	# Por defecto: None (no hay inscripción previa de este club)
	consulta_clubes_en_liga.filter.return_value.first.return_value = None

	# Cuando en el código llamen a db.query(ClubesEnLiga), entregamos este mock inteligente
	db.query.side_effect = lambda modelo: (
		consulta_clubes_en_liga if modelo == ClubesEnLiga else MagicMock()
	)

	# Dejamos la referencia accesible como atributo de 'db' para facilitar que los tests
	# puedan alterar solo count() o first() sin reescribir toda la configuración.
	db.consulta_clubes_en_liga = consulta_clubes_en_liga

	return db, liga, club


def test_unir_club_a_liga_exitoso():
	"""
	Verifica el escenario de éxito:
	- Liga abierta, club perteneciente al usuario, hay cupo y no está inscripto.
	- Comprueba:
	    1. La función retorna el objeto 'club'.
	    2. Se llama a `db.add` exactamente 1 vez para crear el registro 'ClubesEnLiga'.
	    3. Se llama a `db.commit` exactamente 1 vez para guardar los cambios.
	    4. No se ejecuta `db.rollback`.
	"""
	# 1. Preparar: Base de datos con escenario válido
	db, liga, club = preparar_db_para_unir_club()

	# 2. Actuar: Intentar unir el club
	resultado = unir_club_a_liga(liga_id=1, club_id=10, usuario_id=1, db=db)

	# 3. Comprobar: Retorno correcto y efectos secundarios esperados
	assert resultado == club
	db.add.assert_called_once()
	db.commit.assert_called_once()
	db.rollback.assert_not_called()


def test_unir_club_a_liga_rechaza_club_de_otro_usuario():
	"""
	Verifica la regla de seguridad de pertenencia:
	- Un usuario no puede inscribir un club que le pertenece a otro usuario.
	- Simulamos: `club.id_usuario = 99`, pero el usuario que invoca es `usuario_id = 1`.
	- Comprueba:
	    1. Se lanza `DatosLigaInvalidosError` con el mensaje 'La liga o el club no existe'.
	    2. NO se agrega ningún registro (`db.add.assert_not_called`).
	    3. NO se persiste nada en base de datos (`db.commit.assert_not_called`).
	"""
	# 1. Preparar: Cambiamos el dueño del club a otro usuario (id=99)
	db, liga, club = preparar_db_para_unir_club()
	club.id_usuario = 99

	# 2. Actuar y Comprobar: El usuario 1 intenta inscribir el club ajeno
	with pytest.raises(DatosLigaInvalidosError, match="La liga o el club no existe"):
		unir_club_a_liga(liga_id=1, club_id=10, usuario_id=1, db=db)

	# 3. Garantizar que no hubo persistencia
	db.add.assert_not_called()
	db.commit.assert_not_called()


def test_unir_club_a_liga_rechaza_liga_no_abierta():
	"""
	Verifica la regla de estado de la liga:
	- No es posible unirse a ligas en estados como 'EN_CURSO' o 'FINALIZADA'.
	- Simulamos: `liga.estado = 'EN_CURSO'`.
	- Comprueba:
	    1. Se lanza `LigaNoDisponibleError` con el mensaje 'La liga no está abierta'.
	    2. No se realiza `db.add` ni `db.commit`.
	"""
	# 1. Preparar: Liga con estado no disponible
	db, liga, club = preparar_db_para_unir_club()
	liga.estado = "EN_CURSO"

	# 2. Actuar y Comprobar
	with pytest.raises(LigaNoDisponibleError, match="La liga no está abierta"):
		unir_club_a_liga(liga_id=1, club_id=10, usuario_id=1, db=db)

	# 3. Garantizar que no hubo persistencia
	db.add.assert_not_called()
	db.commit.assert_not_called()


def test_unir_club_a_liga_rechaza_liga_llena():
	"""
	Verifica el límite de clubes por liga:
	- Si la cantidad de clubes actuales alcanza o supera `liga.max_equipos`, se bloquea.
	- Simulamos: `liga.max_equipos = 8` y la consulta `count()` devuelve `8`.
	- Comprueba:
	    1. Se lanza `LigaNoDisponibleError` con el mensaje 'La liga alcanzó el máximo de clubes'.
	    2. No se realiza `db.add` ni `db.commit`.
	"""
	# 1. Preparar: Simulamos que el conteo de clubes ya llegó al máximo permitido (8)
	db, liga, club = preparar_db_para_unir_club()
	db.consulta_clubes_en_liga.filter.return_value.count.return_value = 8

	# 2. Actuar y Comprobar
	with pytest.raises(LigaNoDisponibleError, match="La liga alcanzó el máximo de clubes"):
		unir_club_a_liga(liga_id=1, club_id=10, usuario_id=1, db=db)

	# 3. Garantizar que no hubo persistencia
	db.add.assert_not_called()
	db.commit.assert_not_called()


def test_unir_club_a_liga_rechaza_club_ya_inscripto():
	"""
	Verifica que no se permitan inscripciones duplicadas:
	- Si la consulta `first()` encuentra un registro existente en `ClubesEnLiga`, se rechaza.
	- Simulamos: `first()` devuelve un registro (id=50) en lugar de None.
	- Comprueba:
	    1. Se lanza `ClubYaInscriptoError` con el mensaje 'El club ya pertenece a la liga'.
	    2. No se realiza `db.add` ni `db.commit`.
	"""
	# 1. Preparar: Simulamos que el club ya existe en esa liga
	db, liga, club = preparar_db_para_unir_club()
	db.consulta_clubes_en_liga.filter.return_value.first.return_value = SimpleNamespace(id=50)

	# 2. Actuar y Comprobar
	with pytest.raises(ClubYaInscriptoError, match="El club ya pertenece a la liga"):
		unir_club_a_liga(liga_id=1, club_id=10, usuario_id=1, db=db)

	# 3. Garantizar que no hubo persistencia
	db.add.assert_not_called()
	db.commit.assert_not_called()



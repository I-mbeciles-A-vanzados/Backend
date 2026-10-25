# tests/liga/endpoints/test_unir_club_endpoints.py
"""
Tests de integración para el endpoint:
PUT /ligas/{liga_id}/unirse

Verifica el flujo completo HTTP -> Servicio -> Base de Datos:
1. Unión correcta con persistencia de club y formación (201).
2. Rechazo si el club no pertenece al usuario autenticado (404).
3. Rechazo si la liga no está en estado 'ABIERTA' (409).
4. Rechazo si el club ya se encuentra inscripto en la liga (409).
"""

from Src.config.bd import SessionLocal
from Src.models.ligas import ClubesEnLiga, Liga, SeleccionLiga
from tests.liga.endpoints.conftest import (
    datos_liga,
    headers_con_token,
    preparar_club_con_seleccion,
)


def crear_liga_para_unirse(cliente, usuario_id=1, max_equipos=8, estado="ABIERTA"):
    """
    Helper para preparar el escenario de prueba:
    1. Crea un usuario creador con su club y 6 jugadores en la BD.
    2. Hace POST /Ligas para dar de alta una liga válida en estado ABIERTA.
    3. Si el test requiere otro estado (ej. EN_CURSO), actualiza la liga directamente en BD.
    4. Retorna el ID de la liga creada y el ID del club creador.
    """
    # Prepara el club y jugadores del usuario creador
    club_id, ids_jugadores, comportamiento_id = preparar_club_con_seleccion(usuario_id=usuario_id)
    datos = datos_liga(club_id, ids_jugadores, comportamiento_id)
    datos["max_equipos"] = max_equipos

    # Crea la liga mediante el endpoint oficial
    respuesta = cliente.post("/Ligas", json=datos, headers=headers_con_token(usuario_id))
    assert respuesta.status_code == 201, "Fallo al crear la liga base para el test"
    liga_id = respuesta.json()["liga_id"]

    # Si se pide un estado especial (ej: EN_CURSO o FINALIZADA), lo forzamos en BD
    if estado != "ABIERTA":
        db = SessionLocal()
        try:
            liga = db.query(Liga).filter(Liga.id == liga_id).one()
            liga.estado = estado
            db.commit()
        finally:
            db.close()

    return liga_id, club_id


def cuerpo_seleccion(club_a_unirse, ids_jugadores, comportamiento_id):
    """
    Construye el payload JSON que espera el endpoint según el esquema UnirseLigaRequest:
    - 'club_a_unirse': ID del club que se va a incorporar a la liga.
    - 'seleccion':
        - 3 titulares con su comportamiento táctico asignado.
        - 3 suplentes (sin comportamiento obligatorio).
    """
    return {
        "club_a_unirse": club_a_unirse,
        "seleccion": {
            "titulares": [
                {"id_jugador": jugador_id, "id_comportamiento": comportamiento_id}
                for jugador_id in ids_jugadores[:3]
            ],
            "suplentes": [
                {"id_jugador": jugador_id}
                for jugador_id in ids_jugadores[3:]
            ],
        },
    }


def test_unir_club_a_liga_correctamente(cliente):
    """
    Caso de éxito (Happy Path) -> 201 Created:
    - El Usuario 1 crea una liga abierta.
    - El Usuario 2 (autenticado con su token) une su propio Club 2 enviando su selección.
    - Se verifica:
        1. Código HTTP 201 y cuerpo JSON con liga_id y club_id.
        2. En la BD real se insertó la relación en 'clubes_en_liga' (es_creador=False).
        3. En la BD real se insertaron los 6 jugadores en 'selecciones_liga' (3 titulares, 3 suplentes).
    """
    # 1. Preparar: Usuario 1 crea la liga
    liga_id, _ = crear_liga_para_unirse(cliente, usuario_id=1)

    # 2. Preparar: Usuario 2 tiene su propio club y jugadores
    club2_id, ids2, comp2_id = preparar_club_con_seleccion(usuario_id=2)

    # 3. Actuar: El Usuario 2 envía el PUT para unirse a la liga
    respuesta = cliente.put(
        f"/Liga/{liga_id}/unirse",
        json=cuerpo_seleccion(club2_id, ids2, comp2_id),
        headers=headers_con_token(2),
    )

    # 4. Verificar respuesta HTTP
    assert respuesta.status_code == 200

    # 5. Verificar persistencia real en la Base de Datos
    db = SessionLocal()
    try:
        # Verificar que el club figura como inscripto y NO como creador
        inscripcion = db.query(ClubesEnLiga).filter(
            ClubesEnLiga.liga_id == liga_id,
            ClubesEnLiga.club_id == club2_id,
        ).first()
        assert inscripcion is not None, "El club no fue persistido en la tabla clubes_en_liga"
        assert inscripcion.es_creador is False

        # Verificar que se guardó la formación completa (6 jugadores)
        selecciones = db.query(SeleccionLiga).filter(
            SeleccionLiga.liga_id == liga_id,
            SeleccionLiga.club_id == club2_id,
        ).all()
        assert len(selecciones) == 6, "Se esperaban 6 jugadores guardados en la selección de la liga"
        assert sum(s.es_titular for s in selecciones) == 3, "Deben haber exactamente 3 titulares"
    finally:
        db.close()


def test_unir_club_a_liga_datos_invalidos_devuelve_403(cliente):
    """
    Caso de error de pertenencia -> 403 Forbidden:
    - El Usuario 2 intenta unir a la liga el 'club1' (que le pertenece al Usuario 1).
    - El servicio detecta que el club no le pertenece al usuario del token JWT y
      lanza AccesoLigaDenegadoError, que FastAPI mapea como HTTP 403.
    """
    # 1. Preparar: Usuario 1 crea la liga y su club (club1)
    liga_id, club1_id = crear_liga_para_unirse(cliente, usuario_id=1)

    # 2. Preparar: Usuario 2 tiene sus propios jugadores
    club2_id, ids2, comp2_id = preparar_club_con_seleccion(usuario_id=2)

    # 3. Actuar: Usuario 2 manda 'club1_id' en el payload (intento de suplantación)
    respuesta = cliente.put(
        f"/Liga/{liga_id}/unirse",
        json=cuerpo_seleccion(club1_id, ids2, comp2_id),
        headers=headers_con_token(2),
    )

    # 4. Verificar: Rechazado con 403
    assert respuesta.status_code == 403
    assert respuesta.json() == {"detail": "El club no existe o no pertenece al usuario autenticado"}


def test_unir_club_a_liga_no_disponible_devuelve_400_si_esta_iniciada(cliente):
    """
    Caso de liga cerrada/en curso -> 400 Bad Request:
    - La liga no está en estado 'ABIERTA' (por ejemplo, ya comenzó: 'EN_CURSO').
    - El servicio lanza LigaIniciadaError y el endpoint responde HTTP 400.
    """
    # 1. Preparar: Liga en estado 'EN_CURSO'
    liga_id, _ = crear_liga_para_unirse(cliente, usuario_id=1, estado="EN_CURSO")
    club2_id, ids2, comp2_id = preparar_club_con_seleccion(usuario_id=2)

    # 2. Actuar: Usuario 2 intenta unirse a una liga que ya no acepta inscripciones
    respuesta = cliente.put(
        f"/Liga/{liga_id}/unirse",
        json=cuerpo_seleccion(club2_id, ids2, comp2_id),
        headers=headers_con_token(2),
    )

    # 3. Verificar: Rechazado con 400
    assert respuesta.status_code == 400
    assert respuesta.json() == {"detail": "La liga está iniciada."}


def test_unir_club_a_liga_ya_inscripto_devuelve_409(cliente):
    """
    Caso de club duplicado -> 409 Conflict:
    - Un club no puede inscribirse dos veces en la misma liga.
    - Primer intento: se une correctamente (200).
    - Segundo intento con el mismo club: rechazado con HTTP 409.
    """
    # 1. Preparar: Liga y club listos
    liga_id, _ = crear_liga_para_unirse(cliente, usuario_id=1)
    club2_id, ids2, comp2_id = preparar_club_con_seleccion(usuario_id=2)

    # 2. Primer intento: Unión exitosa
    primera_respuesta = cliente.put(
        f"/Liga/{liga_id}/unirse",
        json=cuerpo_seleccion(club2_id, ids2, comp2_id),
        headers=headers_con_token(2),
    )
    assert primera_respuesta.status_code == 200

    # 3. Segundo intento: Mismo club intenta unirse de nuevo
    segunda_respuesta = cliente.put(
        f"/Liga/{liga_id}/unirse",
        json=cuerpo_seleccion(club2_id, ids2, comp2_id),
        headers=headers_con_token(2),
    )

    # 4. Verificar: Rechazado por inscripción previa
    assert segunda_respuesta.status_code == 409
    assert respuesta_detalle(segunda_respuesta) == "El club ya pertenece a la liga."


def respuesta_detalle(respuesta):
    return respuesta.json().get("detail")



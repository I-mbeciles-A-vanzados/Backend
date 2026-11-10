import pytest
from fastapi.testclient import TestClient
from sqlalchemy import event
from unittest.mock import AsyncMock, patch

from Src.app import app
from Src.config.bd import SessionLocal, engine
from Src.config.security import crear_token_de_acceso
from Src.models.club import Club
from Src.models.comportamiento import Comportamiento
from Src.models.jugador import Jugador
from Src.models.ligas import (
    ClubesEnLiga,
    EstadoLiga,
    Liga,
    SeleccionLiga,
)
from Src.models.usuario import Usuario


@pytest.fixture(autouse=True)
def limpiar_datos():
    db = SessionLocal()
    try:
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

    yield

    db = SessionLocal()
    try:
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
    return TestClient(app)


def headers_con_token(usuario_id: int = 1):
    token = crear_token_de_acceso(
        usuario_id,
        f"usuario{usuario_id}@prueba.com",
    )
    return {"Authorization": f"Bearer {token}"}


def preparar_club_con_seleccion(usuario_id=1):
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

        comportamiento = db.query(Comportamiento).filter(
            Comportamiento.id_usuario == 0
        ).first()

        return club.id, [jugador.id for jugador in jugadores], comportamiento.id
    finally:
        db.close()


def datos_liga(club_id, ids_jugadores, comportamiento_id):
    return {
        "nombre_liga": "Liga Apertura",
        "duracion_partido": 5,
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


def datos_union(club_id, ids_jugadores, comportamiento_id, contrasena=None):
    return {
        "club_id": club_id,
        "contrasena": contrasena,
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


def crear_liga(cliente, club_id, ids_jugadores, comportamiento_id, usuario_id=1):
    respuesta = cliente.post(
        "/Ligas",
        json=datos_liga(club_id, ids_jugadores, comportamiento_id),
        headers=headers_con_token(usuario_id),
    )
    assert respuesta.status_code == 201
    return respuesta.json()["liga_id"]


def preparar_liga_para_abandono(cliente, agregar_club_secundario=True):
    # usuario 1 crea la liga
    club_creador_id, ids_jugadores, comportamiento_id = (
        preparar_club_con_seleccion(1)
    )

    # El usuario 2 tendrá otro club que podrá abandonar la liga
    club_secundario_id, _, _ = preparar_club_con_seleccion(2)

    respuesta = cliente.post(
        "/Ligas",
        json=datos_liga(
            club_creador_id,
            ids_jugadores,
            comportamiento_id,
        ),
        headers=headers_con_token(1),
    )

    assert respuesta.status_code == 201
    liga_id = respuesta.json()["liga_id"]

    db = SessionLocal()
    try:
        if agregar_club_secundario:
            db.add(
                ClubesEnLiga(
                    liga_id=liga_id,
                    club_id=club_secundario_id,
                )
            )
            db.commit()
    finally:
        db.close()

    return liga_id, club_creador_id, club_secundario_id


# ---------------------------------------------------------------------------
# Tests de creación de liga
# ---------------------------------------------------------------------------

def test_crear_liga_devuelve_201_y_persiste_la_seleccion(cliente):
    club_id, ids_jugadores, comportamiento_id = preparar_club_con_seleccion()

    respuesta = cliente.post(
        "/Ligas",
        json=datos_liga(club_id, ids_jugadores, comportamiento_id),
        headers=headers_con_token(1),
    )

    assert respuesta.status_code == 201
    cuerpo = respuesta.json()
    assert cuerpo["nombre_liga"] == "Liga Apertura"
    assert cuerpo["estado"] == "ABIERTA"
    assert isinstance(cuerpo["liga_id"], int)

    db = SessionLocal()
    try:
        liga = db.query(Liga).filter(Liga.id == cuerpo["liga_id"]).one()
        assert liga.creador_club_id == club_id
        assert db.query(ClubesEnLiga).filter(
            ClubesEnLiga.liga_id == liga.id
        ).count() == 1
        selecciones = db.query(SeleccionLiga).filter(
            SeleccionLiga.liga_id == liga.id
        ).all()
        assert len(selecciones) == 6
        assert sum(seleccion.es_titular for seleccion in selecciones) == 3
        assert {
            seleccion.id_comportamiento
            for seleccion in selecciones
            if seleccion.es_titular
        } == {comportamiento_id}
    finally:
        db.close()


def test_crear_liga_devuelve_400_si_los_datos_de_negocio_son_invalidos(cliente):
    club_id, ids_jugadores, comportamiento_id = preparar_club_con_seleccion()
    datos = datos_liga(club_id, ids_jugadores, comportamiento_id)
    datos["min_equipos"] = 2

    respuesta = cliente.post(
        "/Ligas",
        json=datos,
        headers=headers_con_token(1),
    )

    assert respuesta.status_code == 400
    assert respuesta.json() == {"detail": "datos inválidos"}


def test_crear_liga_devuelve_409_si_el_nombre_ya_existe(cliente):
    club_id, ids_jugadores, comportamiento_id = preparar_club_con_seleccion()
    datos = datos_liga(club_id, ids_jugadores, comportamiento_id)

    primera_respuesta = cliente.post(
        "/Ligas",
        json=datos,
        headers=headers_con_token(1),
    )
    segunda_respuesta = cliente.post(
        "/Ligas",
        json=datos,
        headers=headers_con_token(1),
    )

    assert primera_respuesta.status_code == 201
    assert segunda_respuesta.status_code == 409
    assert segunda_respuesta.json() == {
        "detail": "El nombre de la liga ya existe"
    }


def test_crear_liga_devuelve_400_si_el_club_no_pertenece_al_usuario(cliente):
    club_id, ids_jugadores, comportamiento_id = preparar_club_con_seleccion(2)

    respuesta = cliente.post(
        "/Ligas",
        json=datos_liga(club_id, ids_jugadores, comportamiento_id),
        headers=headers_con_token(1),
    )

    assert respuesta.status_code == 400
    assert respuesta.json() == {"detail": "datos inválidos"}


def test_crear_liga_sin_token_devuelve_401(cliente):
    respuesta = cliente.post("/Ligas", json={})

    assert respuesta.status_code == 401


def test_crear_liga_con_token_invalido_devuelve_401(cliente):
    respuesta = cliente.post(
        "/Ligas",
        json={},
        headers={"Authorization": "Bearer token-invalido"},
    )

    assert respuesta.status_code == 401
    assert respuesta.json() == {"detail": "Token inválido"}


def test_crear_liga_sin_seleccion_devuelve_422(cliente):
    club_id, _, _ = preparar_club_con_seleccion()

    respuesta = cliente.post(
        "/Ligas",
        json={
            "nombre_liga": "Liga Apertura",
            "duracion_partido": 5,
            "min_equipos": 3,
            "max_equipos": 8,
            "club_id": club_id,
        },
        headers=headers_con_token(1),
    )

    assert respuesta.status_code == 422
    assert respuesta.json()["detail"][0]["loc"] == ["body", "seleccion"]


def test_crear_liga_emite_evento_nueva_liga(cliente):
    club_id, ids_jugadores, comportamiento_id = preparar_club_con_seleccion()

    datos = datos_liga(club_id, ids_jugadores, comportamiento_id)

    with patch(
        "Src.ws.websocket_manager.websocket_manager.broadcast",
        new_callable=AsyncMock,
    ) as broadcast_mock:

        respuesta = cliente.post(
            "/Ligas",
            json=datos,
            headers=headers_con_token(1),
        )

    assert respuesta.status_code == 201

    liga_id = respuesta.json()["liga_id"]

    mensaje_esperado = {
        "event": "nueva_liga",
        "liga_id": liga_id,
        "nombre_liga": "Liga Apertura",
        "min_clubes": 3,
        "max_clubes": 8,
        "es_privada": False,
    }

    broadcast_mock.assert_awaited_once_with(mensaje_esperado)


def test_crear_liga_no_emite_evento_si_el_nombre_ya_existe(cliente):
    club_id, ids_jugadores, comportamiento_id = preparar_club_con_seleccion()

    datos = datos_liga(club_id, ids_jugadores, comportamiento_id)

    primera_respuesta = cliente.post(
        "/Ligas",
        json=datos,
        headers=headers_con_token(1),
    )

    assert primera_respuesta.status_code == 201

    with patch(
        "Src.ws.websocket_manager.websocket_manager.broadcast",
        new_callable=AsyncMock,
    ) as broadcast_mock:

        segunda_respuesta = cliente.post(
            "/Ligas",
            json=datos,
            headers=headers_con_token(1),
        )

    assert segunda_respuesta.status_code == 409
    broadcast_mock.assert_not_awaited()


# ---------------------------------------------------------------------------
# Tests de unirse a liga
# ---------------------------------------------------------------------------

def test_unirse_liga_devuelve_200_y_persiste_la_seleccion(cliente):
    club_creador, ids_creador, comportamiento_id = preparar_club_con_seleccion(1)
    club_invitado, ids_jugadores, _ = preparar_club_con_seleccion(2)
    liga_id = crear_liga(
        cliente,
        club_creador,
        ids_creador,
        comportamiento_id
    )

    respuesta = cliente.put(
        f"/Liga/{liga_id}/unirse",
        json=datos_union(club_invitado, ids_jugadores, comportamiento_id),
        headers=headers_con_token(2)
    )

    assert respuesta.status_code == 200

    db = SessionLocal()
    try:
        assert db.query(ClubesEnLiga).filter(
            ClubesEnLiga.liga_id == liga_id,
            ClubesEnLiga.club_id == club_invitado
        ).count() == 1
        selecciones = db.query(SeleccionLiga).filter(
            SeleccionLiga.liga_id == liga_id,
            SeleccionLiga.club_id == club_invitado
        ).all()
        assert len(selecciones) == 6
        assert sum(seleccion.es_titular for seleccion in selecciones) == 3
    finally:
        db.close()


def test_unirse_liga_devuelve_404_si_la_liga_no_existe(cliente):
    club_id, ids_jugadores, comportamiento_id = preparar_club_con_seleccion()

    respuesta = cliente.put(
        "/Liga/999/unirse",
        json=datos_union(club_id, ids_jugadores, comportamiento_id),
        headers=headers_con_token(1)
    )

    assert respuesta.status_code == 404
    assert respuesta.json() == {"detail": "La liga no existe."}


def test_unirse_liga_devuelve_403_si_el_club_no_pertenece_al_usuario(
    cliente,
):
    club_creador, ids_creador, comportamiento_id = preparar_club_con_seleccion(1)
    club_invitado, ids_invitado, _ = preparar_club_con_seleccion(2)
    liga_id = crear_liga(
        cliente,
        club_creador,
        ids_creador,
        comportamiento_id
    )

    respuesta = cliente.put(
        f"/Liga/{liga_id}/unirse",
        json=datos_union(club_invitado, ids_invitado, comportamiento_id),
        headers=headers_con_token(1)
    )

    assert respuesta.status_code == 403
    assert respuesta.json() == {
        "detail": "El club no existe o no pertenece al usuario autenticado"
    }


def test_unirse_liga_devuelve_401_si_la_contrasena_es_incorrecta(cliente):
    club_creador, ids_creador, comportamiento_id = preparar_club_con_seleccion(1)
    club_invitado, ids_invitado, _ = preparar_club_con_seleccion(2)
    datos = datos_liga(club_creador, ids_creador, comportamiento_id)
    datos["privada"] = True
    datos["contrasena"] = "secreta"
    respuesta_creacion = cliente.post(
        "/Ligas",
        json=datos,
        headers=headers_con_token(1)
    )
    assert respuesta_creacion.status_code == 201

    respuesta = cliente.put(
        f"/Liga/{respuesta_creacion.json()['liga_id']}/unirse",
        json=datos_union(
            club_invitado,
            ids_invitado,
            comportamiento_id,
            contrasena="incorrecta"
        ),
        headers=headers_con_token(2),
    )

    assert respuesta.status_code == 401
    assert respuesta.json() == {"detail": "Contraseña de liga incorrecta."}


def test_unirse_liga_devuelve_409_si_la_liga_esta_iniciada(cliente):
    club_creador, ids_creador, comportamiento_id = preparar_club_con_seleccion(1)
    club_invitado, ids_invitado, _ = preparar_club_con_seleccion(2)
    liga_id = crear_liga(
        cliente,
        club_creador,
        ids_creador,
        comportamiento_id
    )

    db = SessionLocal()
    try:
        db.get(Liga, liga_id).estado = "EN_CURSO"
        db.commit()
    finally:
        db.close()

    respuesta = cliente.put(
        f"/Liga/{liga_id}/unirse",
        json=datos_union(club_invitado, ids_invitado, comportamiento_id),
        headers=headers_con_token(2),
    )

    assert respuesta.status_code == 400
    assert respuesta.json() == {"detail": "La liga está iniciada."}


def test_unirse_liga_devuelve_409_si_el_club_ya_esta_inscrito(cliente):
    club_id, ids_jugadores, comportamiento_id = preparar_club_con_seleccion()
    liga_id = crear_liga(
        cliente,
        club_id,
        ids_jugadores,
        comportamiento_id,
    )

    respuesta = cliente.put(
        f"/Liga/{liga_id}/unirse",
        json=datos_union(club_id, ids_jugadores, comportamiento_id),
        headers=headers_con_token(1),
    )

    assert respuesta.status_code == 409
    assert respuesta.json() == {"detail": "El club ya pertenece a la liga."}


def test_unirse_liga_devuelve_409_si_la_liga_esta_llena(cliente):
    club_creador, ids_creador, comportamiento_id = preparar_club_con_seleccion(1)
    club_invitado, ids_invitado, _ = preparar_club_con_seleccion(2)
    liga_id = crear_liga(
        cliente,
        club_creador,
        ids_creador,
        comportamiento_id
    )

    db = SessionLocal()
    try:
        db.get(Liga, liga_id).max_equipos = 1
        db.commit()
    finally:
        db.close()

    respuesta = cliente.put(
        f"/Liga/{liga_id}/unirse",
        json=datos_union(club_invitado, ids_invitado, comportamiento_id),
        headers=headers_con_token(2)
    )

    assert respuesta.status_code == 409
    assert respuesta.json() == {"detail": "La liga está llena."}


def test_unirse_liga_marca_la_liga_como_llena_al_completar_el_cupo(cliente):
    club_creador, ids_creador, comportamiento_id = preparar_club_con_seleccion(1)
    club_2, ids_2, _ = preparar_club_con_seleccion(2)
    club_3, ids_3, _ = preparar_club_con_seleccion(3)
    club_4, ids_4, _ = preparar_club_con_seleccion(4)

    datos = datos_liga(club_creador, ids_creador, comportamiento_id)
    datos["max_equipos"] = 3
    respuesta = cliente.post(
        "/Ligas",
        json=datos,
        headers=headers_con_token(1),
    )
    assert respuesta.status_code == 201
    liga_id = respuesta.json()["liga_id"]

    for club_id, ids_jugadores, usuario_id in (
        (club_2, ids_2, 2),
        (club_3, ids_3, 3),
    ):
        respuesta = cliente.put(
            f"/Liga/{liga_id}/unirse",
            json=datos_union(club_id, ids_jugadores, comportamiento_id),
            headers=headers_con_token(usuario_id),
        )
        assert respuesta.status_code == 200

    db = SessionLocal()
    try:
        assert db.get(Liga, liga_id).estado == "LLENA"
    finally:
        db.close()

    respuesta = cliente.put(
        f"/Liga/{liga_id}/unirse",
        json=datos_union(club_4, ids_4, comportamiento_id),
        headers=headers_con_token(4),
    )

    assert respuesta.status_code == 409
    assert respuesta.json() == {"detail": "La liga está llena."}


def test_unirse_liga_devuelve_422_si_la_seleccion_es_invalida(cliente):
    club_creador, ids_creador, comportamiento_id = preparar_club_con_seleccion(1)
    club_invitado, ids_invitado, _ = preparar_club_con_seleccion(2)
    liga_id = crear_liga(
        cliente,
        club_creador,
        ids_creador,
        comportamiento_id
    )
    datos = datos_union(club_invitado, ids_invitado, comportamiento_id)
    datos["seleccion"]["suplentes"][0]["id_jugador"] = ids_invitado[0]

    respuesta = cliente.put(
        f"/Liga/{liga_id}/unirse",
        json=datos,
        headers=headers_con_token(2)
    )

    assert respuesta.status_code == 422
    assert respuesta.json() == {
        "detail": "La selección no puede tener jugadores repetidos"
    }


# ---------------------------------------------------------------------------
# Tests de listado de ligas
# ---------------------------------------------------------------------------

def test_get_ligas_devuelve_lista_vacia_si_no_hay_ligas(cliente):
    club_id, _, _ = preparar_club_con_seleccion()
    respuesta = cliente.get(
        f"/club/{club_id}/ligas", headers=headers_con_token()
    )

    assert respuesta.status_code == 200
    assert respuesta.json() == []


def test_get_ligas_requiere_club_id_entero_en_la_ruta(cliente):
    respuesta = cliente.get("/club/invalido/ligas", headers=headers_con_token())

    assert respuesta.status_code == 422
    assert respuesta.json()["detail"][0]["loc"] == ["path", "club_id"]


def test_get_ligas_por_club_reemplaza_la_ruta_anterior(cliente):
    respuesta = cliente.get(
        "/ligas", params={"club_id": 1}, headers=headers_con_token()
    )

    assert respuesta.status_code == 404


@pytest.mark.parametrize("club_existe", [False, True])
def test_get_ligas_rechaza_club_inexistente_o_ajeno(cliente, club_existe):
    club_ajeno, _, _ = preparar_club_con_seleccion(2)
    preparar_club_con_seleccion(1)
    club_id = club_ajeno if club_existe else -1

    respuesta = cliente.get(
        f"/club/{club_id}/ligas", headers=headers_con_token()
    )

    assert respuesta.status_code == 403
    assert respuesta.json() == {
        "detail": "El club no existe o no pertenece al usuario autenticado"
    }


def test_get_ligas_devuelve_ligas_existentes(cliente):
    club_id, ids_jugadores, comportamiento_id = preparar_club_con_seleccion()
    cliente.post(
        "/Ligas",
        json=datos_liga(club_id, ids_jugadores, comportamiento_id),
        headers=headers_con_token(1),
    )

    respuesta = cliente.get(
        f"/club/{club_id}/ligas", headers=headers_con_token()
    )

    assert respuesta.status_code == 200
    ligas = respuesta.json()
    assert len(ligas) == 1
    assert ligas[0]["nombre_liga"] == "Liga Apertura"
    assert ligas[0]["duracion_partido"] == 5
    assert ligas[0]["min_equipos"] == 3
    assert ligas[0]["max_equipos"] == 8
    assert ligas[0]["es_privada"] is False
    assert ligas[0]["contrasena"] is None
    assert ligas[0]["creador_id"] == club_id
    assert ligas[0]["estado"] == "ABIERTA"
    assert ligas[0]["campeon_club_id"] is None
    assert ligas[0]["participa"] is True


@pytest.mark.parametrize("estado", list(EstadoLiga))
def test_get_ligas_devuelve_participacion_del_club_en_cualquier_estado(cliente, estado):
    club_id, ids_jugadores, comportamiento_id = preparar_club_con_seleccion()
    respuesta = cliente.post(
        "/Ligas",
        json=datos_liga(club_id, ids_jugadores, comportamiento_id),
        headers=headers_con_token(1),
    )
    assert respuesta.status_code == 201
    campeon_club_id = club_id if estado == EstadoLiga.FINALIZADA else None
    with SessionLocal() as db:
        liga = db.query(Liga).one()
        liga.estado = estado.value
        liga.campeon_club_id = campeon_club_id
        otro_club = Club(nombre_club="Otro club de la cuenta", id_usuario=1)
        db.add(otro_club)
        db.flush()
        otro_club_id = otro_club.id
        db.commit()

    for club_consultado, participa in [(club_id, True), (otro_club_id, False)]:
        respuesta = cliente.get(
            f"/club/{club_consultado}/ligas", headers=headers_con_token()
        )
        assert respuesta.status_code == 200
        liga_listada, = respuesta.json()
        assert liga_listada["campeon_club_id"] == campeon_club_id
        assert liga_listada["estado"] == estado.value
        assert liga_listada["participa"] is participa


def test_get_ligas_consulta_inscripciones_una_vez_para_todo_el_listado(cliente):
    club_id, ids_jugadores, comportamiento_id = preparar_club_con_seleccion()
    datos = datos_liga(club_id, ids_jugadores, comportamiento_id)
    for nombre in ("Liga Apertura", "Liga Clausura"):
        respuesta = cliente.post(
            "/Ligas", json={**datos, "nombre_liga": nombre}, headers=headers_con_token()
        )
        assert respuesta.status_code == 201

    consultas_inscripciones = []

    def registrar_consulta(conn, cursor, statement, parameters, context, executemany):
        if statement.lstrip().upper().startswith("SELECT") and "clubes_en_liga" in statement:
            consultas_inscripciones.append(statement)

    event.listen(engine, "before_cursor_execute", registrar_consulta)
    try:
        respuesta = cliente.get(
            f"/club/{club_id}/ligas", headers=headers_con_token()
        )
    finally:
        event.remove(engine, "before_cursor_execute", registrar_consulta)

    assert respuesta.status_code == 200
    assert [liga["participa"] for liga in respuesta.json()] == [True, True]
    assert len(consultas_inscripciones) == 1


@pytest.mark.parametrize("falla_aviso_al_club", [False, True])
def test_unirse_liga_emite_evento_websocket(cliente, falla_aviso_al_club, caplog):
    club_creador, ids_creador, comportamiento_id = (
        preparar_club_con_seleccion(1)
    )
    club_invitado, ids_invitados, _ = preparar_club_con_seleccion(2)

    liga_id = crear_liga(
        cliente,
        club_creador,
        ids_creador,
        comportamiento_id,
    )

    with patch(
        "Src.ws.websocket_manager.websocket_manager.broadcast_a_liga",
        new_callable=AsyncMock,
    ) as broadcast_mock, patch(
        "Src.ws.websocket_manager.websocket_manager.broadcast_a_club",
        new_callable=AsyncMock,
        side_effect=RuntimeError("Conexión cerrada") if falla_aviso_al_club else None,
    ) as aviso_al_club:
        respuesta = cliente.put(
            f"/Liga/{liga_id}/unirse",
            json=datos_union(
                club_invitado,
                ids_invitados,
                comportamiento_id,
            ),
            headers=headers_con_token(2),
        )

    assert respuesta.status_code == 200

    aviso_al_club.assert_awaited_once_with(
        club_invitado,
        {"event": "inscripcion_liga_actualizada", "liga_id": liga_id},
    )
    if falla_aviso_al_club:
        assert "No se pudo notificar al club" in caplog.text

    broadcast_mock.assert_awaited_once_with(
        liga_id,
        {
            "evento": "union",
            "nuevo_club_id": club_invitado,
            "nuevo_club_nombre": "Club 2",
            "avatar": "club.png",
        },
    )


def test_unirse_y_abandonar_actualizan_participacion_y_notifican_al_club(cliente):
    club_creador, ids_creador, comportamiento_id = preparar_club_con_seleccion(1)
    club_invitado, ids_invitado, _ = preparar_club_con_seleccion(2)
    liga_id = crear_liga(cliente, club_creador, ids_creador, comportamiento_id)
    headers = headers_con_token(2)
    evento = {"event": "inscripcion_liga_actualizada", "liga_id": liga_id}
    ruta_union = f"/Liga/{liga_id}/unirse"
    ruta_abandono = f"/ligas/{liga_id}/{club_invitado}"
    datos = datos_union(club_invitado, ids_invitado, comportamiento_id)

    def consultar_participacion():
        respuesta = cliente.get(
            f"/club/{club_invitado}/ligas", headers=headers
        )
        assert respuesta.status_code == 200
        liga, = respuesta.json()
        assert liga["liga_id"] == liga_id
        return liga["participa"]

    participacion_al_notificar = []

    async def registrar_inscripcion_guardada(club_id, mensaje):
        with SessionLocal() as db:
            inscripcion = db.query(ClubesEnLiga).filter_by(
                club_id=club_id, liga_id=mensaje["liga_id"]
            ).one_or_none()
        participacion_al_notificar.append(inscripcion is not None)

    with patch(
        "Src.ws.websocket_manager.websocket_manager.broadcast_a_club",
        new_callable=AsyncMock,
        side_effect=registrar_inscripcion_guardada,
    ) as aviso_al_club:
        assert consultar_participacion() is False
        assert cliente.delete(ruta_abandono, headers=headers).status_code == 400
        aviso_al_club.assert_not_awaited()

        assert cliente.put(ruta_union, json=datos, headers=headers).status_code == 200
        assert consultar_participacion() is True
        assert cliente.put(ruta_union, json=datos, headers=headers).status_code == 409
        aviso_al_club.assert_awaited_once_with(club_invitado, evento)
        aviso_al_club.reset_mock()

        assert cliente.delete(ruta_abandono, headers=headers).status_code == 200
        assert consultar_participacion() is False
        aviso_al_club.assert_awaited_once_with(club_invitado, evento)

    assert participacion_al_notificar == [True, False]

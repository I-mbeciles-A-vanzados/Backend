import pytest
from fastapi.testclient import TestClient

from Src.app import app
from Src.config.bd import SessionLocal
from Src.config.security import crear_token_de_acceso
from Src.models.club import Club
from Src.models.comportamiento import Comportamiento
from Src.models.jugador import Jugador
from Src.models.partido import Partido, SeleccionPartido


@pytest.fixture(autouse=True)
def limpiar_datos():
    db = SessionLocal()

    try:
        db.query(SeleccionPartido).delete()
        db.query(Partido).delete()
        db.query(Jugador).delete()
        db.query(Comportamiento).delete()
        db.query(Club).delete()
        db.commit()
    finally:
        db.close()

    yield

    db = SessionLocal()

    try:
        db.query(SeleccionPartido).delete()
        db.query(Partido).delete()
        db.query(Jugador).delete()
        db.query(Comportamiento).delete()
        db.query(Club).delete()
        db.commit()
    finally:
        db.close()


@pytest.fixture
def cliente():
    return TestClient(app)


def headers_con_token(usuario_id):
    token = crear_token_de_acceso(
        usuario_id,
        f"usuario{usuario_id}@prueba.com",
    )

    return {
        "Authorization": f"Bearer {token}",
    }


def crear_jugador(club_id, dorsal):
    return Jugador(
        nombre_jugador=f"Jugador {dorsal}",
        dorsal=dorsal,
        power=60,
        agility=60,
        control=60,
        speed=60,
        strength=60,
        id_club=club_id,
    )


def preparar_amistoso_valido():
    db = SessionLocal()

    try:
        club_creador = Club(
            nombre_club="Club creador",
            avatar="creador.png",
            id_usuario=1,
        )
        club_invitado = Club(
            nombre_club="Club invitado",
            avatar="invitado.png",
            id_usuario=2,
        )

        db.add_all([club_creador, club_invitado])
        db.commit()
        db.refresh(club_creador)
        db.refresh(club_invitado)

        db.add_all([
            crear_jugador(club_creador.id, 1),
            crear_jugador(club_creador.id, 2),
            crear_jugador(club_creador.id, 3),
            crear_jugador(club_creador.id, 4),
            crear_jugador(club_creador.id, 5),
            crear_jugador(club_creador.id, 6),
        ])

        db.add(
            Comportamiento(
                id_usuario=1,
                nombre="Ofensivo",
                codigo="OFENSIVO",
            )
        )

        db.commit()

        return club_creador.id, club_invitado.id
    finally:
        db.close()


def seleccion_valida(club_id):
    db = SessionLocal()

    try:
        jugadores = db.query(Jugador).filter(
            Jugador.id_club == club_id
        ).order_by(Jugador.id).all()
        comportamiento_id = db.query(Comportamiento).filter(
            Comportamiento.id_usuario == 1
        ).one().id

        return {
            "titulares": [
                {
                    "id_jugador": jugador.id,
                    "id_comportamiento": comportamiento_id,
                }
                for jugador in jugadores[:3]
            ],
            "suplentes": [
                {"id_jugador": jugador.id}
                for jugador in jugadores[3:6]
            ],
        }
    finally:
        db.close()


def test_crear_amistoso_persiste_y_devuelve_201(cliente):
    club_creador_id, club_invitado_id = preparar_amistoso_valido()

    respuesta = cliente.post(
        "/amistoso/invitar",
        json={
            "id_creador": club_creador_id,
            "id_invitado": club_invitado_id,
            "seleccion": seleccion_valida(club_creador_id),
        },
        headers=headers_con_token(1),
    )

    assert respuesta.status_code == 201
    assert respuesta.json()["tipo"] == "AMISTOSO"
    assert respuesta.json()["estado"] == "PENDIENTE"
    assert respuesta.json()["club_creador_id"] == club_creador_id
    assert respuesta.json()["club_invitado_id"] == club_invitado_id

    db = SessionLocal()
    try:
        partido = db.query(Partido).filter(
            Partido.id == respuesta.json()["amistoso_id"]
        ).one()

        assert partido.tipo == "AMISTOSO"
        assert partido.estado == "PENDIENTE"
        assert partido.club_creador_id == club_creador_id
        assert partido.club_invitado_id == club_invitado_id
    finally:
        db.close()


def test_crear_amistoso_persiste_la_seleccion_del_club_creador(cliente):
    club_creador_id, club_invitado_id = preparar_amistoso_valido()

    db = SessionLocal()
    try:
        jugadores = db.query(Jugador).filter(
            Jugador.id_club == club_creador_id
        ).order_by(Jugador.id).all()
        comportamiento = db.query(Comportamiento).filter(
            Comportamiento.id_usuario == 1
        ).one()
        ids_jugadores = [jugador.id for jugador in jugadores]
        comportamiento_id = comportamiento.id
    finally:
        db.close()

    respuesta = cliente.post(
        "/amistoso/invitar",
        json={
            "id_creador": club_creador_id,
            "id_invitado": club_invitado_id,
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
        },
        headers=headers_con_token(1),
    )

    assert respuesta.status_code == 201

    db = SessionLocal()
    try:
        seleccion = db.query(SeleccionPartido).filter(
            SeleccionPartido.partido_id == respuesta.json()["amistoso_id"]
        ).order_by(SeleccionPartido.jugador_id).all()

        assert len(seleccion) == 6
        assert sum(registro.es_titular for registro in seleccion) == 3
        assert {
            registro.id_comportamiento
            for registro in seleccion
            if registro.es_titular
        } == {comportamiento_id}
        assert all(
            registro.id_comportamiento is None
            for registro in seleccion
            if not registro.es_titular
        )
    finally:
        db.close()


def test_crear_amistoso_rechaza_la_peticion_sin_seleccion(cliente):
    club_creador_id, club_invitado_id = preparar_amistoso_valido()

    respuesta = cliente.post(
        "/amistoso/invitar",
        json={
            "id_creador": club_creador_id,
            "id_invitado": club_invitado_id,
        },
        headers=headers_con_token(1),
    )

    assert respuesta.status_code == 422
    assert respuesta.json()["detail"][0]["loc"] == ["body", "seleccion"]


def test_crear_amistoso_rechaza_un_jugador_de_otro_club_y_hace_rollback(
    cliente,
):
    club_creador_id, club_invitado_id = preparar_amistoso_valido()

    db = SessionLocal()
    try:
        jugador_invitado = crear_jugador(club_invitado_id, 99)
        db.add(jugador_invitado)
        db.commit()
        db.refresh(jugador_invitado)

        jugadores_creador = db.query(Jugador).filter(
            Jugador.id_club == club_creador_id
        ).order_by(Jugador.id).all()
        comportamiento_id = db.query(Comportamiento).filter(
            Comportamiento.id_usuario == 1
        ).one().id
        ids_jugadores = [jugador.id for jugador in jugadores_creador]
        jugador_invitado_id = jugador_invitado.id
    finally:
        db.close()

    respuesta = cliente.post(
        "/amistoso/invitar",
        json={
            "id_creador": club_creador_id,
            "id_invitado": club_invitado_id,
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
                    for jugador_id in ids_jugadores[3:5]
                ] + [{"id_jugador": jugador_invitado_id}],
            },
        },
        headers=headers_con_token(1),
    )

    assert respuesta.status_code == 422
    assert respuesta.json() == {
        "detail": "Todos los jugadores deben pertenecer al club creador"
    }

    db = SessionLocal()
    try:
        assert db.query(Partido).count() == 0
        assert db.query(SeleccionPartido).count() == 0
    finally:
        db.close()


def test_crear_amistoso_devuelve_422_si_la_seleccion_es_invalida(
    cliente,
):
    club_creador_id, club_invitado_id = preparar_amistoso_valido()

    db = SessionLocal()
    try:
        jugador_a_borrar = db.query(Jugador).filter(
            Jugador.id_club == club_creador_id
        ).first()

        db.delete(jugador_a_borrar)
        db.commit()
    finally:
        db.close()

    respuesta = cliente.post(
        "/amistoso/invitar",
        json={
            "id_creador": club_creador_id,
            "id_invitado": club_invitado_id,
            "seleccion": {
                "titulares": [],
                "suplentes": [],
            },
        },
        headers=headers_con_token(1),
    )

    assert respuesta.status_code == 422
    assert respuesta.json() == {
        "detail": "La selección debe tener exactamente 3 titulares"
    }


def test_rechazar_amistoso_elimina_el_partido_y_devuelve_200(cliente):
    club_creador_id, club_invitado_id = preparar_amistoso_valido()
    
    respuesta_crear = cliente.post(
        "/amistoso/invitar",
        json={
            "id_creador": club_creador_id,
            "id_invitado": club_invitado_id,
            "seleccion": seleccion_valida(club_creador_id),
        },
        headers=headers_con_token(1),
    )
    assert respuesta_crear.status_code == 201
    amistoso_id = respuesta_crear.json()["amistoso_id"]
    
    respuesta_rechazar = cliente.delete(
        f"/amistoso/{amistoso_id}/rechazar",
        headers=headers_con_token(2),
    )
    
    assert respuesta_rechazar.status_code == 200
    assert respuesta_rechazar.json()["amistoso_id"] == amistoso_id
    assert respuesta_rechazar.json()["mensaje"] == "Invitación rechazada correctamente"
    
    db = SessionLocal()
    try:
        partido = db.query(Partido).filter(Partido.id == amistoso_id).first()
        assert partido is None  # ← Eliminado
    finally:
        db.close()

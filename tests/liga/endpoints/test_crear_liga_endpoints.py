from Src.config.bd import SessionLocal
from Src.models.ligas import ClubesEnLiga, Liga, SeleccionLiga
from .conftest import (
    datos_liga,
    headers_con_token,
    preparar_club_con_seleccion,
)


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
            "duracion_partido": 90,
            "min_equipos": 3,
            "max_equipos": 8,
            "club_id": club_id,
        },
        headers=headers_con_token(1),
    )

    assert respuesta.status_code == 422
    assert respuesta.json()["detail"][0]["loc"] == ["body", "seleccion"]


def test_get_ligas_devuelve_lista_vacia_si_no_hay_ligas(cliente):
    respuesta = cliente.get("/ligas", headers=headers_con_token())

    assert respuesta.status_code == 200
    assert respuesta.json() == []

def test_get_ligas_devuelve_ligas_existentes(cliente):
    club_id, ids_jugadores, comportamiento_id = preparar_club_con_seleccion()
    cliente.post(
        "/Ligas",
        json=datos_liga(club_id, ids_jugadores, comportamiento_id),
        headers=headers_con_token(1),
    )

    respuesta = cliente.get("/ligas", headers=headers_con_token())

    assert respuesta.status_code == 200
    ligas = respuesta.json()
    assert len(ligas) == 1
    assert ligas[0]["nombre_liga"] == "Liga Apertura"
    assert ligas[0]["duracion_partido"] == 90
    assert ligas[0]["min_equipos"] == 3
    assert ligas[0]["max_equipos"] == 8
    assert ligas[0]["es_privada"] is False
    assert ligas[0]["contrasena"] is None
    assert ligas[0]["creador_id"] == club_id
    assert ligas[0]["estado"] == "ABIERTA"

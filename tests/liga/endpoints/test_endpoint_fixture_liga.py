import pytest

from Src.config.bd import SessionLocal
from Src.config.security import crear_token_de_acceso
from Src.models.usuario import Usuario
from Src.models.club import Club
from Src.models.ligas import Liga, ClubesEnLiga
from Src.models.partido import Partido


URL_FIXTURE = "/ligas/{}/fixture"
URL_OBTENER_FIXTURE = "/ligas/{}/fixture"


def crear_headers(usuario_id=1):
    token = crear_token_de_acceso(
        usuario_id,
        f"usuario{usuario_id}@prueba.com",
    )
    return {"Authorization": f"Bearer {token}"}


def crear_liga(cantidad_clubes=4, estado="INICIADA"):
    """
    Crea una liga con la cantidad indicada de clubes asociados.
    Retorna el ID de la liga y los IDs de los clubes.
    """
    db = SessionLocal()

    try:
        clubes = []

        for i in range(1, cantidad_clubes + 1):
            usuario = Usuario(
                id=i,
                nombre=f"Usuario {i}",
                email=f"usuario{i}@prueba.com",
                hash_contrasena="hash",
            )
            db.add(usuario)
            db.flush()

            club = Club(
                nombre_club=f"Club {i}",
                avatar="club.png",
                id_usuario=usuario.id,
            )
            db.add(club)
            db.flush()

            clubes.append(club)

        liga = Liga(
            nombre_liga="Liga de prueba",
            duracion_partido=90,
            min_equipos=2,
            max_equipos=8,
            privada=False,
            contrasena=None,
            estado=estado,
            creador_club_id=clubes[0].id,
        )

        db.add(liga)
        db.flush()

        for club in clubes:
            db.add(
                ClubesEnLiga(
                    liga_id=liga.id,
                    club_id=club.id,
                    es_creador=(club.id == clubes[0].id),
                )
            )

        db.commit()

        return liga.id, [club.id for club in clubes]

    finally:
        db.close()


def test_post_fixture_genera_fixture_correctamente(cliente):
    liga_id, clubes = crear_liga(4)

    respuesta = cliente.post(
        URL_FIXTURE.format(liga_id),
        headers=crear_headers(),
    )

    assert respuesta.status_code == 201

    datos = respuesta.json()

    assert datos["liga_id"] == liga_id
    assert datos["total_partidos"] == 6
    assert datos["total_fechas"] == 3

    db = SessionLocal()
    try:
        partidos = (
            db.query(Partido)
            .filter(Partido.liga_id == liga_id)
            .order_by(Partido.numero_fecha)
            .all()
        )

        assert len(partidos) == 6

        assert sorted(set(p.numero_fecha for p in partidos)) == [1, 2, 3]

        # Todos los partidos deben pertenecer a la liga.
        assert all(p.tipo == "LIGA" for p in partidos)
        assert all(p.estado == "PENDIENTE" for p in partidos)

        # Todos los clubes deben enfrentarse entre sí exactamente una vez.
        enfrentamientos = {
            frozenset((p.club_creador_id, p.club_invitado_id))
            for p in partidos
        }

        enfrentamientos_esperados = {
            frozenset((clubes[i], clubes[j]))
            for i in range(len(clubes))
            for j in range(i + 1, len(clubes))
        }

        assert enfrentamientos == enfrentamientos_esperados

    finally:
        db.close()

def test_post_fixture_con_cantidad_impar_de_clubes(cliente):
    liga_id, _ = crear_liga(3)

    respuesta = cliente.post(
        URL_FIXTURE.format(liga_id),
        headers=crear_headers(),
    )

    assert respuesta.status_code == 201

    datos = respuesta.json()

    assert datos["total_partidos"] == 3
    assert datos["total_fechas"] == 3

def test_post_fixture_liga_inexistente(cliente):
    respuesta = cliente.post(
        URL_FIXTURE.format(99999),
        headers=crear_headers(),
    )

    assert respuesta.status_code == 404

def test_post_fixture_liga_no_iniciada(cliente):
    liga_id, _ = crear_liga(4, estado="ABIERTA")

    respuesta = cliente.post(
        URL_FIXTURE.format(liga_id),
        headers=crear_headers(),
    )

    assert respuesta.status_code == 400

def test_post_fixture_no_permite_generarlo_dos_veces(cliente):
    liga_id, _ = crear_liga(4)

    primera_respuesta = cliente.post(
        URL_FIXTURE.format(liga_id),
        headers=crear_headers(),
    )

    assert primera_respuesta.status_code == 201

    segunda_respuesta = cliente.post(
        URL_FIXTURE.format(liga_id),
        headers=crear_headers(),
    )

    assert segunda_respuesta.status_code == 409

def test_post_fixture_liga_con_un_solo_club(cliente):
    liga_id, _ = crear_liga(1)

    respuesta = cliente.post(
        URL_FIXTURE.format(liga_id),
        headers=crear_headers(),
    )

    assert respuesta.status_code == 400

def test_post_fixture_requiere_autenticacion(cliente):
    liga_id, _ = crear_liga(4)

    respuesta = cliente.post(URL_FIXTURE.format(liga_id))

    assert respuesta.status_code == 401

def test_get_fixture_devuelve_fixture_correctamente(cliente):
    liga_id, clubes = crear_liga(4)

    # Primero generamos el fixture.
    generar = cliente.post(
        URL_FIXTURE.format(liga_id),
        headers=crear_headers(),
    )
    assert generar.status_code == 201

    # Consultamos el fixture.
    respuesta = cliente.get(
        URL_OBTENER_FIXTURE.format(liga_id),
        headers=crear_headers(),
    )

    assert respuesta.status_code == 200

    datos = respuesta.json()

    assert datos["liga_id"] == liga_id
    assert len(datos["fechas"]) == 3

    cantidad_partidos = 0

    for numero_fecha, fecha in enumerate(datos["fechas"], start=1):
        assert fecha["numero_fecha"] == numero_fecha
        assert len(fecha["partidos"]) == 2

        for partido in fecha["partidos"]:
            assert partido["partido_id"] is not None
            assert partido["club_creador_id"] in clubes
            assert partido["club_invitado_id"] in clubes
            assert partido["club_creador_id"] != partido["club_invitado_id"]
            assert partido["estado"] == "PENDIENTE"

            cantidad_partidos += 1

    assert cantidad_partidos == 6

def test_get_fixture_liga_sin_fixture_devuelve_fechas_vacias(cliente):
    liga_id, _ = crear_liga(4)

    respuesta = cliente.get(
        URL_OBTENER_FIXTURE.format(liga_id),
        headers=crear_headers(),
    )

    assert respuesta.status_code == 200
    assert respuesta.json() == {
        "liga_id": liga_id,
        "fechas": [],
    }

def test_get_fixture_liga_inexistente(cliente):
    respuesta = cliente.get(
        URL_OBTENER_FIXTURE.format(99999),
        headers=crear_headers(),
    )

    assert respuesta.status_code == 404

def test_get_fixture_requiere_autenticacion(cliente):
    liga_id, _ = crear_liga(4)

    respuesta = cliente.get(
        URL_OBTENER_FIXTURE.format(liga_id),
    )

    assert respuesta.status_code == 401

@pytest.mark.parametrize("sin_avatar", [False, True])
def test_get_fixture_expone_nombre_y_avatar_de_ambos_clubes(cliente, sin_avatar):
    from Src.services.liga_services import generar_fixture

    liga_id, clubes = crear_liga(4)
    esperados = {}
    with SessionLocal() as db:
        for club_id in clubes:
            club = db.get(Club, club_id)
            club.avatar = None if sin_avatar else f"avatar-{club_id}.png"
            esperados[club_id] = (club.nombre_club, club.avatar)
        db.commit()
        generar_fixture(liga_id, db)

    respuesta = cliente.get(
        URL_OBTENER_FIXTURE.format(liga_id),
        headers=crear_headers(),
    )

    assert respuesta.status_code == 200
    partidos = [
        partido
        for fecha in respuesta.json()["fechas"]
        for partido in fecha["partidos"]
    ]
    assert len(partidos) == 6
    for partido in partidos:
        for lado in ("creador", "invitado"):
            nombre, avatar = esperados[partido[f"club_{lado}_id"]]
            assert partido[f"club_{lado}_nombre"] == nombre
            assert partido[f"club_{lado}_avatar"] == avatar

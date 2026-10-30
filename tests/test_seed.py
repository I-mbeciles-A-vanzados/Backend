import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

import Src.partido.cerebro.comportamiento.cargador as modulo_cargador
from Src.config.bd import Base
from Src.config.comportamientos_default import COMPORTAMIENTOS_DEFAULT
from Src.config.seed import cargar_comportamientos_default
from Src.models.comportamiento import Comportamiento
from Src.models.usuario import Usuario        
from Src.partido.cerebro.comportamiento.cargador import cargar_comportamiento
from Src.partido.cerebro.comportamiento.primitivas import PRIMITIVAS

NOMBRES = [nombre for nombre, _ in COMPORTAMIENTOS_DEFAULT]


@pytest.fixture
def db():
    engine = create_engine("sqlite://")         
    Base.metadata.create_all(engine)
    sesion = sessionmaker(bind=engine)()
    sesion.add(Usuario(
    id=0,
    nombre="Sistema",
    email="default@system",
    hash_contrasena="system",
    ))
    sesion.commit()
    yield sesion
    sesion.close()
    engine.dispose()


def defaults(db):
    return db.query(Comportamiento).filter(Comportamiento.id_usuario == 0).all()


def test_el_seed_inserta_todos_los_comportamientos_default(db):
    cargar_comportamientos_default(db)
    assert sorted(c.nombre for c in defaults(db)) == sorted(NOMBRES)


def test_cada_default_guarda_su_codigo_python(db):
    cargar_comportamientos_default(db)
    guardados = {c.nombre: c.codigo for c in defaults(db)}
    for nombre, codigo in COMPORTAMIENTOS_DEFAULT:
        assert guardados[nombre] == codigo.strip()
        assert "def comportamiento()" in guardados[nombre]


@pytest.mark.parametrize("veces", [2, 3])
def test_el_seed_es_idempotente(db, veces):
    for _ in range(veces):
        cargar_comportamientos_default(db)
    assert db.query(Comportamiento).count() == len(NOMBRES)
    for nombre in NOMBRES:
        assert db.query(Comportamiento).filter(Comportamiento.nombre == nombre).count() == 1

def test_los_comportamientos_guardados_en_la_base_se_pueden_cargar_y_ejecutar(
    db, monkeypatch
):
    cargar_comportamientos_default(db)

    monkeypatch.setattr(
        modulo_cargador,
        "SessionLocal",
        lambda: db,
    )

    for fila in defaults(db):
        cargado = cargar_comportamiento(fila.id, PRIMITIVAS)

        assert cargado.nombre == fila.nombre
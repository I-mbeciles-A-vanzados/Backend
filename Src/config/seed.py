from sqlalchemy.orm import Session

from ..config.bd import SessionLocal
from ..models.usuario import Usuario
from ..models.comportamiento import Comportamiento
from .comportamientos_default import COMPORTAMIENTOS_DEFAULT


def crear_usuario_sistema():
    db = SessionLocal()
    usuario = db.query(Usuario).filter(Usuario.id == 0).first()
    if not usuario:
        sistema = Usuario(
            id=0,
            nombre="Sistema",
            email="default@system",
            hash_contrasena="system"
        )
        db.add(sistema)
        db.commit()
    db.close()


# hace que la bd quede con los comportamientos default
def cargar_comportamientos_default(db: Session) -> None:
    for nombre, codigo in COMPORTAMIENTOS_DEFAULT:
        existente = (
            db.query(Comportamiento)
            .filter(Comportamiento.id_usuario == 0, Comportamiento.nombre == nombre)
            .first()
        )
        if existente:
            existente.codigo = codigo.strip()
        else:
            db.add(Comportamiento(id_usuario=0, nombre=nombre, codigo=codigo.strip()))
    db.commit()


def crear_comportamientos_por_default() -> None:
    db = SessionLocal()
    try:
        cargar_comportamientos_default(db)
    finally:
        db.close()


def ejecutar_seed() -> None:
    crear_usuario_sistema()
    crear_comportamientos_por_default()
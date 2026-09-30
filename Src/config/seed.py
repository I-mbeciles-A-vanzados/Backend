from sqlalchemy.orm import Session
from ..config.bd import SessionLocal
from ..models.usuario import Usuario
from ..models.comportamiento import Comportamiento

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
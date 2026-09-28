from sqlalchemy.orm import Session
from pathlib import Path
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

def crear_comportamientos_por_default():
    ruta_comportamientos = (
        Path(__file__).resolve().parent.parent / "comportamientos"
    )

    comportamientos_default = [
        {
            "nombre": "Buscar la pelota y patear",
            "archivo": "buscar_pelota_y_patear.py",
        },
        {
            "nombre": "Ir al arco",
            "archivo": "ir_arco_contrincante.py",
        },
        {
            "nombre": "Ir al mediocampo",
            "archivo": "ir_mediocampo.py",
        },
    ]

    db = SessionLocal()
    try:
        for comportamiento_default in comportamientos_default:
            nombre = comportamiento_default["nombre"]

            ya_existe = (
                db.query(Comportamiento)
                .filter(
                    Comportamiento.id_usuario == 0,
                    Comportamiento.nombre == nombre,
                )
                .first()
            )

            if ya_existe:
                continue

            ruta_archivo = (
                ruta_comportamientos / comportamiento_default["archivo"]
            )
            codigo = ruta_archivo.read_text(encoding="utf-8")

            db.add(
                Comportamiento(
                    id_usuario=0,
                    nombre=nombre,
                    codigo=codigo,
                )
            )

        db.commit()
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()
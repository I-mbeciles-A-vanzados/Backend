from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker, declarative_base
from .config import DATABASE_FILENAME

# Configuracion
engine = create_engine(f'sqlite:///{DATABASE_FILENAME}', echo=True)


@event.listens_for(engine, "connect")
def activar_claves_foraneas_sqlite(conexion, _):
    cursor = conexion.cursor()
    cursor.execute("PRAGMA foreign_keys=ON")
    cursor.close()

#Crear sesion
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()

def get_db():
    db = SessionLocal()
    try: 
        yield db
    finally:
        db.close()
from sqlalchemy import create_engine
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker
from settings import DATABASE_FILENAME

# Configuracion
engine = create_engine(f'sqlite:///{DATABASE_FILENAME}', echo=True)

#Crear sesion
Base = declarative_base()
SessionLocal = sessionmaker(bind=engine)
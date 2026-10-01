from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from .config.bd import Base, engine
from .config.seed import crear_usuario_sistema

# Importamos los modelos para que SQLAlchemy registre sus tablas en el metadata.
from .models.usuario import Usuario
from .models.club import Club
from .models.jugador import Jugador
from .models.EquipoEnPartido import EquipoEnPartido
from .models.JugadorEnPartido import JugadorEnPartido
from .models.Partido import Partido

from .endpoints import usuario_endpoints
from .endpoints import club_endpoints
from .endpoints import jugador_endpoints

app = FastAPI()
app.include_router(usuario_endpoints.router)
app.include_router(club_endpoints.router)
app.include_router(jugador_endpoints.router)

# Crea todas las tablas en la base de datos con los modelos importados.
Base.metadata.create_all(bind=engine)
crear_usuario_sistema()

@app.get("/health")
def health_check():
    return {"status": "ok"}


if __name__ == '__main__':
    import uvicorn
    uvicorn.run(app, host='0.0.0.0', port=8000)
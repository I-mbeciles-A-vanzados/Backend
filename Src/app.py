from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from Src.endpoints import comportamiento_endpoints
from .config.bd import Base,engine
from .models.usuario import Usuario
from .models.comportamiento import Comportamiento
from .models.ligas import Liga, ClubesEnLiga, SeleccionLiga
from .endpoints import usuario_endpoints
from .endpoints import club_endpoints
from .endpoints import jugador_endpoints
from .ws import websocket_endpoints
from .models.partido import Partido, SeleccionPartido
from .endpoints import partido_endpoints
from .endpoints import liga_endpoints
from .config.seed import (
    crear_comportamientos_por_default,
    crear_usuario_sistema,
)
from .models.ligas import (
    Liga,
    ClubesEnLiga,
    SeleccionLiga,
    EstadisticasClub,
)

app = FastAPI()
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
app.include_router(usuario_endpoints.router)
app.include_router(club_endpoints.router)
app.include_router(jugador_endpoints.router)
app.include_router(websocket_endpoints.router)
app.include_router(partido_endpoints.router)
app.include_router(liga_endpoints.router)
app.include_router(comportamiento_endpoints.router)

Base.metadata.create_all(bind=engine)
crear_usuario_sistema()
crear_comportamientos_por_default()

@app.get("/health")
def health_check():
    return {"status": "ok"}


if __name__ == '__main__':
    import uvicorn
    uvicorn.run(app, host='0.0.0.0', port=8000)
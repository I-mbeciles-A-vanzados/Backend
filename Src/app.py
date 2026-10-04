from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from .config.bd import Base,engine
from .config.seed import crear_usuario_sistema
from .models.usuario import Usuario
from .endpoints import usuario_endpoints
from .endpoints import club_endpoints
from .endpoints import jugador_endpoints
from .ws import websocket_endpoints
from .models.partido import Partido
from .endpoints import partido_endpoints

app = FastAPI()
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173"],  # Permite peticiones desde el puerto de React
    allow_credentials=True,
    allow_methods=["*"],                      # Permite métodos HTTP (POST, GET, OPTIONS, etc.)
    allow_headers=["*"],                      # Permite todos los encabezados (Content-Type, etc.)
)
app.include_router(usuario_endpoints.router)
app.include_router(club_endpoints.router)
app.include_router(jugador_endpoints.router)
app.include_router(websocket_endpoints.router)
app.include_router(partido_endpoints.router)

Base.metadata.create_all(bind=engine)
crear_usuario_sistema()

@app.get("/health")
def health_check():
    return {"status": "ok"}


if __name__ == '__main__':
    import uvicorn
    uvicorn.run(app, host='0.0.0.0', port=8000)
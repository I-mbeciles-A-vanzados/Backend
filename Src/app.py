from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from .config.bd import Base,engine
from .models.usuario import Usuario
from .endpoints import usuario_endpoints
from .endpoints import club_endpoints
from .endpoints import jugador_endpoints

app = FastAPI()
app.include_router(usuario_endpoints.router)
app.include_router(club_endpoints.router)
app.include_router(jugador_endpoints.router)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173/"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

Base.metadata.create_all(bind=engine)

@app.get("/health")
def health_check():
    return {"status": "ok"}


if __name__ == '__main__':
    import uvicorn
    uvicorn.run(app, host='0.0.0.0', port=8000)
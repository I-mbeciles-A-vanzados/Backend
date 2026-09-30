from fastapi import FastAPI
from .config.bd import Base,engine
from .config.seed import crear_usuario_sistema
from .models.usuario import Usuario
from .endpoints import usuario_endpoints
from .endpoints import club_endpoints

app = FastAPI()
app.include_router(usuario_endpoints.router)
app.include_router(club_endpoints.router)

Base.metadata.create_all(bind=engine)
crear_usuario_sistema()

@app.get("/health")
def health_check():
    return {"status": "ok"}


if __name__ == '__main__':
    import uvicorn
    uvicorn.run(app, host='0.0.0.0', port=8000)
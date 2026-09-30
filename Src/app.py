from fastapi import FastAPI
from .config.bd import Base,engine
from .models.usuario import Usuario
from .models.comportamiento import Comportamiento
from .endpoints import usuario_endpoints
from .config.seed import (
    crear_comportamientos_por_default,
    crear_usuario_sistema,
)

app = FastAPI()
app.include_router(usuario_endpoints.router)

Base.metadata.create_all(bind=engine)
crear_usuario_sistema()
crear_comportamientos_por_default()

@app.get("/health")
def health_check():
    return {"status": "ok"}


if __name__ == '__main__':
    import uvicorn
    uvicorn.run(app, host='0.0.0.0', port=8000)
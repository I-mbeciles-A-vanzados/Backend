from fastapi import WebSocket


class WebSocketManager:
    def __init__(self):
        self.active_connections: dict[int, list[WebSocket]] = {}
        self.partido_connections: dict[int, list[WebSocket]] = {}
        self.active_user_connections: dict[int, list[WebSocket]] = {}

    async def conectar(self, club_id: int, websocket: WebSocket) -> None:
        await websocket.accept()
        self.active_connections.setdefault(club_id, []).append(websocket)

    def desconectar(self, club_id: int, websocket: WebSocket) -> None:
        conexiones = self.active_connections.get(club_id)
        if conexiones is None or websocket not in conexiones:
            return

        conexiones.remove(websocket)
        if not conexiones:
            del self.active_connections[club_id]

    async def broadcast(self, mensaje: dict) -> None:
        for conexiones in list(self.active_connections.values()):
            for websocket in list(conexiones):
                await websocket.send_json(mensaje)

    async def broadcast_a_club(self, club_id: int, mensaje: dict) -> None:
        for websocket in list(self.active_connections.get(club_id, [])):
            await websocket.send_json(mensaje)

    async def conectar_usuario(self, usuario_id: int, websocket: WebSocket) -> None:
        await websocket.accept()
        self.active_user_connections.setdefault(usuario_id, []).append(websocket)

    def desconectar_usuario(self, usuario_id: int, websocket: WebSocket) -> None:
        conexiones = self.active_user_connections.get(usuario_id)
        if conexiones is None or websocket not in conexiones:
            return

        conexiones.remove(websocket)
        if not conexiones:
            del self.active_user_connections[usuario_id]

    async def enviar_a_usuario(self, usuario_id: int, mensaje: dict) -> None:
        for websocket in list(self.active_user_connections.get(usuario_id, [])):
            await websocket.send_json(mensaje)

    async def conectar_partido(self, partido_id: int, websocket: WebSocket) -> None:
        await websocket.accept()
        self.partido_connections.setdefault(partido_id, []).append(websocket)

    def desconectar_partido(self, partido_id: int, websocket: WebSocket) -> None:
        conexiones = self.partido_connections.get(partido_id)
        if conexiones is None or websocket not in conexiones:
            return

        conexiones.remove(websocket)
        if not conexiones:
            del self.partido_connections[partido_id]

    async def broadcast_a_partido(self, partido_id: int, mensaje: dict) -> None:
        for websocket in list(self.partido_connections.get(partido_id, [])):
            await websocket.send_json(mensaje)


websocket_manager = WebSocketManager()
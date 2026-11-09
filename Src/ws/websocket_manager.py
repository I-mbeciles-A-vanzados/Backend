from collections import OrderedDict
from copy import deepcopy

from fastapi import WebSocket


class WebSocketManager:
    def __init__(self):
        self.active_connections: dict[int, list[WebSocket]] = {}
        self.liga_connections: dict[int, list[WebSocket]] = {}
        self.clasificaciones_liga: dict[int, dict] = {}
        self.partido_connections: dict[int, list[WebSocket]] = {}
        self.active_user_connections: dict[int, list[WebSocket]] = {}
        self.inicios_partido: dict[int, dict] = {}
        self.inicios_partido_liga: dict[int, dict] = {}
        self.finales_partido: OrderedDict[int, dict] = OrderedDict()
        self.max_partidos_finalizados = 100

    async def conectar(self, club_id: int, websocket: WebSocket) -> None:
        await websocket.accept()
        self.active_connections.setdefault(club_id, []).append(websocket)
        for mensaje in list(self.inicios_partido_liga.values()):
            clubes = (mensaje["club_creador"]["club_id"], mensaje["club_invitado"]["club_id"])
            if club_id in clubes:
                await websocket.send_json(deepcopy(mensaje))

    def desconectar(self, club_id: int, websocket: WebSocket) -> None:
        conexiones = self.active_connections.get(club_id)
        if conexiones is None or websocket not in conexiones:
            return

        conexiones.remove(websocket)
        if not conexiones:
            del self.active_connections[club_id]

    async def conectar_a_liga(self, liga_id: int, websocket: WebSocket) -> None:
        await websocket.accept()
        self.liga_connections.setdefault(liga_id, []).append(websocket)
        clasificacion = self.clasificaciones_liga.get(liga_id)
        if clasificacion is not None:
            await websocket.send_json(deepcopy(clasificacion))

    def desconectar_de_liga(self, liga_id: int, websocket: WebSocket) -> None:
        conexiones = self.liga_connections.get(liga_id)
        if conexiones is None or websocket not in conexiones:
            return

        conexiones.remove(websocket)
        if not conexiones:
            del self.liga_connections[liga_id]

    async def broadcast_a_liga(self, liga_id: int, mensaje: dict) -> None:
        if "clasificacion" in mensaje:
            # conservar el ultimo mensaje completo, aunque no haya conectados
            self.clasificaciones_liga[liga_id] = deepcopy(mensaje)
        for websocket in list(self.liga_connections.get(liga_id, [])):
            await websocket.send_json(mensaje)

    async def broadcast(self, mensaje: dict) -> None:
        for conexiones in list(self.active_connections.values()):
            for websocket in list(conexiones):
                await websocket.send_json(mensaje)

    def eliminar_inicio_partido_liga(self, partido_id: int) -> None:
        self.inicios_partido_liga.pop(partido_id, None)

    async def broadcast_a_club(self, club_id: int, mensaje: dict) -> None:
        if mensaje.get("event") == "partido_liga_iniciado":
            # Guardar antes del envío, incluso si no hay conexiones o falla una.
            self.inicios_partido_liga[mensaje["partido_id"]] = deepcopy(mensaje)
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
        mensaje_inicio = self.inicios_partido.get(partido_id)
        if mensaje_inicio is not None:
            await websocket.send_json(deepcopy(mensaje_inicio))
        mensaje_final = self.finales_partido.get(partido_id)
        if mensaje_final is not None:
            await websocket.send_json(deepcopy(mensaje_final))

    def desconectar_partido(self, partido_id: int, websocket: WebSocket) -> None:
        conexiones = self.partido_connections.get(partido_id)
        if conexiones is None or websocket not in conexiones:
            return

        conexiones.remove(websocket)
        if not conexiones:
            del self.partido_connections[partido_id]

    async def broadcast_a_partido(self, partido_id: int, mensaje: dict) -> None:
        evento = mensaje.get("evento")
        if evento == "inicio_partido":
            self.finales_partido.pop(partido_id, None)
            self.inicios_partido[partido_id] = deepcopy(mensaje)
        elif evento == "tick" and partido_id in self.inicios_partido:
            inicio = self.inicios_partido[partido_id]
            for campo in ("Jugadores", "pelota", "tick_actual", "tiempo_transcurrido", "goles_por_club"):
                if campo in mensaje:
                    inicio[campo] = deepcopy(mensaje[campo])
            inicio["estado"] = "JUGANDO"
            inicio.pop("cambios_entretiempo", None)
        elif evento == "entretiempo" and partido_id in self.inicios_partido:
            inicio = self.inicios_partido[partido_id]
            inicio["estado"] = "ENTRETIEMPO"
            inicio["cambios_entretiempo"] = deepcopy(mensaje.get("cambios", []))
            for cambio in mensaje.get("cambios", []):
                for lado in ("club_izquierda", "club_derecha"):
                    equipo = inicio.get(lado, {})
                    if equipo.get("club_id") != cambio["club_id"]:
                        continue
                    sale = next((j for j in equipo["titulares"] if j["seleccion_partido_id"] == cambio["sale"]), None)
                    entra = next((j for j in equipo["suplentes"] if j["seleccion_partido_id"] == cambio["entra"]), None)
                    if sale is not None and entra is not None:
                        equipo["titulares"].remove(sale)
                        equipo["suplentes"].remove(entra)
                        equipo["titulares"].append(entra)
                        equipo["suplentes"].append(sale)
        elif evento == "partido_finalizado":
            self.eliminar_inicio_partido_liga(partido_id)
            self.finales_partido[partido_id] = deepcopy(mensaje)
            self.finales_partido.move_to_end(partido_id)
            if partido_id in self.inicios_partido:
                self.inicios_partido[partido_id]["estado"] = "FINALIZADO"
                self.inicios_partido[partido_id].pop("cambios_entretiempo", None)
            while len(self.finales_partido) > self.max_partidos_finalizados:
                antiguo, _ = self.finales_partido.popitem(last=False)
                self.inicios_partido.pop(antiguo, None)

        for websocket in list(self.partido_connections.get(partido_id, [])):
            await websocket.send_json(mensaje)


websocket_manager = WebSocketManager()

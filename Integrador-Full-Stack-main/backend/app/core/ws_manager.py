import json
from fastapi import WebSocket


class WSManager:
    def __init__(self) -> None:
        self._admin: set[WebSocket] = set()
        self._por_pedido: dict[int, set[WebSocket]] = {}

    async def connect_admin(self, ws: WebSocket) -> None:
        await ws.accept()
        self._admin.add(ws)

    async def connect_pedido(self, ws: WebSocket, pedido_id: int) -> None:
        await ws.accept()
        self._por_pedido.setdefault(pedido_id, set()).add(ws)

    def disconnect_admin(self, ws: WebSocket) -> None:
        self._admin.discard(ws)

    def disconnect_pedido(self, ws: WebSocket, pedido_id: int) -> None:
        if pedido_id in self._por_pedido:
            self._por_pedido[pedido_id].discard(ws)

    async def broadcast_admin(self, evento: dict) -> None:
        payload = json.dumps(evento, default=str)
        for ws in list(self._admin):
            try:
                await ws.send_text(payload)
            except Exception:
                self._admin.discard(ws)

    async def broadcast_pedido(self, pedido_id: int, evento: dict) -> None:
        payload = json.dumps(evento, default=str)
        for ws in list(self._por_pedido.get(pedido_id, set())):
            try:
                await ws.send_text(payload)
            except Exception:
                self._por_pedido[pedido_id].discard(ws)
        for ws in list(self._admin):
            try:
                await ws.send_text(payload)
            except Exception:
                self._admin.discard(ws)

ws_manager = WSManager()

"""Diffusion temps réel (WebSocket) par restaurant."""
import asyncio

from fastapi import WebSocket


class Manager:
    def __init__(self) -> None:
        self.rooms: dict[int, set[WebSocket]] = {}
        self.loop: asyncio.AbstractEventLoop | None = None

    async def connect(self, rid: int, ws: WebSocket) -> None:
        await ws.accept()
        self.rooms.setdefault(rid, set()).add(ws)

    def disconnect(self, rid: int, ws: WebSocket) -> None:
        self.rooms.get(rid, set()).discard(ws)

    async def _send(self, rid: int, message: dict) -> None:
        for ws in list(self.rooms.get(rid, ())):
            try:
                await ws.send_json(message)
            except Exception:
                self.disconnect(rid, ws)

    def publish(self, rid: int, event: str, data: dict | None = None) -> None:
        """Appelable depuis du code synchrone (threads FastAPI)."""
        if self.loop and self.loop.is_running():
            asyncio.run_coroutine_threadsafe(self._send(rid, {"event": event, "data": data or {}}), self.loop)


manager = Manager()

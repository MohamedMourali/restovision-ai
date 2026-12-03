import asyncio
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.staticfiles import StaticFiles

from . import models  # noqa: F401  (enregistre les tables)
from .database import Base, engine
from .config import settings
from .routers import (auth, customers, dashboard, forecast, menu, orders, organization, reservations,
                      stock, tables, vision)
from .security import decode_token
from .ws import manager


@asynccontextmanager
async def lifespan(app: FastAPI):
    if settings.environment == "production" and (
            len(settings.secret_key) < 32 or settings.secret_key.startswith(("change-me", "remplacez"))):
        raise RuntimeError("SECRET_KEY doit être définie (32 caractères minimum) en production")
    if settings.auto_create_tables:
        Base.metadata.create_all(engine)
    manager.loop = asyncio.get_running_loop()
    yield


app = FastAPI(title="RestoVision AI", version="0.2.0", lifespan=lifespan)
for r in (auth, tables, menu, stock, orders, dashboard, reservations, customers, vision, forecast, organization):
    app.include_router(r.router)


@app.get("/api/health")
def health():
    return {"status": "ok"}


@app.websocket("/ws")
async def ws_endpoint(ws: WebSocket, token: str = ""):
    try:
        rid = decode_token(token)["rid"]
    except Exception:
        await ws.close(code=4401)
        return
    await manager.connect(rid, ws)
    try:
        while True:
            await ws.receive_text()
    except WebSocketDisconnect:
        manager.disconnect(rid, ws)


FRONT = Path(__file__).resolve().parents[2] / "frontend"
if FRONT.exists():
    app.mount("/", StaticFiles(directory=FRONT, html=True), name="frontend")

"""FastAPI server for Spark Grill controller."""

import asyncio
import json
import logging
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from .ble import FanMode, SparkGrill

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
logger = logging.getLogger(__name__)

grill = SparkGrill()

# WebSocket clients
ws_clients: set[WebSocket] = set()


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Startup: connect to grill and start broadcasting
    try:
        await grill.start()
        broadcast_task = asyncio.create_task(_broadcast_loop())
        logger.info("Spark Grill controller started")
        yield
    except Exception as e:
        logger.error(f"Failed to connect to grill: {e}")
        logger.info("Starting in offline mode — grill not connected")
        yield
    finally:
        await grill.stop()
        if "broadcast_task" in dir():
            broadcast_task.cancel()


app = FastAPI(title="Spark Grill Controller", lifespan=lifespan)

static_dir = Path(__file__).parent / "static"
app.mount("/static", StaticFiles(directory=str(static_dir)), name="static")


class FanRequest(BaseModel):
    mode: FanMode


class SetpointRequest(BaseModel):
    temp: float


@app.get("/")
async def index():
    return FileResponse(str(static_dir / "index.html"))


@app.get("/api/status")
async def get_status():
    return grill.get_status()


@app.post("/api/fan")
async def set_fan(req: FanRequest):
    await grill.set_fan(req.mode)
    return {"ok": True, "fan_mode": req.mode.value}


@app.post("/api/setpoint")
async def set_setpoint(req: SetpointRequest):
    result = await grill.try_set_setpoint(req.temp)
    return result


@app.websocket("/ws")
async def websocket_endpoint(ws: WebSocket):
    await ws.accept()
    ws_clients.add(ws)
    try:
        # Send initial state
        await ws.send_json(grill.get_status())
        # Keep connection alive, handle incoming messages
        while True:
            data = await ws.receive_text()
            try:
                msg = json.loads(data)
                if msg.get("action") == "set_fan":
                    mode = FanMode(msg["mode"])
                    await grill.set_fan(mode)
            except (json.JSONDecodeError, ValueError, KeyError) as e:
                logger.warning(f"Invalid WebSocket message: {e}")
    except WebSocketDisconnect:
        pass
    finally:
        ws_clients.discard(ws)


async def _broadcast_loop():
    """Push state to all WebSocket clients every second."""
    while True:
        await asyncio.sleep(1)
        if not ws_clients:
            continue
        status = grill.get_status()
        dead = set()
        for ws in ws_clients:
            try:
                await ws.send_json(status)
            except Exception:
                dead.add(ws)
        ws_clients -= dead

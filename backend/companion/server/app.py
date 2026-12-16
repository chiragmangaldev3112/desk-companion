"""The HTTP/WebSocket application."""

import asyncio
import contextlib
import json
import threading

import numpy as np
import uvicorn
from fastapi import FastAPI, WebSocket, WebSocketDisconnect

from companion import config
from companion.ai import llm
from companion.constants import ServerMsg
from companion.security import audit, auth, privacy
from companion.server import background, handlers, state
from companion.server.session import Session


def _warm_up() -> None:
    """Load the speech models in the background so the first request is not a 30-60 s stall."""
    try:
        state.gate.transcribe(np.zeros(16000, dtype=np.int16).tobytes(), lang="en")
        if state.tts.available:
            state.tts.synth_wav("ready", "am_adam")
        print("[warm] speech models ready", flush=True)
    except Exception as e:
        print("[warm] failed:", e, flush=True)


@contextlib.asynccontextmanager
async def lifespan(_app: FastAPI):
    alerts = asyncio.create_task(background.alert_loop())
    threading.Thread(target=_warm_up, daemon=True).start()
    yield
    alerts.cancel()


app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None, lifespan=lifespan)


@app.get("/health")
def health():
    return {"ok": True}


@app.websocket("/ws")
async def ws_endpoint(ws: WebSocket):
    if not auth.allowed(ws.headers, ws.query_params.get("token")):
        audit.record("connection", "refused")
        await ws.close(code=1008)
        return
    await ws.accept()
    s = Session(ws)
    state.SESSIONS.add(s)
    telemetry = asyncio.create_task(background.telemetry_loop(s))
    personas = {k: {"name": v["name"], "tint": v["tint"], "model": v["model"]} for k, v in config.PERSONAS.items()}
    await s.send(type=ServerMsg.HELLO, personas=personas, persona=s.persona, tts=state.tts.available, **llm.status())
    await s.send(type=ServerMsg.PRIVACY, on=privacy.enabled())
    try:
        while True:
            await handlers.dispatch(s, json.loads(await ws.receive_text()))
    except WebSocketDisconnect:
        pass
    finally:
        telemetry.cancel()
        s.closed = True
        s.stop_watch()
        s.cancel()
        state.SESSIONS.discard(s)


def main() -> None:
    auth.token()  # exists before the window asks for it
    # local socket: a heavy model load must not drop it, hence no ping timeouts
    uvicorn.run(app, host=config.HOST, port=config.PORT, log_level="warning", ws_ping_interval=None, ws_ping_timeout=None)

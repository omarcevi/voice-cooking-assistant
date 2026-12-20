"""FastAPI + WebSocket server for the sous chef.

Binary frames from the browser are 16 kHz mono PCM audio.
Text frames are JSON: {"type": "image" | "text" | "end"}.
The server sends 24 kHz PCM audio as binary frames and everything else as JSON.
"""

import asyncio
import base64
import binascii
import json
import logging
import os
from urllib.parse import urlparse
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()

from fastapi import FastAPI, WebSocket, WebSocketDisconnect  # noqa: E402
from fastapi.responses import FileResponse  # noqa: E402
from fastapi.staticfiles import StaticFiles  # noqa: E402
from google.adk.agents import LiveRequestQueue  # noqa: E402
from google.adk.agents.run_config import RunConfig, StreamingMode  # noqa: E402
from google.adk.runners import InMemoryRunner  # noqa: E402
from google.genai import types  # noqa: E402

from sous_chef.agent import root_agent  # noqa: E402

log = logging.getLogger("sous_chef.server")
logging.basicConfig(level=logging.INFO)

APP_NAME = "sous_chef"
STATIC = Path(__file__).parent / "static"
MAX_IMAGE_BYTES = 2 * 1024 * 1024  # decoded JPEG; the page sends ~100 KB
MAX_TEXT_CHARS = 2000
MAX_AUDIO_FRAME = 64 * 1024
# Limits so a public URL cannot run up your bill.
MAX_SESSIONS = int(os.getenv("MAX_SESSIONS", "5"))  # at once, per instance
MAX_SESSION_SECONDS = int(os.getenv("MAX_SESSION_SECONDS", "900"))  # 15 min, the Live API audio limit
ALLOWED_ORIGIN_HOSTS = {h.strip() for h in os.getenv("ALLOWED_ORIGIN_HOSTS", "").split(",") if h.strip()}
active_sessions = 0

runner = InMemoryRunner(agent=root_agent, app_name=APP_NAME)
app = FastAPI()


def run_config() -> RunConfig:
    return RunConfig(
        streaming_mode=StreamingMode.BIDI,
        response_modalities=[types.Modality.AUDIO],
        input_audio_transcription=types.AudioTranscriptionConfig(),
        output_audio_transcription=types.AudioTranscriptionConfig(),
        # Reconnects to the model transparently when a connection ends (~10 min).
        session_resumption=types.SessionResumptionConfig(),
        # Without this, audio + video sessions stop after 2 minutes.
        context_window_compression=None if os.getenv("NO_COMPRESSION") else
        types.ContextWindowCompressionConfig(
            trigger_tokens=100_000,
            sliding_window=types.SlidingWindow(target_tokens=80_000),
        ),
    )


@app.get("/")
async def index():
    return FileResponse(STATIC / "index.html")


# Not /healthz: Cloud Run reserves paths ending in "z".
@app.get("/health")
async def health():
    return {"ok": True}


app.mount("/static", StaticFiles(directory=STATIC), name="static")


def _image_blob(msg: dict) -> types.Blob | None:
    """Checks type and size before anything reaches the model."""
    if msg.get("mime_type") != "image/jpeg":
        return None
    try:
        data = base64.b64decode(msg.get("data", ""), validate=True)
    except (binascii.Error, ValueError):
        return None
    if not data or len(data) > MAX_IMAGE_BYTES or not data.startswith(b"\xff\xd8"):
        return None
    return types.Blob(data=data, mime_type="image/jpeg")


async def upstream(ws: WebSocket, queue: LiveRequestQueue) -> None:
    """Browser -> model."""
    while True:
        message = await ws.receive()
        if message["type"] == "websocket.disconnect":
            return
        if message.get("bytes") is not None:
            chunk = message["bytes"]
            if 0 < len(chunk) <= MAX_AUDIO_FRAME:
                queue.send_realtime(types.Blob(data=chunk, mime_type="audio/pcm;rate=16000"))
            continue
        try:
            msg = json.loads(message.get("text") or "")
        except json.JSONDecodeError:
            continue
        kind = msg.get("type")
        if kind == "image":
            blob = _image_blob(msg)
            if blob is None:
                await ws.send_json({"type": "error", "message": "bad_image"})
            else:
                queue.send_realtime(blob)
        elif kind == "text":
            text = str(msg.get("text", ""))[:MAX_TEXT_CHARS].strip()
            if text:
                queue.send_content(types.Content(role="user", parts=[types.Part(text=text)]))
        elif kind == "end":
            return


async def downstream(ws: WebSocket, live_events) -> None:
    """Model -> browser."""
    async for event in live_events:
        if event.interrupted:
            await ws.send_json({"type": "interrupted"})
        if event.input_transcription and event.input_transcription.text:
            await ws.send_json({"type": "transcript", "role": "user",
                                "text": event.input_transcription.text,
                                "final": bool(event.input_transcription.finished)})
        if event.output_transcription and event.output_transcription.text:
            await ws.send_json({"type": "transcript", "role": "agent",
                                "text": event.output_transcription.text,
                                "final": bool(event.output_transcription.finished)})
        for part in (event.content.parts if event.content else None) or []:
            if part.inline_data and (part.inline_data.mime_type or "").startswith("audio/pcm"):
                await ws.send_bytes(part.inline_data.data)
            elif part.function_call:
                await ws.send_json({"type": "tool_call", "name": part.function_call.name})
            elif part.function_response:
                await ws.send_json({"type": "tool_result", "name": part.function_response.name,
                                    "result": part.function_response.response})
        if event.turn_complete:
            await ws.send_json({"type": "turn_complete"})
        if event.error_code:
            await ws.send_json({"type": "error", "message": event.error_code})


async def run_session(ws: WebSocket, user_id: str) -> None:
    """One voice session. Always closes the queue so no model session keeps billing."""
    session = await runner.session_service.create_session(app_name=APP_NAME, user_id=user_id)
    queue = LiveRequestQueue()
    live_events = runner.run_live(user_id=user_id, session_id=session.id,
                                  live_request_queue=queue, run_config=run_config())
    tasks = [asyncio.create_task(upstream(ws, queue)),
             asyncio.create_task(downstream(ws, live_events))]
    try:
        done, _ = await asyncio.wait(tasks, timeout=MAX_SESSION_SECONDS,
                                     return_when=asyncio.FIRST_COMPLETED)
        if not done:
            await ws.send_json({"type": "ended", "message": "Süre doldu. Yeniden başlamak için dokun."})
        for task in done:
            if task.exception() and not isinstance(task.exception(), WebSocketDisconnect):
                log.warning("session ended: %r", task.exception())
    finally:
        queue.close()
        for task in tasks:
            task.cancel()
        await asyncio.gather(*tasks, return_exceptions=True)
        await live_events.aclose()
        await runner.session_service.delete_session(app_name=APP_NAME, user_id=user_id,
                                                    session_id=session.id)


def _same_origin(ws: WebSocket) -> bool:
    """Only our own page may open a session: another site must not spend your credits."""
    origin = ws.headers.get("origin")
    if origin is None:  # not a browser (curl, tests)
        return True
    host = urlparse(origin).netloc
    if not host:  # "Origin: null" from sandboxed frames and file:// pages
        return False
    own = {ws.headers.get("host", ""), ws.headers.get("x-forwarded-host", "").split(",")[0].strip()}
    return host in (own - {""}) or host in ALLOWED_ORIGIN_HOSTS


@app.websocket("/ws")
async def ws_endpoint(ws: WebSocket):
    global active_sessions
    if not _same_origin(ws):
        log.warning("rejected origin %s (host %s); add it to ALLOWED_ORIGIN_HOSTS if it is yours",
                    ws.headers.get("origin"), ws.headers.get("host"))
        await ws.close(code=1008, reason="origin")
        return
    await ws.accept()
    if active_sessions >= MAX_SESSIONS:
        await ws.send_json({"type": "busy"})
        await ws.close()
        return
    active_sessions += 1
    try:
        await ws.send_json({"type": "ready"})
        await run_session(ws, user_id=os.urandom(8).hex())
    finally:
        active_sessions -= 1
    try:
        await ws.close()
    except (RuntimeError, WebSocketDisconnect):
        pass  # the browser already closed the socket

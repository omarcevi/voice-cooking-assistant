import pytest
from fastapi.testclient import TestClient
from starlette.websockets import WebSocketDisconnect

import server.main as main


@pytest.fixture
def client(monkeypatch):
    async def fake_session(ws, user_id):  # no model call
        await ws.receive_text()
    monkeypatch.setattr(main, "run_session", fake_session)
    return TestClient(main.app)


def test_health(client):
    assert client.get("/health").json() == {"ok": True}


def test_other_origin_rejected(client):
    with pytest.raises(WebSocketDisconnect):
        with client.websocket_connect("/ws", headers={"origin": "https://evil.example"}) as ws:
            ws.receive_json()


def test_same_origin_accepted(client):
    with client.websocket_connect("/ws", headers={"origin": "http://testserver"}) as ws:
        assert ws.receive_json() == {"type": "ready"}
        ws.send_text("{}")


def test_busy_when_full(client, monkeypatch):
    monkeypatch.setattr(main, "active_sessions", main.MAX_SESSIONS)
    with client.websocket_connect("/ws") as ws:
        assert ws.receive_json() == {"type": "busy"}


def test_image_checks():
    assert main._image_blob({"mime_type": "image/png", "data": "AAAA"}) is None
    assert main._image_blob({"mime_type": "image/jpeg", "data": "not base64!"}) is None
    assert main._image_blob({"mime_type": "image/jpeg", "data": "iVBORw0KGgo="}) is None  # PNG bytes
    import base64
    assert main._image_blob({"mime_type": "image/jpeg", "data": base64.b64encode(b"\xff\xd8\xff\xe0x").decode()})


def test_null_origin_rejected(client):
    with pytest.raises(WebSocketDisconnect):
        with client.websocket_connect("/ws", headers={"origin": "null"}) as ws:
            ws.receive_json()


async def test_client_gone_before_final_close(monkeypatch):
    """The browser often closes first; closing again must not raise (it logged an ASGI error)."""

    class GoneSocket:
        headers = {"host": "localhost:8080", "origin": "http://localhost:8080"}

        async def accept(self):
            pass

        async def send_json(self, data):
            pass

        async def close(self, code=1000, reason=None):
            raise main.WebSocketDisconnect(code=1006)

    async def no_session(ws, user_id):
        pass

    monkeypatch.setattr(main, "run_session", no_session)
    await main.ws_endpoint(GoneSocket())
    assert main.active_sessions == 0

"""Scripted client for server/main.py: plays a script of steps against /ws and logs what comes back.

uv run --with websockets python scripts/ws_client.py ws://localhost:8080/ws step...
Steps: image:<jpg>  audio:<16k wav>  silence:<sec>  text:<msg>  bad_image  frames:<jpg>:<sec>
"""
import asyncio, base64, json, sys, time, wave
import websockets

async def main(url, steps):
    t0 = time.monotonic(); st = lambda: f"[{time.monotonic()-t0:6.1f}s]"
    audio_bytes = 0
    async with websockets.connect(url, max_size=None) as ws:
        async def pcm_stream(pcm):
            for i in range(0, len(pcm), 3200):
                await ws.send(pcm[i:i+3200]); await asyncio.sleep(0.1)
        async def send():
            for s in steps:
                kind, _, arg = s.partition(":")
                if kind == "image":
                    await ws.send(json.dumps({"type": "image", "mime_type": "image/jpeg", "data": base64.b64encode(open(arg,"rb").read()).decode()})); print(st(), "-> image")
                elif kind == "bad_image":
                    await ws.send(json.dumps({"type": "image", "mime_type": "image/png", "data": "AAAA"})); print(st(), "-> bad image")
                elif kind == "audio":
                    w = wave.open(arg); print(st(), "-> audio", arg.split("/")[-1]); await pcm_stream(w.readframes(w.getnframes()))
                elif kind == "silence":
                    await pcm_stream(b"\0" * int(32000 * float(arg)))
                elif kind == "text":
                    await ws.send(json.dumps({"type": "text", "text": arg})); print(st(), "-> text", arg)
                elif kind == "frames":  # camera: one JPEG/s plus silence for N seconds
                    path, secs = arg.rsplit(":", 1); data = base64.b64encode(open(path,"rb").read()).decode()
                    for _ in range(int(secs)):
                        await ws.send(json.dumps({"type": "image", "mime_type": "image/jpeg", "data": data}))
                        await pcm_stream(b"\0" * 32000)
            await ws.send(json.dumps({"type": "end"}))
        async def recv():
            nonlocal audio_bytes
            async for m in ws:
                if isinstance(m, bytes): audio_bytes += len(m); continue
                e = json.loads(m)
                if e["type"] == "transcript" and not e["final"]: continue
                if e["type"] == "transcript": print(st(), e["role"].upper() + ":", e["text"])
                else: print(st(), e)
        await asyncio.gather(send(), recv())
    print(st(), f"closed; agent audio {audio_bytes/48000:.1f}s")

asyncio.run(main(sys.argv[1], sys.argv[2:]))

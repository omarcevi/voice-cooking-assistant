"""Talks to the real live model and prints what happens. Not part of CI.

uv run python scripts/live_probe.py text "Merhaba"            # text in, audio out
uv run python scripts/live_probe.py audio in.pcm [img.jpg]   # 16 kHz PCM in, at real-time pace
Writes the model's audio to /tmp-like path given by OUT (default out.wav).
"""
import asyncio, os, sys, time, wave
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from dotenv import load_dotenv

load_dotenv()
from google.adk.agents import LiveRequestQueue, RunConfig
from google.adk.agents.run_config import StreamingMode
from google.adk.runners import InMemoryRunner
from google.genai import types

from sous_chef.agent import root_agent


def run_config():
    return RunConfig(
        streaming_mode=StreamingMode.BIDI,
        response_modalities=[types.Modality.AUDIO],
        input_audio_transcription=types.AudioTranscriptionConfig(),
        output_audio_transcription=types.AudioTranscriptionConfig(),
        session_resumption=types.SessionResumptionConfig(),
        context_window_compression=types.ContextWindowCompressionConfig(
            trigger_tokens=100_000, sliding_window=types.SlidingWindow(target_tokens=80_000)
        ),
    )


async def main():
    mode = sys.argv[1]
    runner = InMemoryRunner(agent=root_agent, app_name="probe")
    session = await runner.session_service.create_session(app_name="probe", user_id="u")
    q = LiveRequestQueue()
    audio = bytearray()
    state = {"speaking": False}
    t0 = time.monotonic()
    stamp = lambda: f"[{time.monotonic()-t0:5.1f}s]"

    async def feed():
        if mode == "text":
            for turn in sys.argv[2:]:
                print(stamp(), "SEND:", turn)
                q.send_content(types.Content(role="user", parts=[types.Part(text=turn)]))
                await asyncio.sleep(float(os.getenv("GAP", "15")))
        else:
            pcm = open(sys.argv[2], "rb").read()
            if len(sys.argv) > 3:
                q.send_realtime(types.Blob(data=open(sys.argv[3], "rb").read(), mime_type="image/jpeg"))
                print(stamp(), "sent image")
            chunk = 3200  # 100 ms
            for i in range(0, len(pcm), chunk):
                q.send_realtime(types.Blob(data=pcm[i:i+chunk], mime_type="audio/pcm;rate=16000"))
                await asyncio.sleep(0.1)
            silence = b"\0" * chunk
            for _ in range(int(float(os.getenv("TAIL", "15")) * 10)):
                q.send_realtime(types.Blob(data=silence, mime_type="audio/pcm;rate=16000"))
                await asyncio.sleep(0.1)
        await asyncio.sleep(float(os.getenv("WAIT", "5")))
        q.close()

    async def read():
        async for ev in runner.run_live(user_id="u", session_id=session.id, live_request_queue=q, run_config=run_config()):
            if ev.input_transcription and ev.input_transcription.text and ev.input_transcription.finished:
                print(stamp(), "USER:", ev.input_transcription.text)
            if ev.output_transcription and ev.output_transcription.text and ev.output_transcription.finished:
                print(stamp(), "AGENT:", ev.output_transcription.text)
            if ev.interrupted:
                print(stamp(), "INTERRUPTED")
            if ev.turn_complete:
                print(stamp(), "turn_complete")
                state["speaking"] = False
            for p in (ev.content.parts if ev.content else []) or []:
                if p.inline_data and p.inline_data.mime_type.startswith("audio"):
                    if not state["speaking"]:
                        print(stamp(), "first audio chunk")
                        state["speaking"] = True
                    audio.extend(p.inline_data.data)
                if p.function_call:
                    print(stamp(), "CALL", p.function_call.name, p.function_call.args)
                if p.function_response:
                    print(stamp(), "RESULT", p.function_response.name, str(p.function_response.response)[:160])
            if ev.error_code:
                print(stamp(), "ERROR", ev.error_code, ev.error_message)

    await asyncio.gather(feed(), read())
    with wave.open(os.getenv("OUT", "out.wav"), "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(24000); w.writeframes(bytes(audio))
    print(stamp(), f"audio out: {len(audio)/48000:.1f}s")


asyncio.run(main())

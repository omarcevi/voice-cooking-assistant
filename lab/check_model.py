"""Opens one short Live API session and waits for the first audio. Exit 0 if it answers."""
import asyncio
import os
import sys

from dotenv import load_dotenv
from google import genai
from google.genai import types

load_dotenv()
MODEL = os.getenv("LIVE_MODEL", "gemini-3.8-live")


async def main() -> int:
    client = genai.Client()
    config = types.LiveConnectConfig(response_modalities=[types.Modality.AUDIO])
    try:
        async with client.aio.live.connect(model=MODEL, config=config) as session:
            await session.send_client_content(
                turns=types.Content(role="user", parts=[types.Part(text="Sadece 'merhaba' de.")])
            )
            async for msg in session.receive():
                if msg.server_content and msg.server_content.model_turn:
                    return 0
    except Exception as e:  # noqa: BLE001
        print(f"{type(e).__name__}: {str(e)[:300]}", file=sys.stderr)
    return 1


sys.exit(asyncio.run(asyncio.wait_for(main(), 45)))

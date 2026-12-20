"""Step 2: pick the voice. Wrap the model in Gemini() to pass a speech_config."""

from google.adk.agents import Agent
from google.adk.models import Gemini
from google.genai import types

root_agent = Agent(
    name="sous_chef",
    model=Gemini(
        model="gemini-3.8-live",
        speech_config=types.SpeechConfig(
            voice_config=types.VoiceConfig(
                # Try Puck, Charon or Aoede too.
                prebuilt_voice_config=types.PrebuiltVoiceConfig(voice_name="Kore")
            )
        ),
    ),
    instruction=(
        "You are Sous Chef, a friendly cooking assistant. "
        "Reply in the language the user speaks, in short spoken sentences. "
        "Give one step at a time."
    ),
)

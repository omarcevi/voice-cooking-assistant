"""Step 2: pick the voice. Wrap the model in Gemini() to pass a speech_config."""

from google.adk.agents import Agent
from google.adk.models import Gemini
from google.genai import types

root_agent = Agent(
    name="sous_chef",
    # ✏️ Step 2: type model=Gemini(...) with the voice here (see the guide).
    instruction=(
        "You are Sous Chef, a friendly cooking assistant. "
        "Reply in the language the user speaks, in short spoken sentences. "
        "Give one step at a time."
    ),
)

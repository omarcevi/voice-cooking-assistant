"""Step 1: the smallest voice agent. A name, a live model and an instruction."""

from google.adk.agents import Agent

root_agent = Agent(
    name="sous_chef",
    model="gemini-3.8-live",
    instruction=(
        "You are Sous Chef, a friendly cooking assistant. "
        "Reply in the language the user speaks, in short spoken sentences. "
        "Give one step at a time."
    ),
)

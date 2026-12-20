# Sous Chef · a voice cooking assistant with ADK

Code for the workshop **Build a Voice Cooking Assistant with ADK** (Virtual DevFest Türkiye, 20 December 2026).

You talk to Sous Chef while you cook. It finds a recipe from what you have, reads it one step at a time, sets timers, and can see your counter through a photo or the live camera. It runs on the Gemini Live API (`gemini-3.8-live` on Vertex AI) with [ADK](https://github.com/google/adk-python) 2.17.1, and deploys to Cloud Run.

**Follow the guide:** [omarcevi.dev/workshops/voice-cooking-assistant](https://omarcevi.dev/workshops/voice-cooking-assistant) (source: [guide/voice-cooking-assistant.md](guide/voice-cooking-assistant.md)).

## Quick start (Cloud Shell)

[![Open in Cloud Shell](https://gstatic.com/cloudssh/images/open-btn.svg)](https://shell.cloud.google.com/cloudshell/editor?cloudshell_git_repo=https://github.com/omarcevi/voice-cooking-assistant.git&cloudshell_git_branch=main&cloudshell_tutorial=tutorial.md&cloudshell_workspace=.&show=ide%2Cterminal)

The button clones the repo and opens the step-by-step tutorial in a side panel. Or by hand:

```bash
git clone https://github.com/omarcevi/voice-cooking-assistant
cd voice-cooking-assistant
./lab/setup.sh
./lab/step.sh 1
```

Each step loads files with lines marked ✏️; the guide shows the code to type in their place. `./lab/step.sh N done` loads the finished code for step N.

## What's where

| Path | What |
|---|---|
| `sous_chef/` | The agent (`agent.py`), its tools and the recipe book (`recipes.json`) |
| `server/` | FastAPI WebSocket server and the web page (voice, photos, camera, timers) |
| `lab/` | `setup.sh`, `step.sh`, `check.sh`, `cleanup.sh`; `steps/` has each step's finished agent, `blanks/` the files with ✏️ gaps |
| `guide/` | The workshop guide and its diagrams |
| `tests/` | `uv run pytest` |

No API keys: it uses Vertex AI with your Google Cloud project (`GOOGLE_GENAI_USE_ENTERPRISE=TRUE`). When you're done, `./lab/cleanup.sh` removes what the workshop created.

The recipes and allergen notes are guidance only; always check the labels.

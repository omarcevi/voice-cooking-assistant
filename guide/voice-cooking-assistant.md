---
title: "Build a Voice Cooking Assistant with ADK"
description: "Build a cooking assistant you talk to while you cook, with the Gemini Live API and the Agent Development Kit (ADK): it can be interrupted, sees photos and a live camera, and runs on Cloud Run."
---

# Build a Voice Cooking Assistant with ADK

In this workshop we build **Sous Chef**, a cooking assistant you talk to while you cook. You say what's in your kitchen, it suggests a recipe, walks you through it one step at a time and sets timers. When you interrupt it, it stops at once. Send it a photo or turn on the live camera and it sees what's on your counter.

[![Architecture: the browser streams audio and images over one WebSocket to the server; upstream() puts them on a LiveRequestQueue, runner.run_live() holds one live session with gemini-3.8-live, and downstream() sends audio and JSON events back.](images/architecture.svg)](images/architecture.svg)

*What you'll have by the end: one WebSocket from the browser, one live session to the model.*

What we use:

- **Agent Development Kit (ADK) 2.17.1**: the Python library that runs the agent, its tools and the live session.
- **Gemini Live API** with the `gemini-3.8-live` model: it takes audio in and answers with audio.
- **Agent Platform (Vertex AI)** in `us-central1`: no API key, your own Google Cloud project.
- **Cloud Shell** and **Cloud Run**: a terminal with nothing to install, and serverless hosting.

What you need:

1. Chrome and a Google account.
2. A Google Cloud project with billing turned on.
3. **Headphones.** If the agent plays through speakers, it hears itself and interrupts itself.

Time plan (60 minutes in total):

| Part | Time |
|---|---|
| Setup | 5 min |
| Step 1 · Your first voice agent | 10 min |
| Step 2 · Pick a voice (optional) | 5 min |
| Step 3 · Tools | 12 min |
| Step 4 · Photos and live camera | 10 min |
| Step 5 · Your own server and Cloud Run | 13 min |
| Production notes, clean-up | 5 min |

**How every step works:** you write the important code yourself.

1. `./lab/step.sh N` loads the step. The files it names have lines marked **✏️**.
2. Open the file (`cloudshell edit <file>` opens the Cloud Shell editor) and replace each ✏️ line with the code the guide shows under **✏️ Type this**. Keep the ✏️ line's indentation. Typing it is the point, but every block has a Copy button.
3. Run it and talk to it.

**Stuck or fell behind?** `./lab/step.sh N done` loads the finished code for that step, so you can always carry on.

## Setup

**Goal:** pick your project in Cloud Shell, get the code, and see ✅ on every line of `./lab/setup.sh`.

### Cloud Shell

Open [shell.cloud.google.com](https://shell.cloud.google.com) in Chrome. If you haven't used it for a while it can take 1–2 minutes to start ("unarchive your disk"). Then:

```bash
gcloud config set project PROJECT_ID
git clone https://github.com/omarcevi/voice-cooking-assistant
cd voice-cooking-assistant
./lab/setup.sh
```

Replace `PROJECT_ID` with your own project ID.

### Expected result

```text
✅ Project: your-project-id
✅ Billing is on
✅ APIs on (Agent Platform, Cloud Run, Cloud Build, Artifact Registry)
✅ uv 0.12.3
✅ Python packages installed (google-adk 2.17.1)
✅ Wrote .env and lab/env.yaml
✅ Cloud Run's service account can call the model and build from source
✅ gemini-3.8-live answers in us-central1
```

What the script does: checks the project and billing, turns on only the four APIs it needs, installs `uv` if it's missing, installs the packages at the versions in `uv.lock`, writes `.env` and `lab/env.yaml` (git ignores both), lets the account Cloud Run runs as call the model, and sends the model one short test request. It's safe to run again.

### If this fails

- **❌ Billing is not on:** no billing account is linked to this project. Open the link in the output.
- **❌ gemini-3.8-live did not answer:** the location must be `us-central1`. Check with `cat .env`. More on the [Troubleshooting](../troubleshooting/) page.

## Step 1 · Your first voice agent

**Goal:** talk to a three-line agent and interrupt it.

[![Step 1: you talk to the sous_chef agent in adk web in Cloud Shell; it holds one live session with gemini-3.8-live. Below, a timeline shows the agent stopping when you cut in.](images/step-1.svg)](images/step-1.svg)

*The agent runs in Cloud Shell; the model answers with audio. When you cut in, it stops mid-sentence.*

```bash
./lab/step.sh 1
cloudshell edit sous_chef/agent.py
```

The file has one import and a ✏️ line. **✏️ Type this** in its place:

<!-- fill: lab/blanks/step1.py 1 -->
```python
root_agent = Agent(
    name="sous_chef",
    model="gemini-3.8-live",
    instruction=(
        "You are Sous Chef, a friendly cooking assistant. "
        "Reply in the language the user speaks, in short spoken sentences. "
        "Give one step at a time."
    ),
)
```

An agent is three things: a **name**, a **model** and an **instruction**. The instruction is yours: change the wording if you like, keep it short. We always name the model: ADK's default live model (`gemini-live-2.5-flash-native-audio`) was retired on 13 December 2026. The instruction is in English, and the model still answers in the language you speak.

Run it:

```bash
uv run adk web --port 8080 --allow_origins "*"
```

1. In Cloud Shell, click **Web Preview** (top right) → **Preview on port 8080**.
2. Pick `sous_chef` on the left.
3. Click the **phone icon** next to the message box. If Chrome asks for the microphone, click **Allow**.
4. Talk.

**Talk, don't type.** `gemini-3.8-live` only works in a live session. If you type a message and press Enter you get `gemini-3.8-live is not supported in the generateContent API`.

`--allow_origins "*"` is needed: without it, ADK 2.17 rejects requests from the Web Preview address. It also turns off ADK's check on which other websites may call the dev server. That's acceptable for a short-lived Cloud Shell preview whose address only you know; stop `adk web` when you're done, and never use `"*"` on a server other people can reach.

### Say to the agent

- "Hi! How do I make menemen?" (or in Turkish: "Merhaba! Menemen nasıl yapılır?")
- Cut in while it answers: "Wait, I don't have peppers."

### Expected result

It answers in short sentences, in your language. When you cut in, it stops at once and answers what you just said.

### If this fails

- **Blank page:** reload the Web Preview; the port must be 8080.
- **No sound, or it talks to itself:** put on headphones.
- **Chrome didn't ask for the mic:** click the lock icon in the address bar → Microphone → Allow.

Press **Ctrl+C** in Cloud Shell to stop it.

## Step 2 · Pick a voice

**Goal:** change the assistant's voice. **Optional:** if you're short on time, skip to Step 3.

[![Step 2: Gemini(model, speech_config) with PrebuiltVoiceConfig picks one of the prebuilt voices Kore, Puck, Charon or Aoede.](images/step-2.svg)](images/step-2.svg)

*One line picks the voice. The same voice speaks Turkish and English.*

```bash
./lab/step.sh 2
cloudshell edit sous_chef/agent.py
```

The agent now has a ✏️ line where `model=` was. **✏️ Type this** in its place (the imports are already there):

<!-- fill: lab/blanks/step2.py 2 -->
```python
model=Gemini(
    model="gemini-3.8-live",
    speech_config=types.SpeechConfig(
        voice_config=types.VoiceConfig(
            # Try Puck, Charon or Aoede too.
            prebuilt_voice_config=types.PrebuiltVoiceConfig(voice_name="Kore")
        )
    ),
),
```

Instead of a plain model name we pass a `Gemini(...)` object, which gives us the model's settings, here `speech_config`. Voice names don't depend on the language: the same voice speaks Turkish too.

Run `uv run adk web --port 8080 --allow_origins "*"` again and start a new session. Then change `"Kore"` to `"Charon"` or `"Puck"` in `sous_chef/agent.py`, restart, and listen to the difference.

### Expected result

The voice changes. In our test the pitch of Kore was about 200 Hz, Puck 110 Hz and Charon 95 Hz.

### If this fails

If the voice didn't change, stop `adk web` with Ctrl+C and start it again; an open session doesn't pick up file changes.

## Step 3 · Tools

**Goal:** the assistant finds recipes, reads them out, sets timers and converts amounts, and doesn't go silent while it looks things up.

[![Step 3: a timeline in four lanes, You, Agent, Tools and Browser. The agent asks about allergies, says 'Bakıyorum' while find_recipe runs NON_BLOCKING, reads the names, calls get_recipe, then set_timer, and the browser counts down.](images/step-3.svg)](images/step-3.svg)

*One conversation, lane by lane. The agent keeps talking while find_recipe runs.*

```bash
./lab/step.sh 3
cloudshell edit sous_chef/agent.py
```

The file now has a full instruction and two ✏️ lines. First, a look at the tools. Tools are plain Python functions. ADK builds the description the model reads from the function's name, parameter types and docstring.

<!-- source: sous_chef/tools.py -->
```python
def find_recipe(ingredients: list[str]) -> dict:
    """Finds recipes the user can cook with the ingredients they have.

    Call this when the user tells you what is in their kitchen. Basics such as
    salt, oil and water are assumed. Returns recipe names with a one-line
    summary and what is missing. Read out only the names first; call
    get_recipe for the full recipe once the user picks one.

    Args:
        ingredients: Ingredients the user has, in Turkish or English, e.g.
            ["yumurta", "domates", "biber"].
    """
```

We have four tools:

| Tool | What it does |
|---|---|
| `find_recipe(ingredients)` | Recipes you can make with what you have, and what's missing. Names and a one-line summary only. |
| `get_recipe(recipe)` | One full recipe: ingredients, steps and allergens. |
| `set_timer(label, minutes)` | Returns at once; the browser shows the countdown and rings. |
| `convert_units(amount, from_unit, to_unit)` | Turkish glasses and spoons, grams, cups, °C/°F. |

In a voice interface **silence feels like a bug.** We do three things about it:

1. The recipe tools are **NON_BLOCKING**: the model can keep talking while the tool runs.
2. The instruction says to say "one moment, I'm looking" before a lookup.
3. The recipe book is in memory (`recipes.json`), and only names come back first; the full recipe comes when the user picks one.

**✏️ Type this** in place of the first ✏️ line (3a), under the comment about NON_BLOCKING:

<!-- fill: lab/blanks/step3.py 3a -->
```python
recipe_tools = [FunctionTool(find_recipe), FunctionTool(get_recipe)]
for tool in recipe_tools:
    tool.behavior = types.Behavior.NON_BLOCKING
```

Then give the agent its tools. **✏️ Type this** in place of the second ✏️ line (3b), inside `Agent(...)`:

<!-- fill: lab/blanks/step3.py 3b -->
```python
tools=[*recipe_tools, set_timer, convert_units],
```

`set_timer` and `convert_units` are plain functions too; ADK wraps them for you. Only the recipe tools need the `FunctionTool` wrapper, to set the behaviour.

Spoken ingredients arrive as "domatesler", "yumurtam" or "eggs". `find_recipe` understands Turkish and English names, plurals and suffixes, and assumes basics such as salt, oil and water.

The instruction has one more rule: **ask about allergies before suggesting a recipe, and never say a dish is safe for an allergy.**

Run `uv run adk web --port 8080 --allow_origins "*"`.

### Say to the agent

- "I have eggs, tomatoes and peppers. What can I make?"
- (When it asks about allergies) "No allergies."
- "Let's make menemen."
- "Set a five-minute timer."
- "How many millilitres are two Turkish water glasses?"

### Expected result

It asks about allergies first. It says it's looking, suggests Menemen and reads the steps one at a time. In the **Events** panel on the right you see the `find_recipe`, `get_recipe`, `set_timer` and `convert_units` calls and their results. (`adk web` doesn't ring the timer; the page in Step 5 does.)

### If this fails

- **No tool is called:** name the ingredients clearly. Check the Events panel for an error.
- **Error 429:** you hit the quota; wait a minute. See [Troubleshooting](../troubleshooting/).

## Step 4 · Photos and live camera

**Goal:** cook on the assistant's own page, which shows the recipe and timers, and let the assistant see your counter.

[![Step 4: a photo or camera frame is resized in the browser, checked by the server (JPEG, under 2 MB) and sent with send_realtime into the live session.](images/step-4.svg)](images/step-4.svg)

*Photos and camera frames take the same path into the live session as audio.*

`adk web` can't send a photo from a file during a live session, so this step uses our own page.

```bash
./lab/step.sh 4
cloudshell edit server/main.py
cloudshell edit server/static/app.js
```

This step has a ✏️ line in the server and one in the page. Fill both in (below), then run the server:

```bash
uv run uvicorn server.main:app --port 8080
```

Web Preview → port 8080. Tap the big blue mic button in the middle of the bar at the bottom.

### What's on the page

- **The blue card at the top** first asks what you have. After `find_recipe` it lists the suggestions, with what each one is missing ("Eksik: sucuk"). After `get_recipe` it shows the step you're on in big type, the next step under it, and the recipe's allergens.
- **The step line** under the card shows each step as a stop on a route: done steps are checked, the current one is larger. The page follows the agent's words to move along; tap a stop to correct it.
- **Timers** sit under the step line. When one runs out it rings and turns amber.
- **The conversation** stays in a scrolling panel (on the right on a wide screen).
- **The bottom bar:** photo, mic, camera and a red stop key. During a session the mic key **mutes** you (it turns red with a crossed-out mic); the session keeps going. Only the stop key ends it. The four coloured dots move with your voice while it listens and with the agent's voice while it talks.

The page builds all of this from the tool results the server forwards. It never asks the model to draw anything. In `server/static/app.js`, find `case "tool_result":` and **✏️ type this** in place of its ✏️ line (4b):

<!-- fill: lab/blanks/app_step4.js 4b -->
```js
if (msg.name === "set_timer" && msg.result?.status === "started") addTimer(msg.result);
else if (msg.name === "find_recipe") showChoices(msg.result);
else if (msg.name === "get_recipe") showRecipe(msg.result);
```

The agent can't see the clock, so when a timer runs out the page tells it, as a short text message in the same live session. The instruction tells the agent that this message comes from the app, not from you, and to say what to do next:

<!-- source: server/static/app.js -->
```js
function timerDone(label) {
  if (ws?.readyState !== WebSocket.OPEN) return;
  addCap("note", `Süre doldu: ${label}`);
  send({ type: "text", text: `[Otomatik bildirim: "${label}" zamanlayıcısı doldu.]` });
}
```

Each new session starts with an empty memory on the model's side. If a recipe is on screen when you start again, the page sends one line with the recipe and the step you were on, so the agent carries on instead of asking what you were doing.

### Photos and the camera

Images go into the same live stream as the audio. In `server/main.py`, under `if kind == "image":`, **✏️ type this** in place of the ✏️ line (4a). It checks the photo from the browser (a JPEG, under 2 MB?) and sends it to the model:

<!-- fill: lab/blanks/main_step4.py 4a -->
```python
blob = _image_blob(msg)
if blob is None:
    await ws.send_json({"type": "error", "message": "bad_image"})
else:
    queue.send_realtime(blob)
```

Audio uses the same call with another MIME type: `types.Blob(data=chunk, mime_type="audio/pcm;rate=16000")`. The browser shrinks photos to 1024 pixels and sends them as JPEG. The **Camera** button opens the webcam on a computer and the back camera on a phone, and sends one frame a second (the Live API's maximum).

The instruction says: "Don't describe images unless asked; when asked, use the most recent one."

### Say to the agent

- Pick a photo of your counter with the **photo key** (left of the mic), then: "What do you see in this photo?"
- Turn on the **camera key** (right of the mic), hold an ingredient up to it: "What is this? What can I make with it?"
- "Let's make menemen", then "Set a timer" when it reaches a step with waiting. Wait for it to ring.

### Expected result

It names what it sees and can suggest a recipe. When you turn the camera off, its light goes off. When the timer runs out, the page rings and the agent tells you the next step without being asked.

**Tip for rehearsing:** nobody wants to wait five minutes. Start the server with `TIMER_TEST_SECONDS=10 uv run uvicorn server.main:app --port 8080` and every timer rings after 10 seconds (the agent still says the real time).

### If this fails

- **"Kamera izni verilmedi"** (no camera permission): allow the camera from the lock icon in the address bar. The voice chat keeps going.
- **Audio plus video stops at 2 minutes:** the docs limit audio-plus-video sessions to 2 minutes; the server turns on **context window compression** to go past it. In our test, a session with the camera on ran past 3 minutes.

## Step 5 · Your own server and Cloud Run

**Goal:** understand the server behind Step 4's page, and put it at an address anyone can open on a phone.

```bash
./lab/step.sh 5
cloudshell edit server/main.py
```

`server/main.py` has two ✏️ lines: the heart of the server, and one setting. The server runs two tasks at once: browser to model (**upstream**) and model to browser (**downstream**). The queue between them is `LiveRequestQueue`.

[![Architecture: the browser streams audio and images over one WebSocket to the server; upstream() puts them on a LiveRequestQueue, runner.run_live() holds one live session with gemini-3.8-live, and downstream() sends audio and JSON events back.](images/architecture.svg)](images/architecture.svg)

*One WebSocket from the browser, one live session to the model. The numbers follow a single turn.*

In `run_session`, **✏️ type this** in place of the ✏️ line (5a):

<!-- fill: lab/blanks/main_step5.py 5a -->
```python
queue = LiveRequestQueue()
live_events = runner.run_live(user_id=user_id, session_id=session.id,
                              live_request_queue=queue, run_config=run_config())
tasks = [asyncio.create_task(upstream(ws, queue)),
         asyncio.create_task(downstream(ws, live_events))]
```

- **upstream:** binary WebSocket frames are 16 kHz PCM audio; JSON frames are photos, camera frames, text or an "end" message.
- **downstream:** the model's 24 kHz audio as binary frames, everything else as JSON: transcripts, tool results, `interrupted`.
- **When `interrupted` arrives,** the browser drops the queued audio at once. That's why the assistant goes quiet the moment you speak.
- **When the connection drops,** the queue is always closed and the other task cancelled, so no session is left open and billing.

The `RunConfig` in `run_config()` turns on audio replies, transcripts for the captions and context window compression (without it, audio-plus-video sessions stop after 2 minutes). One setting is missing: a live connection to the model ends after about 10 minutes. **✏️ Type this** in place of the ✏️ line (5b) so ADK reconnects on its own and the conversation carries on:

<!-- fill: lab/blanks/main_step5.py 5b -->
```python
session_resumption=types.SessionResumptionConfig(),
```

Check it locally before you deploy: run `uv run uvicorn server.main:app --port 8080`, open the Web Preview and say hello. Then press Ctrl+C.

### Deploy to Cloud Run

```bash
gcloud run deploy sous-chef --source . --region us-central1 --env-vars-file lab/env.yaml --allow-unauthenticated --timeout 3600 --max-instances 2
```

If it asks whether to create an Artifact Registry repository, answer **Y**. `--timeout 3600` is for long WebSocket connections; `--max-instances 2` caps the bill. It took about 75 seconds in our test.

Open the `Service URL` from the end of the output on your phone.

### Expected result

The same page opens on your phone; the mic, mute, photos, camera and timers work.

### If this fails

- **`PERMISSION_DENIED ... could not resolve source`:** the permission `setup.sh` granted hasn't spread yet. Wait 2 minutes and run the command again.
- **The page opens but doesn't connect:** run `./lab/check.sh`.

## Production notes

What we built is a starting point. Before you open it to real users:

**Limits (Live API, from the docs):**

| Limit | Value | What we did |
|---|---|---|
| Audio-only session | 15 minutes | The server ends a session at 15 minutes (`MAX_SESSION_SECONDS`). |
| Audio plus video session | 2 minutes | Context window compression is on. |
| One connection | about 10 minutes | Session resumption is on; ADK reconnects. |
| Cloud Run request | up to 60 minutes | `--timeout 3600`. |

**Latency:** the first answer starts after about 2–4 seconds, later ones in under a second. Pick a region close to your users; live models aren't served at the `global` location.

**Cost:** audio and video are billed by token, not by the minute, and the camera sends a frame every second. Cap session length, set `--max-instances`, and set up a **budget alert**.

**Security and limits:** the server only accepts connections from its own page and opens at most 5 sessions at once (`MAX_SESSIONS`). For a public demo, add a limit per IP and a daily cap. Check photo type and size on the server.

**Guardrails:** for safety topics such as allergies, don't rely on the instruction alone; limit it with what the tool returns too (our `get_recipe` returns the allergens and a "check the labels" note).

**Evaluation:** test the voice agent too. Build an evaluation set of recorded questions that checks the tool calls and answers (`adk eval` in ADK).

**Going further:** to show tool results as rich UI, look at A2UI. The ADK dev UI can render A2UI messages; a countdown timer still needs code in the browser.

## Clean-up

**Goal:** leave nothing that costs money.

```bash
./lab/cleanup.sh
```

It deletes the Cloud Run service, the built images and the uploaded sources. If the project has other Cloud Run services, it leaves the shared image repository and bucket alone and deletes only what belongs to `sous-chef`.

If the project was only for this workshop, you can delete it entirely:

```bash
gcloud projects delete PROJECT_ID
```

## Troubleshooting

**No mic or camera permission.** Click the lock (or settings) icon left of the address bar → Microphone/Camera → Allow, then reload. On macOS also check System Settings → Privacy & Security → Microphone/Camera → Chrome is on.

**The agent hears itself and interrupts itself.** Put on headphones. The page turns on echo cancellation, but that isn't enough when the speaker and mic are close.

**Web Preview is blank or "couldn't connect".** Is the server running (a `Uvicorn running` line)? Is it on port 8080? In the Web Preview menu use **Change port** and pick 8080.

**`gemini-3.8-live is not supported in the generateContent API`.** You typed a message in `adk web`. Click the phone icon and talk.

**429 / RESOURCE_EXHAUSTED.** Quota hit. Wait a minute and close open sessions (close tabs). A new project has a quota of 1000 sessions at once for `gemini-3.8-live` in `us-central1`, so a 429 is usually brief.

**404 / model not found.** `.env` must have `GOOGLE_CLOUD_LOCATION=us-central1` and `LIVE_MODEL=gemini-3.8-live`. `global` doesn't work. Run `./lab/setup.sh` again to fix it.

**`PERMISSION_DENIED` (deploy).** The permission is still spreading; wait 2 minutes and try again. If it persists, run `./lab/setup.sh` again.

**WebSocket closed / "Bağlantı kapandı" (connection closed).** Happens when the tab goes to the background or the network changes. Tap the mic button again; if a recipe is on screen, the agent is told which step you were on. A session also ends by itself after 15 minutes. If the server log shows `rejected origin`, make sure you opened the page from the server's own address.

**I fell behind.** `./lab/step.sh N` loads that step's code. If there's no `.env`, it runs setup first.

## Links

- Code: [github.com/omarcevi/voice-cooking-assistant](https://github.com/omarcevi/voice-cooking-assistant)
- Live demo: [omarcevi.dev/demos/voice-cooking-assistant](https://omarcevi.dev/demos/voice-cooking-assistant)
- ADK live (bidi-streaming) docs: [adk.dev/live](https://adk.dev/live/)
- ADK release notes: [github.com/google/adk-python/blob/main/CHANGELOG.md](https://github.com/google/adk-python/blob/main/CHANGELOG.md)
- WebSockets on Cloud Run: [cloud.google.com/run/docs/triggering/websockets](https://cloud.google.com/run/docs/triggering/websockets)
- Everything verified for this workshop, with versions and measurements: `docs/VERIFIED.md` in the repo

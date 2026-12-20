# Verified facts

Everything the workshop relies on, checked against the installed source or a real call.
Checked on 19 Dec 2026 in the instructor's project, region `us-central1`.

## Versions

| Package | Version | Source |
|---|---|---|
| google-adk | 2.17.1 (latest on PyPI on 19 Dec; 1.40.0 of 18 Dec is the 1.x maintenance line) | `uv.lock` |
| google-genai | 3.12.0 | `uv.lock` |
| fastapi / uvicorn | 0.168.3 / 0.58.0 | `uv.lock` |
| Python | 3.13 | `uv sync` |

Changelog: https://github.com/google/adk-python/blob/main/CHANGELOG.md
Live docs: https://adk.dev/live/

## Model and backend

- `gemini-3.8-live` answers over the Live API on Agent Platform (Vertex AI) in `us-central1`,
  with `GOOGLE_GENAI_USE_ENTERPRISE=TRUE`, `GOOGLE_CLOUD_PROJECT`, `GOOGLE_CLOUD_LOCATION`.
  Read in `google/genai/_api_client.py` (`GOOGLE_GENAI_USE_ENTERPRISE` wins over `GOOGLE_GENAI_USE_VERTEXAI`).
- ADK 2.17.1 still has `LlmAgent.DEFAULT_LIVE_MODEL = 'gemini-live-2.5-flash-native-audio'`
  (`google/adk/agents/llm_agent.py:287`). We always pass the model; `LIVE_MODEL` env var, default `gemini-3.8-live`.
- `gemini-3.8-live` is live-only: a `generateContent` call returns
  `400 INVALID_ARGUMENT ... gemini-3.8-live is not supported in the generateContent API`.
  In `adk web`, **typing a message** goes through `generateContent` and shows this error. Attendees must talk, not type.
- No `thinking_config` / `thinking_level` is sent anywhere.

## ADK APIs used (file:line in `google/adk`)

| API | Where |
|---|---|
| `Gemini(model=, speech_config=)` | `models/google_llm.py:192`, applied in `connect()` at `:669` |
| `BaseTool.behavior` (`types.Behavior.NON_BLOCKING`) | `tools/base_tool.py:101`; `FunctionTool.__init__` has no `behavior` arg, so set the attribute |
| `LiveRequestQueue.send_realtime / send_content / close` | `live/live_request_queue.py` (also exported from `google.adk.agents`) |
| `Runner.run_live(user_id=, session_id=, live_request_queue=, run_config=)` | `runners.py:1762` |
| `RunConfig` fields: `streaming_mode`, `response_modalities`, `input_audio_transcription`, `output_audio_transcription`, `session_resumption`, `context_window_compression`, `save_live_blob` (default `False`) | `agents/run_config.py` |
| `RunConfig.enable_live_context_updates` (new in 2.17.0, default `True`) | `agents/run_config.py:201` |
| `adk web --allow_origins "*"` disables the DNS-rebinding host guard, needed behind Cloud Shell Web Preview | `cli/api_server.py:308-365` |

## Real-model results (Turkish)

| Test | Result |
|---|---|
| Text turn, connect to first audio | 3.7 s first turn, ~0.6 s later turns |
| Turkish speech in (macOS `say -v Yelda`, 16 kHz PCM) | Transcribed word for word; answer starts ~1.8 s after speech ends |
| Allergy question before suggesting | Yes, every run |
| `find_recipe` with `NON_BLOCKING` | Says "Bakıyorum..." then reads names and what is missing |
| `get_recipe`, `set_timer`, `convert_units` | Called with correct args (`2 su bardağı -> ml = 400`) |
| Barge-in by voice mid-answer | `interrupted` event at once; next answer handles the correction |
| Voice setting | Median pitch: Kore 203 Hz, Puck 108 Hz, Charon 94 Hz, so the setting changes the voice |
| `adk web` `/run_live` socket with Turkish audio | Works: transcript, tool call, audio back |

## adk web (2.17.1 Dev UI)

- Agent picker lists only `sous_chef` (folders without an agent are skipped).
- Live session starts with a **phone (call) icon**, not a mic icon. A camera icon sends 1 JPEG/s.
- No way to send a photo from a file during a live session. No context window compression. So Step 4 uses our own page.
- **Mic in Cloud Shell Web Preview (Chrome): works.** Tested by the instructor on 19 Dec 2026 with a minimal
  `gemini-3.8-live` agent and `uvx --from google-adk==2.17.1 adk web --port 8080 --allow_origins "*"`.
  Step 1 stays on Cloud Shell + `adk web`.
- A Cloud Shell that was unused for a while took about 70 s to start (disk unarchive). Ask attendees to open it early.

## Our server (`server/main.py`), real model, 19 Dec 2026

| Test | Result |
|---|---|
| Photo (JPEG) then spoken question "Fotoğrafta ne görüyorsun?" | Correct: "üç domates ve iki yumurta" |
| Bad image (wrong type / not JPEG) | Rejected with `{"type":"error","message":"bad_image"}`, session continues |
| Barge-in by voice | `interrupted` reaches the browser at once, then the corrected answer |
| Camera at 1 JPEG/s for 150 s, question at 160 s, **with** compression | Session alive at 175 s, answers correctly, no reconnect |
| Same **without** compression (`NO_COMPRESSION=1`) | Also alive at 175 s. The 2-minute audio+video limit did not cut this session. We keep compression on anyway, as the docs require it for longer sessions. |
| Page in Chrome (macOS) | Loads with no console errors; audio worklets register |

## Cloud Run

- `gcloud run deploy sous-chef --source . --region us-central1 --env-vars-file lab/env.yaml --allow-unauthenticated --timeout 3600 --max-instances 2`
  took **73 s** on 19 Dec 2026 in a project where the image repo and source bucket already existed.
  A brand-new project also creates both on the first deploy; not yet timed.
- WebSockets work on Cloud Run: photo, voice and `set_timer` tested over `wss://`.
- Cloud Run reserves URL paths ending in `z` (`/healthz` returns Google's own 404). The health check is `/health`.
- The `cloud-run-source-deploy` image repo and `run-sources-PROJECT-REGION` bucket are shared by every `--source`
  deploy in the region. `cleanup.sh` deletes them whole only if no other Cloud Run service remains;
  otherwise it removes only sous-chef's images and sources. Tested: `budget-guard` and other images untouched.
- `setup.sh`: 13 s on an already-set-up project; second run is a no-op.

## Brand-new project (20 Dec 2026)

- New project, billing linked, no APIs enabled. `./lab/setup.sh`: **40 s**, all ✅, model answers.
- Live quota on a new project: `BidiGenContentConcurrentReqsPerProjectPerBaseModel` for `gemini-3.8-live`
  in `us-central1` = **1000** concurrent sessions.
- First `gcloud run deploy --source` ~1 min after `setup.sh` **failed**: `PERMISSION_DENIED ... could not resolve source`
  for the compute service account. The `roles/run.builder` grant was present; it had not propagated yet.
  The same command a few minutes later succeeded in **74 s** (including creating the image repo).
  `setup.sh` now warns when it grants a role. Attendees run setup before 11:15 and deploy ~50 min later, so they should not hit it.
- `cleanup.sh -y` on that project: service, image repo and source bucket all deleted; nothing listed afterwards.
- Run from macOS with the gcloud CLI, not from a fresh Cloud Shell (instructor asked not to drive Cloud Shell).

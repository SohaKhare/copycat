# CopyCat backend

FastAPI service (`backend/src/backend/`) that learns skills from demonstrations and executes them.

## Run

```bash
cd backend
uv sync
uv run uvicorn backend.main:app --reload --app-dir src   # http://localhost:8000, docs at /docs
```

Copy `.env.example` to `.env` first. Requires Python ≥ 3.13, and `npx` (Node) for the browser executor (`@playwright/mcp`). Logs go to `log.txt` (see `logging_setup.py`). Uploads and extracted frames are written to `uploads/` and `frames/` in the working directory.

## Tests

```bash
cd backend
uv run --group dev pytest
uv run python -m backend.evals              # fixed task suite: success rate + latency (no API key needed)
```

Covers the workspace setting (validation, precedence, persistence) and the Windows/macOS file executors (path traversal, symlink escape, overwrite protection, plan failure handling). No API keys or Supabase needed.

## Bring your own AI key

Open **Settings → AI providers** and add any provider: Gemini, OpenAI, Anthropic, Groq, OpenRouter, Mistral, DeepSeek, xAI, Ollama (local) or any OpenAI-compatible server (LM Studio, vLLM, Together…). Each key gets a test call before it is saved, so a typo is caught immediately.

- **Order = priority.** The first provider is primary; if it errors or hits a rate limit the next one is tried. Keys from `backend/.env` are still honoured and sit after the ones you add.
- **Storage.** Saved to `backend/.copycat/providers.json` (mode 600, gitignored). The API only ever returns a masked hint such as `…a1b2`.
- **How it routes.** Gemini uses the native SDK (with model fallback); all others go through [LiteLLM](https://docs.litellm.ai) as `<provider>/<model>`. Each provider has its own model; `RESOLVER_MODEL`/`PLANNER_MODEL`/`ANALYSIS_MODEL` apply to Gemini providers only when you leave the model blank.
- **Requirements.** Teaching from video needs a **vision** model. Browser skills need a model with **tool calling** (the primary provider runs the browser agent). Spoken input works with Gemini, OpenAI or Groq; spoken replies with Gemini or OpenAI. Without those, voice degrades to text.
- **Warnings.** If LiteLLM's model registry says a model lacks image or tool support, the provider shows a ⚠ note in Settings. If a call fails for that reason, the error message says so (e.g. "choose a vision-capable model"). Unknown or local models get no warning.

## Environment (`backend/.env`)

| Variable | Purpose |
| --- | --- |
| `SUPABASE_URL`, `SUPABASE_SECRET_KEY` | **Required.** Process fails at import without them. The same project also does sign-in (see Auth). |
| `AUTH_DISABLED=true` | Skip sign-in: every request is one anonymous local user and data is not scoped. Single-user dev only; pair with `NEXT_PUBLIC_AUTH_DISABLED=true` in the frontend. |
| `GEMINI_API_KEY`, `GEMINI_API_KEY_2…N`, or `GEMINI_API_KEYS` (comma-separated) | Optional now — you can add providers in Settings instead. Gemini keys, tried in order on 429/5xx. |
| `GROQ_API_KEY`, `GROQ_MODEL` | Optional; treated as a provider placed after Gemini (Groq Whisper is used for speech-to-text). |
| `ANTHROPIC_API_KEY`, `OPENAI_API_KEY`, `MODEL_NAME` | Optional alternative models for the browser agent (`gemini/…`, `groq/…`, `anthropic/…`, `openai/…`). |
| `ANALYSIS_MODEL`, `RESOLVER_MODEL`, `PLANNER_MODEL`, `SPEAKABLE_MODEL`, `STT_MODEL`, `TTS_MODEL`, `TTS_VOICE` | Per-task model overrides (defaults: `gemini-3.1-flash-lite`, STT `gemini-flash-latest`, TTS `gemini-2.5-flash-preview-tts`, voice `Kore`). |
| `GEMINI_TEXT_MODEL`, `GEMINI_BROWSER_MODEL` | Used by `env_config` for resolver/planner and browser agent defaults. |
| `COPYCAT_WORKSPACE` | Default workspace folder for file operations (default `~/CopyCatWorkspace`). Overridden by the folder saved in Settings. |
| `CORS_ALLOWED_ORIGINS` | Comma-separated browser origins (default `localhost:3000`). |
| `BROWSER_PREWARM=true` | Start the Playwright MCP session at boot. |
| `SHOW_BROWSER=true` | Headed browser instead of headless. |
| `BROWSER_CDP_ENDPOINT` | Attach to an already-running Chrome (`--remote-debugging-port`). |
| `BROWSER_PROFILE_DIR` | Persistent profile dir (default `~/.cache/copycat-browser-profile`). |
| `PLAYWRIGHT_MCP_VERSION`, `PLAYWRIGHT_MCP_CONNECT_TIMEOUT` | Playwright MCP version (default 0.0.79) and connect timeout (60s). |

## Modules

```text
main.py                  FastAPI app, all HTTP routes, error mapping (429 quota, 503 Gemini down)
env_config.py            .env loading, key/model selection, CORS origins
ai/providers.py          BYOK provider store (saved + env), presets, key masking
ai/llm.py                call_llm(): ordered failover across providers (Gemini native, others via LiteLLM)
ai/gemini_client.py      call_gemini() entry point (delegates to call_llm); Gemini model fallback + retry
ai/gemini.py             analyze_frames (video → candidate skills), analyze_description (text → skills)
ai/environment.py        OS-aware environment choices for teach prompts + normalisation (mac teaches `macos`, not `windows`)
ai/skill_resolver.py     command + accepted skills → ordered list of skills with parameters
ai/planner.py            skill → ExecutionPlan (Gemini for OS skills; no LLM call for browser plans)
ai/orchestrator.py       run resolved skills in order; stop on first failure; merge consecutive browser skills
ai/user_reply.py         text / speakable / modality reply contract; reply_polish.py tightens wording
ai/voice.py              transcribe (Groq Whisper → Gemini), summarize_for_speech, Gemini TTS → WAV
ai/retry.py              tenacity backoff for transient Gemini errors
video/processor.py       OpenCV: one frame per second
video/privacy.py         RapidOCR + regex detection, black-box redaction written to frames/<id>/redacted/
executors/router.py      plan.environment → windows | macos | browser (OS must match for non-browser)
workspace.py             user-chosen workspace folder (saved setting → COPYCAT_WORKSPACE → ~/CopyCatWorkspace)
executors/windows.py     sandboxed file ops (find/create/rename folder, find/move/copy/rename file, move every file matching a pattern, zip, delete-to-trash, verify_exists)
ai/skill_check.py        teach-time check of file skills against the real verbs; one repair attempt, then review-screen warnings
executors/browser_policy.py  per-run limits for browser skills: only sites the skill/request names, http(s) only, no file uploads (`BROWSER_DOMAIN_POLICY=enforce|warn|off`)
ai/success_check.py      checks a browser run against the skill's "done when" statements (needs the success_criteria column from supabase/schema.sql to store them)
ai/repair.py             after a failed run, proposes a new version of one skill step (the user accepts it; never adds new websites)
ai/plan_preview.py       which steps change files; read-only preflight warnings (missing source, outside workspace); pauses browser runs that cross sites or may send/delete
evals/voice.py           scripted-speech tests of live voice against the real model (`python -m backend.evals.voice`, macOS)
voice/confirmation.py    spoken go-ahead for voice commands that change files
voice/turn_guard.py      catches turns where the live model talks instead of calling a tool
executors/fileops.py     shared file verbs, undo journal; trash older than 30 days is purged at startup
pending_runs.py          previewed plans waiting for Run (in memory, single-use, expiring)
evals/                   fixed task suite (20 tasks: real work, undo-restores-start, refused-and-unchanged safety tasks)
executors/fileops.py     shared by macOS/Windows: new verbs, per-step verification, undo journal, stop-at-first-failure runner
executors/macos.py       same verbs
executors/browser*.py    Google ADK LlmAgent + Playwright MCP toolset; browser_permission.py blocks
                         risky clicks (delete/pay/send/checkout…); stealth_init.js, clipboard_tool.py
storage/skills.py        Supabase `skills` CRUD
storage/execution_history.py   Supabase `execution_history`
storage/chats.py         Supabase `chats` + `chat_messages`
storage/profile.py       Supabase `user_profiles` (remembered facts)
ai/chat_memory.py        Chat context building, compaction into a summary, fact extraction + secret filter
voice/command_bridge.py  run_command(): resolve → orchestrate → reply (the /execute pipeline)
voice/live_agent.py      Desktop Gemini Live + PyAudio session (experimental, not used by the web app)
scripts/test_composition.py    Manual multi-skill composition checks
```

## Auth

Sign-in is a Supabase Auth **magic link**, done by the frontend. It sends the session's access token as `Authorization: Bearer <jwt>`. [`auth.py`](src/backend/auth.py) asks Supabase to validate the token (`auth.get_user`), so it works with both legacy and asymmetric JWT keys and needs no extra secret. Verified tokens are cached for 60 s.

- Every route requires a valid token except `GET /` and `GET /health` (the dependency is registered on the whole app, so new routes are protected by default). Missing/invalid token → `401`; Supabase unreachable → `503`.
- Endpoints that touch data take `user: User = Depends(current_user)` and pass `user.id` to `storage/`, whose functions require a keyword-only `user_id` and filter every query by it (a forgotten argument is a `TypeError`, not a leak). Voice sessions and `run_command` carry the id too.
- `AUTH_DISABLED=true` turns this off (`user.id` is `None`, no scoping).
- `/settings/*` (AI keys, workspace folder) is machine-level state, but still needs a signed-in user.

## API

| Method & path | Description |
| --- | --- |
| `GET /`, `GET /health` | Liveness (the only routes that need no token). |
| `POST /upload-video` | multipart `file` (video/*) + `privacy_filter` (default `true`). Extracts frames, redacts, analyzes, saves **pending** skills. Returns `frames_extracted`, `privacy_filter_applied`, `privacy_regions_redacted`, `analysis`, `saved_skills`. |
| `POST /teach-skill` | Body `{command}` or `{audio_b64, audio_format, modality}`. Creates pending skills from a described workflow. |
| `GET /skills`, `GET /skills/{id}` | List / fetch skills. |
| `PUT /skills/{id}` | Edit name, description, steps, environment. |
| `POST /skills/{id}/accept`, `/reject`, `/tested` | Status changes. |
| `DELETE /skills/{id}` | Delete. |
| `POST /resolve-skill` | Dry-run resolution of a text command. |
| `GET/POST /chats`, `DELETE /chats/{id}`, `GET /chats/{id}/messages` | List / create / delete chats; read a chat's messages. |
| `POST /chats/{id}/message` | Same body as `/execute`. Runs the command with chat context (facts + summary + recent messages), saves the user and assistant messages, titles the chat from its first message, and schedules compaction in the background. Nothing is saved if the run fails. Returns the `/execute` payload plus `chat`, `user_message`, `assistant_message`. With `"preview": true`, a plan that changes files is **not run**: it comes back as `{needs_confirmation, token, preview: {plans}}` (steps plus preflight warnings) and nothing is saved. Read-only and browser plans run straight away. |
| `POST /chats/{id}/confirm` `{token}` | Run exactly the previewed plan (no second planning call), then save the turn. Tokens are single-use, per user and chat, held in memory for 15 minutes. |
| `DELETE /chats/{id}/pending/{token}` | Drop a previewed plan. |
| `GET /memory`, `DELETE /memory/{fact_id}`, `DELETE /memory` | What CopyCat remembers about you; forget one fact or everything. |
| `POST /execute` | Body `{command}` or `{audio_b64, audio_format, modality: "text"\|"voice"}`. Resolve → plan → execute → log. Returns `resolved_skills`, `skill_runs`, `execution_plan/result/history`, `reply`, `text`, `speakable`, `modality`, `audio_b64`/`audio_mime` (voice only), `stopped_at_order`. |
| `GET /execution-history`, `GET /execution-history/{id}` | Run records (file runs include per-step results). |
| `POST /execution-history/{id}/undo` | Reverse a file run, newest step first. Skips anything that changed since and says why. |
| `POST /execution-history/{id}/resume` | Re-run a failed file run from the failed step, as a new record. |
| `GET/POST /settings/providers`, `POST /settings/providers/{id}/primary`, `DELETE /settings/providers/{id}` | Manage BYOK providers. POST body `{kind, model, api_key, base_url}`; the key is tested first (`verify: false` skips). Keys are never returned. |
| `GET /settings/workspace`, `PUT /settings/workspace` | Read / change the folder file skills may touch. Body `{path}` (absolute). Rejects roots, the home directory itself and files; creates the folder. Saved to `backend/.copycat/settings.json`. |
| `GET /test-gemini` | Smoke test. |
| `POST /voice/start`, `/voice/stop` | Start/stop the experimental local Gemini Live session. A spoken command that changes files is planned, read aloud with its warnings, and runs only after a clear spoken yes (checked against the transcript, not just the model's say-so); no or silence cancels. |

## Chat context and memory

[`ai/chat_memory.py`](src/backend/ai/chat_memory.py). Each chat turn passes the resolver a text context made of: remembered **facts**, the chat's **summary** of older messages, and the **recent messages** not yet summarized. Once 6 messages have piled up outside the newest 10, one model call (`CHAT_MEMORY_MODEL`, default the resolver model) folds them into `chats.compacted_summary`, advances `chats.summarized_count`, and extracts lasting facts into `user_profiles.facts`. This runs as a background task and never fails a command. Facts that look like secrets (password, key, token, PIN, card/ID-like numbers) are dropped even if the model returns them; at most 30 facts are kept. Context only guides the resolver (e.g. "the same folder again"); it does not change what a skill does.

## Data model (Supabase)

Create the tables by running [`supabase/schema.sql`](../supabase/schema.sql) once in the Supabase SQL Editor (idempotent). Then put the project URL and **secret/service** key in `.env`.

- `skills`: `id (uuid), user_id, name, description, steps (jsonb), environment (windows|macos|browser; unconstrained), confidence, status (pending|accepted|rejected), tested, created_at`
- `chats`: `id, user_id, title, compacted_summary, summarized_count, created_at, updated_at`; `chat_messages`: `id, chat_id (cascade), user_id, role, content, speakable, modality, resolved_skill_ids, meta, created_at`; `user_profiles`: `user_id (unique), facts (jsonb list of {id, text, created_at}), updated_at`.
- `execution_history`: `id (uuid), user_id, command, skill_id, skill_name, environment, success, execution_plan (jsonb), execution_result (jsonb), created_at` — `skill_id` has no foreign key, so deleting a skill keeps its history.

Both tables have `user_id uuid references auth.users(id) on delete cascade`. RLS is enabled with policies that let a signed-in user touch only their own rows. The backend uses the secret key (bypasses RLS) and scopes queries itself. Rows created before auth have `user_id = null` and are hidden once auth is on; the comments in `schema.sql` show how to assign them to your user.

## How a command runs

1. `run_command` loads accepted skills; none → friendly "no skills" reply.
2. `resolve_skills` asks Gemini for 0..N skills (`order`, `parameters`, `match_confidence`); unknown IDs are discarded.
3. `orchestrate_skills` plans each skill. Windows/macOS plans come from Gemini; browser plans carry the goal plus demonstrated steps and are interpreted live by the ADK agent. Several browser skills are merged into one compound plan on a shared browser session.
4. Each result is saved to `execution_history`; a failure stops the chain and the reply names the failed step.
5. For `modality=voice`, the reply is condensed to one sentence and synthesized to WAV; a TTS failure degrades to text.

## Voice settings

`VOICE_BARGE_IN=true` lets you interrupt CopyCat while it is speaking. Use it with headphones only: with speakers it hears itself. Off by default.

`VOICE_MODEL` picks the Gemini Live model (default `gemini-4-live`). After changing it, run `python -m backend.evals.voice`.

A dropped call reconnects on its own and keeps the conversation. A plan that was waiting is read again and needs a new yes. Retries stop after about 15 seconds without a connection.

# CopyCat

**Teach AI by showing.** Record a workflow once (or describe it by voice/text), CopyCat turns it into a reusable *skill*, and you re-run it later with a spoken or typed command.

```text
Teach  → screen recording (or spoken/typed description)
       → frames every 1s → privacy redaction → Gemini analysis
       → candidate skill saved to Supabase (status: pending)
Review → accept / reject / edit on the My Skills page
Run    → command (text or voice) → resolve 1..N skills → plan → execute → reply (+ speech)
```

| Part | Stack | Docs |
| --- | --- | --- |
| `backend/` | Python 3.13, FastAPI, Gemini + LiteLLM (any provider), Google ADK + Playwright MCP, Supabase, OpenCV, RapidOCR | [backend/README.md](backend/README.md) |
| `frontend/` | Next.js 16 (App Router), React 19, Tailwind 4, TypeScript | [frontend/README.md](frontend/README.md) |

Other docs: [docs/ROADMAP.md](docs/ROADMAP.md) (phase plan with current status), [frontend/DESIGN.md](frontend/DESIGN.md) (visual system).
`frontend/FRONTEND_SPEC.md` and `frontend/PHASE_1_INSPECTION.md` are historical build-time documents.

## Quick start

Prerequisites: [uv](https://docs.astral.sh/uv/), Node 20+, a Supabase project (run [supabase/schema.sql](supabase/schema.sql) in its SQL Editor; its Email provider handles magic-link sign-in), an API key for any AI provider (added in the app's Settings or in `backend/.env`).

```bash
# Backend (http://localhost:8000)
cd backend
cp .env.example .env   # add Supabase (AI keys can be added later in Settings); create tables with ../supabase/schema.sql
uv sync
uv run uvicorn backend.main:app --reload --app-dir src
```

```bash
# Frontend (http://localhost:3000)
cd frontend
cp .env.example .env.local   # add the Supabase URL + anon key for sign-in
npm install
npm run dev
```

Open <http://localhost:3000>, click through to `/app`, sign in with your email (magic link; add `http://localhost:3000` under Supabase → Authentication → URL Configuration), teach a skill, accept it, then run it from the dashboard.

## Current implementation (summary)

- **Teach** from a video upload (`POST /upload-video`) or a spoken/typed description (`POST /teach-skill`).
- **Privacy filter** (on by default): local OCR (RapidOCR) finds emails, phone numbers, SSN/card/ID-like numbers and password labels in frames and covers them with black boxes before any frame goes to Gemini.
- **Sign-in**: passwordless magic link (Supabase Auth); every API route requires a valid token, and skills/history are scoped to the signed-in user.
- **Chat & memory**: conversations with context. Each turn the resolver sees your last messages, a model-written summary of older ones (compacted past 10 messages) and lasting facts CopyCat remembers about you (name, preferred folders; never passwords or other secrets). **New chat** starts clean; facts are listed and can be forgotten in Settings.
- **Skill review**: pending → accepted/rejected, edit, mark tested, delete.
- **Run** (`POST /execute`): Gemini resolves one *or several* accepted skills with order and parameters; the orchestrator plans and runs them in sequence, stopping at the first failure; every run is stored in `execution_history`.
- **Executors**: `windows` and `macos` (sandboxed workspace file operations), `browser` (Google ADK agent driving Playwright MCP).
- **Replies**: every response carries `text`, `speakable`, `modality`; voice turns also return synthesized WAV audio.
- **Bring your own key**: add any AI provider (OpenAI, Anthropic, Gemini, Groq, OpenRouter, Ollama, any OpenAI-compatible server…) in Settings; ordered failover between them.

See the [backend](backend/README.md) and [frontend](frontend/README.md) READMEs for details, and [docs/ROADMAP.md](docs/ROADMAP.md) for what is not built yet (form-fill skill type, Sarvam voice).

## Known limitations

- Sign-in is a Supabase magic link; skills and history are private per user. Settings (AI keys, workspace folder) are per machine, not per account. For a quick single-user run without sign-in set `AUTH_DISABLED=true` (backend) and `NEXT_PUBLIC_AUTH_DISABLED=true` (frontend).
- File skills run in a workspace folder you choose in **Settings** (default `~/CopyCatWorkspace`). Linux has no file executor.
- Context lives in **Chat** (`/app/chat`). Dashboard commands (`POST /execute`) are one-shot and stateless. Memory facts are extracted by the model, so they can be imperfect; review them in Settings.
- Intended distribution is clone-and-run (judges/developers), not a hosted app: file operations need the backend on the user's own machine.

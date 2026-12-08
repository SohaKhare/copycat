# CopyCat frontend

Next.js 16 (App Router) · React 19 · Tailwind CSS 4 · TypeScript. Visual system: [DESIGN.md](DESIGN.md).

## Run

```bash
cp .env.example .env.local   # NEXT_PUBLIC_API_URL=http://localhost:8000
npm install
npm run dev                  # http://localhost:3000
npm run build && npm run lint
```

`NEXT_PUBLIC_API_URL` makes the browser call the FastAPI backend directly (backend CORS must allow the origin). If it is unset, requests go through the `/api-backend/*` proxy route handlers (`src/app/api-backend/`), which use a long-timeout undici agent (default 300s, Vercel Hobby limit; tune with `BACKEND_PROXY_MAX_DURATION_SEC` / `BACKEND_PROXY_TIMEOUT_MS`).

## Routes

| Route | Purpose |
| --- | --- |
| `/` | Landing page (`components/landing/*`). |
| `/app` | Dashboard: voice/text command box (`VoiceCommand`) → `POST /execute`; shows resolved skills, per-skill run results, reply text, and plays returned audio for voice turns. Supports `?command=` deep link. Recent activity and skills previews load live data (`DashboardPreviews`). |
| `/app/teach` | Teach by video upload (progress, privacy toggle) or by voice/text description (`TeachUpload`, `TeachVoice`); `TeachSuccess` reviews candidate skills and offers "try saying this". |
| `/app/skills` | List, accept, reject, edit, expand details of skills. |
| `/app/activity` | Execution history with expandable details. |
| `/app/settings` | AI providers (bring your own key), workspace folder (PUT /settings/workspace) and "Hide personal details in recordings" toggle (stored in `localStorage`, default on; sent as `privacy_filter` on upload). |

## Code map

```text
src/lib/api.ts            Typed client: getSkills, getSkill, acceptSkill, rejectSkill, editSkill, resolveSkill,
                          teachSkill, executeCommand, getExecutionHistory, uploadVideo (XHR with progress)
src/lib/use-mic-recorder.ts, audio.ts   MediaRecorder capture → WAV → base64 sent to the backend (Gemini/Groq STT)
src/lib/privacy-settings.ts             Privacy toggle + copy
src/lib/backend-fetch.ts, proxy-config.ts   Server-side proxy helpers (forward the Authorization header)
src/lib/supabase.ts       Supabase client (magic-link sign-in, access token, sign-out)
src/app/login/            Magic-link sign-in page; src/components/app/AuthGate.tsx guards /app/*
src/components/chat/      ChatView: chat list + New chat, message thread, text/voice composer (/app/chat)
src/components/settings/MemoryCard.tsx   "CopyCat remembers" list with Forget
src/components/app/       AppShell, SidebarNav, PageHeader, VoiceCommand, VoiceComposer
src/components/teach/     Upload and voice teaching flows, success/review screen
src/components/ui/        Button, Card, Badge, Input, Container, Icons, Markdown
```

## Not implemented

Form-fill skills, theme switching, Sarvam voice.

`FRONTEND_SPEC.md` and `PHASE_1_INSPECTION.md` are the original build specification and the initial inspection report; they describe how the frontend was planned, not its current state.

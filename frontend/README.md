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
| `/` | Landing page (single file `app/page.tsx`). |
| `/app` | Chat (home): text/voice composer → `POST /chats/{id}/message`; recent chats live in the sidebar. Plans that change files appear first as a preview card (`PlanPreviewCard`: steps, paths, warnings, **Run** / **Cancel**); replies have **Show steps and undo** (`RunStepsToggle`). Supports `?ask=` prefill. |
| `/app/teach` | "New skill": teach by video upload (progress, privacy toggle) or by voice/text description (`TeachUpload`, `TeachVoice`); `TeachSuccess` reviews candidate skills and offers "try saying this". |
| `/app/skills` | List, accept, reject, edit, expand details of skills. |
| `/app/activity` | Execution history; expand a file run to see each step (done, failed, checked), **Undo this run** and **Resume from step N** (`components/activity/RunSteps.tsx`). |
| `/app/settings` | Side sections: Safe runs ("Ask before changing files", on by default, stored in `localStorage`), Appearance (light/dark/system), AI providers (bring your own key), workspace folder (PUT /settings/workspace) and "Hide personal details in recordings" toggle (stored in `localStorage`, default on; sent as `privacy_filter` on upload). |

## Code map

```text
src/lib/api.ts            Typed client: getSkills, getSkill, acceptSkill, rejectSkill, editSkill, resolveSkill,
                          teachSkill, executeCommand, getExecutionHistory, uploadVideo (XHR with progress)
src/lib/use-mic-recorder.ts, audio.ts   MediaRecorder capture → WAV → base64 sent to the backend (Gemini/Groq STT)
src/lib/privacy-settings.ts             Privacy toggle + copy
src/lib/backend-fetch.ts, proxy-config.ts   Server-side proxy helpers (forward the Authorization header)
src/lib/supabase.ts       Supabase client (magic-link sign-in, access token, sign-out)
src/app/login/            Magic-link sign-in page; src/components/app/AuthGate.tsx guards /app/*
src/components/chat/      ChatView: message thread, run cards, suggestion chips, composer (/app)
src/components/settings/MemoryCard.tsx   "CopyCat remembers" list with Forget
src/components/app/       AppShell, SidebarNav, ChatsProvider, PageHeader, VoiceComposer
src/components/teach/     Upload and voice teaching flows, success/review screen
src/components/ui/        Button, Card, Badge, Input, Skeleton, EmptyState, ErrorBanner, Icons, Markdown
```

## Not implemented

Form-fill skills, theme switching, Sarvam voice.

`FRONTEND_SPEC.md` and `PHASE_1_INSPECTION.md` are the original build specification and the initial inspection report; they describe how the frontend was planned, not its current state.

# CopyCat — product plan

_Draft. Research on competitors comes from web searches (vendor blogs and arXiv abstracts); treat positioning claims as directional._

## 1. The problem

People repeat the same digital chores (organise files, fill the same form, move data between sites) that are too small or too personal to justify building automation. Existing tools need either **code / flow-building skills** or **an API**. CopyCat's bet: *show it once, say it later* — a voice-first assistant that learns a workflow from a demonstration and re-runs it with new parameters.

Target user: a non-technical individual (student, freelancer, small-office worker) with recurring desktop + browser chores.

## 2. Landscape

| Category | Examples | What they do well | Gap CopyCat can fill |
| --- | --- | --- | --- |
| API workflow builders | n8n, Zapier, Make | Reliable, huge integration catalogue, self-host (n8n) | Need APIs and flow-building; weak/no local desktop UI automation; n8n is developer-oriented |
| RPA / desktop recorders | Power Automate Desktop, UiPath | Drive Windows apps that have no API; recorder + replay | Enterprise-heavy, brittle selectors, flow editor to maintain, not voice-first or conversational |
| Agentic computer-use | OpenAI Operator/CUA, Claude computer use, Gemini computer use, Browser Use, Skyvern | Flexible, no scripting, vision-based | Re-reason every run (slow, costly, non-deterministic); I found no built-in "teach once, save skill" in the big three |
| Demo-to-skill (emerging) | Salesforce GPA, Autotab, ShowUI-Aloha, research (Watch & Learn, Syll, CUA-Skill) | Learn from recordings; GPA makes replayable graphs | Mostly enterprise or research; not consumer, voice-first, or privacy-first |

**Positioning:** *a personal, voice-first, privacy-preserving skill library learned from your own demonstrations*, spanning local files **and** browser, composable ("do A then B").

Differentiators already in the code: multi-skill composition, local OCR redaction before any frame leaves the machine, voice in/out, permission gate on risky browser clicks.

Honest weaknesses: browser skills are re-interpreted by an LLM each run (non-deterministic); file executor only supports 6 verbs; no chat memory; single-model dependence (Gemini/Groq).

Sources: [Zapier n8n vs Power Automate](https://zapier.com/blog/n8n-vs-power-automate/), [Zapier Power Automate vs UiPath](https://zapier.com/blog/power-automate-vs-uipath/), [Salesforce GPA](https://www.salesforce.com/blog/gpa-gui-process-automation/), [ShowUI-Aloha](https://arxiv.org/html/2601.07181), [Watch & Learn](https://arxiv.org/html/2510.04673v3), [Skyvern vs Browser Use](https://www.skyvern.com/blog/browser-use-alternatives/), [Autotab (YC)](https://www.ycombinator.com/launches/Nsm-autotab-the-first-ai-agent-you-onboard-not-integrate).

## 3. How to make it better

1. **Reliability over cleverness.** Save skills as parameterised, verifiable steps (GPA-style); use the LLM to *repair* rather than to *re-plan* every run. Add a "dry run / preview plan" and post-run verification.
2. **Richer demonstration capture.** Optionally record click/keystroke events with the video (ShowUI-Aloha approach) instead of inferring actions only from 1 fps frames.
3. **User-controlled scope** (see §4): the user chooses which folders CopyCat may touch.
4. **Conversation + memory:** chats, profile facts, "use my usual details".
5. **Trust:** redaction preview, run confirmation for destructive steps, audit log, undo for file moves.
6. **Parameterised skills & form-fill** as a first-class skill type.
7. **Cross-platform:** a real Linux executor and a packaged desktop app (the file executor needs local access; a hosted web app cannot reach the user's disk).

> **Decision:** audience is judges and developers, so distribution is a clone-and-run GitHub repo (no hosted app, no installer). Phase A below is implemented: workspace setting, `.env.example`. Packaging (phase G) is deferred.

## 4. Feature: user-chosen file path (implemented)

Today the Windows path is hardcoded (`D:\hackathons\gemini-hackdays\Workspace`) and macOS uses `~/CopyCatWorkspace`. Browsers cannot reveal absolute paths, so the choice must be stored on the backend (which runs on the user's machine).

- Backend: `GET/PUT /settings/workspace` — validates the path (exists or can be created, is a directory, not a system root such as `/`, `C:\`, the home directory itself), persists it (local JSON file first; Supabase `user_settings` once auth exists). Executors and the planner prompt read the current workspace via one `get_workspace()` helper instead of constants. Default `~/CopyCatWorkspace` on every OS.
- Frontend: Settings → "Workspace folder" text input with validation errors and current value; optional native picker once packaged as a desktop app (Tauri/Electron).
- Safety: keep the existing "no path escapes the workspace" check; resolve symlinks; allow multiple workspaces later (named roots) and show the active one in the reply ("moved 4 files in *Documents/Semester*").
- Tests: path traversal, symlink escape, invalid roots, Windows vs POSIX paths.

## 5. Phased plan

| Phase | Goal | Key work | Done when |
| --- | --- | --- | --- |
| A — Foundations (1 wk) | Make it configurable & shippable | Workspace setting (§4), `.env.example` (done), Supabase schema (`supabase/schema.sql`, done), migrations, CI (`.github/workflows/ci.yml`, done), tests for resolver/orchestrator | Fresh clone runs end-to-end from docs; path is user-chosen |
| A2 — BYOK providers | Any AI, user's own key | **Done:** provider store, LiteLLM routing + failover, Settings UI, key masking | Add OpenAI/Anthropic/Ollama key in UI and teach + run a skill |
| B — Auth & data (1 wk) | Multi-user | **Done:** Supabase magic-link sign-in, `user_id` on skills/history, RLS, token check on every route (`AUTH_DISABLED` for single-user). Left: per-user settings in Supabase | Two users cannot see each other's skills |
| C — Chat & memory (1.5 wk) | Conversational product | **Done:** `chats`/`chat_messages`/`user_profiles`, 10-message window + summary, New chat UI (`/app`), remembered facts + Forget (Settings). Left: show a chat's context in the UI; per-user settings in Supabase | Follow-up commands use context |
| UI — Complete UI revamp (1.5–2 wk) | A professional, easy-to-use interface | **Done (v2):** soft warm-neutral light/dark design system, Chat-home shell with recent chats, merged Skills/Teach, sectioned Settings, simplified landing. Left: full accessibility audit. Original scope: (1) Audit the current UI on phone and desktop and list what feels unprofessional or confusing. (2) Pick a new design direction and write it into `frontend/DESIGN.md` (replaces the current warm editorial look if it is not working). (3) Rebuild the app shell and navigation around Chat as the main surface. (4) Redo the core flows: sign-in, teach, review/accept skills, run, activity, settings. (5) One consistent component set with clear loading, empty and error states. (6) Accessibility: contrast, keyboard use, focus, screen-reader labels. (7) Plain-language copy. (8) Responsive from 375 px up. | A first-time user finishes sign-in → teach → run without help; accessibility audit has no serious issues; the same patterns repeat on every screen |
| D — Reliability (2 wk) | Trust the runs | **D1 done:** copy/rename file/zip/delete-to-trash verbs (trash is recoverable, inside the workspace), per-step verification, undo (`POST /execution-history/{id}/undo`), resume from failed step, steps/Undo/Resume in Activity. **D2 done:** plan preview + confirm in chat (runs exactly the shown plan; nothing saved until it runs), preflight warnings, steps/undo from the reply, "Ask before changing files" setting, and a fixed 20-task suite (`python -m backend.evals`, 100%, p50 under 1 ms on the executors; it also fixed an undo gap for nested folders). Voice sessions now read file-changing plans aloud and need a spoken yes too. **Left:** measure end-to-end success including the model's planning (needs API keys), richer verbs beyond files, scheduled runs. Original scope: plan preview/confirm, per-step verification, undo for file ops, richer file verbs (copy, delete-to-trash, zip, rename file), run logs in UI, replay-from-failure | Success rate measured on a fixed task suite |
| E — Form-fill & parameters (1 wk) | Killer use case | `skill_type`, field-level steps, parameter extraction from command/profile | Same form filled with different values |
| F — Capture quality (1–2 wk) | Better skills from demos | Optional event recorder (extension/desktop helper), redaction preview UI, UI-element detection (e.g. UI-DETR) | Fewer wrong steps vs frame-only inference |
| G — Distribution (2 wk) | Real users | Desktop packaging (Tauri/Electron) bundling backend, native folder picker, Linux executor, onboarding | Install-and-run without a terminal |
| H — Polish & evaluation | Demo + metrics | Benchmark suite, cost/latency dashboard, demo script, failure states | Reported success rate, p50 latency |

Out of scope for now: marketplace/sharing of skills (privacy risk), scheduled/triggered runs (consider after D — this is where n8n-style triggers would matter).

## 5b. Next up (from the Dec 2026 research pass)

Ordered by risk and payoff. Status is updated as each lands.

| # | Item | Why (source) | Status |
| --- | --- | --- | --- |
| 1 | **Browser skill safety**: domain limits per run, action checks, then a step preview and confirm for browser skills | Pages can hijack a browser agent mid-task; the defence is deterministic limits, not a smarter model ([BrowseSafe](https://arxiv.org/html/2511.20597v1), [WebTrap](https://arxiv.org/pdf/2605.08310), [Anthropic](https://www.anthropic.com/research/prompt-injection-defenses)) | Done (v1): site limits + preview/confirm for cross-site or risky browser runs. Left: a "first run of this skill" rule, checks on redirects |
| 2 | **Success criteria per skill**: each skill states what "done" looks like and the run checks it (browser skills get the equivalent of file verification) | Skills as contracts with explicit assumptions and success criteria ([ContractSkill](https://arxiv.org/abs/2604.13318), [WebXSkill](https://www.microsoft.com/en-us/research/publication/webxskill-skill-learning-for-autonomous-web-agents/)) | Done (v1) for browser skills; file skills already verify each step. Left: edit criteria on the review screen, check the page itself rather than the final reply |
| 3 | **Failure repair**: when a run fails, offer to re-teach just the failing step instead of showing "Failed" | Self-healing record/replay ([OpenAdapt](https://github.com/OpenAdaptAI/OpenAdapt)) | Done (v1): "Fix a step" on a failed run, shown before and after, saved only on accept. Tried in Activity. Left: combined runs, the chat view |
| 4 | **Voice eval harness**: interruption and tool-call cases, drop buffered audio on barge-in | Voice agents trail text agents; test turn-taking explicitly ([τ-Voice](https://arxiv.org/html/2604.04847v1)) | Done: 8 scripted cases (`python -m backend.evals.voice`); opt-in barge-in. Moved to `gemini-4-live` (the old preview model dropped 3 of 28 sessions with error 1007 and shuts down 2027-03-31). A dropped call reconnects with session resumption; context compression lifts the 15-minute limit. Open: live retest with a real mic still pending |
| 5 | **Skill import/export in SKILL.md format** | Portable skills; catalogs like [Browse.sh](https://browserbase.com/blog/browse.sh) | Not started |
| 6 | **Cross-site skills**: avoid skills tied to one page layout | [PolySkill](https://arxiv.org/html/2510.15863v1) | Idea |
| 7 | **Richer capture**: click/keystroke events alongside video; action inference between frames | [Watch & Learn](https://research.google/pubs/watch-and-learn-learning-to-use-computers-from-online-videos-2/), [ShowUI-Aloha](https://arxiv.org/html/2601.07181) | Idea (see phase F) |

Also still open: a form-fill skill type (phase E), Sarvam voice, voice only works from the desktop CLI, and the unverified UI states (upload progress, mic states, chat "Working on it", Activity across several dates).

## 6. Risks

- **Non-determinism / safety** of LLM-driven browsing → permission gate, confirmations, verification (D).
- **Privacy**: OCR+regex misses things → preview + allowlist mode; keep redaction local.
- **Model/vendor dependence & cost** → provider abstraction already partly in place (Gemini/Groq); track cost per run.
- **Hosted vs local**: file access requires a local component; decide early on the desktop-app path (G).

# CopyCat Design System (v2: soft warm-neutral)

This replaces the earlier "warm editorial" system (cream + burgundy, oversized
headings, many cards). That look worked for a landing page but not for a tool
people use every day. v2 is a calm, compact product UI.

## 1. Principles

1. **Calm and quiet.** Warm off-white surfaces, thin borders, no decoration for its own sake. Colour is reserved for state and the one primary action.
2. **Content first.** The conversation and the user's skills are the product. Chrome (nav, headers, borders) stays small and low-contrast.
3. **One way to do each thing.** One primary button style, one list pattern, one empty state, one error pattern. Repeat them everywhere.
4. **Plain language.** Say "Needs review", not "pending"; "12 steps", not "confidence: low". Errors say what happened and what to do next.
5. **Every state is designed.** Loading, empty, error and success all exist for every screen.
6. **Accessible by default.** WCAG AA contrast, visible focus, full keyboard use, 44px touch targets on mobile, respects reduced motion.

## 2. Colour tokens

All colours are CSS variables defined once in `globals.css`; components use the token, never a hex value. Dark mode swaps the values, not the names.

| Token | Light | Dark | Use |
| --- | --- | --- | --- |
| `--bg` | `#FCF8F2` | `#191817` | App background |
| `--sidebar` | `#F7F1E8` | `#1F1E1C` | Navigation rail |
| `--surface` | `#FFFFFF` | `#232220` | Cards, inputs, message bubbles |
| `--hover` | `#F1E9DD` | `#2C2B28` | Hover and selected rows |
| `--border` | `#E9DFD0` | `#34322F` | Default 1px borders |
| `--text` | `#2B2926` | `#ECEAE6` | Primary text |
| `--text-2` | `#6B665F` | `#A8A29A` | Secondary text |
| `--text-3` | `#9A948B` | `#7C766E` | Hints, timestamps (not for essential text) |
| `--accent` | `#C94A17` | `#FF8D57` | Primary action, links, focus ring, selected state |
| `--accent-soft` | `#FDE9DB` | `#3A2418` | Selected background, info chips |
| `--success` | `#2E7D5B` | `#5DBB92` | Succeeded |
| `--warning` | `#B26A00` | `#E0A340` | Needs attention |
| `--danger` | `#C23B32` | `#F0746B` | Failed, destructive |

Contrast: `--text` and `--text-2` on `--bg`/`--surface` meet 4.5:1; `--accent` on white meets 4.5:1. `--text-3` is for non-essential hints only.

## 3. Typography

One typeface: **IBM Plex Sans** (system sans fallback), chosen over the default-Inter look. **IBM Plex Mono** only for paths, code, step numbers and IDs. No display or serif font.

| Role | Size / line | Weight |
| --- | --- | --- |
| Page title | 24 / 32 | 600 |
| Section title | 16 / 24 | 600 |
| Body (app default) | 14 / 22 | 400 |
| Small, labels | 13 / 20 | 500 |
| Caption | 12 / 16 | 400 |
| Landing hero (landing only) | 44 / 52 | 600 |

Letter-spacing is normal except −0.01em on the page title and hero. Sentence case everywhere (no UPPERCASE labels).

## 4. Spacing, radius, elevation

- 4px base grid: 4, 8, 12, 16, 24, 32, 48.
- Radius: 6px buttons and inputs, 10px cards and panels, full only for avatars and the mic button.
- Elevation: borders do the work. `--shadow-sm: 0 1px 2px rgb(43 41 38 / 6%)` for cards that need lift; `--shadow-pop: 0 8px 24px rgb(43 41 38 / 12%)` for menus and dialogs only.
- Content widths: chat thread 720px, lists and settings 960px. Sidebar 248px.

## 5. App shell and navigation

- **Left rail (desktop), drawer (mobile).** Four items: **Chat**, **Skills**, **Activity**, **Settings**. Recent chats are listed under Chat with a **New chat** button. The account email and sign-out sit at the bottom.
- **Chat is home.** After sign-in the user lands in a chat. The empty state suggests prompts built from their accepted skills.
- **Skills** holds both the library and teaching: filter tabs (All, Needs review, Ready), search, a detail panel, and a primary **New skill** button that opens the three-step teach flow (Show or describe → Review steps → Accept).
- **Settings** has a section list on the left (AI providers, Workspace, Privacy, Memory, Account) and one section visible at a time.
- Mobile: top bar with menu and page title; the chat composer is pinned to the bottom.

## 6. Components

- **Button.** Primary (`--accent` fill, white text), Secondary (surface, border), Ghost (no border, hover fill), Danger (text and border in `--danger`). Heights 32 / 36 / 44 (mobile). One primary button per view.
- **Input.** 36px, 6px radius, `--surface` fill, `--border`; focus = 2px `--accent` ring. Labels above, helper text below, errors in `--danger` with an icon (never colour alone).
- **Chip (status).** Small rounded rectangle, tinted background, icon plus text: Ready (success), Needs review (warning), Failed (danger), environment (neutral).
- **List row.** 56px, title + one-line description, status chip on the right, hover fill, full-row click target. Replaces card grids.
- **Message.** User: right-aligned, `--accent-soft` background. Assistant: left-aligned on the page background with an avatar, no bubble border; runs appear as a compact "run card" (skills used, result, expandable steps).
- **Empty state.** Icon, one sentence of what this is, one primary action.
- **Loading.** Skeleton rows, not spinners, for lists; an inline "Working on it…" with elapsed time for runs.
- **Error.** Inline banner: what happened, what to try, a Retry button. No raw status codes in the UI.
- **Toast.** Bottom-centre, 4s, for confirmations (saved, deleted, copied). Destructive actions get an Undo where possible, otherwise a confirm dialog.

## 7. Motion

150–200ms ease-out for hover, focus and panel changes. No entrance animations on app screens. Everything is disabled under `prefers-reduced-motion`.

## 8. Voice

Short, direct, second person. Verbs on buttons ("Teach a skill", "Run again"). No jargon (confidence, environment, resolver) in user-facing text; show "Runs on your Mac / in the browser / on Windows".

## 9. Landing page

Short and honest: one headline, one screenshot of the real app, three steps (Show it, Review it, Ask for it), the clone-and-run commands, and a link to GitHub. Same tokens as the app; the hero size is the only landing-specific style.

## 10. Rules for contributors

- Use tokens, never hard-coded colours, sizes or shadows.
- Build the empty, loading and error state with the screen, not afterwards.
- Check light and dark, 375px and 1280px, keyboard only, before opening a PR.

## 11. Identity and anti-generic rules

- **Wordmark:** plain text "CopyCat", semibold, no logo tile or symbol.
- **Cat theme:** one flat cat-head silhouette in `--accent` marks the assistant (beside replies, larger on the empty chat state). Nothing else is cat-themed. Keep it slight.
- **Flat:** no gradients, glows, glass blur or decorative shadows. Separate regions with 1px borders. One solid accent colour.
- **Layout:** left-aligned, asymmetric landing hero beside real content (a taught skill with its recorded steps and a real path), not placeholder text or centred stacks.
- **Motion:** only colour, border and shadow transitions (180ms). No entrance animations or looping effects.

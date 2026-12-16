# CopyCat Design System (v3: Siamese)

v3 replaces v2 (soft warm-neutral, terracotta accent, IBM Plex Sans). The
product is the same calm, compact tool; what changed is the identity and how
lists are drawn:

- **Palette:** a Siamese cat's coat. Cream paper, seal-brown ink, one cocoa accent. The earlier orange read as too contrasting.
- **Type:** Bricolage Grotesque for headlines, Instrument Sans for everything else.
- **Structure:** hairline-separated rows and sections instead of boxed cards.
- **Motion:** GSAP on the landing page only. The app stays quiet.

## 1. Principles

1. **Calm and quiet.** Warm paper surfaces, thin borders, no decoration for its own sake. Colour is reserved for state and the one primary action.
2. **Content first.** The conversation and the user's skills are the product. Chrome (nav, headers, borders) stays small and low-contrast.
3. **Group by what the person has to do.** Skills are "Needs your review", "Ready to run", "Rejected". Activity is grouped by day. Tabs and filters are for narrowing, not for the main structure.
4. **Ink is what you did, cocoa is what CopyCat did.** User messages sit in a neutral chip; CopyCat's actions and primary buttons carry the accent.
5. **One way to do each thing.** One primary button style, one list pattern, one empty state, one error pattern. Repeat them everywhere.
6. **Plain language.** Say "Needs your review", not "pending"; "on your Mac", not "macos". Errors say what happened and what to do next.
7. **Every state is designed.** Loading, empty, error and success all exist for every screen.
8. **Accessible by default.** WCAG AA contrast, visible focus, full keyboard use, reduced motion respected.

## 2. Colour tokens

All colours are CSS variables defined once in `src/app/globals.css`. Components use the Tailwind name, never a hex value. Dark mode swaps the values, not the names (`[data-theme="dark"]`).

| Token | Light | Dark | Use |
| --- | --- | --- | --- |
| `--bg` | `#F4EEE6` | `#1A1512` | App background |
| `--sidebar` | `#EBE3D8` | `#201A17` | Navigation rail |
| `--surface` | `#FCF9F4` | `#241E1A` | Inputs, secondary buttons, panels |
| `--hover` | `#E9DFD2` | `#2D2622` | Hover, selected rows, user message chip |
| `--border` | `#D8CBBB` | `#3B322C` | Hairlines and 1px borders |
| `--text` | `#2E2420` | `#F0E8E0` | Primary text |
| `--text-2` | `#5F5049` | `#BDB0A5` | Secondary text |
| `--text-3` | `#82746B` | `#8D8077` | Hints, times, paths (not for essential text) |
| `--accent` | `#6B4A3A` | `#D3B19E` | Primary action, focus ring, selected tab underline |
| `--accent-hover` | `#553A2D` | `#E2C6B5` | Primary action hover |
| `--accent-soft` | `#E6D8CB` | `#35291F` | Drag-over and selected backgrounds |
| `--on-accent` | `#FFFFFF` | `#22150D` | Text on an accent fill |
| `--success` | `#2E7D5B` | `#5DBB92` | Done, ready |
| `--warning` | `#9A5B00` | `#E0A340` | Needs review |
| `--danger` | `#B23A31` | `#F0746B` | Failed, destructive |

Tailwind names: `bg-cream` (= `--bg`), `bg-beige` (= `--sidebar`), `bg-surface`, `bg-hover`, `text-ink`, `text-ink-secondary`, `text-ink-muted`, `border-line`, `bg-accent`, `text-on-accent`, `text-success`, `text-warning`, `text-error`. The old names (cream, beige, ink, line) are kept as aliases.

Status is shown by a small dot plus a word, never by colour alone: green "Done", red "Failed", amber "Needs your review", muted grey "Rejected".

## 3. Typography

Three families, each with one job. All are loaded in `src/app/layout.tsx`.

| Family | Variable | Used for |
| --- | --- | --- |
| **Bricolage Grotesque** (opsz + wdth axes) | `--font-landing-display`, as `font-heading` | h1, h2, the wordmark, large display lines |
| **Instrument Sans** | `--font-landing`, as `font-sans` | Everything else, including h3 to h6 |
| **IBM Plex Mono** | `--font-plex-mono`, as `font-mono` | Paths, code, step actions, ids, timestamps in logs |

h1 and h2 are set at weight 700, `font-stretch: 92%` and `letter-spacing: -0.03em`. Sentence case everywhere (no UPPERCASE labels).

| Role | Size / line |
| --- | --- |
| Page title (`PageHeader`) | `clamp(1.875rem, 4vw, 2.5rem)` / 1.05 |
| Section group label | 13 / 20, medium, `text-ink-secondary` |
| Row title | 16 to 17, medium |
| Body (app default, `text-base`) | 15 / 24 |
| Small, labels, buttons (`text-small`) | 13 / 20 |
| Caption (`text-caption`) | 12 / 16 |
| Landing hero | `clamp(2.75rem, 8vw, 5.75rem)` / 0.98 |

## 4. Spacing, radius, elevation

- 4px base grid: 4, 8, 12, 16, 24, 32, 48.
- Radius: 6px buttons and inputs (`rounded-md`), 10px panels (`rounded-lg`), 12 to 16px for the chat composer and the Teach drop zone, full for the mic button and status dots.
- Elevation: borders and hairlines do the work. `--shadow-sm` is the lift on secondary buttons; `--shadow-pop` is for menus and dialogs only. No decorative shadows.
- Content widths: chat thread 760px, lists and settings 960px (`PageContainer`). Sidebar 248px.

## 5. Structure: hairlines, not cards

The main pattern is a list separated by 1px lines, with no box around it:

```
<ul className="divide-y divide-line border-y border-line"> ... </ul>
```

- **Section header:** a 6px status dot, the group name, and a count in `text-ink-muted`. Only non-empty groups render.
- **Row:** title (16 to 17px, medium), one line of secondary text, a mono tag on the right on wide screens, a chevron that rotates 90 degrees when open. The whole row is the click target.
- **Expand:** `grid-template-rows` going `0fr` to `1fr` over 200ms ease-out, with `inert` on the closed panel and `aria-expanded` / `aria-controls` on the trigger. It animates to the content's real height without measuring it.
- **Steps:** a numbered list. The step number is mono and right-aligned in a 1.5rem column; the description is in ink, and the raw action is a small mono tag after it.
- **Tabs:** an underline (2px, `--accent`) under the selected tab, not filled pills. Used for Teach's mode switch and Activity's "All runs / Failed N". Activity only shows the tabs when something failed.
- **Cards** are for floating things (menus, dialogs). Do not put a card inside a card; use a hairline inside the section instead.

## 6. App shell and navigation

- **Left rail (desktop), top bar and drawer (mobile).** Four items: **Chat**, **Skills**, **Activity**, **Settings**. Recent chats are grouped Today / Yesterday / Earlier under a solid **New chat** button.
- **Chat is home.** The empty state is left-aligned with a display headline and the user's taught skills as hairline rows (name, environment in mono, "Run" on hover).
- **Chat messages.** User: a `--hover` chip. Assistant: plain text with a hairline receipt (Done or Failed, skill name, environment, "View in Activity"), then an expandable list of steps. New messages settle in with the `rise` keyframe.
- **Composer.** A rounded box with a footer that says whether changes are shown first or run straight away, linking to the Safe runs setting.
- **Skills.** Grouped by what needs the user (see section 5). A summary line under the title, for example "3 skills. 2 ready to run, 1 waiting for your review." **New skill** opens the Teach page.
- **Activity.** A log grouped by day: time in mono, a status dot, skill name, "Done" or "Failed", the command, the environment. Expanding a row shows the result and, for file runs, the steps with **Undo** and **Resume**.
- **Teach.** Underline tabs (Screen recording, Voice or text). One large drop zone with a display headline. The upload, error and voice-working states are hairline blocks. The review screen shows the learned goal as a headline, then the skill with numbered steps and **Accept / Reject / Edit**.
- **Settings.** One section visible at a time, chosen from a plain text list (underline tabs on mobile): AI providers, Workspace, Safe runs, Privacy, Memory, Appearance, Account. Each is an open page with a display heading, a short explanation, and hairline rows. Toggles are one bordered row with the label, its current state, and the switch.

## 7. Components

- **Button** (`components/ui/Button.tsx`). Primary (accent fill, `--on-accent` text), Secondary (surface, border, `--shadow-sm`), Ghost, Danger (error text and border). Heights: sm 32, md 36, lg 44. One primary button per view.
- **Input.** 36px, 6px radius, `--surface` fill, `--border`; focus is a 2px accent ring. Errors use `--danger` with words, never colour alone.
- **Status.** A dot plus text (section 2) on the Skills, Activity and Teach pages. `Badge` (a small tinted tag) is still used inside Settings providers, the plan preview and the per-step "Checked" tag in Activity. New status UI should use the dot, not a badge.
- **Empty state.** One sentence of what this is, one primary action.
- **Loading.** Skeleton rows for lists. In chat, "Working on it" with an indeterminate sweep line.
- **Error.** Inline banner: what happened, what to try, a Retry button. No raw status codes in the UI.
- **Cat mark.** `Orb` in `components/ui/Brand.tsx` is a flat cat-head silhouette in `--accent`. It marks CopyCat's replies in chat and the finished state of the landing demo. The wordmark is plain text "CopyCat" in Bricolage, bold, with no logo tile.

## 8. Motion

**In the app:** 150 to 200ms ease-out for hover, focus and panel expand. Chat messages rise in once. Nothing loops except the working sweep line and the recording pulse. Everything is disabled under `prefers-reduced-motion`.

**On the landing page only:** GSAP 3 with `@gsap/react`, using SplitText, ScrollTrigger and ScrollToPlugin (`components/landing/LandingMotion.tsx`).

- The hero headline reveals line by line through a mask.
- Section headings reveal on scroll; rows and blocks use `ScrollTrigger.batch`.
- The replay demo (`ReplayDemo.tsx`) pins while you scroll. On desktop the scroll position scrubs the replay, with a timeline bar and a "done / 5" counter. **Run** and **Undo** tween the window scroll to the end or start of the pin.
- On phones and under reduced motion there is no pinning. A timer drives the demo instead.
- Pre-reveal states are hidden in CSS only under `prefers-reduced-motion: no-preference`, so nothing flashes before GSAP starts, with a `<noscript>` override that shows everything if scripts never run.
- `html:has(.landing)` sets `scroll-behavior: auto` so the browser does not fight GSAP.

## 9. Voice (writing)

Short, direct, second person. Verbs on buttons ("Run in chat", "Teach CopyCat from this"). No jargon (confidence, environment, resolver) in headlines; show "on your Mac", "on Windows", "in the browser". File-changing runs are described before they happen.

## 10. Landing page

One headline, a pinned scroll-driven demo of a real taught skill (steps it learned, files landing in folders, Run and Undo), "Nothing changes behind your back." as four plain rows, then the clone-and-run commands. There is no recorded video: the scrubbed demo stands in for it.

## 11. Rules for contributors

- Use tokens, never hard-coded colours, sizes or shadows.
- Use the hairline list pattern before reaching for a card.
- Build the empty, loading and error state with the screen, not afterwards.
- Check light and dark, 375px and 1280px, and keyboard only, before opening a PR.
- Keep motion out of the app screens. If it is not on the landing page, it should be a 150 to 200ms colour, border, or expand transition.

## 12. Anti-generic rules

- **Flat:** no gradients, glows, glass blur or decorative shadows. One solid accent colour.
- **Layout:** left-aligned and asymmetric, beside real content (a taught skill with its recorded steps and a real path), not placeholder text or centred stacks.
- **No emoji in the UI.** Status is a dot and a word.
- **Cat theme:** slight. The palette and the name carry it. No paw prints, whiskers, or puns.

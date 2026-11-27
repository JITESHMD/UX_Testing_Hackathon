# AI Persona-Based UX Testing Agent — Development Document

**Event:** Overnight Designathon 2026 (12-hour build)
**Stack:** Python (agent + export pipeline) · React (Vite) · Vercel (final hosting)
**Document version:** 1.0 · Created 27 Nov 2026

---

## 1. Goal

Build an AI agent that behaves like different users (personas) on a web app, tries to finish key journeys, records where each persona struggles and why, checks accessibility, and produces a **prioritized UX findings report with suggested fixes**. A UX lead reviews and accepts the findings.

**Success = the four minimum-scope items work in the hosted demo:**

1. At least 3 personas attempt one journey on a demo app.
2. A step-by-step replay with screenshots is available.
3. Friction and accessibility findings are shown with explanations.
4. A prioritized findings report exists, with UX-lead accept / edit / dismiss.

**Bonus (only after the minimum is done):** v1 vs v2 comparison, abandonment heatmap, Jira CSV export.

---

## 2. The key architecture decision (read this first)

**Vercel cannot run the Playwright browser agent.** Vercel hosts static sites and short serverless functions. A browser agent needs a full Chromium, long run times and disk for screenshots.

So we split the system in two:

| Part | Where it runs | What it does |
|---|---|---|
| **Agent pipeline (Python + Playwright)** | Your laptop (offline) | Runs personas against the demo shop, writes JSON + screenshots, computes findings |
| **Export step** | Your laptop | Copies results into the React app's `public/data/` folder |
| **React app + demo shop** | **Vercel (static)** | Shows replay, findings, review, comparison, report from the stored results |

This makes the hosted demo fast and reliable, with no live-browser or rate-limit risk during judging. The agent can still be pointed at the **deployed** demo shop URL, so the "app under test" is also live on the internet.

```
┌─────────────── your laptop ────────────────┐        ┌──────────── Vercel ────────────┐
│ personas.yaml + journeys.yaml              │        │  /                React app    │
│        │                                   │        │  /demo-shop/v1/   flawed app   │
│        ▼                                   │ export │  /demo-shop/v2/   fixed app    │
│ Playwright loop ──► Vision LLM (free/paid) │ ─────► │  /data/*.json, /data/shots/*   │
│        │                                   │ (git   │                                │
│        ├─► axe-core a11y checks            │  push) └────────────────────────────────┘
│        ├─► friction detector
│        └─► analyst (dedupe, severity, fixes)
└────────────────────────────────────────────┘
```

Review decisions (accept / edit / dismiss) are stored in the browser (`localStorage`) and exportable as JSON. An optional upgrade using a Vercel serverless function is described in section 11.

---

## 3. Tech stack

| Layer | Choice | Notes |
|---|---|---|
| Agent language | Python 3.11 | |
| Browser automation | Playwright (async) | Screenshots, tracing, keyboard control |
| LLM / vision | Claude (Anthropic SDK), with free-tier fallbacks (Gemini, OpenRouter `:free`) behind one OpenAI-compatible client | Provider fallback on 429/errors |
| Accessibility | axe-core injected via Playwright (`axe-playwright-python`) | Plus custom keyboard Tab test |
| Demo app | **Static HTML/CSS/vanilla JS** shop, v1 (flawed) and v2 (fixed) | Static so it deploys on Vercel with the React app |
| Frontend | React + Vite + Tailwind (+ shadcn/ui if time) | Plain JSON files as the data source |
| Storage | JSON files + WebP screenshots | No database needed |
| Reports | In-app printable report page (`window.print()` to PDF) | Optional HTML export |
| Hosting | **Vercel** (static, SPA rewrites) | Free subdomain `*.vercel.app` |
| Config | `.env` (local only), YAML for personas/journeys | Never commit keys |

Install:

```bash
# Python side
pip install playwright anthropic openai pyyaml pillow axe-playwright-python python-dotenv
playwright install chromium

# React side
npm create vite@latest web -- --template react
cd web && npm i && npm i -D tailwindcss postcss autoprefixer
```

---

## 4. Repository structure

```
ux-agent/
├── agent/                      # Python pipeline (runs locally)
│   ├── personas.yaml
│   ├── journeys.yaml
│   ├── llm.py                  # provider fallback client + JSON validation
│   ├── runner.py               # perceive -> think -> act loop
│   ├── a11y.py                 # axe-core + keyboard Tab test
│   ├── friction.py             # dead end / loop / hesitation detection
│   ├── analyst.py              # dedupe, severity, fix suggestions
│   ├── export_static.py        # copy results into web/public/data
│   └── main.py                 # CLI: run all personas for v1 / v2
├── runs/                       # raw output (git-ignored except final export)
│   └── v1/<persona>/step_01.webp, steps.json
├── web/                        # React app (deployed to Vercel)
│   ├── public/
│   │   ├── demo-shop/v1/       # flawed shop (static)
│   │   ├── demo-shop/v2/       # fixed shop (static)
│   │   └── data/               # exported JSON + screenshots
│   ├── src/
│   │   ├── pages/              # Dashboard, Replay, Findings, Review, Compare, Report
│   │   ├── components/
│   │   └── lib/                # data loaders, severity helpers, audit log
│   └── vercel.json
├── .env.example
├── .gitignore
└── README.md
```

---

## 5. Data contracts

Keep these stable from the start so the agent and UI can be built in parallel.

### 5.1 Persona (`personas.yaml`)

```yaml
- id: elderly
  name: "Asha, 68, first online purchase"
  goal_style: "Careful, reads every label, avoids icon-only buttons"
  patience: 2            # failed attempts before abandoning
  zoom: 1.25
  input_mode: mouse      # mouse | keyboard
  traits: ["low tech confidence", "slow", "misreads jargon"]
- id: lowvision
  zoom: 2.0
  input_mode: keyboard
  ...
- id: firsttimer
  ...
```

Behavior must change in **code** (zoom, input mode, patience), not only in the prompt.

### 5.2 Journey (`journeys.yaml`)

```yaml
- id: checkout
  goal: "Buy a pair of running shoes and complete payment"
  success_url_contains: "/order-confirmed"
  max_steps: 20
```

### 5.3 Step (`runs/<version>/<persona>/steps.json`)

```json
{
  "step": 4,
  "url": "/checkout",
  "screenshot": "shots/v1/elderly/step_04.webp",
  "observation": "I see a button with only a cart icon",
  "confusion": 4,
  "action": {"type": "click", "target": "Place order"},
  "result": "error_shown",
  "dwell_ms": 5200,
  "friction": ["unclear_error"],
  "a11y_violations": ["color-contrast", "label"]
}
```

### 5.4 Finding (`data/findings_v1.json`)

```json
{
  "id": "F-007",
  "title": "Promo code field hidden below the fold",
  "description": "Three personas scrolled past the field and abandoned.",
  "category": "friction",
  "personas": ["elderly", "firsttimer"],
  "evidence": [{"persona": "elderly", "step": 6, "shot": "shots/v1/elderly/step_06.webp"}],
  "wcag": null,
  "severity": "high",
  "score": 7.8,
  "suggested_fix": "Show the promo field inline in the order summary with a visible label.",
  "confidence": 0.82,
  "status": "pending"
}
```

### 5.5 Review/audit event (browser-side, exportable)

```json
{"ts": "2026-11-28T03:10:00Z", "actor": "ux.lead", "finding_id": "F-007",
 "action": "EDIT", "field": "severity", "before": "high", "after": "critical",
 "reason": "Blocks purchase for 2 of 3 personas"}
```

---

## 6. Component design

### 6.1 Demo shop (static, v1 flawed / v2 fixed)

Pages: Home → Product list → Product → Cart → Checkout → Order confirmed, plus Sign-up. Cart state in `localStorage`.

Planted flaws (v1) and the fix (v2):

| # | Flaw in v1 | Detected by | Fix in v2 |
|---|---|---|---|
| 1 | "Pay now" button has low contrast | axe `color-contrast` | Contrast ≥ 4.5:1 |
| 2 | Card number input has no `<label>` | axe `label` | Add label + `for` |
| 3 | Error text just says "Invalid input" | persona + friction | Specific message ("Card number must be 16 digits") |
| 4 | Promo code field hidden under a collapsed section | persona confusion | Visible inline field |
| 5 | Cart is an icon-only button | persona (elderly) | Icon + "Cart (2)" text |
| 6 | Modal traps keyboard focus, no Esc | keyboard test | Focus trap with close + Esc |
| 7 | 6-step checkout | step count | Merge into 3 steps |
| 8 | Jargon: "SKU", "Tender type" | persona (non-native) | Plain words: "Product code", "Payment method" |

The v1/v2 split is two folders (`/demo-shop/v1/`, `/demo-shop/v2/`), so the comparison needs no extra logic.

### 6.2 LLM client (`llm.py`)

- One OpenAI-compatible interface; provider list tried in order on error or 429.
- Providers: Claude (primary, if key available) → Gemini free tier → OpenRouter `:free` vision model.
- Always request **strict JSON**; validate with a schema; retry once on invalid JSON.
- Downscale screenshots to ~1024 px wide before sending.

### 6.3 Persona runner (`runner.py`)

```
launch browser (viewport, zoom from persona)
for step in 1..max_steps:
    shot  = screenshot (webp, downscaled)
    snap  = accessibility snapshot (visible interactive elements: role, name)
    reply = llm(persona, goal, history, shot, snap) -> JSON
              { observation, confusion(1-5), next_action, would_abandon }
    perform action with Playwright
        - keyboard personas: Tab / Enter only
        - action targets use element *names* from snap, not pixel coordinates
    run a11y.check(page) once per new page state
    save step JSON + screenshot
    stop if success_url reached | would_abandon | same error twice | step cap
```

Prompt rules for the persona model:
- Stay in character; describe what *this* person would notice and misunderstand.
- Report honest confusion (1–5); give up if patience is exhausted.
- Choose only from the listed interactive elements.

### 6.4 Accessibility (`a11y.py`)

- Inject axe-core on each new page state; store rule id, impact, element selector, help URL.
- **Keyboard test:** press Tab up to N times; record unreachable controls, missing visible focus, and keyboard traps.
- axe results are treated as *facts*; the LLM only phrases the explanation.

### 6.5 Friction detection (`friction.py`)

| Signal | Rule |
|---|---|
| Dead end | No progress after 3 steps or a page revisited 3+ times |
| Excess steps | Step count > threshold for the journey (e.g. > 10) |
| Hesitation | confusion ≥ 4 or dwell time above 2× the median |
| Wrong path | Action did not move toward the goal |
| Unclear error | Error shown and persona fails to recover in 2 attempts |
| Abandonment | Persona gives up (record the exact step) |

### 6.6 Analyst (`analyst.py`)

1. Group friction and a11y events by (page, element, issue type) → one **finding** each.
2. Score (explainable, rule-based):

```
score = 4 * (personas_affected / total_personas)
      + 3 * journey_blocking          # 1 if any persona abandoned at this issue
      + 2 * wcag_weight               # A=1.0, AA=0.7, AAA=0.4, none=0
      + 1 * (avg_confusion / 5)

severity: score >= 7 critical | >= 5 high | >= 3 medium | else low
```

3. LLM writes the plain-language description and a concrete suggested fix per finding; code attaches the evidence and confidence.

---

## 7. Frontend (React) screens

| Screen | Purpose |
|---|---|
| **Dashboard** | Version picker (v1/v2), completion rate per persona, finding counts by severity, link to report |
| **Replay** | Persona tabs; filmstrip/slider of steps; screenshot with persona thought, action, friction and a11y badges |
| **Findings** | Sorted table: severity, title, personas affected, confidence; click for detail + evidence screenshots |
| **Review** | UX lead: Accept / Edit (severity, fix text) / Dismiss with reason; audit log view; export JSON |
| **Compare** | v1 vs v2: completion rate, issues count, steps to finish, per-persona deltas |
| **Report** | Printable page of accepted findings (print to PDF) |

Build order: Findings → Replay → Review → Dashboard → Compare → Report. Start the UI against **mock JSON** that follows the contracts in section 5 so it never waits for the agent.

---

## 8. Audit trail

- Every review action creates an event (section 5.5), stored in `localStorage` and shown in the Review screen.
- The agent side records `model`, `provider`, `prompt_version` and timestamp in each run file.
- "Export audit log" downloads a JSON file. Optional upgrade: persist events through a Vercel function (section 11).

---

## 9. Phase plan (start 20:15 → finish 06:00)

Adjust times to your actual start. Do not move on until the checkpoint passes. Commit at every checkpoint.

| Phase | Time | Work | Checkpoint |
|---|---|---|---|
| **0. Setup + hello-world deploy** | 20:15–20:45 | Repo, Vite React app, empty page deployed to Vercel, `.env` and `.gitignore` | Public `*.vercel.app` link works on your phone |
| **1. Demo shop v1/v2** | 20:45–22:30 | Static shop with 8 planted flaws, v2 fixes, both folders under `public/demo-shop/` | You can complete checkout manually in v1 and v2 on Vercel |
| **2. Agent core** | 22:30–01:00 | `llm.py`, `runner.py`, personas/journeys YAML, one persona end to end, steps + screenshots saved | One persona completes or abandons with a full step log |
| **3. Personas + a11y + friction + findings** | 01:00–03:00 | Behavior per persona, parallel runs, axe + Tab test, friction rules, analyst scoring, run on v1 and v2 | `findings_v1.json` and `findings_v2.json` generated |
| **4. React screens** | 03:00–05:00 | Findings, Replay, Review (with audit log), Dashboard, Compare, Report | All four minimum-scope items work against exported data |
| **5. Export + production deploy** | 05:00–05:30 | `export_static.py`, commit data, deploy to Vercel, test on phone and mobile data | Public link shows real results |
| **6. Demo prep** | 05:30–06:00 | Script, slides, backup recording | Rehearsed once end to end |

**If you have teammates:** one person builds the React screens against mock JSON from Phase 0 onward, while another builds the agent. This removes about 2 hours from the critical path.

**Cut order if behind:** Jira export → heatmap → 4th and 5th personas → Compare screen → PDF styling. Never cut the replay, findings or review screens.

---

## 10. Vercel deployment

### 10.1 One-time setup

1. Push the repo to GitHub.
2. In Vercel: **Add New → Project → import the repo**.
3. Set **Root Directory** to `web`.
4. Framework preset: **Vite**; build command `npm run build`; output directory `dist`.
5. Deploy. Every push to `main` redeploys automatically.

### 10.2 `web/vercel.json` (SPA routing, keep static demo-shop pages working)

```json
{
  "rewrites": [
    { "source": "/demo-shop/:path*", "destination": "/demo-shop/:path*" },
    { "source": "/((?!demo-shop|data|assets).*)", "destination": "/index.html" }
  ]
}
```

### 10.3 What goes in the deployment

- `web/public/demo-shop/v1|v2/` — the shop under test.
- `web/public/data/` — exported JSON and WebP screenshots.
- Keep total screenshot weight small: WebP, ~1024 px wide, ideally under 50 MB overall.

### 10.4 Environment variables

The static app needs **none**. LLM keys stay in your local `.env` and are never uploaded. If you add the optional serverless function, set its secrets in Vercel → Project → Settings → Environment Variables.

### 10.5 Custom domain (optional)

Vercel → Project → Settings → Domains → add your domain and follow the DNS record shown (A or CNAME). The free `*.vercel.app` URL is enough for the hackathon.

### 10.6 Release routine

```bash
python agent/main.py --version v1 --base-url https://<your-app>.vercel.app/demo-shop/v1/
python agent/main.py --version v2 --base-url https://<your-app>.vercel.app/demo-shop/v2/
python agent/export_static.py          # copies results to web/public/data
git add -A && git commit -m "Update results" && git push   # Vercel redeploys
```

---

## 11. Optional upgrades (only if time remains)

- **Persist review decisions across devices:** a Vercel Function at `web/api/review.js` writing to a hosted key-value store (e.g. Upstash Redis), with its token in Vercel env vars. Keep `localStorage` as the fallback.
- **"Run live" button:** only works if the agent runs on a machine reachable by a tunnel; label it clearly as optional and keep the stored results as the default path.
- **Jira export:** generate a CSV (summary, description, priority, labels) from accepted findings.
- **Abandonment heatmap:** count of personas abandoning per step/page, shown as a bar strip over the journey.

---

## 12. Testing and QA checklist

- [ ] v1 and v2 shops both complete checkout manually on the deployed URL.
- [ ] Each planted flaw is detected by at least one persona or axe rule.
- [ ] Every persona run produces a valid `steps.json` (validate against the schema).
- [ ] LLM invalid-JSON retry works; provider fallback works (simulate a 429).
- [ ] Findings are deduplicated (no repeated cards for the same issue).
- [ ] Severity scores match the formula (spot-check three findings by hand).
- [ ] Review actions change status and appear in the audit log.
- [ ] Hosted app loads on mobile data, deep links (e.g. `/findings`) do not 404.
- [ ] No API keys in the repo (`git grep -i "api_key"`).

---

## 13. Risks and mitigations

| Risk | Mitigation |
|---|---|
| Browser agent loops or misclicks | Step cap of 20, same-error abandonment, element-name actions from the accessibility snapshot |
| Free-tier rate limits | Provider fallback, downscaled screenshots, **pre-run everything once** and serve stored results |
| Personas look identical | Behavior in code (zoom, keyboard-only, patience), distinct prompts |
| UI eats the time | Mock JSON first, 4 core screens only, Tailwind + shadcn, no custom design system |
| Vercel deploy surprises late | Deploy hello-world in Phase 0 and redeploy at every checkpoint |
| Large screenshot payload | WebP, downscale, cap steps, only export what the UI needs |
| Fatigue after 2 AM | 10-minute break each phase, commit often, protect the 05:30 demo-prep slot |

---

## 14. Demo script (about 3 minutes)

1. **Problem (20 s):** functional tests pass, yet real users get confused and leave.
2. **Demo app (20 s):** open the v1 shop on the hosted link.
3. **Persona replay (60 s):** show the elderly persona struggling at checkout, with screenshots and her reasoning.
4. **Findings (40 s):** accessibility violations and friction, sorted by severity, with suggested fixes.
5. **Review (20 s):** UX lead accepts one finding, edits another; show the audit log.
6. **Before/after (20 s):** v2 completion rate and issue count versus v1.
7. **Close (10 s):** how it plugs into a real QA pipeline (CI runs, Jira tickets).

Backup: a recorded screen capture of the same flow.

---

## 15. Definition of done

- Public Vercel link works on desktop and phone.
- Three personas have completed or abandoned the checkout journey, with replay and screenshots.
- Friction and accessibility findings show explanations, evidence and suggested fixes.
- Findings are ranked by severity, and the UX lead can accept, edit or dismiss each with an audit trail.
- A 3-minute demo script and a backup recording exist.

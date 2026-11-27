# Hexaware UX Testing

Sign in, give it a website URL (and a test account if the site needs one). It signs in through **Playwright MCP**,
clicks through the screens it can reach, produces a **functionality document (PDF)**, writes test cases, waits for
your approval, runs them as three personas and reports Pass / Fail / Blocked with screenshots and ranked UX
findings. A dashboard shows testing activity.

Flow diagram: [docs/FLOW.md](docs/FLOW.md)

## Layout
```
ux_venv/                Python + Node.js environment (created by setup.sh, not committed)
setup.sh  create-admin.sh  start.sh  stop.sh
backend/                FastAPI
  config/               settings.py, .env, .env.example, personas.yaml
  app/routers/          auth, health, stats, runs, testcases, findings, artifacts, reports
  app/schemas/          Pydantic models
  app/agents/           scanner (crawler), documenter, test_generator, executor, analyst, orchestrator, actors/
  app/services/         sign-in, vault, site login, form filler, browser/MCP, accessibility, friction, verifier,
                        LLM, URL guard, PDF, report, statistics
  app/repositories/     SQLite persistence
  assets/               logo and fonts used in the PDF
  demo_shop/ mcp_runtime/ logs/ storage/ scripts/ tests/
frontend/               React, Vite, Tailwind, React Three Fiber, Framer Motion
  src/theme.css         brand colours and typography
```

## Run it
One environment, `ux_venv/`, holds Python **and** Node.js for both the backend and the frontend.
Setup needs Linux, Python 3.12 (tested) and internet access; it installs Node.js 22 inside `ux_venv`.

```bash
./setup.sh         # first time, or after dependencies change
./create-admin.sh  # first time, or to reset the password (you type it privately)
./start.sh      # starts both: frontend :5173, backend :8000 (API docs at /docs)
./stop.sh       # stops both
```
`./start.sh` builds the frontend first, so run it again after changing frontend code.
Use `./start.sh dev` for live reload while developing (it downloads far more over a forwarded port).
Both run in the background and keep running after the terminal closes, until `./stop.sh`.
Restart after editing `backend/config/.env`. Startup output is in `.run/*.console.log`.

For other commands, activate the environment first: `source ux_venv/bin/activate`.
`ux_venv` cannot be moved or copied to another folder; run `./setup.sh` again there.
Node packages stay in `node_modules/` folders, and the browser is in the user's Playwright cache.

**Backend on a remote machine:** in VS Code's *Ports* panel forward port **8000** (and **5173** if you run the
frontend there). Keep the forwarded local port at 8000. The tested URL is opened by the *backend's* machine, so
`localhost` in the URL box means that machine.

## Turn on AI
Without a key, personas are **simulated by fixed rules (no AI)** and every screen says so. The rules were built
and tuned against the bundled shop; on other sites expect more **Blocked** journeys.

In `backend/config/.env`:
```
LLM_MODEL=anthropic/claude-sonnet-5-5
ANTHROPIC_API_KEY=your-key
ACCESS_CODE=choose-a-long-code
```
Any LiteLLM model name works (`gemini/...`, `openrouter/...`, `ollama_chat/...`). Add `LLM_FALLBACK_MODELS` for
fallback. Restart the backend. With AI on, page text and screenshots are sent to the model provider.

## Testing a website
1. Sign in, open **New test** and enter the URL. Add the website's **test** username and password if needed.
2. When the crawl ends, open **Functionality document** and download the PDF.
3. Review the generated test cases, choose personas and approve.

### The three personas
| Persona | Focus | What changes in code | Measured or rule-based checks |
|---|---|---|---|
| First-Time User (Beginner) | Learnability | Mouse, 100% zoom, does not recognise icon-only buttons at first, gives up after 2 failed attempts | Jargon from a word list, vague errors, dead ends |
| Elderly / Low-Vision User | Accessibility | Keyboard only, 175% zoom, slow reading, overlooks collapsed sections | Control text under 14px, buttons under 24px, keyboard problems; axe checks contrast and labels |
| Impatient Power User | Efficiency | Tab first then mouse, tries another input format, gives up after 2 failed attempts | More than 14 journey actions, more than 5 inputs on a screen, actions over 4s, pop-ups |

Settings are in `backend/config/personas.yaml`. Without AI, judgements such as confusing navigation or missing
help text cannot be assessed fully. Response times include automation overhead and are not a performance test.
Small text is checked only on controls the persona uses.

What the agents may do is set in `backend/config/.env`, not in the form:

| Setting | Default | Effect |
|---|---|---|
| `CRAWL_FILL_FORMS` | true | The crawler fills and submits forms with dummy data |
| `CRAWL_ALLOW_TRANSACTIONS` | **true** | The crawler may press *Finish*, *Place order* or *Pay*. **Set to false for any site where that has real effects** |
| `TEST_ALLOW_DESTRUCTIVE` | false | Personas may use delete, cancel or unsubscribe controls during tests |

The crawler never uses sign-out, delete, reset or remove controls and does not follow other websites. It tries one
of several similar controls and has limits (`MAX_PAGES`, `CRAWL_MAX_ACTIONS`). The document lists what was not
covered; do not assume it is complete. CAPTCHA, one-time codes and single sign-on are not supported.

## Deploy the frontend to Vercel
The backend address is set only by `VITE_API_URL` when the frontend is built (default `http://localhost:8000`).

Set the Vercel **Root Directory** to `frontend` (preset: Vite), or run `npx vercel --prod` inside `frontend/` after
`source ux_venv/bin/activate`. Add the Vercel address to `ALLOWED_ORIGINS` in `backend/config/.env` and restart.
Everything, including sign-in, needs the backend: the page works only in a browser that can reach it at
`localhost:8000` (same computer, or with the port forwarded). Chrome may ask for local network access: choose
**Allow**. No results or credentials are bundled with the frontend.

## Stop and resume
**Stop run** halts a working run. A failed, stopped or interrupted run (including after `./stop.sh`) shows **Resume**.

| Stopped during | Resume does |
|---|---|
| Crawl | Starts the crawl again: a partly finished crawl is not saved |
| Document | Reuses the crawl |
| Test cases | Reuses the crawl and document |
| Run personas | Keeps finished tests and runs only the rest; the interrupted test starts again |
| Analyse | Keeps all results and repeats only the analysis |

A test or crawl that is repeated performs its website actions again. Runs with reviewed findings cannot be resumed.

## Finding review
The interface no longer has accept / edit / dismiss. Reports include every finding (except ones dismissed earlier).
The review API (`POST /api/runs/{id}/findings/{finding}/review`) and its audit history remain in the backend.

## Deleting a run
**Delete** on a History card (with confirmation) removes that run's database records and screenshot folder.
It cannot be undone. A working run must be stopped first. Entries already written to the log files are kept
until log rotation removes them.

## Tests
```bash
source ux_venv/bin/activate
(cd backend && python -m pytest -q)
(cd frontend && npm run lint && npm run build)
```

## Logs
`backend/logs/app.log` has every step; `error.log` has warnings and errors (a failed persona test is logged as a
warning). Both rotate at midnight to `app.log.YYYY-MM-DD`; files older than `LOG_RETENTION_DAYS` are deleted.
Each line carries the run id and persona. Common secret formats are redacted.

## Brand
Colours, fonts and logo use follow the Hexaware Brand Guidelines (Q1 2024). Web tokens: `frontend/src/theme.css`;
PDF tokens: `backend/app/services/brand.py`. Notes for the Brand team:
- The guide's *Light* colour has an RGB value (#EEEFF2) that differs from its printed hex (#F4EFF2); the RGB is used.
- The logo files were cut from a screenshot. Replace `frontend/public/brand/` and `backend/assets/` logos with the
  official artwork.
- The approved icon set (SalesCentral) was not available, so the interface uses text labels instead of icons.
- Pass is shown in Hexaware blue because the palette has no green.
- A short summary of the Terms and Conditions is agreed on the sign-in card. The text is a draft that needs legal
  review (`frontend/src/components/auth/Terms.jsx`). Acceptance is asked in the browser and is not recorded by the server.

## Safety and known limits
- **Browser sandbox is off by default** because it does not start on the development machine. Test only sites you
  trust, or set `BROWSER_SANDBOX=true` where the OS supports it.
- Passwords are stored as scrypt hashes; sessions expire (`SESSION_HOURS`) and repeated failures are locked.
  The attempt counter resets when the backend restarts. Use HTTPS if the backend is reachable off your machine
  (and add the hostname to `ALLOWED_HOSTS`).
- Website credentials and test data are encrypted with `storage/secret.key`. The key sits next to the database, so
  this protects a copied database file, not a compromised machine. **Screenshots are not encrypted.**
- With AI enabled, page text and screenshots of the tested site go to the model provider.
- The URL check blocks private addresses for pages the agent opens. It does not filter a page's own sub-requests
  and does not defend against DNS rebinding.
- Safety rules for buttons are based on their names and are not a guarantee. Use test environments and accounts.
- Without an AI model, personas are simulated by rules and every screen says so.
- One pipeline runs at a time. A backend restart marks an active run as failed.
- Automated accessibility checks cover only part of WCAG. This is not a compliance audit.

# BloodCare AI

Blood bank management with an **AI operations copilot**. Donors and patients
request and donate blood; admins approve. An LLM agent with tool access triages
the pending queue against live stock and blood-group compatibility, ranks requests
by urgency, and drafts outreach to eligible donors when a group runs low.

**The agent proposes, a human decides.** It can read data and write proposals,
but it cannot approve a request, change stock, or contact anyone.

Built with Django 5.2 + Django REST Framework, React 19 + Vite + Tailwind CSS 4,
PostgreSQL, and Google Gemini function calling.

---

## Architecture

```
 React 19 (Vite, Tailwind)  ──JWT──▶  Django REST Framework API
                                          │
             ┌────────────────────────────┼─────────────────────────────┐
             ▼                            ▼                             ▼
   bloodbank/services.py           agent/runner.py                accounts (roles:
   approvals & stock changes       tool-calling loop               admin / donor /
   in transactions with            ├── providers.py: Gemini        patient, JWT)
   SELECT ... FOR UPDATE           │   or scripted policy
             │                     └── tools.py: 12 validated tools
             ▼                                │
         PostgreSQL  ◀────────────────────────┘
   (CHECK constraints, audit tables: AgentRun, AgentStep, Proposal, OutreachDraft)
```

In production, Django serves the built React app with WhiteNoise, so there is
one service, one origin, and no CORS.

## The AI agent

| | Admin copilot | Donor/patient assistant |
|---|---|---|
| Purpose | Triage the queue, propose decisions, draft donor outreach | Answer "can I donate?", "who can I receive from?", "is blood available?" |
| Tools | 7: stock levels, pending requests and donations, compatible supply, eligible donors, `propose_request_decision`, `draft_donor_outreach` | 5, read-only, scoped to the signed-in user |
| Can change data? | Only creates Proposal / OutreachDraft rows | No |

How a run works (`backend/agent/runner.py`):

1. The model receives a system prompt and JSON schemas for its tools.
2. It replies with tool calls. The runner validates arguments, executes each
   tool, stores the call and result as an `AgentStep`, and sends results back.
3. Repeat until the model answers in plain text, or a step limit is hit.
4. Each proposal shows up in the admin UI with its rationale. **Accept** runs the
   same transactional service a manual approval uses, so the AI path has no
   shortcut around stock and compatibility checks.

Safety measures:

- **Human in the loop** for every state change.
- **Validated tools.** Bad input returns a readable error so the model can
  self-correct (wrong group, not enough stock, ineligible donor).
- **Prompt-injection guard.** User-written text is returned in fields named
  `*_untrusted_text`, and the system prompt says to treat it as data. The demo
  data includes an injection attempt; tests assert it doesn't raise priority.
- **Data minimisation.** Tools never expose phone numbers or birth dates.
- **Full audit trail** of every model call and tool call, with token counts.
- **Step limit and per-user rate limits** on agent endpoints.

Providers (`backend/agent/providers.py`):

- **Gemini**, via the `google-genai` SDK with manual function calling. Used when
  `GEMINI_API_KEY` is set. Transient errors (503/429/timeouts) are retried with
  backoff, then the next model in `GEMINI_FALLBACK_MODELS` is tried. An empty model
  reply is logged and the model is nudged to continue.
- **Scripted**, a deterministic policy that calls the same tools on the same
  data. Used when no key is set, so the demo never breaks and tests stay offline.

## Stock safety

- Approvals and stock changes run in a transaction with the stock row locked by
  `SELECT ... FOR UPDATE`, so two admins approving at once can never over-draw stock.
- A database `CHECK` constraint makes negative stock impossible.
- A request can be approved when stock exactly equals the units needed.

`test_concurrent_approvals_never_overdraw` runs two approvals in parallel threads
against PostgreSQL and checks that only one succeeds.

## Run locally

Requirements: Python 3.12, Node 20+, and optionally Docker.

```bash
# backend
python3 -m venv .venv && .venv/bin/pip install -r backend/requirements-dev.txt
cp .env.example .env                      # DJANGO_DEBUG=1, SQLite by default
cd backend && ../.venv/bin/python manage.py migrate && ../.venv/bin/python manage.py seed_demo
../.venv/bin/python manage.py runserver   # API on :8000

# frontend (second terminal)
cd frontend && npm install && npm run dev # UI on :5173, proxies /api to :8000
```

Or the production-like stack with PostgreSQL:

```bash
docker compose up --build                 # http://localhost:8000
```

Demo accounts (password `demo-pass-123` locally, or `DEMO_PASSWORD`):
`admin_demo` (admin), `diya`, `kabir`, `aarav` (donors), `ananya`, `ishaan` (patients).

To use Gemini, add `GEMINI_API_KEY=...` to `.env` (free key from
[Google AI Studio](https://aistudio.google.com/apikey)).

## Tests

```bash
cd backend && ../.venv/bin/python -m pytest                     # SQLite: 35 pass, 1 skipped
DATABASE_URL=postgres://... ../.venv/bin/python -m pytest       # PostgreSQL: all 36, incl. the race test
```

36 tests cover blood-group compatibility, eligibility rules, transactional
approvals, the concurrency race, role permissions, the agent's tool validation,
"the agent never changes stock", prompt injection, and the Gemini adapter
(retries, model fallback, empty replies, thought signatures) against fake SDK
responses. Tests never call a real model, even if `.env` contains a key.

## Environment variables

| Variable | Default | Purpose |
|---|---|---|
| `DJANGO_SECRET_KEY` | required in production | Django signing key |
| `DJANGO_DEBUG` | `0` | Development mode |
| `DATABASE_URL` | SQLite | PostgreSQL connection string |
| `AI_PROVIDER` | `auto` | `auto`, `gemini` or `scripted` |
| `GEMINI_API_KEY` | none | Enables Gemini |
| `GEMINI_MODEL` | `gemini-3.5-flash-lite` | Primary Gemini model |
| `GEMINI_FALLBACK_MODELS` | `gemini-3.5-flash` | Comma-separated models tried when the primary is overloaded |
| `GEMINI_TIMEOUT_SECONDS` | `40` | Per-request timeout for a model call |
| `AGENT_MAX_STEPS` | `20` | Max model turns per run |
| `DONATION_INTERVAL_DAYS` | `90` | Minimum gap between donations |
| `LOW_STOCK_THRESHOLD` | `5` | Units below which a group is "low" |
| `SEED_DEMO` / `DEMO_PASSWORD` | `0` / none | Seed demo data on container start |

## Project layout

```
backend/
  config/       settings (env-driven), URLs, SPA fallback
  accounts/     User with role, donor/patient profiles, auth API
  bloodbank/    models, compatibility + eligibility rules, transactional services, API
  agent/        tools, providers (Gemini / scripted), runner, audit models, API
  tests/        pytest suite
frontend/src/   React pages: admin overview, AI copilot, requests, donations, stock, people;
                donor/patient dashboard and AI assistant
Dockerfile, docker-entrypoint.sh, docker-compose.yml
```

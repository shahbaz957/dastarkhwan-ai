# Dastarkhwan AI — Project Analysis

**Reviewed:** 2026-12-13  
**Scope:** Repository structure, application source, configuration examples, documented workflows, integrations, and available test/evaluation scripts. This is a source review; I did not install dependencies, run the services, or verify external API credentials.

## Executive summary

Dastarkhwan AI is a two-part restaurant operations prototype: a Next.js customer/admin interface and a FastAPI backend. The backend combines a LangGraph conversation workflow, SQLAlchemy/PostgreSQL persistence, rule-based ordering tools, and a Groq-hosted language model. Voice capture is browser-based, using Web Speech or a direct Deepgram WebSocket, with browser speech synthesis for output. JSON fixtures and a small Python HTTP server support frontend and contract development without the real backend.

The project has a substantial feature surface and a useful separation between language understanding and code-owned business facts. It is **not production-ready** based on the source reviewed. Highest-priority gaps are admin/API authorization, browser exposure of the Deepgram key, broad CORS, incomplete production database migration/deployment practices, inconsistent setup documentation, and absence of automated backend/frontend unit test suites. There are also integration and UX risks around direct-to-vendor voice connectivity and mock-versus-real behavior.

## How it is built

### Repository map

- `web/`: Next.js 16 / React 19 / TypeScript app. Customer ordering pages, admin operations pages, shared UI/context, API clients, and voice feature live under `web/src/`.
- `backend/`: FastAPI app, SQLAlchemy models, LangGraph agent, business tools, inventory operations, and API routers under `backend/app/`.
- `data/seed_menu.json`: initial menu, deals, operating hours, ingredients, and recipe data.
- `contracts/fixtures/`: JSON response fixtures used by UI mock mode and mock endpoints.
- `mock_server.py`: lightweight fixture-backed HTTP server on port 8000.
- `test_contracts.sh`: shell smoke script for the API surface.
- `eval/scenarios.json` and `backend/run_eval_scenarios.py`: conversational scenario benchmark against a running backend.
- `team-docs/`: team responsibility notes.

### Request and data flow

1. The browser renders customer or admin pages in the single Next.js app.
2. Customer and admin API clients select between fixture/mock behavior and the real backend using `NEXT_PUBLIC_USE_MOCKS`.
3. In live mode, those clients send HTTP requests to `NEXT_PUBLIC_API_URL` (default `http://localhost:8000`). FastAPI exposes `/chat`, menu, order, reservation, feedback, and `/admin/*` endpoints.
4. `/chat` invokes a LangGraph state machine. The graph routes turns through conversation, order, clarification, verification, substitution, confirmation, and human-handoff logic. PostgreSQL-backed LangGraph checkpoints use the session ID as the thread ID.
5. SQLAlchemy models persist menu, orders, order lines, reservations, sessions/traces, inventory, purchase orders, handoffs, and feedback. Business tools calculate totals, validate items, check availability, estimate preparation time, and update inventory.
6. The admin pages read and mutate the same backend data for kitchen queue, pickups, inventory, handoffs, purchase orders, analytics, and feedback/failure views.
7. Voice capture is in the browser. The voice feature can use native browser speech recognition or Deepgram streaming STT. TTS uses `speechSynthesis`; the browser/vendor support and language voices therefore affect behavior.

### Important implementation details

- FastAPI is initialized in `backend/app/main.py`; startup creates missing SQLAlchemy tables, applies one hand-written additive order column check, and initializes the Postgres checkpointer.
- This is `create_all` plus a one-off schema alteration, not a versioned migration system. It is convenient locally but risky for coordinated upgrades and production rollbacks.
- The mock mode in the web client is primarily local fixture loading and browser/local state; the separate `mock_server.py` is useful for API contract checks. These are not equivalent to the stateful PostgreSQL backend.
- The documented business principle—LLM for language, code for truth—is reflected in separate cart, totals, validation, inventory, and analytics functions. The LLM still needs operational failure handling and testing to ensure it cannot accidentally turn an error/fallback response into a successful workflow.

## Integrations

| Integration | Where/how it is used | Operational notes |
|---|---|---|
| PostgreSQL | SQLAlchemy application data and LangGraph checkpoint storage | Required for the real backend; create the DB and configure `DATABASE_URL`. Startup runs schema creation/checkpoint setup. |
| Groq | LangChain model provider; default model is `openai/gpt-oss-120b` | `GROQ_API_KEY` is required for model-backed flows. Confirm provider/model availability and quotas in the intended Groq account before deployment. |
| LangGraph | Agent routing, resumable state, human interrupt/checkpoint workflow | Checkpoint persistence depends on PostgreSQL and stable session IDs. Exercise restart/resume and handoff against a real database. |
| LangSmith | Optional trace collection configured in `backend/.env.example` | Traces may contain messages/cart data; use synthetic data or apply privacy controls. |
| Deepgram | Optional direct browser WebSocket STT (`nova-3`) | `NEXT_PUBLIC_DEEPGRAM_API_KEY` is compiled into client-side code and exposed to users. Do not use a durable secret this way; issue short-lived scoped tokens from a backend endpoint instead. |
| Browser Web Speech / speech synthesis | Alternative STT path and TTS path | Support and Urdu quality vary by browser, OS, and installed voices. Test the intended devices and languages; document fallback behavior. |
| Next.js fixture route | Reads contract JSON from `contracts/fixtures/` | Good for UI development, but static fixtures do not validate database persistence, workflow recovery, or backend authorization. |

No payment gateway, SMS provider, supplier API, or telephony integration is implemented in the reviewed source. README lists these as future work.

## Current issues and recommended fixes

Priority is based on production impact; the items below are findings from source/config review, not a claim that each has been reproduced at runtime.

### Critical before any public deployment

1. **Admin and customer API routes have no visible authentication/authorization.** The `/admin/*` routes include order/menu changes, inventory adjustments, purchase-order approvals, handoff decisions, and operational data. Anyone who can reach the API may be able to read or mutate them. Add authenticated identities, role/tenant authorization on every route, audit records, rate limits, and negative authorization tests. Keep admin routes private until then.
2. **Deepgram credentials are designed to be public.** `deepgramStt.ts` reads `NEXT_PUBLIC_DEEPGRAM_API_KEY`, a Next.js public environment variable. A long-lived API key in browser bundles can be extracted and abused. Replace it with a backend-issued, short-lived token or a server-side audio proxy; rotate any key previously shipped to a browser.
3. **CORS is unrestricted.** `main.py` sets `allow_origins=["*"]`, `allow_credentials=True`, and allows every method/header. Configure an explicit environment-driven allowlist for deployed customer/admin origins and only necessary methods/headers.
4. **Customer/order privacy and access control need a review.** Orders can be queried/cancelled by ID and operational endpoints return customer/order data. Require an authorized customer/session ownership proof for customer routes and role checks for staff views; avoid treating unguessable-looking IDs as access control.

### High priority for correctness and deployment

5. **Documented real-backend command is wrong.** Root `README.md` says `uvicorn main:app`; the actual app is `app.main:app` when run from `backend/`. `backend/README.md` has the correct command. Consolidate the instructions so a clean checkout has one accurate path.
6. **Environment setup is split across incompatible locations.** The root `.env.example` contains frontend-style keys, while the backend expects `backend/.env`; Next.js started from `web/` expects `web/.env.local` (or another supported web env file). Copying the root example does not automatically configure either process. Provide explicit backend and web examples and state each working directory.
7. **Database setup and schema evolution are fragile.** Runtime `create_all` plus `ensure_order_schedule_schema()` only covers a specific additive column and cannot safely represent future renames, constraints, or rollback. Introduce Alembic migrations, run them as a deployment step, and avoid relying on app startup to mutate production schema.
8. **Python dependency declaration is underspecified.** `backend/requirements.txt` lists `dotenv`, while code imports `from dotenv import load_dotenv`. Declare the intended distribution explicitly as `python-dotenv`, pin/test compatible dependency versions, and use a lock/constraints file for repeatable installs.
9. **Local run instructions assume prerequisites without documenting them.** A real run requires a supported Python version, Node/npm, PostgreSQL, database role/database, and Groq credentials. Add a prerequisite/version matrix and a clear health-check sequence; offer a Docker Compose dev setup if onboarding should be one-command.
10. **No automated isolated test suite is evident.** The repository includes API smoke checks and scenario evaluation, but no pytest suite, frontend component tests, or CI workflow was found. Add unit tests for cart/totals/validators/inventory/status transitions and API authorization; add mocked integration tests for LLM/checkpoint paths and frontend tests for API mode selection. Run contract/eval checks in CI against disposable Postgres.
11. **Mock/live modes can be confused.** The frontend default in the root sample is `NEXT_PUBLIC_USE_MOCKS=true`; mock mode serves fixture-based UI behavior rather than exercising real API persistence. Make mode explicit in the UI/docs and add a separate live-backend profile. Keep test names/output clear about which implementation they cover.
12. **Potential concurrent stock/order race needs database-level protection.** Inventory is deducted during order processing. Review transaction boundaries and concurrent confirmations; use atomic conditional updates/row locking and idempotency keys so retries do not double-create orders or double-deduct stock.

### Medium priority / maintainability

13. **Voice integrations are browser- and network-dependent.** Deepgram WebSocket failures, microphone denial, dropped connections, unsupported codecs, and missing Urdu voices need user-visible states and graceful fallback tests. Do not rely only on local browser support for a core accessibility path.
14. **Broad exception fallback can hide operational failures.** `invoke_llm_safely` prints an exception and returns a generic handoff sentence. Make the failure typed/observable, avoid logging secrets or personal data, ensure downstream routing produces an actual handoff state, and test provider timeout/rate-limit/invalid-key cases.
15. **Setup and repository documentation drift.** Root README lists `docs/team/` and `docs/report/`, but current files are in `team-docs/`; it also provides the incorrect backend command. Reconcile the tree and add a single source of truth for local setup and testing.
16. **Operational details need production hardening.** Add structured logs, metrics, request IDs, readiness checks that validate PostgreSQL/checkpointer/model configuration, backup/restore procedures, secret management, and deployment guidance. `/health` currently reports process health rather than dependency readiness.
17. **Input schemas need explicit constraints.** Add Pydantic constraints for message length, phone/name fields, reservation party size/date/time, channel and order quantities, and stricter status/action enums. Validate behavior consistently between mock and live implementations.
18. **Reservation business rules need test coverage.** Validate past dates, operating hours, capacity, duplicate bookings, and timezone handling in code. The smoke script uses a hard-coded reservation date (`2026-12-12`) that is already in the past relative to this report date (`2026-12-13`); use a future date generated at runtime or a deterministic fixture clock.

## How to run locally

### Option A: UI with fixture/mock behavior

Prerequisites: Node.js/npm installed. Open two terminals from the repository root.

Terminal 1 — Next.js UI:

```bash
cd web
npm ci
NEXT_PUBLIC_USE_MOCKS=true NEXT_PUBLIC_API_URL=http://localhost:8000 npm run dev
```

Open `http://localhost:3000`. In this mode the frontend primarily uses local fixtures; the real database and Groq agent are not required for the mock interactions.

Terminal 2 — optional fixture HTTP API for contract checks:

```bash
python3 mock_server.py
```

The UI mock mode does not require this server; it is a separate fixture-backed API for the smoke script and independent API consumers.

### Option B: Real backend plus UI

Prerequisites: Python 3, Node.js/npm, PostgreSQL, and a Groq API key.

1. Create and configure PostgreSQL. Example for a local default PostgreSQL role:

```bash
createdb dastarkhwan
```

2. Set up and initialize the backend:

```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
cp .env.example .env
```

Edit `backend/.env` and set at minimum:

```dotenv
DATABASE_URL=postgresql+psycopg://postgres:YOUR_PASSWORD@localhost:5432/dastarkhwan
GROQ_API_KEY=your_real_groq_key
```

Then initialize the tables and seed menu/inventory data, and start the API:

```bash
python -c "from app.db import Base, engine; import app.models; Base.metadata.create_all(bind=engine)"
python -m app.seed
uvicorn app.main:app --reload --port 8000
```

The app also creates tables/checkpoint schema during startup. The explicit table creation command follows the current backend README; do not use it as a substitute for future migrations. Verify `http://localhost:8000/health`, `http://localhost:8000/db-health`, and `http://localhost:8000/docs`.

3. In another terminal configure and run the web client in live mode:

```bash
cd web
npm ci
NEXT_PUBLIC_USE_MOCKS=false NEXT_PUBLIC_API_URL=http://localhost:8000 npm run dev
```

Open `http://localhost:3000`. Restart Next.js after changing `.env.local`; `NEXT_PUBLIC_*` values are embedded at build/start time. Do not add a Deepgram secret to a `NEXT_PUBLIC_*` variable.

### Contract and scenario checks

With either the fixture server or real API listening on port 8000:

```bash
# From the repository root
bash ./test_contracts.sh

# Against the real backend, from the repository root
cd backend
source .venv/bin/activate
python run_eval_scenarios.py --base-url http://127.0.0.1:8000
```

The contract script exercises many endpoints but is not a unit-test suite. The scenario runner exercises conversational flows and may need seeded data plus a working Groq key. Read scenario failures individually; a green fixture smoke run does not establish that the production backend is correct.

### Build/lint web app

```bash
cd web
npm run lint
npm run build
```

## Suggested remediation order

1. Keep the service private; implement auth/roles and restrict CORS; remove the public Deepgram secret pattern and rotate exposed credentials.
2. Correct the setup docs and environment examples; establish a reproducible clean-checkout run using exact Python/Node/PostgreSQL versions.
3. Add database migrations, request idempotency, and concurrency-safe inventory/order transactions.
4. Build focused backend tests and CI for business rules, API permissions, persistence/recovery, and mocked integration failures.
5. Test voice behavior on target browsers/devices; add user-visible fallbacks and privacy-safe observability.
6. Add production operations guidance: secrets, logging/metrics, backups, readiness, deployment, and rollback.

## Files inspected

Primary references include `README.md`, `backend/README.md`, `backend/requirements.txt`, `backend/app/main.py`, `backend/app/db.py`, `backend/app/models.py`, `backend/app/agent/`, `backend/app/routers/`, `backend/app/tools/`, `backend/app/ops/`, `web/package.json`, `web/src/lib/`, `web/src/context/CustomerContext.tsx`, `web/src/features/voice/`, `mock_server.py`, `test_contracts.sh`, and `backend/run_eval_scenarios.py`.

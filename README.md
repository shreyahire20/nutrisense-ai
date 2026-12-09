# NutriSense AI

A web-based nutrition assistant that reduces typing. Instead of searching a food database item
by item, you photograph the plate; instead of re-reading a nutritionist's PDF, you upload it
once and it becomes a daily checklist.

- **Photograph a meal** → the AI names what it sees, you correct anything wrong, confirm, and
  it's logged with nutrition values from the USDA food database.
- **Upload a diet-plan PDF** → the AI extracts meal slots, targets and restrictions, you review
  them side by side and edit anything, and on confirmation it becomes a recurring daily
  checklist.
- **Answer one tap-only question** at moments where it's relevant — never a text box.

Two rules run through the whole thing. **Nothing AI-derived is saved until you confirm it**, and
**nutrition numbers are never invented by the model** — every one traces to a food-database
record.

Phase 1 MVP, built as a solo academic project for IU International University of Applied
Sciences. `CONTEXT.md` is the conception-report baseline and the source of the FR/NFR/WP/test
IDs used throughout the code, commits and issue tracker.

## Live demo

- Website: https://nutrisense-shreya.vercel.app
- API health check: https://nutrisense-api-shreya-two.vercel.app/health

Both run on free plans (two Vercel Hobby projects and a Neon Postgres database). How it is
set up is in [`docs/DEPLOYMENT-VERCEL.md`](docs/DEPLOYMENT-VERCEL.md). The database sleeps
when idle, so the first request after a quiet spell takes a second or two longer.

## Status

Phase 1 is feature-complete. `docs/ACCEPTANCE.md` is the acceptance record: every Must-have
requirement has passing evidence, one release-gate requirement is not met (NFR-01,
photo-analysis time), and three are conditional. The honest summary of what
the AI actually does is `evaluation/FINDINGS.md`.

## Running it locally

You need Docker, and for the AI features a Google Gemini API key.

```bash
cp .env.example .env     # then fill in JWT_SECRET and GEMINI_API_KEY (USDA_API_KEY optional)
docker compose up --build
```

The SPA is then on http://localhost:5173 and the API on http://localhost:8000.
`GET /health` answers `{"status":"ok"}`; the API's own docs are at http://localhost:8000/docs.

Without a Gemini key everything except the two AI endpoints works; those answer 503 with a
clear message rather than failing oddly. Without a USDA FoodData Central key
(free at https://fdc.nal.usda.gov/api-key-signup) meals are logged without nutrition values,
because the app never lets the model invent them.

### Without Docker

```bash
# API — needs a PostgreSQL 16 to point DATABASE_URL at
cd backend && uv sync && uv run alembic upgrade head
uv run uvicorn app.main:create_app --factory --reload

# SPA
cd frontend && npm install && npm run dev
```

## Running the tests

```bash
# Unit, integration and performance. Needs a PostgreSQL for the DB-backed tests;
# without TEST_DATABASE_URL those skip rather than fail.
cd backend
TEST_DATABASE_URL="postgresql+psycopg://test:test@localhost:5439/nutriai_test" uv run pytest

# RG-01: the Must-have smoke suite on its own
TEST_DATABASE_URL=... uv run pytest -m regression

# Frontend component tests
cd frontend && npm test -- --run

# ST-01, ST-02 and US-01 in real browsers. Starts its own API and SPA; needs a
# `nutriai_e2e` database, which it migrates itself.
cd e2e && npx playwright test

# The evaluation harness's own tests (no API key, no database)
cd backend && uv run python -m pytest ../evaluation/tests -q --rootdir=..

# AI-03 against the live Gemini API — 15 billed calls
uv run --project backend python evaluation/run.py plans
```

A test database for the first three is one command:

```bash
docker run -d --name nutriai-test-pg --restart unless-stopped \
  -e POSTGRES_USER=test -e POSTGRES_PASSWORD=test -e POSTGRES_DB=nutriai_test \
  -p 5439:5432 postgres:16
docker exec nutriai-test-pg createdb -U test nutriai_e2e   # for the e2e suite
```

## Layout

```
backend/       FastAPI application (Python 3.11), one package per C4 component
  app/auth             signup, login, JWT, preference survey
  app/meal_photo       the only component that sends photos to Gemini
  app/diet_plan        the only component that sends PDFs to Gemini
  app/nutrition_lookup the only caller of USDA FoodData Central
  app/quick_tap        tap-only contextual questions
  app/checklist_log    daily checklist, meal history, dashboard
  app/common/crypto.py encryption at rest for uploads
frontend/      React 18 + TypeScript SPA (Vite)
e2e/           Playwright: the Must-have journeys on Chromium, Firefox and WebKit
evaluation/    labelled test sets, scoring, and the AI accuracy evidence
specs/         one spec per work item, written before the code
docs/          acceptance record, test record, user and technical guides
```

## Documentation

| Document | What it's for |
|---|---|
| [`docs/USER-GUIDE.md`](docs/USER-GUIDE.md) | Using the app, with no reference to internals |
| [`docs/TECHNICAL.md`](docs/TECHNICAL.md) | Architecture, configuration, maintenance, known limits |
| [`docs/DEPLOYMENT.md`](docs/DEPLOYMENT.md) | Deploying it with Docker on a VM, start to finish, including rollback |
| [`docs/DEPLOYMENT-VERCEL.md`](docs/DEPLOYMENT-VERCEL.md) | The free public demo on Vercel + Neon |
| [`HOW_TO_RUN_THIS_APP.md`](HOW_TO_RUN_THIS_APP.md) | Step-by-step local setup for non-developers |
| [`docs/ACCEPTANCE.md`](docs/ACCEPTANCE.md) | AT-01: every requirement and its evidence (generated) |
| [`docs/TEST-RECORD.md`](docs/TEST-RECORD.md) | Every test case in the report's §9 and where it lives |
| [`docs/PHASE-2-INPUTS.md`](docs/PHASE-2-INPUTS.md) | What Phase 1 left for Phase 2, and why |
| [`evaluation/FINDINGS.md`](evaluation/FINDINGS.md) | What the AI actually does, measured |
| [`CONTEXT.md`](CONTEXT.md) | The conception-report baseline — requirements, risks, plan |

## Conventions

- Requirement IDs (`FR-05`, `NFR-07`), test IDs (`IT-02`, `AI-03`) and work packages (`WP6`)
  come from `CONTEXT.md` and appear in code comments, test names, commits and issue tracking.
  If you change behaviour, the requirement ID is how you find what else cares.
- Each work item gets a spec in `specs/` **before** the code, and the spec's acceptance
  criteria are what the tests verify.
- One task, one branch, one merge. `main` is always deployable.

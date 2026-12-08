# NUTRI-9 – WP1 Detailed design & project setup

**Plane:** https://app.plane.so/nutriai/browse/NUTRI-9/   **Branch:** nutri-9/project-setup   **Covers:** Foundation, NFR-13; prepares NFR-11, NFR-14, FR-01, FR-10, FR-23

## Goal

When this is done a developer can clone the repo, copy `.env.example` to `.env`, run `docker compose up`, and get a running PostgreSQL 16, a FastAPI API answering `GET /health`, and a Vite dev server serving a placeholder React screen. The database schema for the six domain entities exists as a versioned Alembic migration, and every push runs lint and tests for both halves in CI. No feature logic is implemented; the structure is frozen so WP2–WP6 can each fill in one API component.

## Scope

**In**
- Monorepo layout: `backend/` (FastAPI, Python 3.11, Pydantic v2, SQLAlchemy 2, Alembic), `frontend/` (React 18, TypeScript, Vite), root `docker-compose.yml`, root `.env.example`, `.github/workflows/ci.yml`.
- Backend package skeleton with one sub-package per C4 Level 3 component (CONTEXT.md §7) and interface stubs for the two external integrations (NFR-11).
- Frozen DB schema for User, MealLog, FoodItem, DietPlan, ChecklistInstance, QuickTapResponse as SQLAlchemy models plus initial Alembic migration (NFR-13), including auth and audit fields called out in CONTEXT.md §6.2 (FR-01, NFR-14).
- Env-var configuration for `DATABASE_URL`, `JWT_SECRET`, `GEMINI_API_KEY`, `USDA_API_KEY`, `UPLOAD_DIR`.
- CI: ruff + pytest (backend, with a Postgres service), eslint + tsc + vitest (frontend).

**Out (deferred, with ID)**
- Signup/login endpoints and JWT middleware → NUTRI-10 (WP2, FR-01–FR-04, NFR-06).
- Any Gemini or USDA call → NUTRI-11 / NUTRI-12 (WP3, WP4). Only interface stubs here.
- Encrypted object storage on the deployment platform → NUTRI-17 (WP9, NFR-07). Dev uses a local volume at `UPLOAD_DIR`.
- Deployment to a cloud VM, public demo URL → NUTRI-17 (WP9).
- Frontend screens beyond a placeholder route → WP2–WP6.

## Acceptance criteria

- [x] AC-1 (Foundation) `docker compose up` starts `db` (postgres:16), `api`, `web`; `GET http://localhost:8000/health` returns `200 {"status":"ok"}` and the web dev server serves the placeholder page.
- [x] AC-2 (Foundation) All runtime configuration is read from environment variables via a single settings object; `.env.example` lists every variable with a comment; the API refuses to start with a clear message if `DATABASE_URL` or `JWT_SECRET` is missing. `GEMINI_API_KEY` and `USDA_API_KEY` are optional at startup (they are not used until WP3/WP4).
- [x] AC-3 (NFR-13) `alembic upgrade head` on an empty database creates exactly the tables `users`, `meal_logs`, `food_items`, `diet_plans`, `checklist_instances`, `quick_tap_responses` (plus `alembic_version`); `alembic check` reports no drift between models and migrations.
- [x] AC-4 (NFR-14, FR-01) `users` has `email` (unique) and `password_hash`; `meal_logs` and `diet_plans` carry `created_by`, `created_at`, `updated_at`, `confirmed_at`; every table has `created_at`.
- [x] AC-5 (FR-23, UT-02 prep) `checklist_instances` has a unique constraint on `(plan_id, date)` so at most one instance can exist per plan per day.
- [x] AC-6 (FR-10 prep) `food_items` has a nullable `food_db_ref` column reserved for the USDA FoodData Central record id.
- [x] AC-7 (NFR-11) Backend has sub-packages `auth`, `meal_photo`, `diet_plan`, `nutrition_lookup`, `quick_tap`, `checklist_log`, each exposing an `APIRouter` mounted under `/api/v1/<name>` with a single placeholder `GET /` (FastAPI does not surface an included router that has no routes); `integrations/gemini.py` and `integrations/usda.py` define `Protocol` classes only, with no HTTP code.
- [x] AC-8 (Foundation) GitHub Actions runs on every push and pull request: backend job (ruff check, ruff format --check, pytest against a `postgres:16` service), frontend job (eslint, `tsc -b --noEmit`, vitest, `vite build`). Both jobs pass on this branch.
- [x] AC-9 (Foundation) `frontend/` builds with `npm run build`; a typed API client module exposes `getHealth()`; one Vitest test renders the placeholder screen.

## Design

### Repository layout

```
backend/
  pyproject.toml            # uv-managed; deps: fastapi, uvicorn, pydantic-settings, sqlalchemy, alembic, psycopg[binary], bcrypt, python-jose (WP2 will use), pytest, httpx, ruff
  alembic.ini
  alembic/env.py, versions/0001_initial_schema.py
  app/
    main.py                 # create_app(), mounts routers, /health
    config.py               # Settings(BaseSettings)
    db.py                   # engine, SessionLocal, Base, get_db
    models/                 # one file per entity, all import Base
    auth/router.py  meal_photo/router.py  diet_plan/router.py
    nutrition_lookup/router.py  quick_tap/router.py  checklist_log/router.py
    integrations/gemini.py  integrations/usda.py   # Protocols only
  tests/conftest.py, test_health.py, test_config.py, test_schema.py
  Dockerfile
frontend/
  package.json, vite.config.ts, tsconfig.json, .eslintrc.cjs
  src/main.tsx, App.tsx, api/client.ts, App.test.tsx
  Dockerfile
docker-compose.yml
.env.example
.github/workflows/ci.yml
```

### Schema (frozen for Phase 1)

| Table | Columns |
|---|---|
| `users` | id UUID PK, email TEXT UNIQUE NOT NULL, password_hash TEXT NOT NULL, name TEXT, restrictions JSONB NOT NULL DEFAULT '[]', goals JSONB NOT NULL DEFAULT '[]', active BOOL NOT NULL DEFAULT true, onboarding_completed BOOL NOT NULL DEFAULT false, created_at, updated_at |
| `meal_logs` | id UUID PK, user_id FK users, source ENUM(photo, manual), image_ref TEXT NULL, total_nutrition JSONB NULL, status ENUM(pending, confirmed), logged_at TIMESTAMPTZ NOT NULL, created_by FK users, created_at, updated_at, confirmed_at NULL |
| `food_items` | id UUID PK, meal_log_id FK meal_logs ON DELETE CASCADE, label TEXT NOT NULL, confidence FLOAT NULL, portion JSONB NULL, nutrition JSONB NULL, food_db_ref TEXT NULL, created_at |
| `diet_plans` | id UUID PK, user_id FK users, source_file TEXT NULL, restrictions JSONB NOT NULL DEFAULT '[]', daily_targets JSONB NULL, checklist_template JSONB NULL, confirmed BOOL NOT NULL DEFAULT false, created_by FK users, created_at, updated_at, confirmed_at NULL |
| `checklist_instances` | id UUID PK, plan_id FK diet_plans ON DELETE CASCADE, date DATE NOT NULL, slot_statuses JSONB NOT NULL DEFAULT '{}', created_at, updated_at, UNIQUE(plan_id, date) |
| `quick_tap_responses` | id UUID PK, user_id FK users, question_id TEXT NOT NULL, response JSONB NOT NULL, linked_entity_type ENUM(meal_log, diet_plan, day) NULL, linked_entity_id UUID NULL, created_at |

All timestamps are `TIMESTAMPTZ`, `created_at` defaults to `now()`, `updated_at` is set on update by the ORM. Cascades on `food_items` and `checklist_instances` support NFR-12 deletion later.

Additions beyond the §6.2 domain model, each tied to a requirement: `email`/`password_hash`/`onboarding_completed` (FR-01, FR-02), `goals` (FR-02), `status`/`confirmed_at` (FR-08, NFR-04), `food_db_ref` (FR-10), `created_by` (NFR-14), `linked_entity_type` (FR-26), `user_id` on `quick_tap_responses` (SC-01 cross-user isolation).

### Services and config

- `docker-compose.yml`: `db` (postgres:16, volume `pgdata`, healthcheck), `api` (build `backend/`, runs `alembic upgrade head` then uvicorn, depends on db healthy, port 8000), `web` (build `frontend/`, Vite dev server, port 5173, `VITE_API_URL=http://localhost:8000`).
- `Settings` uses pydantic-settings; `.env` is read locally, real env in Compose/CI.
- No external calls anywhere in this work package.

## Tests

| Test ID | Verifies | Type |
|---|---|---|
| WP1-T01 `test_health_returns_ok` | AC-1 | pytest (TestClient, runs startup) |
| WP1-T02 `test_settings_reads_env`, `test_external_api_keys_are_optional`, `test_settings_missing_required_fails[DATABASE_URL, JWT_SECRET]`, `test_app_startup_fails_without_required_config` | AC-2 | pytest |
| WP1-T03 `test_migration_creates_expected_tables` | AC-3 | pytest against Postgres (Compose or `docker run` locally, service container in CI) |
| WP1-T04 `test_alembic_check_no_drift` | AC-3 | pytest (runs `alembic check`) |
| WP1-T05 `test_audit_and_auth_columns_present[6 tables]`, `test_users_email_is_unique` | AC-4, AC-6 | pytest (SQLAlchemy inspector) |
| WP1-T06 `test_checklist_instance_unique_per_day` | AC-5 | pytest (insert twice, expect IntegrityError) |
| WP1-T07 `test_component_router_mounted[6 components]`, `test_gemini_integration_is_protocol_only`, `test_usda_integration_is_protocol_only` | AC-7 | pytest (OpenAPI paths, `inspect.getsource`) |
| WP1-T08 `App.test.tsx` renders placeholder; `client.test.ts` covers `getHealth()` success and error | AC-9 | Vitest + RTL |
| CI run green on branch | AC-8 | GitHub Actions |
| Manual: `docker compose up`, curl `/health`, load web page, list tables | AC-1 | walkthrough, recorded in the Plane comment |

Tests carry their WP1-Txx ID and the AC/requirement ID in the docstring.

## Open questions

All resolved on 2026-09-21 (user replied "go"):

1. **Branch name.** Work happens on `nutri-9/project-setup`, created from `main` inside the worktree.
2. **Package managers.** `uv` for Python, `npm` for the frontend; the Dockerfiles and CI use the same.
3. **Tests that need Postgres.** WP1-T03 to T06 read `TEST_DATABASE_URL` and skip with a reason when unset; CI always sets it.
4. **Schema additions.** All columns listed under "Additions beyond the §6.2 domain model" are accepted and frozen in migration `0001_initial_schema`.
5. **Toolchain versions (found during implementation).** The Vite template now defaults to React 19 and oxlint; pinned back to React 18 and eslint per the report. Vitest 5 is required for Vite 8 type compatibility. Starlette's test client now needs the `httpx2` package.

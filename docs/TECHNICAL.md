# NutriSense AI — technical guide

For whoever maintains or extends this. `CONTEXT.md` is the requirements baseline;
`specs/NUTRI-*.md` are the per-work-item specifications. This file is the running system.

## Architecture

Three containers and two external services (CONTEXT.md §7):

```
Browser ──HTTPS──> Caddy ─┬─ /api/* ──> API (FastAPI, Python 3.11) ──> PostgreSQL 16
                          │                    │                       encrypted uploads volume
                          └─ /*     ──> static SPA build
                                               ├──> Google Gemini      (vision + document)
                                               └──> USDA FoodData Central (nutrition)
```

Only the API talks to the database, to object storage and to the two external systems. The SPA
never holds a third-party credential. In deployment Caddy puts the SPA and the API on one
origin, so CORS does not apply at all; in development they are separate origins and
`CORS_ORIGINS` does.

### Components

One Python package per C4 Level 3 component, each mounted at `/api/v1/<name>`. `test_components.py`
asserts this structurally, so the architecture and the code cannot drift apart.

| Package | Responsibility |
|---|---|
| `app/auth` | Signup, login, JWT issue and verify, the preference survey |
| `app/meal_photo` | Photo analysis, portion heuristic, confirmation, deletion. **The only component that sends photos to Gemini.** |
| `app/diet_plan` | PDF extraction, review, activation, deletion. **The only component that sends PDFs to Gemini.** |
| `app/nutrition_lookup` | **The sole caller of USDA FoodData Central.** Holds no tables. |
| `app/quick_tap` | The tap-only question catalogue and stored responses |
| `app/checklist_log` | Daily checklist, meal history, nutrition summary |
| `app/common` | Confidence bands, upload encryption, cross-component deletion |
| `app/integrations` | `gemini.py` and `usda.py`: Protocol definitions plus the vendor client |

**NFR-11 is enforced, not just intended.** `google.genai` is importable from
`app/integrations/gemini.py` alone and `pypdf` from `app/diet_plan/pdf_text.py` alone;
`test_components.py` fails if a second module imports either. Everything else depends on the
`GeminiClient` / `UsdaClient` Protocols, which is also what lets every test substitute a fake
and the E2E suite stub both services from outside the application.

### Authentication

`app/main.py` mounts every component router behind `Depends(get_current_user)` wholesale, and
only `auth` protects its routes individually (signup and login must stay public). A route added
to any component is therefore protected without anyone remembering to protect it —
`test_security_routes.py` is parametrised over the live OpenAPI schema and will cover it
automatically.

### Confirmation-before-commit

The design rule from CONTEXT.md §10, and the reason two endpoints exist where one would do:

- `POST /meal_photo/analyze` stores the file and returns detections. It writes no meal.
- `POST /meal_photo/confirm` writes the meal, from what the user sent back.

Same shape for `diet_plan/extract` and `diet_plan/confirm`. `IT-02` and `IT-03` assert that
nothing is persisted before the confirm call, and that what is persisted is the user's edited
values rather than the raw extraction.

## Data model

Six tables (CONTEXT.md §6.2), created by a single Alembic revision.

| Table | Notes |
|---|---|
| `users` | Email unique, bcrypt password hash, restrictions and goals as JSONB |
| `meal_logs` | `status` is `pending` or `confirmed`; only confirmed counts as logged |
| `food_items` | Cascades from `meal_logs`. `food_db_ref` is the USDA trace required by FR-10 |
| `diet_plans` | `checklist_template` JSONB; `confirmed` gates activation |
| `checklist_instances` | Unique on `(plan_id, date)` — one per plan per day |
| `quick_tap_responses` | `linked_entity_id` is a **loose reference with no foreign key** |

That last row matters: because there is no FK, deleting a meal or plan does not cascade to its
quick-tap answers, so `app/common/deletion.py` removes them explicitly. Forgetting this would
leave rows pointing at nothing and quietly break NFR-12.

Audit fields (`created_by`, `created_at`, `updated_at`) are on every table that NFR-14 covers.
Checklist ticks record `done_by` and `done_at` inside the `slot_statuses` JSONB.

### Migrations (NFR-13)

```bash
cd backend
uv run alembic upgrade head              # apply
uv run alembic revision --autogenerate -m "NUTRI-nn: what changed"
uv run alembic check                     # models vs migrations
```

The API container runs `alembic upgrade head` before `uvicorn` starts, so a deployment can never
serve against an out-of-date schema. `test_migrations.py` asserts the history has a single head
and is linear, which is what keeps `upgrade head` unambiguous, and that every revision is
reversible — without a `downgrade`, rolling back a bad deploy means restoring a backup.

## Configuration

Everything comes from the environment or a `.env` file, via `app/config.py`. Required values
have no default, so the application fails at startup with a validation error rather than
running half-configured.

| Variable | Required | Notes |
|---|---|---|
| `DATABASE_URL` | yes | |
| `JWT_SECRET` | yes | At least 32 bytes |
| `JWT_EXPIRES_MINUTES` | no | 1440. No refresh tokens in Phase 1 |
| `CORS_ORIGINS` | no | JSON list. Irrelevant in deployment (one origin) |
| `UPLOAD_ENCRYPTION_KEY` | **in deployment** | Fernet key. Unset = uploads stored in the clear, with a warning at startup. The production compose refuses to start without it |
| `UPLOAD_DIR` | no | `./uploads` |
| `MAX_UPLOAD_BYTES` | no | 10 MB |
| `GEMINI_API_KEY` | no | Unset = the two AI endpoints answer 503 with a clear message |
| `GEMINI_MODEL` | no | `gemini-flash-lite-latest` |
| `GEMINI_TIMEOUT_SECONDS` | no | 60 — see Known limitations |
| `USDA_API_KEY` | no | Unset = meals log without nutrition rather than with invented values |

### Encryption at rest (NFR-07)

`app/common/crypto.py` is the whole of it: `encrypt`/`decrypt` around Fernet (AES-128-CBC with
an HMAC, so a tampered file fails loudly instead of decrypting to noise). Both storage modules
encrypt on write and decrypt on read, so nothing above them is aware of it.

**The key is not recoverable.** Lose it and every stored upload is unreadable. Back it up
wherever the database backups go.

If a future deployment moves uploads to an object store that encrypts server-side, this module
should be deleted rather than kept alongside it.

## Testing

`docs/TEST-RECORD.md` maps every test case in CONTEXT.md §9 to the test that runs it. In short:

```bash
cd backend && TEST_DATABASE_URL=... uv run pytest        # ~340 tests
cd backend && TEST_DATABASE_URL=... uv run pytest -m regression   # Must-have smoke suite
cd frontend && npm test -- --run
cd e2e && npx playwright test                            # 3 engines
uv run --project backend python evaluation/run.py plans  # AI-03, billed
```

DB-backed tests skip without `TEST_DATABASE_URL` rather than fail, so a contributor without
PostgreSQL still gets a useful run.

Two conventions worth keeping:

- **Every test names the requirement it verifies** in its name or docstring. That is how a
  change to `FR-09` finds the four tests that care.
- **Fakes live in `tests/*_fakes.py`** and implement the same Protocols as the real clients, so
  a test cannot drift from the interface it is standing in for.

## Known limitations

From `evaluation/FINDINGS.md`, measured rather than assumed:

1. **Extraction latency depends on Gemini's load (NFR-03, 20 s budget).** The same 15 one-page
   plans took a median 30 s in September 2026, when the API was degraded, and 3.9 s in December.
   About 1 s is the application. `GEMINI_TIMEOUT_SECONDS` defaults to 60 so that a slow spell
   gives a slow result rather than an error.

2. **A noisy scan returned a wrong number confidently.** 1800 kcal where the plan said 1600 —
   not flagged, not low-confidence. The review screen is what stands between this and a wrong
   calorie goal, which is exactly why FR-21 exists. Do not remove or shortcut that screen.

3. **The confidence indicator is not yet shown to predict correctness.** In the AI-03 run no
   value landed in the low band and both populated bands scored 100%, while the one wrong value
   was not low-confidence. It currently distinguishes *scanned* from *text* — a property of the
   input path. In the meal-photo run, wrong answers were still rated high.

4. **Food identification is good but not fast.** 92.3% of labelled foods were identified in 41
   photos, at a median 6.0 s against NFR-01's 5 s (`evaluation/FINDINGS.md`).

5. **`day_start` quick-tap questions are unreachable.** The API supports the trigger and a
   question exists, but nothing in the SPA asks it.

6. **No partial-failure message for PDF extraction.** NFR-10's own example is "we couldn't read
   2 items — tap to enter manually". Extraction currently either succeeds or fails whole.
   Low-confidence rules are flagged individually, which covers the intent but not the letter.

## Extending it

- **Adding an endpoint:** put it in the component package that owns the responsibility. It is
  protected by the global dependency automatically, and `SC-01` will cover it without changes.
- **Adding a quick-tap question:** add an entry to `app/quick_tap/catalogue.py`. It is tap-only
  by construction — the type has nowhere to put free text — and `UT-05` will check it.
- **Swapping the AI vendor:** implement the `GeminiClient` Protocol and change
  `app/meal_photo/dependencies.py`. Nothing else should need to know.
- **Adding a table:** model, then `alembic revision --autogenerate`, then check the generated
  migration by hand — autogenerate misses constraint and index changes more often than people
  expect.
- **Adding a requirement:** it goes in `CONTEXT.md`, then in the spec, then in
  `backend/tests/acceptance_matrix.py`, or `AT-01` will fail for having no evidence.

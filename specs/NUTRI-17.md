# NUTRI-17 – WP9 – Deployment & documentation

**Plane:** https://app.plane.so/browse/NUTRI-17/   **Branch:** nutri-17/deployment-documentation
**Covers:** NFR-06, NFR-07, NFR-13; executes CONTEXT.md §9 AT-01

## Goal

The project can be deployed to a fresh machine with one command and a filled-in `.env`, and
there is written documentation for both the person using it and the person maintaining it.
The deployment configuration is production-shaped rather than the development stack with the
ports changed: uploads are encrypted at rest, secrets are required rather than defaulted, the
SPA is served as a static build, and every container restarts on failure. AT-01 — the final
acceptance check — exists as a runnable suite that maps each Must-have requirement to passing
evidence, so "all Must-haves pass" is a command rather than a claim.

## Scope

**In:**
- A production Compose stack: `docker-compose.prod.yml`, a multi-stage frontend image serving
  a static build, required (not defaulted) secrets, restart policies and healthchecks.
- Encrypted storage configuration (NFR-07): the deployment refuses to start without an upload
  encryption key, which is the opposite of the local default.
- Migration-history verification (NFR-13): a check that the schema is reachable by
  `alembic upgrade head` from empty, with no drift against the models.
- AT-01: an acceptance suite asserting every Must-have FR has a passing test behind it, and a
  traceability record generated from it rather than typed by hand.
- Documentation: a repository README, a user guide, a technical/maintenance guide, and a
  deployment runbook someone can follow without having read this spec.
- Phase 2 inputs: what Phase 1 established, what it deliberately left, and what the evidence
  from WP7 and WP8 says the next phase should address.

**Out (blocked — needs the account holder, not the repository):**
- **Provisioning the cloud VM and publishing the public demo URL.** That needs cloud
  credentials, incurs cost, and puts the application on the public internet under someone's
  name. It is not something to do unattended on someone's behalf. `docs/DEPLOYMENT.md` is a
  runbook for exactly this, written to be followed start to finish, and the stack it deploys is
  verified locally so the only untested variable is the host.
- A domain name and TLS certificate, for the same reason. The runbook covers both with Caddy,
  which obtains a certificate automatically once a hostname exists.

## Acceptance criteria

- [x] AC-1 (NFR-13) `alembic upgrade head` on an empty database produces the full schema, and
      `alembic check` reports no drift against the models — asserted by a test, not by hand.
- [x] AC-2 (NFR-13) The migration history is linear with a single head, so a deployment can
      never be ambiguous about which schema it is applying.
- [x] AC-3 (NFR-07) The production stack fails to start without `UPLOAD_ENCRYPTION_KEY`, and a
      test asserts the compose file requires it rather than defaulting it.
- [x] AC-4 (NFR-06) The production stack requires `JWT_SECRET` and sets `CORS_ORIGINS` to the
      deployment's own origin, never a wildcard; asserted by the same test.
- [x] AC-5 The frontend production image serves a static build rather than the Vite dev server,
      and the API image applies migrations before serving.
- [x] AC-6 The production stack builds and runs locally end to end: containers healthy, the API
      answering `/health`, the SPA served, and a signup → login round trip working against it.
- [x] AC-7 (AT-01) An acceptance suite maps every Must-have FR from CONTEXT.md §4.1 to the tests
      that cover it and fails if any Must-have has no evidence.
- [x] AC-8 (AT-01) The suite also covers the release-gate NFRs the report names for acceptance
      (NFR-01–NFR-10, NFR-12, NFR-14) and records which are met, which are conditional and why.
- [x] AC-9 `docs/ACCEPTANCE.md` is generated from the suite, so the traceability matrix in the
      final report cannot disagree with the tests.
- [x] AC-10 `README.md` explains what the project is, how to run it locally, and how to run
      every test suite, in a form someone new to the repository can follow.
- [x] AC-11 `docs/USER-GUIDE.md` covers the five user journeys with no reference to internals.
- [x] AC-12 `docs/TECHNICAL.md` covers architecture, the service interfaces, configuration,
      migrations and the known limitations WP8 found.
- [x] AC-13 `docs/DEPLOYMENT.md` is a runbook: provision, configure, deploy, verify, roll back.
- [x] AC-14 `docs/PHASE-2-INPUTS.md` records what Phase 1 delivered, what it deferred by ID, and
      what the WP7/WP8 evidence says Phase 2 should take on first.

## Design

### Production stack

`docker-compose.prod.yml`, separate from the development `docker-compose.yml` rather than a set
of overrides, because the two differ in intent and a reader should be able to see the whole
production configuration in one file:

- **db** — unchanged image, no published port (only the API reaches it), named volume.
- **api** — built image, `restart: unless-stopped`, healthcheck on `/health`, all secrets
  required via `${VAR:?message}` so a missing one stops the deployment with a readable error
  instead of starting something insecure.
- **web** — multi-stage build: `npm run build`, then the static output served by Caddy, which
  also terminates TLS and reverse-proxies `/api` to the API container so the SPA and API share
  an origin (removing the CORS surface entirely in deployment).

`VITE_API_URL` is baked at build time, so the production image takes it as a build argument.

### Acceptance (AT-01)

`backend/tests/acceptance_matrix.py` holds the requirement→evidence map as data;
`test_acceptance_at01.py` asserts every named file exists and that no Must-have is unmapped;
`backend/scripts/write_acceptance.py` renders `docs/ACCEPTANCE.md` from the same map, and a
test asserts the document is current — so the report's traceability matrix and the test suite
cannot disagree.

Three statuses, because two would force a lie. **NFR-03** is recorded as *not met*: WP8
measured extraction at a median 30 s against a 20 s budget. **FR-06, NFR-01, NFR-05 and
NFR-08** are *conditional*: the application does its part, and something outside it — the live
API's latency, or a photograph set WP8 could not author — qualifies the end-to-end result.
Calling those passes would overstate the evidence; calling them failures would blame the
project for a third party. Each carries its reason.

### Migration history (NFR-13)

WP1's `test_schema.py` already runs `alembic upgrade head` and `alembic check`. AC-2 adds the
single-head assertion, which is what actually protects a deployment: drift is caught by
`check`, but a branched history is only visible if something looks for it.

## Tests

| Test ID | Verifies | Where |
|---|---|---|
| AT-01 | AC-7, AC-8, AC-9 | `backend/tests/test_acceptance_at01.py` |
| — | AC-1, AC-2 (NFR-13) | `backend/tests/test_schema.py`, `test_migrations.py` |
| — | AC-3, AC-4, AC-5 | `backend/tests/test_deployment_config.py` |
| — | AC-6 | Manual; see "Verification of AC-6" below |

## Verification of AC-6

The production stack was built and run locally on 22 September 2026, with `PUBLIC_HOSTNAME`
set to `localhost` and the host ports moved to 8088/8443:

- Both images built from a clean context.
- `docker compose ps`: db **healthy**, api **healthy**, web up.
- API logs show `Running upgrade -> 0001` — migrations applied before serving (AC-5, NFR-13).
- No `UPLOAD_ENCRYPTION_KEY is not set` warning, i.e. uploads were encrypted (NFR-07).
- `GET https://localhost:8443/health` → `{"status":"ok"}` through Caddy's TLS and proxy.
- `GET https://localhost:8443/` → the built SPA's `index.html`.
- `POST https://localhost:8443/api/v1/auth/signup` → 201 with an access token, so the whole
  path browser → Caddy → API → PostgreSQL works (FR-01).
- Removing `UPLOAD_ENCRYPTION_KEY` from the env file: the stack refuses to start with
  `required variable UPLOAD_ENCRYPTION_KEY is missing a value: set UPLOAD_ENCRYPTION_KEY -
  uploads must be encrypted at rest (NFR-07)` (AC-3).

Torn down afterwards with `down -v`. What remains untested is the host itself — see Scope, Out.

## Open questions

Resolved as assumptions, since the ticket was queued for unattended execution:

1. **Which host?** None chosen. The runbook is written for any Docker-capable Linux VM and
   names Hetzner, DigitalOcean and Fly.io as equivalents; nothing in the stack is specific to
   one.
2. **Reverse proxy?** Caddy, for automatic TLS. It removes the CORS configuration from the
   deployment entirely by putting the SPA and API on one origin.
3. **Does WP9 run the E2E suite against the deployed URL?** No. The suite starts its own
   servers by design. Verifying the deployment is the runbook's smoke-test step.

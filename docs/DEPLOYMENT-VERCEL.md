# Free deployment on Vercel + Neon

The public demo runs on free plans only: two Vercel Hobby projects from this repository and a
Neon Postgres database.

Live: website https://nutrisense-shreya.vercel.app, API https://nutrisense-api-shreya-two.vercel.app
(check `/health`). Both redeploy automatically on every push to `main`.

The Docker runbook in [DEPLOYMENT.md](DEPLOYMENT.md) still works for a VM.

| Part | Where | Vercel "Root Directory" |
| --- | --- | --- |
| API (FastAPI) | Vercel Function, region `fra1` | `backend` |
| Website (React/Vite) | Vercel static hosting | `frontend` |
| Database | Neon Postgres (free plan), added from the API project's Storage tab | – |

## What is different from the Docker deployment

- **Uploads live in the database.** A Vercel Function's disk does not survive between requests,
  so `UPLOAD_STORAGE=database` keeps the (still Fernet-encrypted, NFR-07) photos and PDFs in the
  `stored_uploads` table (migration 0002). Deleting a meal, plan or user removes them too.
- **Uploads are capped at 4 MB.** Vercel accepts at most 4.5 MB per request. The website shrinks
  larger meal photos in the browser before sending them; diet-plan PDFs must be under 4 MB.
- **Migrations run on every deploy** through `[tool.vercel.scripts] build` in
  `backend/pyproject.toml`, instead of at container start.
- **Two origins.** The website calls the API by its own URL (`VITE_API_URL`), so the API allows
  exactly that origin in `CORS_ORIGINS`. Never a wildcard (NFR-06).

## API project (`backend`)

Environment variables (Production):

| Name | Value |
| --- | --- |
| `DATABASE_URL` | Added by the Neon integration (plain `postgres://` URLs are accepted) |
| `JWT_SECRET` | `openssl rand -hex 32` |
| `UPLOAD_ENCRYPTION_KEY` | `python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"` |
| `UPLOAD_STORAGE` | `database` |
| `MAX_UPLOAD_BYTES` | `4000000` |
| `GEMINI_API_KEY` | from Google AI Studio |
| `GEMINI_TIMEOUT_SECONDS` | `60` |
| `USDA_API_KEY` | optional, free at https://fdc.nal.usda.gov/api-key-signup. Without it meals log without nutrition values (FR-10) |
| `CORS_ORIGINS` | `["https://<website>.vercel.app"]` |

Check: `https://<api>.vercel.app/health` answers `{"status":"ok"}`.

## Website project (`frontend`)

Framework preset Vite. One variable, `VITE_API_URL=https://<api>.vercel.app` (no trailing
slash). It is baked in at build time, so redeploy after changing it.

## Limits of the free plans

Vercel Hobby is for non-commercial use. Neon Free gives 1 GB of storage per project and suspends the
database after 5 minutes idle; the first request after that takes about a second longer.

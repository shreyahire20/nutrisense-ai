# How to run NutriSense AI

The app runs in three Docker containers: the website (React), the API (FastAPI) and the
database (PostgreSQL 16). Node, Python and PostgreSQL do not need to be installed.

## 1. Install Docker

Install [Docker Desktop](https://www.docker.com/products/docker-desktop/), open it, and wait
until it shows **Engine running**.

## 2. Create the settings file

In this folder, copy `.env.example` to `.env`:

```bash
cp .env.example .env                 # macOS / Linux
Copy-Item .env.example .env          # Windows PowerShell
```

Then edit `.env`, with no quotes and no spaces around `=`:

| Setting | Value |
|---|---|
| `JWT_SECRET` | A long random string, for example from `openssl rand -hex 32` |
| `GEMINI_API_KEY` | A free key from https://aistudio.google.com/apikey |
| `USDA_API_KEY` | A free key from https://fdc.nal.usda.gov/api-key-signup |

Without the Gemini key, the meal-photo and diet-plan features answer "not configured". Without
the USDA key, meals are logged without nutrition values.

## 3. Start the app

```bash
docker compose up --build -d
```

The first start takes 2 to 10 minutes. Then open **http://localhost:5173**. The API health check
at http://localhost:8000/health should answer `{"status":"ok"}`.

## 4. Try it

1. Create an account (the password needs at least 8 characters).
2. Answer or skip the preference questions.
3. Log a meal from a photo. A sample is `e2e/fixtures/meal.jpg`.
4. Upload a diet plan. A sample is `e2e/fixtures/plan.pdf`. Extraction can take 30 s or more.

The full guide is `docs/USER-GUIDE.md`.

## Stopping

```bash
docker compose stop          # stop; data is kept
docker compose down -v       # remove the app and delete all its data
```

## Troubleshooting

| Symptom | Fix |
|---|---|
| Cannot connect to the Docker daemon | Open Docker Desktop and wait for "Engine running" |
| `set JWT_SECRET in .env` | Step 2 was skipped, or `JWT_SECRET` is empty |
| `port is already allocated` | Change `WEB_PORT`, `API_PORT` or `POSTGRES_PORT` in `.env` (for example 5180, 8010, 5440) and start again |
| "AI features are not configured on this server" | Set `GEMINI_API_KEY`, then run `docker compose up -d` |
| Gemini quota, 429 or 503 errors | Google's rate limit or load; wait a minute and retry |
| Anything else | `docker compose logs --tail 80 api web` |
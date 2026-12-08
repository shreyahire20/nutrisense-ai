# Deploying NutriSense AI

A runbook. Follow it top to bottom and you get a working public deployment with HTTPS; it takes
about twenty minutes, most of which is waiting for DNS.

The stack in `docker-compose.prod.yml` has been built and run end to end locally — containers
healthy, migrations applied, TLS served, SPA loaded, signup working through the proxy. The only
untested variable is the host you pick.

## What you need

- A Linux VM with Docker and the Compose plugin. Anything with 2 GB of RAM is enough: Hetzner
  CX22, DigitalOcean's $12 droplet, an AWS t3.small. Nothing here is specific to a provider.
- A domain name you can add a DNS record to.
- A Google Gemini API key.
- Optionally a USDA FoodData Central key — without it meals log without nutrition values rather
  than with invented ones.

## 1. Point the domain at the machine

Create an `A` record for the hostname you'll use, pointing at the VM's public IPv4 address.

**Do this first.** Caddy requests a TLS certificate on first start, and the certificate
authority verifies by connecting to that hostname. If DNS isn't propagated yet, the first start
fails and you'll be rate-limited for retrying.

Check it resolves before continuing:

```bash
dig +short nutrisense.example.com     # should print the VM's IP
```

## 2. Open the ports

Ports 80 and 443 must be reachable from the internet. 80 is not optional — it's how the
certificate challenge works.

```bash
sudo ufw allow 80/tcp
sudo ufw allow 443/tcp
sudo ufw allow 22/tcp     # don't lock yourself out
sudo ufw enable
```

**Do not open 5432.** The database publishes no port at all; the API reaches it over the
Compose network. A publicly reachable PostgreSQL is the single most common way a stack like
this gets breached.

## 3. Get the code onto the machine

```bash
git clone <repository-url> nutriai
cd nutriai
```

## 4. Configure it

```bash
cp .env.prod.example .env.prod
```

Generate real secrets — do not invent them by hand:

```bash
# POSTGRES_PASSWORD
openssl rand -hex 24

# JWT_SECRET (must be at least 32 bytes)
openssl rand -hex 32

# UPLOAD_ENCRYPTION_KEY
docker run --rm python:3.11-slim sh -c \
  "pip install -q cryptography && python -c 'from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())'"
```

Edit `.env.prod` and fill in every value, including `PUBLIC_HOSTNAME`, `GEMINI_API_KEY` and the
three secrets above.

```bash
chmod 600 .env.prod
```

> **Back up `UPLOAD_ENCRYPTION_KEY` now**, somewhere other than this machine. Lose it and every
> stored photo and diet plan becomes permanently unreadable — the database rows survive, the
> files don't. Keep it with your database backups.

The stack refuses to start if any required value is missing, and says which one. That is
deliberate: a deployment that starts without an encryption key would be storing health data in
the clear.

## 5. Deploy

```bash
docker compose -f docker-compose.prod.yml --env-file .env.prod up -d --build
```

First build takes a few minutes. The API applies database migrations automatically before it
starts serving, so there is no separate migration step.

## 6. Verify

```bash
# All three containers up, db and api healthy
docker compose -f docker-compose.prod.yml --env-file .env.prod ps

# The API, through the proxy
curl https://nutrisense.example.com/health
# {"status":"ok"}

# The SPA
curl -s https://nutrisense.example.com/ | head -5
# <!doctype html> ...

# A real round trip: create an account
curl -X POST https://nutrisense.example.com/api/v1/auth/signup \
  -H "Content-Type: application/json" \
  -d '{"email":"you@example.com","password":"a long passphrase","name":"You"}'
# {"access_token":"...","token_type":"bearer","user":{...}}
```

Then open the site, complete the onboarding survey, and log a meal from a photo. That last step
is the only one that exercises the Gemini key.

Check the logs for the encryption warning — you should **not** see it:

```bash
docker compose -f docker-compose.prod.yml --env-file .env.prod logs api | grep -i encryption
```

If `UPLOAD_ENCRYPTION_KEY is not set` appears, stop and fix the configuration.

## 7. Back it up

Two things matter, and they must be kept together — the uploads are useless without the key,
and the database rows point at uploads.

```bash
# Database
docker compose -f docker-compose.prod.yml --env-file .env.prod exec -T db \
  pg_dump -U nutri nutri | gzip > nutri-$(date +%F).sql.gz

# Uploads (already encrypted at rest; the archive is too)
docker run --rm -v nutriai_uploads:/data -v "$PWD":/backup alpine \
  tar czf /backup/uploads-$(date +%F).tar.gz -C /data .
```

Plus `.env.prod` itself, somewhere safe, because it holds the encryption key.

## Updating

```bash
git pull
docker compose -f docker-compose.prod.yml --env-file .env.prod up -d --build
```

Migrations run automatically as the API container starts. Take a database dump first — see
rollback.

## Rolling back

```bash
# Back to a known-good commit
git checkout <previous-commit>
docker compose -f docker-compose.prod.yml --env-file .env.prod up -d --build
```

**If the release included a migration**, the schema is now ahead of the code. Step it back
before starting the old version:

```bash
docker compose -f docker-compose.prod.yml --env-file .env.prod run --rm api alembic downgrade -1
```

Every migration in this project has a working `downgrade` — `test_migrations.py` enforces it —
so this is a real option rather than a hope. If a downgrade fails, restore the dump you took
before updating.

## Verify the stack locally first

You can run the whole production stack on your own machine before touching a server. Use
`localhost` as the hostname — Caddy issues a local certificate for it — and move the ports if
80 and 443 are in use:

```bash
cp .env.prod.example .env.prod.local
# set PUBLIC_HOSTNAME=localhost, HTTP_PORT=8088, HTTPS_PORT=8443, and the secrets
docker compose -f docker-compose.prod.yml --env-file .env.prod.local -p nutrilocal up -d --build
curl -k https://localhost:8443/health
docker compose -f docker-compose.prod.yml --env-file .env.prod.local -p nutrilocal down -v
```

## Troubleshooting

| Symptom | Cause and fix |
|---|---|
| `required variable UPLOAD_ENCRYPTION_KEY is missing a value` | Working as intended. Generate one (step 4) and put it in `.env.prod`. |
| Certificate never issued; Caddy logs show a challenge failure | DNS doesn't resolve to this machine yet, or port 80 is blocked. Fix, then `docker compose restart web`. |
| API restarting | `docker compose logs api`. Usually a bad `DATABASE_URL` or a `JWT_SECRET` under 32 bytes. |
| "AI features are not configured on this server." | `GEMINI_API_KEY` is empty. |
| Photo analysis times out | The Gemini API is slow or busy — WP8 measured a median 30 s for plan extraction. Raise `GEMINI_TIMEOUT_SECONDS` and redeploy. See `evaluation/FINDINGS.md`. |
| Meals log with no calories | No `USDA_API_KEY`. By design the app logs the meal without nutrition rather than inventing values (FR-10). |
| Uploads readable as plain files on disk | The key wasn't set when they were written. Files written before the key was added stay unencrypted; re-upload them. |

## What this runbook does not do

It doesn't provision the VM, buy the domain, or publish anything on your behalf — those need
your credentials and cost money, so they're yours to run. Everything up to that point is
verified.

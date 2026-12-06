# Provider Directory API

A backend service partner systems call to look up healthcare providers by NPI, specialty, name, or
location. Python, FastAPI, PostgreSQL.

The goal was a service another team could pick up and integrate against without needing me in the room.
So the contract matters as much as the code: validated inputs, one predictable error shape, a versioned
schema, and a written spec that stays in sync with what's deployed.

![CI](https://github.com/Bhoomikap1269/provider-directory/actions/workflows/ci.yml/badge.svg)

**Stack:** Python 3.12 · FastAPI · Pydantic v2 · SQLAlchemy 2 · PostgreSQL 16 · Alembic · pytest · Ruff ·
Docker · GitHub Actions

**For partners:** start with [SPEC.md](SPEC.md). The OpenAPI contract is [docs/openapi.json](docs/openapi.json).

## What's in it

- **REST endpoints** under `/v1/providers` and `/v1/specialties`: search (specialty, last-name prefix, state, ZIP, accepting
  new patients, pagination), get by NPI, create, partial update, delete. Health and readiness checks too.
- **Input validation with Pydantic.** NPIs must pass the CMS Luhn check digit. Phones get normalized to
  E.164, states to uppercase codes. ZIP and ZIP+4 are both accepted. Unknown fields are rejected instead of
  dropped, and a validation error lists every bad field at once, with dot paths like `locations.0.zip`.
- **Versioned schema.** Alembic migrations, numbered, each with a working downgrade. Migration 0002 adds a
  column the safe way (with a default), which is why it shipped as API 1.1.0 and not a breaking v2.
- **Partner auth.** API keys in `X-API-Key` with `read` and `write` scopes. Only a SHA-256 of each key is
  stored. A small CLI issues and revokes them.
- **One error shape** for everything: `{"error": {"code", "message", "details"}}`, with stable codes
  partners can branch on.

## Tests and CI

76 tests, **100% line and branch coverage**, run against a real PostgreSQL database migrated with the same
scripts production uses. CI fails below 90%.

Three tests guard the contract itself, not just the code:

| Test | Catches |
|---|---|
| `test_migrations_match_the_models` | Someone changed `models.py` but didn't write a migration |
| `test_migrations_downgrade_and_upgrade_cleanly` | A migration whose `downgrade()` is broken |
| `test_published_openapi_is_current` | The API changed but `docs/openapi.json` wasn't regenerated, so partners would be reading a stale spec |

GitHub Actions runs on every pull request: Ruff lint and format check, the full test suite against a
Postgres service container with a coverage summary on the run page, and a Docker build. `main` is protected,
so nothing merges without all three passing.

## Run it

**Docker (everything):**

```bash
docker compose up --build
docker compose exec api python scripts/seed_demo.py   # 3 sample providers, prints a read and a write key
```

Open http://localhost:8000/docs, click **Authorize**, paste a key, and try the endpoints.

**Local development:**

```bash
python -m venv .venv
.venv\Scripts\activate            # Windows. On Mac/Linux: source .venv/bin/activate
pip install -e ".[dev]"

docker compose up -d db           # just the database, on port 5433
docker compose exec db createdb -U providers providers_test

# PowerShell: $env:DATABASE_URL="postgresql+psycopg://providers:providers@localhost:5433/providers"
export DATABASE_URL=postgresql+psycopg://providers:providers@localhost:5433/providers
alembic upgrade head
python scripts/seed_demo.py
uvicorn app.main:app --reload
```

**Tests:**

```bash
# PowerShell: $env:DATABASE_URL="postgresql+psycopg://providers:providers@localhost:5433/providers_test"
export DATABASE_URL=postgresql+psycopg://providers:providers@localhost:5433/providers_test
pytest                             # wipes that database between tests, never point it at real data
ruff check . && ruff format --check .
```

## Making changes

- **Schema change:** edit `app/models.py`, then `alembic revision --autogenerate -m "what changed"`, review
  the generated file, and make sure `downgrade()` works. Never edit a migration that's already merged.
- **API change:** run `python scripts/export_openapi.py` and commit the updated `docs/openapi.json`. If it's
  additive, bump the minor version in `app/__init__.py` and add it to CHANGELOG.md and SPEC.md section 7. If
  it would break a client, it belongs in `/v2` (see SPEC.md section 6).
- **New partner:** `python -m app.cli create-key --name "Acme Health" --scope read`. The key is printed once.

## Project layout

```
app/
  main.py            app factory, routers, error handlers
  routers/           providers (the /v1 API) and health
  schemas.py         request/response models: where validation happens
  validators.py      NPI check digit, state, ZIP, phone. Pure functions, unit tested.
  models.py          SQLAlchemy tables
  security.py        API key auth and scopes
  errors.py          the single error shape
  cli.py             issue and revoke API keys
migrations/versions/ 0001 initial schema, 0002 accepting_new_patients
tests/               unit, API, auth, migration, and spec-drift tests
docs/openapi.json    published contract (generated, checked in CI)
SPEC.md              partner integration guide
```

## What changed

<!-- One or two sentences. -->

## Why

<!-- The problem or request this solves. -->

## Partner impact

- [ ] None (internal change)
- [ ] Additive (new optional field, parameter, or endpoint). SPEC.md and CHANGELOG updated.
- [ ] Breaking. Stop: breaking changes need a new API version. See "Versioning" in SPEC.md.

## Checklist

- [ ] Tests added or updated, coverage still at or above 90%
- [ ] Schema change has a new Alembic migration (never edit an old one), and `downgrade()` works
- [ ] `python scripts/export_openapi.py` run if the API changed
- [ ] No secrets or `.env` files committed

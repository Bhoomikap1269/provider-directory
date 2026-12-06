# Changelog

API versions follow the policy in SPEC.md section 6. Migration numbers refer to `migrations/versions/`.

## 1.2.0

- `GET /v1/specialties`: every specialty with its provider count, most common first, optional `state`
  filter. Additive, existing clients are unaffected. No schema change.

## 1.1.0

- Providers have `accepting_new_patients` (boolean, default `true`). Additive, existing clients are unaffected.
- Search filter `accepting_new_patients=true|false`.
- Migration 0002.

## 1.0.0

- `GET /v1/providers` search by specialty, last-name prefix, state, ZIP, with pagination.
- `GET`, `POST`, `PATCH`, `DELETE` on `/v1/providers/{npi}`.
- Input validation: NPI check digit, US state and territory codes, ZIP and ZIP+4, phone normalized to E.164,
  at most one primary location, unknown fields rejected.
- Partner API keys with `read` and `write` scopes, stored hashed. `python -m app.cli` to issue and revoke.
- One error shape with stable codes.
- Migration 0001.

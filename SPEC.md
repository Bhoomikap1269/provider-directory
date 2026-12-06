# Provider Directory API: Partner Integration Guide

**API version:** 1.2.0 · **Base path:** `/v1` · **Format:** JSON over HTTPS

This guide is for teams integrating with the Provider Directory. It covers everything you need to call the API
without asking us questions. The machine-readable contract is [`docs/openapi.json`](docs/openapi.json), and a
running instance serves interactive docs at `/docs`.

## 1. Quick start

```bash
curl -H "X-API-Key: $KEY" "https://<host>/v1/providers?specialty=Cardiology&state=IN"
```

```json
{
  "items": [
    {
      "npi": "1245319599",
      "first_name": "Ben",
      "last_name": "Okafor",
      "credential": "DO",
      "specialty": "Cardiology",
      "phone": null,
      "email": null,
      "accepting_new_patients": true,
      "locations": [
        { "id": 2, "address_line1": "100 Main St", "address_line2": null, "city": "Carmel",
          "state": "IN", "zip": "46032", "is_primary": true }
      ],
      "created_at": "2026-12-05T22:48:56.870413-05:00",
      "updated_at": "2026-12-05T22:48:56.870413-05:00"
    }
  ],
  "total": 1,
  "page": 1,
  "page_size": 20
}
```

## 2. Authentication

Send your key in the `X-API-Key` header on every request to `/v1`. Keys are issued per partner.

| Scope | Can do |
|---|---|
| `read` | Search providers, get a provider by NPI |
| `write` | Everything `read` can, plus create, update, and delete providers |

* Keep keys server-side. Never put them in a browser or mobile app.
* Missing, unknown, or revoked key → `401 unauthorized`. Valid key without the needed scope → `403 forbidden`.
* To rotate a key, ask for a new one, deploy it, then ask us to revoke the old one. Both work in between.
* We store only a hash of your key. If you lose it, we can't recover it. We issue a new one.

## 3. Endpoints

| Method | Path | Scope | Success | Purpose |
|---|---|---|---|---|
| `GET` | `/v1/providers` | read | 200 | Search with filters and pagination |
| `GET` | `/v1/providers/{npi}` | read | 200 | Fetch one provider |
| `GET` | `/v1/specialties` | read | 200 | Specialties with provider counts (1.2.0) |
| `POST` | `/v1/providers` | write | 201 + `Location` header | Create a provider |
| `PATCH` | `/v1/providers/{npi}` | write | 200 | Partial update |
| `DELETE` | `/v1/providers/{npi}` | write | 204 | Delete a provider and its locations |
| `GET` | `/health` | none | 200 | Process is up |
| `GET` | `/health/ready` | none | 200 / 503 | Database is reachable |

### Search parameters (`GET /v1/providers`)

All filters are optional and combine with AND.

| Parameter | Type | Behavior |
|---|---|---|
| `specialty` | string | Case-insensitive exact match (`cardiology` matches `Cardiology`) |
| `name` | string, 2+ chars | Case-insensitive **prefix** of last name. `%` and `_` are matched literally. |
| `state` | 2-letter code | Provider has at least one location in this state |
| `zip` | `12345` or `12345-6789` | Matches on the first five digits of any location |
| `accepting_new_patients` | `true` / `false` | Added in 1.1.0 |
| `page` | int ≥ 1 | Default 1 |
| `page_size` | int 1–100 | Default 20 |

Results are sorted by last name, first name, then NPI, so paging is stable.

### Specialties (`GET /v1/specialties`)

Returns every specialty in the directory with how many providers have it, most common first. Use it to
build a specialty picker instead of hardcoding a list. Optional `state` limits the count to providers with
a location in that state.

```json
{ "items": [ { "specialty": "Cardiology", "providers": 12 }, { "specialty": "Pediatrics", "providers": 7 } ] }
```

Specialties that differ only by case are counted together, matching how the `specialty` search filter works.
Pass a returned `specialty` value straight into `GET /v1/providers?specialty=...`.

### Updates (`PATCH`)

* Send only the fields you want to change. Omitted fields are untouched.
* `npi` can't be changed. It is the provider's identity. Sending it returns `422`.
* If you send `locations`, it **replaces** the whole list. Send the full list you want to keep.

## 4. Data rules

Requests are validated before anything is written. Unknown fields are rejected (not silently ignored), so a
typo like `"specailty"` fails loudly instead of losing data.

| Field | Rule | Stored as |
|---|---|---|
| `npi` | 10 digits, starts with 1 or 2, passes the CMS Luhn check digit (computed with the `80840` prefix) | as sent |
| `first_name`, `last_name`, `specialty` | 1–100 characters, trimmed | trimmed |
| `credential` | up to 20 characters | trimmed |
| `phone` | any common US format: `(317) 555-0142`, `317.555.0142`, `+1 317 555 0142` | E.164: `+13175550142` |
| `email` | valid email address | as sent |
| `accepting_new_patients` | boolean, default `true` | |
| `locations` | up to 20; **at most one** with `is_primary: true` | |
| `locations[].state` | US state, DC, or territory (PR, GU, VI, AS, MP), any case | uppercase |
| `locations[].zip` | `12345` or `12345-6789` | as sent |

## 5. Errors

Every error, including validation errors, has the same shape:

```json
{
  "error": {
    "code": "validation_error",
    "message": "Request is invalid",
    "details": [
      { "field": "npi", "message": "must be a valid 10-digit NPI (starts with 1 or 2, passes the CMS check digit)" },
      { "field": "locations.0.state", "message": "must be a two-letter US state or territory code" }
    ]
  }
}
```

**Branch on `code`, not `message`.** Codes are part of the contract and won't change within `/v1`. Messages
are written for people and may be reworded.

| HTTP | `code` | When |
|---|---|---|
| 401 | `unauthorized` | Missing, unknown, or revoked API key |
| 403 | `forbidden` | Key lacks the required scope |
| 404 | `provider_not_found` | No provider with that NPI |
| 404 | `not_found` | Unknown path |
| 405 | `method_not_allowed` | Wrong HTTP method for the path |
| 409 | `duplicate_npi` | Creating a provider whose NPI already exists |
| 422 | `validation_error` | Body or query failed validation. `details` lists every problem, not just the first. |

`details[].field` uses dot paths into your payload (`locations.0.zip`). For query parameters it's the
parameter name.

## 6. Versioning and change policy

**The API version** (`1.1.0`, shown in `/docs` and `openapi.json`) follows semantic versioning:

* **Patch** (1.1.x): bug fixes, no contract change.
* **Minor** (1.x.0): **additive only.** New optional request fields, new response fields, new query
  parameters, new endpoints, new error codes for new situations. Existing clients keep working.
* **Major** (`/v2`): anything that could break a client: removing or renaming a field, changing a type,
  making an optional field required, changing what a status code means. A major version gets a new path
  prefix. `/v1` keeps running for at least **6 months** after `/v2` ships, and we announce the shutdown date
  at launch.

**What you should do to stay compatible:** ignore response fields you don't recognize, and don't rely on
the order of JSON keys.

**The database schema** is versioned separately with Alembic migrations in `migrations/versions/`. Every
schema change is a new numbered migration with a working downgrade, and CI checks that the migrations match
the code. Migration 0002, which added `accepting_new_patients` with a default, is an example of a schema
change that shipped as a minor API version because it was additive.

## 7. Version history

| Version | Changes |
|---|---|
| 1.2.0 | Added `GET /v1/specialties` |
| 1.1.0 | Added `accepting_new_patients` to providers (default `true`) and as a search filter |
| 1.0.0 | Initial release: search, get, create, update, delete providers; API keys with read/write scopes |

Full details are in [CHANGELOG.md](CHANGELOG.md).

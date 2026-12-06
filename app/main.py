from fastapi import FastAPI

from app import API_VERSION, errors
from app.routers import health, providers, specialties

DESCRIPTION = """
Look up healthcare providers by NPI, specialty, name, or location.

* Authenticate with an `X-API-Key` header. Read keys can search and fetch; write keys can also create,
  update, and delete.
* Every error has the same shape: `{"error": {"code", "message", "details"}}`. Branch on `code`.
* The `/v1` contract only grows. New optional fields and endpoints can appear; nothing is removed or
  renamed inside `/v1`. See SPEC.md for the full partner guide and versioning policy.
"""


def create_app() -> FastAPI:
    app = FastAPI(title="Provider Directory API", version=API_VERSION, description=DESCRIPTION)
    errors.install(app)
    app.include_router(health.router)
    app.include_router(providers.router)
    app.include_router(specialties.router)
    return app


app = create_app()

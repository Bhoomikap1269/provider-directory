"""Tests run against a real PostgreSQL database, migrated with the same Alembic scripts production uses.

Point TEST_DATABASE_URL (or DATABASE_URL) at a throwaway database. Every table is truncated between tests.
"""

import os

TEST_DB = os.environ.get(
    "TEST_DATABASE_URL",
    os.environ.get("DATABASE_URL", "postgresql+psycopg://providers:providers@localhost:5432/providers_test"),
)
os.environ["DATABASE_URL"] = TEST_DB  # must be set before app.db creates its engine

import pytest  # noqa: E402
from alembic import command  # noqa: E402
from alembic.config import Config  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from sqlalchemy import text  # noqa: E402

from app.db import SessionLocal, engine  # noqa: E402
from app.main import app  # noqa: E402
from app.models import ApiKey  # noqa: E402
from app.security import hash_key  # noqa: E402
from app.validators import npi_check_digit  # noqa: E402


def alembic_config() -> Config:
    cfg = Config("alembic.ini")
    cfg.attributes["database_url"] = TEST_DB
    return cfg


@pytest.fixture(scope="session", autouse=True)
def migrated_db():
    cfg = alembic_config()
    command.downgrade(cfg, "base")
    command.upgrade(cfg, "head")
    yield
    engine.dispose()


@pytest.fixture(autouse=True)
def clean_tables():
    yield
    with engine.begin() as conn:
        conn.execute(text("TRUNCATE locations, providers, api_keys RESTART IDENTITY CASCADE"))


@pytest.fixture
def client() -> TestClient:
    return TestClient(app)


def _make_key(scope: str, revoked: bool = False) -> str:
    raw = f"test-{scope}-{'revoked' if revoked else 'live'}"
    with SessionLocal() as s:
        s.add(ApiKey(name=f"test {scope}", key_hash=hash_key(raw), scope=scope, revoked=revoked))
        s.commit()
    return raw


@pytest.fixture
def read_headers() -> dict[str, str]:
    return {"X-API-Key": _make_key("read")}


@pytest.fixture
def write_headers() -> dict[str, str]:
    return {"X-API-Key": _make_key("write")}


@pytest.fixture
def revoked_headers() -> dict[str, str]:
    return {"X-API-Key": _make_key("read", revoked=True)}


def make_npi(seed: int) -> str:
    """A valid NPI derived from a number, so tests never hardcode magic check digits."""
    first_nine = f"1{seed:08d}"
    return first_nine + str(npi_check_digit(first_nine))


def provider_payload(seed: int = 1, **overrides) -> dict:
    body = {
        "npi": make_npi(seed),
        "first_name": "Ana",
        "last_name": f"Diaz{seed}",
        "credential": "MD",
        "specialty": "Family Medicine",
        "phone": "317-555-0142",
        "email": f"ana{seed}@example.org",
        "locations": [
            {
                "address_line1": "1 Monument Cir",
                "city": "Indianapolis",
                "state": "IN",
                "zip": "46204",
                "is_primary": True,
            }
        ],
    }
    body.update(overrides)
    return body

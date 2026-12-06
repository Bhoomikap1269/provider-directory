"""Guards that keep the versioned schema and the published spec honest."""

import json
from pathlib import Path

from alembic import command
from alembic.autogenerate import compare_metadata
from alembic.migration import MigrationContext

from app.db import Base, engine
from app.main import app
from tests.conftest import alembic_config

OPENAPI_FILE = Path(__file__).parent.parent / "docs" / "openapi.json"


def test_migrations_match_the_models():
    """If someone edits models.py without writing a migration, this fails."""
    with engine.connect() as conn:
        diff = compare_metadata(MigrationContext.configure(conn), Base.metadata)
    assert diff == []


def test_migrations_downgrade_and_upgrade_cleanly():
    cfg = alembic_config()
    command.downgrade(cfg, "0001")  # the 1.0.0 schema
    command.downgrade(cfg, "base")
    command.upgrade(cfg, "head")


def test_published_openapi_is_current():
    """docs/openapi.json is what partners read. Regenerate it with `python scripts/export_openapi.py`."""
    published = json.loads(OPENAPI_FILE.read_text())
    assert published == app.openapi(), "docs/openapi.json is stale: run python scripts/export_openapi.py"

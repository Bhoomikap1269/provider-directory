"""Add providers.accepting_new_patients (API 1.1.0)

An additive change: the column has a server default, so existing rows stay valid, old clients that
don't send the field keep working, and no API version bump past v1 is needed.

Revision ID: 0002
Revises: 0001
Create Date: 2026-12-05
"""

import sqlalchemy as sa
from alembic import op

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "providers",
        sa.Column("accepting_new_patients", sa.Boolean, server_default=sa.true(), nullable=False),
    )


def downgrade() -> None:
    op.drop_column("providers", "accepting_new_patients")

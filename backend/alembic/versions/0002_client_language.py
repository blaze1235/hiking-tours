"""add client language

Revision ID: 0002
Revises: 0001
Create Date: 2026-08-08
"""
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0002"
down_revision: str | None = "0001"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

language = sa.Enum("en", "ru", "uz", name="language")


def upgrade() -> None:
    language.create(op.get_bind(), checkfirst=True)
    op.add_column(
        "clients",
        sa.Column("language", language, nullable=False, server_default="en"),
    )


def downgrade() -> None:
    op.drop_column("clients", "language")
    language.drop(op.get_bind(), checkfirst=True)

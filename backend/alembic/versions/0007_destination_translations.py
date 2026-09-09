"""destination translations

Revision ID: 0007
Revises: 0006
Create Date: 2026-09-09
"""
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0007"
down_revision: str | None = "0006"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

TRANSLATED = {
    "name": sa.String(length=200),
    "summary": sa.Text,
    "route_description": sa.Text,
    "what_to_bring": sa.Text,
}


def upgrade() -> None:
    for field, kind in TRANSLATED.items():
        for language in ("ru", "uz"):
            column = kind() if callable(kind) else kind
            op.add_column("destinations", sa.Column(f"{field}_{language}", column, nullable=True))


def downgrade() -> None:
    for field in TRANSLATED:
        for language in ("ru", "uz"):
            op.drop_column("destinations", f"{field}_{language}")

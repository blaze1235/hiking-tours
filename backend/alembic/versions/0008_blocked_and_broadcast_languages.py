"""track blocked clients and per-language broadcast copy

Revision ID: 0008
Revises: 0007
Create Date: 2026-09-09
"""
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0008"
down_revision: str | None = "0007"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "clients",
        sa.Column("bot_blocked", sa.Boolean(), nullable=False, server_default=sa.false()),
    )
    op.add_column("clients", sa.Column("bot_blocked_at", sa.DateTime(timezone=True)))
    op.create_index("ix_clients_bot_blocked", "clients", ["bot_blocked"])

    op.add_column("broadcasts", sa.Column("message_ru", sa.Text()))
    op.add_column("broadcasts", sa.Column("message_uz", sa.Text()))
    op.add_column(
        "broadcasts", sa.Column("blocked", sa.Integer(), nullable=False, server_default="0")
    )

    # Tours built from a destination had the destination's English text copied
    # into them, which pinned every announcement to English. Clearing the copy
    # lets the tour inherit the destination's translations instead. Only exact
    # matches are cleared, so anything an admin actually wrote is left alone.
    op.execute(
        """
        UPDATE tours t
        SET route_description = NULL
        FROM destinations d
        WHERE t.destination_id = d.id
          AND t.route_description IS NOT NULL
          AND btrim(t.route_description) = btrim(d.route_description)
        """
    )
    op.execute(
        """
        UPDATE tours t
        SET what_to_bring = NULL
        FROM destinations d
        WHERE t.destination_id = d.id
          AND t.what_to_bring IS NOT NULL
          AND btrim(t.what_to_bring) = btrim(d.what_to_bring)
        """
    )


def downgrade() -> None:
    op.drop_column("broadcasts", "blocked")
    op.drop_column("broadcasts", "message_uz")
    op.drop_column("broadcasts", "message_ru")
    op.drop_index("ix_clients_bot_blocked", table_name="clients")
    op.drop_column("clients", "bot_blocked_at")
    op.drop_column("clients", "bot_blocked")

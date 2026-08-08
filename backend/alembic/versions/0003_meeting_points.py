"""saved meeting points; drop campaign kits

Revision ID: 0003
Revises: 0002
Create Date: 2026-08-08
"""
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0003"
down_revision: str | None = "0002"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "meeting_points",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("name", sa.String(length=200), nullable=False),
        sa.Column("address", sa.Text(), nullable=False),
        sa.Column("notes", sa.Text()),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.UniqueConstraint("name", name="uq_meeting_points_name"),
    )
    op.add_column("tours", sa.Column("meeting_point_id", sa.Integer(), nullable=True))
    op.create_foreign_key(
        "fk_tours_meeting_point",
        "tours",
        "meeting_points",
        ["meeting_point_id"],
        ["id"],
        ondelete="SET NULL",
    )
    op.create_index("ix_tours_meeting_point_id", "tours", ["meeting_point_id"])

    # The AI campaign generator was removed; its table goes with it.
    op.drop_table("campaign_kits")


def downgrade() -> None:
    op.create_table(
        "campaign_kits",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column(
            "tour_id", sa.Integer(), sa.ForeignKey("tours.id", ondelete="CASCADE"), nullable=False
        ),
        sa.Column("model", sa.String(length=80), nullable=False),
        sa.Column("content", sa.Text(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
    )
    op.drop_index("ix_tours_meeting_point_id", table_name="tours")
    op.drop_constraint("fk_tours_meeting_point", "tours", type_="foreignkey")
    op.drop_column("tours", "meeting_point_id")
    op.drop_table("meeting_points")

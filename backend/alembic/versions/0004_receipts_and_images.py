"""payment receipts and tour images

Revision ID: 0004
Revises: 0003
Create Date: 2026-08-08
"""
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0004"
down_revision: str | None = "0003"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

receipt_status = sa.Enum("pending", "approved", "rejected", name="receipt_status")
# The type is created explicitly below; create_type=False stops create_table
# from emitting a second CREATE TYPE for the same name.
receipt_status_col = postgresql.ENUM(
    "pending", "approved", "rejected", name="receipt_status", create_type=False
)


def upgrade() -> None:
    receipt_status.create(op.get_bind(), checkfirst=True)
    op.create_table(
        "payment_receipts",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column(
            "booking_id",
            sa.Integer(),
            sa.ForeignKey("bookings.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "client_id",
            sa.Integer(),
            sa.ForeignKey("clients.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("telegram_file_id", sa.String(length=256), nullable=False),
        sa.Column("telegram_unique_id", sa.String(length=128)),
        sa.Column("caption", sa.Text()),
        sa.Column("status", receipt_status_col, nullable=False, server_default="pending"),
        sa.Column("amount", sa.Numeric(12, 2)),
        sa.Column("review_note", sa.Text()),
        sa.Column("reviewed_by", sa.String(length=200)),
        sa.Column("reviewed_at", sa.DateTime(timezone=True)),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
    )
    op.create_index("ix_payment_receipts_booking_id", "payment_receipts", ["booking_id"])
    op.create_index("ix_payment_receipts_client_id", "payment_receipts", ["client_id"])
    op.create_index("ix_payment_receipts_status", "payment_receipts", ["status"])
    op.create_index("ix_payment_receipts_created_at", "payment_receipts", ["created_at"])

    op.create_table(
        "tour_images",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column(
            "tour_id", sa.Integer(), sa.ForeignKey("tours.id", ondelete="CASCADE"), nullable=False
        ),
        sa.Column("data", sa.LargeBinary(), nullable=False),
        sa.Column("content_type", sa.String(length=80), nullable=False),
        sa.Column("filename", sa.String(length=255)),
        sa.Column("byte_size", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("sort_order", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("telegram_file_id", sa.String(length=256)),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
    )
    op.create_index("ix_tour_images_tour_id", "tour_images", ["tour_id"])


def downgrade() -> None:
    op.drop_table("tour_images")
    op.drop_table("payment_receipts")
    receipt_status.drop(op.get_bind(), checkfirst=True)

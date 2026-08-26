"""referrals, settings and the transaction ledger

Revision ID: 0005
Revises: 0004
Create Date: 2026-08-08
"""
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0005"
down_revision: str | None = "0004"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

reward_status = sa.Enum("pending", "earned", "used", "void", name="reward_status")
reward_status_col = postgresql.ENUM(
    "pending", "earned", "used", "void", name="reward_status", create_type=False
)
transaction_type = sa.Enum("income", "expense", name="transaction_type")
transaction_type_col = postgresql.ENUM(
    "income", "expense", name="transaction_type", create_type=False
)


def upgrade() -> None:
    # --- referral columns on existing tables -------------------------------
    op.add_column("clients", sa.Column("referral_code", sa.String(length=16), nullable=True))
    op.add_column("clients", sa.Column("referred_by_id", sa.Integer(), nullable=True))
    op.create_unique_constraint("uq_clients_referral_code", "clients", ["referral_code"])
    op.create_index("ix_clients_referral_code", "clients", ["referral_code"])
    op.create_index("ix_clients_referred_by_id", "clients", ["referred_by_id"])
    op.create_foreign_key(
        "fk_clients_referred_by", "clients", "clients", ["referred_by_id"], ["id"],
        ondelete="SET NULL",
    )

    op.add_column(
        "bookings",
        sa.Column("discount_percent", sa.Numeric(5, 2), nullable=False, server_default="0"),
    )

    # --- settings ----------------------------------------------------------
    op.create_table(
        "settings",
        sa.Column("key", sa.String(length=64), primary_key=True),
        sa.Column("value", sa.Text(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
    )
    # Seed the referral rate so the feature works before anyone visits settings.
    op.execute(
        "INSERT INTO settings (key, value) VALUES ('referral_discount_percent', '10')"
    )

    # --- referral rewards --------------------------------------------------
    reward_status.create(op.get_bind(), checkfirst=True)
    op.create_table(
        "referral_rewards",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column(
            "referrer_id", sa.Integer(), sa.ForeignKey("clients.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "invitee_id", sa.Integer(), sa.ForeignKey("clients.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "invitee_booking_id", sa.Integer(),
            sa.ForeignKey("bookings.id", ondelete="CASCADE"), nullable=False,
        ),
        sa.Column("percent", sa.Numeric(5, 2), nullable=False, server_default="0"),
        sa.Column("status", reward_status_col, nullable=False, server_default="pending"),
        sa.Column("earned_at", sa.DateTime(timezone=True)),
        sa.Column("used_on_booking_id", sa.Integer(), sa.ForeignKey("bookings.id", ondelete="SET NULL")),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.UniqueConstraint("invitee_booking_id", name="uq_reward_per_invitee_booking"),
    )
    op.create_index("ix_referral_rewards_referrer_id", "referral_rewards", ["referrer_id"])
    op.create_index("ix_referral_rewards_invitee_id", "referral_rewards", ["invitee_id"])
    op.create_index("ix_referral_rewards_status", "referral_rewards", ["status"])

    # --- transactions ------------------------------------------------------
    transaction_type.create(op.get_bind(), checkfirst=True)
    op.create_table(
        "transactions",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("type", transaction_type_col, nullable=False),
        sa.Column("category", sa.String(length=60), nullable=False),
        sa.Column("amount", sa.Numeric(12, 2), nullable=False),
        sa.Column("currency", sa.String(length=8), nullable=False, server_default="UZS"),
        sa.Column("occurred_on", sa.Date(), nullable=False),
        sa.Column("description", sa.Text()),
        sa.Column("tour_id", sa.Integer(), sa.ForeignKey("tours.id", ondelete="SET NULL")),
        sa.Column("client_id", sa.Integer(), sa.ForeignKey("clients.id", ondelete="SET NULL")),
        sa.Column("booking_id", sa.Integer(), sa.ForeignKey("bookings.id", ondelete="SET NULL")),
        sa.Column(
            "receipt_id", sa.Integer(),
            sa.ForeignKey("payment_receipts.id", ondelete="SET NULL"),
        ),
        sa.Column("created_by", sa.String(length=200)),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        # One income row per approved receipt — the guard against double posting.
        sa.UniqueConstraint("receipt_id", name="uq_transaction_per_receipt"),
    )
    for column in ("type", "category", "occurred_on", "tour_id", "client_id"):
        op.create_index(f"ix_transactions_{column}", "transactions", [column])


def downgrade() -> None:
    op.drop_table("transactions")
    transaction_type.drop(op.get_bind(), checkfirst=True)
    op.drop_table("referral_rewards")
    reward_status.drop(op.get_bind(), checkfirst=True)
    op.drop_table("settings")
    op.drop_column("bookings", "discount_percent")
    op.drop_constraint("fk_clients_referred_by", "clients", type_="foreignkey")
    op.drop_index("ix_clients_referred_by_id", table_name="clients")
    op.drop_index("ix_clients_referral_code", table_name="clients")
    op.drop_constraint("uq_clients_referral_code", "clients", type_="unique")
    op.drop_column("clients", "referred_by_id")
    op.drop_column("clients", "referral_code")

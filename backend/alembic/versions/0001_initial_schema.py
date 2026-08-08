"""initial schema

Revision ID: 0001
Revises:
Create Date: 2026-08-08
"""
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0001"
down_revision: str | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

client_status = sa.Enum("new", "contacted", "booked", "repeat", "lost", name="client_status")
difficulty = sa.Enum("easy", "moderate", "hard", name="difficulty")
tour_status = sa.Enum("draft", "open", "full", "completed", "cancelled", name="tour_status")
payment_status = sa.Enum("unpaid", "deposit", "paid", name="payment_status")
interaction_type = sa.Enum(
    "message", "booking", "status_change", "admin_note", name="interaction_type"
)
broadcast_segment = sa.Enum(
    "all", "past_clients", "never_booked", "tour_attendees", name="broadcast_segment"
)


def upgrade() -> None:
    op.create_table(
        "clients",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("telegram_id", sa.BigInteger(), nullable=False),
        sa.Column("full_name", sa.String(length=200)),
        sa.Column("phone", sa.String(length=40)),
        sa.Column("username", sa.String(length=64)),
        sa.Column("source", sa.String(length=120)),
        sa.Column("status", client_status, nullable=False, server_default="new"),
        sa.Column("first_contact_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.Column("last_activity_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.Column("notes", sa.Text()),
        sa.UniqueConstraint("telegram_id", name="uq_clients_telegram_id"),
    )
    op.create_index("ix_clients_telegram_id", "clients", ["telegram_id"])
    op.create_index("ix_clients_source", "clients", ["source"])
    op.create_index("ix_clients_status", "clients", ["status"])

    op.create_table(
        "tours",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("name", sa.String(length=200), nullable=False),
        sa.Column("route_description", sa.Text()),
        sa.Column("start_date", sa.Date(), nullable=False),
        sa.Column("end_date", sa.Date()),
        sa.Column("capacity", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("price", sa.Numeric(12, 2), nullable=False, server_default="0"),
        sa.Column("currency", sa.String(length=8), nullable=False, server_default="UZS"),
        sa.Column("difficulty", difficulty, nullable=False, server_default="moderate"),
        sa.Column("status", tour_status, nullable=False, server_default="draft"),
        sa.Column("meeting_point", sa.Text()),
        sa.Column("what_to_bring", sa.Text()),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
    )
    op.create_index("ix_tours_start_date", "tours", ["start_date"])
    op.create_index("ix_tours_status", "tours", ["status"])

    op.create_table(
        "bookings",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column(
            "client_id",
            sa.Integer(),
            sa.ForeignKey("clients.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "tour_id", sa.Integer(), sa.ForeignKey("tours.id", ondelete="CASCADE"), nullable=False
        ),
        sa.Column("payment_status", payment_status, nullable=False, server_default="unpaid"),
        sa.Column("amount_paid", sa.Numeric(12, 2), nullable=False, server_default="0"),
        sa.Column("registered_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.UniqueConstraint("client_id", "tour_id", name="uq_booking_client_tour"),
    )
    op.create_index("ix_bookings_client_id", "bookings", ["client_id"])
    op.create_index("ix_bookings_tour_id", "bookings", ["tour_id"])

    op.create_table(
        "interactions",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column(
            "client_id",
            sa.Integer(),
            sa.ForeignKey("clients.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("type", interaction_type, nullable=False),
        sa.Column("content", sa.Text()),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
    )
    op.create_index("ix_interactions_client_id", "interactions", ["client_id"])
    op.create_index("ix_interactions_created_at", "interactions", ["created_at"])

    op.create_table(
        "admin_users",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("email", sa.String(length=200), nullable=False),
        sa.Column("password_hash", sa.String(length=255), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.UniqueConstraint("email", name="uq_admin_users_email"),
    )
    op.create_index("ix_admin_users_email", "admin_users", ["email"])

    op.create_table(
        "broadcasts",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("segment", broadcast_segment, nullable=False),
        sa.Column("tour_id", sa.Integer(), sa.ForeignKey("tours.id", ondelete="SET NULL")),
        sa.Column("message", sa.Text(), nullable=False),
        sa.Column("recipients", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("delivered", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("failed", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
    )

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
    op.create_index("ix_campaign_kits_tour_id", "campaign_kits", ["tour_id"])

    op.create_table(
        "tracking_links",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("label", sa.String(length=120), nullable=False),
        sa.Column("note", sa.Text()),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.UniqueConstraint("label", name="uq_tracking_links_label"),
    )
    op.create_index("ix_tracking_links_label", "tracking_links", ["label"])


def downgrade() -> None:
    op.drop_table("tracking_links")
    op.drop_table("campaign_kits")
    op.drop_table("broadcasts")
    op.drop_table("admin_users")
    op.drop_table("interactions")
    op.drop_table("bookings")
    op.drop_table("tours")
    op.drop_table("clients")
    for enum in (
        broadcast_segment,
        interaction_type,
        payment_status,
        tour_status,
        difficulty,
        client_status,
    ):
        enum.drop(op.get_bind(), checkfirst=True)

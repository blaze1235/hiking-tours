"""administrator roles, destinations, and a backfill for missed payments

Revision ID: 0006
Revises: 0005
Create Date: 2026-08-26
"""
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0006"
down_revision: str | None = "0005"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

admin_role = sa.Enum("owner", "staff", name="admin_role")
admin_role_col = postgresql.ENUM("owner", "staff", name="admin_role", create_type=False)
difficulty_col = postgresql.ENUM(
    "easy", "moderate", "hard", name="difficulty", create_type=False
)


def upgrade() -> None:
    # --- administrators ----------------------------------------------------
    admin_role.create(op.get_bind(), checkfirst=True)
    op.add_column("admin_users", sa.Column("full_name", sa.String(length=200), nullable=True))
    op.add_column(
        "admin_users",
        sa.Column("role", admin_role_col, nullable=False, server_default="staff"),
    )
    op.add_column(
        "admin_users", sa.Column("last_login_at", sa.DateTime(timezone=True), nullable=True)
    )
    # Whoever already exists set this system up, so they are the owner.
    op.execute("UPDATE admin_users SET role = 'owner'")

    # --- destinations ------------------------------------------------------
    op.create_table(
        "destinations",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("name", sa.String(length=200), nullable=False),
        sa.Column("region", sa.String(length=200)),
        sa.Column("summary", sa.Text()),
        sa.Column("route_description", sa.Text()),
        sa.Column("what_to_bring", sa.Text()),
        sa.Column("difficulty", difficulty_col, nullable=False, server_default="moderate"),
        sa.Column("duration_days", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("default_price", sa.Numeric(12, 2)),
        sa.Column("default_capacity", sa.Integer()),
        sa.Column(
            "meeting_point_id",
            sa.Integer(),
            sa.ForeignKey("meeting_points.id", ondelete="SET NULL"),
        ),
        sa.Column("notes", sa.Text()),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.UniqueConstraint("name", name="uq_destinations_name"),
    )
    op.add_column("tours", sa.Column("destination_id", sa.Integer(), nullable=True))
    op.create_foreign_key(
        "fk_tours_destination", "tours", "destinations", ["destination_id"], ["id"],
        ondelete="SET NULL",
    )
    op.create_index("ix_tours_destination_id", "tours", ["destination_id"])

    # --- price frozen at booking time --------------------------------------
    op.add_column("bookings", sa.Column("price_at_booking", sa.Numeric(12, 2), nullable=True))
    op.execute(
        "UPDATE bookings b SET price_at_booking = t.price FROM tours t WHERE t.id = b.tour_id"
    )

    # --- the 50/50 rule ----------------------------------------------------
    op.execute(
        "INSERT INTO settings (key, value) VALUES ('deposit_percent', '50') "
        "ON CONFLICT (key) DO NOTHING"
    )

    # --- backfill ----------------------------------------------------------
    # Receipts approved before the ledger existed never posted income. Post them
    # now, dated to when they were reviewed, so historical revenue is not lost.
    op.execute(
        """
        INSERT INTO transactions (
            type, category, amount, currency, occurred_on, description,
            tour_id, client_id, booking_id, receipt_id, created_by, created_at
        )
        SELECT
            'income',
            'tour_payment',
            r.amount,
            t.currency,
            COALESCE(r.reviewed_at::date, r.created_at::date),
            'Backfilled from receipt #' || r.id || ' for ' || t.name,
            b.tour_id,
            r.client_id,
            r.booking_id,
            r.id,
            COALESCE(r.reviewed_by, 'backfill'),
            COALESCE(r.reviewed_at, now())
        FROM payment_receipts r
        JOIN bookings b ON b.id = r.booking_id
        JOIN tours t ON t.id = b.tour_id
        WHERE r.status = 'approved'
          AND r.amount IS NOT NULL
          AND r.amount > 0
          AND NOT EXISTS (SELECT 1 FROM transactions x WHERE x.receipt_id = r.id)
        """
    )


def downgrade() -> None:
    op.execute("DELETE FROM transactions WHERE created_by = 'backfill'")
    op.execute("DELETE FROM settings WHERE key = 'deposit_percent'")
    op.drop_column("bookings", "price_at_booking")
    op.drop_index("ix_tours_destination_id", table_name="tours")
    op.drop_constraint("fk_tours_destination", "tours", type_="foreignkey")
    op.drop_column("tours", "destination_id")
    op.drop_table("destinations")
    op.drop_column("admin_users", "last_login_at")
    op.drop_column("admin_users", "role")
    op.drop_column("admin_users", "full_name")
    admin_role.drop(op.get_bind(), checkfirst=True)

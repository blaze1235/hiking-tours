"""SQLAlchemy models. Postgres from day one — no spreadsheet migration path needed."""
import enum
from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import (
    BigInteger,
    Boolean,
    Date,
    DateTime,
    Enum,
    ForeignKey,
    Integer,
    Numeric,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db import Base


class Language(str, enum.Enum):
    en = "en"
    ru = "ru"
    uz = "uz"


class ClientStatus(str, enum.Enum):
    new = "new"
    contacted = "contacted"
    booked = "booked"
    repeat = "repeat"
    lost = "lost"


class Difficulty(str, enum.Enum):
    easy = "easy"
    moderate = "moderate"
    hard = "hard"


class TourStatus(str, enum.Enum):
    draft = "draft"
    open = "open"
    full = "full"
    completed = "completed"
    cancelled = "cancelled"


class PaymentStatus(str, enum.Enum):
    unpaid = "unpaid"
    deposit = "deposit"
    paid = "paid"


class InteractionType(str, enum.Enum):
    message = "message"
    booking = "booking"
    status_change = "status_change"
    admin_note = "admin_note"


class BroadcastSegment(str, enum.Enum):
    all = "all"
    past_clients = "past_clients"
    never_booked = "never_booked"
    tour_attendees = "tour_attendees"


def _enum(py_enum, name: str) -> Enum:
    return Enum(py_enum, name=name, values_callable=lambda e: [m.value for m in e])


class Client(Base):
    __tablename__ = "clients"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    telegram_id: Mapped[int] = mapped_column(BigInteger, unique=True, index=True)
    full_name: Mapped[str | None] = mapped_column(String(200))
    phone: Mapped[str | None] = mapped_column(String(40))
    username: Mapped[str | None] = mapped_column(String(64))
    # Where the lead came from — set once, on first contact, never overwritten.
    source: Mapped[str | None] = mapped_column(String(120), index=True)
    status: Mapped[ClientStatus] = mapped_column(
        _enum(ClientStatus, "client_status"), default=ClientStatus.new, index=True
    )
    # Chosen on first contact and changeable any time with /language.
    language: Mapped[Language] = mapped_column(
        _enum(Language, "language"), default=Language.en, server_default="en"
    )
    first_contact_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    last_activity_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    notes: Mapped[str | None] = mapped_column(Text)

    bookings: Mapped[list["Booking"]] = relationship(
        back_populates="client", cascade="all, delete-orphan"
    )
    interactions: Mapped[list["Interaction"]] = relationship(
        back_populates="client", cascade="all, delete-orphan"
    )


class Tour(Base):
    __tablename__ = "tours"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(200))
    route_description: Mapped[str | None] = mapped_column(Text)
    start_date: Mapped[date] = mapped_column(Date, index=True)
    end_date: Mapped[date | None] = mapped_column(Date)
    capacity: Mapped[int] = mapped_column(Integer, default=0)
    price: Mapped[Decimal] = mapped_column(Numeric(12, 2), default=0)
    currency: Mapped[str] = mapped_column(String(8), default="UZS")
    difficulty: Mapped[Difficulty] = mapped_column(
        _enum(Difficulty, "difficulty"), default=Difficulty.moderate
    )
    status: Mapped[TourStatus] = mapped_column(
        _enum(TourStatus, "tour_status"), default=TourStatus.draft, index=True
    )
    meeting_point: Mapped[str | None] = mapped_column(Text)
    what_to_bring: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )

    bookings: Mapped[list["Booking"]] = relationship(
        back_populates="tour", cascade="all, delete-orphan"
    )
    campaign_kits: Mapped[list["CampaignKit"]] = relationship(
        back_populates="tour", cascade="all, delete-orphan"
    )


class Booking(Base):
    __tablename__ = "bookings"
    __table_args__ = (UniqueConstraint("client_id", "tour_id", name="uq_booking_client_tour"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    client_id: Mapped[int] = mapped_column(
        ForeignKey("clients.id", ondelete="CASCADE"), index=True
    )
    tour_id: Mapped[int] = mapped_column(ForeignKey("tours.id", ondelete="CASCADE"), index=True)
    payment_status: Mapped[PaymentStatus] = mapped_column(
        _enum(PaymentStatus, "payment_status"), default=PaymentStatus.unpaid
    )
    amount_paid: Mapped[Decimal] = mapped_column(Numeric(12, 2), default=0)
    registered_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )

    client: Mapped[Client] = relationship(back_populates="bookings")
    tour: Mapped[Tour] = relationship(back_populates="bookings")


class Interaction(Base):
    __tablename__ = "interactions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    client_id: Mapped[int] = mapped_column(
        ForeignKey("clients.id", ondelete="CASCADE"), index=True
    )
    type: Mapped[InteractionType] = mapped_column(_enum(InteractionType, "interaction_type"))
    content: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), index=True
    )

    client: Mapped[Client] = relationship(back_populates="interactions")


class AdminUser(Base):
    __tablename__ = "admin_users"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    email: Mapped[str] = mapped_column(String(200), unique=True, index=True)
    password_hash: Mapped[str] = mapped_column(String(255))
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )


class Broadcast(Base):
    __tablename__ = "broadcasts"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    segment: Mapped[BroadcastSegment] = mapped_column(_enum(BroadcastSegment, "broadcast_segment"))
    tour_id: Mapped[int | None] = mapped_column(ForeignKey("tours.id", ondelete="SET NULL"))
    message: Mapped[str] = mapped_column(Text)
    recipients: Mapped[int] = mapped_column(Integer, default=0)
    delivered: Mapped[int] = mapped_column(Integer, default=0)
    failed: Mapped[int] = mapped_column(Integer, default=0)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )


class CampaignKit(Base):
    """A generated Instagram marketing kit, stored so it can be reviewed/regenerated."""

    __tablename__ = "campaign_kits"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    tour_id: Mapped[int] = mapped_column(ForeignKey("tours.id", ondelete="CASCADE"), index=True)
    model: Mapped[str] = mapped_column(String(80))
    content: Mapped[str] = mapped_column(Text)  # JSON blob of the kit
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )

    tour: Mapped[Tour] = relationship(back_populates="campaign_kits")


class TrackingLink(Base):
    """A saved `t.me/<bot>?start=<label>` attribution link."""

    __tablename__ = "tracking_links"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    label: Mapped[str] = mapped_column(String(120), unique=True, index=True)
    note: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )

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
    LargeBinary,
    Numeric,
    String,
    Text,
    UniqueConstraint,
    false,
    func,
    true,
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


class ReceiptStatus(str, enum.Enum):
    pending = "pending"
    approved = "approved"
    rejected = "rejected"


class RewardStatus(str, enum.Enum):
    """A referral reward's life: earned once the invitee actually travels."""

    pending = "pending"   # invitee booked, has not travelled yet
    earned = "earned"     # invitee completed a tour — the discount is live
    used = "used"         # spent on one of the referrer's own bookings
    void = "void"         # invitee cancelled or was removed


class AdminRole(str, enum.Enum):
    """owner can manage other administrators; staff can run the day to day."""

    owner = "owner"
    staff = "staff"


class TransactionType(str, enum.Enum):
    income = "income"
    expense = "expense"


class BroadcastSegment(str, enum.Enum):
    all = "all"
    past_clients = "past_clients"
    never_booked = "never_booked"
    tour_attendees = "tour_attendees"


def _enum(py_enum, name: str) -> Enum:
    return Enum(py_enum, name=name, values_callable=lambda e: [m.value for m in e])


def _money(value) -> Decimal:
    """Two decimal places everywhere, so the API never mixes "0" and "0.00"."""
    return Decimal(value or 0).quantize(Decimal("0.01"))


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

    # Set when Telegram tells us a send was refused because the client blocked
    # the bot. Cleared the moment they talk to us again.
    bot_blocked: Mapped[bool] = mapped_column(
        Boolean, default=False, server_default=false(), index=True
    )
    bot_blocked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    # --- referrals ---------------------------------------------------------
    # Their own shareable code, and who brought them in (set once, on signup).
    referral_code: Mapped[str | None] = mapped_column(String(16), unique=True, index=True)
    referred_by_id: Mapped[int | None] = mapped_column(
        ForeignKey("clients.id", ondelete="SET NULL"), index=True
    )

    bookings: Mapped[list["Booking"]] = relationship(
        back_populates="client", cascade="all, delete-orphan"
    )
    # Self-referential: remote_side marks the "one" end, so SQLAlchemy knows
    # which side of clients.referred_by_id -> clients.id is the parent.
    referred_by: Mapped["Client | None"] = relationship(
        "Client", remote_side="Client.id", back_populates="referrals"
    )
    referrals: Mapped[list["Client"]] = relationship(
        "Client", back_populates="referred_by", viewonly=False
    )
    interactions: Mapped[list["Interaction"]] = relationship(
        back_populates="client", cascade="all, delete-orphan"
    )


class MeetingPoint(Base):
    """A reusable pickup spot, so common ones are saved once and picked later."""

    __tablename__ = "meeting_points"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(200), unique=True)
    address: Mapped[str] = mapped_column(Text)
    notes: Mapped[str | None] = mapped_column(Text)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, server_default=true())
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )

    tours: Mapped[list["Tour"]] = relationship(back_populates="meeting_point_ref")


class Destination(Base):
    """A place you run treks to. Holds the writing you would otherwise retype
    for every tour: the route, the difficulty, the kit list."""

    __tablename__ = "destinations"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    # English is the base row; the _ru / _uz columns are what clients actually
    # read when their language is set. A blank translation falls back to English
    # rather than showing nothing.
    name: Mapped[str] = mapped_column(String(200), unique=True)
    name_ru: Mapped[str | None] = mapped_column(String(200))
    name_uz: Mapped[str | None] = mapped_column(String(200))
    region: Mapped[str | None] = mapped_column(String(200))
    summary: Mapped[str | None] = mapped_column(Text)
    summary_ru: Mapped[str | None] = mapped_column(Text)
    summary_uz: Mapped[str | None] = mapped_column(Text)
    route_description: Mapped[str | None] = mapped_column(Text)
    route_description_ru: Mapped[str | None] = mapped_column(Text)
    route_description_uz: Mapped[str | None] = mapped_column(Text)
    what_to_bring: Mapped[str | None] = mapped_column(Text)
    what_to_bring_ru: Mapped[str | None] = mapped_column(Text)
    what_to_bring_uz: Mapped[str | None] = mapped_column(Text)
    difficulty: Mapped[Difficulty] = mapped_column(
        _enum(Difficulty, "difficulty"), default=Difficulty.moderate
    )
    duration_days: Mapped[int] = mapped_column(Integer, default=1, server_default="1")
    default_price: Mapped[Decimal | None] = mapped_column(Numeric(12, 2))
    default_capacity: Mapped[int | None] = mapped_column(Integer)
    meeting_point_id: Mapped[int | None] = mapped_column(
        ForeignKey("meeting_points.id", ondelete="SET NULL")
    )
    notes: Mapped[str | None] = mapped_column(Text)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, server_default=true())
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )

    tours: Mapped[list["Tour"]] = relationship(back_populates="destination")

    def localised(self, field: str, language: "Language") -> str | None:
        """`route_description` in Russian, falling back to English if blank."""
        if language is not Language.en:
            translated = getattr(self, f"{field}_{language.value}", None)
            if translated:
                return translated
        return getattr(self, field, None)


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
    destination_id: Mapped[int | None] = mapped_column(
        ForeignKey("destinations.id", ondelete="SET NULL"), index=True
    )
    # Either pick a saved meeting point or type a one-off into `meeting_point`.
    # `resolved_meeting_point` is what the bot actually shows.
    meeting_point_id: Mapped[int | None] = mapped_column(
        ForeignKey("meeting_points.id", ondelete="SET NULL")
    )
    meeting_point: Mapped[str | None] = mapped_column(Text)
    what_to_bring: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )

    bookings: Mapped[list["Booking"]] = relationship(
        back_populates="tour", cascade="all, delete-orphan"
    )
    images: Mapped[list["TourImage"]] = relationship(
        back_populates="tour",
        cascade="all, delete-orphan",
        order_by="TourImage.sort_order, TourImage.id",
    )
    # selectin, not lazy: the bot reads this outside the loading context, and a
    # lazy load under asyncio raises MissingGreenlet.
    meeting_point_ref: Mapped["MeetingPoint | None"] = relationship(
        back_populates="tours", lazy="selectin"
    )
    destination: Mapped["Destination | None"] = relationship(
        back_populates="tours", lazy="selectin"
    )

    def localised_name(self, language: "Language") -> str:
        """Clients see the destination's name in their language — but only when
        the tour still carries the name the destination gave it. The moment an
        admin renames a tour, that name is theirs and is shown verbatim."""
        destination = self.destination
        if destination is not None and self.name == destination.name:
            return destination.localised("name", language) or self.name
        return self.name

    def localised_route(self, language: "Language") -> str | None:
        """The tour's own text wins; otherwise the destination's, translated."""
        if self.route_description:
            return self.route_description
        if self.destination is not None:
            return self.destination.localised("route_description", language)
        return None

    def localised_what_to_bring(self, language: "Language") -> str | None:
        if self.what_to_bring:
            return self.what_to_bring
        if self.destination is not None:
            return self.destination.localised("what_to_bring", language)
        return None

    @property
    def resolved_meeting_point(self) -> str | None:
        """The saved point wins; the free-text field is the fallback."""
        if self.meeting_point_ref is not None:
            point = self.meeting_point_ref
            text = f"{point.name} — {point.address}"
            return f"{text}\n{point.notes}" if point.notes else text
        return self.meeting_point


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
    # Referral discount locked in at booking time, so later rate changes never
    # rewrite what a client was already promised.
    discount_percent: Mapped[Decimal] = mapped_column(
        Numeric(5, 2), default=0, server_default="0"
    )
    # The list price as it stood when they booked. Stored rather than read from
    # the tour so that repricing a tour never changes what someone who already
    # booked owes — and so the money properties never need a lazy load.
    price_at_booking: Mapped[Decimal | None] = mapped_column(Numeric(12, 2))
    registered_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )

    @property
    def list_price(self) -> Decimal:
        """The price this booking was made at.

        Falls back to the tour only for rows written before the column existed,
        and only when the relationship is already loaded — reaching for a lazy
        load here would raise MissingGreenlet under asyncio.
        """
        if self.price_at_booking is not None:
            return Decimal(self.price_at_booking)
        from sqlalchemy import inspect as sa_inspect

        if "tour" not in sa_inspect(self).unloaded and self.tour is not None:
            return Decimal(self.tour.price)
        return Decimal(0)

    @property
    def price_due(self) -> Decimal:
        """What this client actually owes, after any referral discount."""
        price = self.list_price
        if not self.discount_percent:
            return _money(price)
        return _money(price * (Decimal(100) - self.discount_percent) / Decimal(100))

    @property
    def discount_amount(self) -> Decimal:
        return _money(self.list_price - self.price_due)

    def deposit_due(self, deposit_percent: Decimal) -> Decimal:
        """The part that must be paid up front to hold the spot."""
        return _money(self.price_due * Decimal(deposit_percent) / Decimal(100))

    @property
    def balance_due(self) -> Decimal:
        """What is still owed. Never negative, even if someone overpays."""
        return _money(max(Decimal(0), self.price_due - (self.amount_paid or Decimal(0))))

    client: Mapped[Client] = relationship(back_populates="bookings")
    tour: Mapped[Tour] = relationship(back_populates="bookings", lazy="selectin")
    receipts: Mapped[list["PaymentReceipt"]] = relationship(
        back_populates="booking", cascade="all, delete-orphan"
    )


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
    full_name: Mapped[str | None] = mapped_column(String(200))
    role: Mapped[AdminRole] = mapped_column(
        _enum(AdminRole, "admin_role"), default=AdminRole.staff, server_default="staff"
    )
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    last_login_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )


class Broadcast(Base):
    __tablename__ = "broadcasts"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    segment: Mapped[BroadcastSegment] = mapped_column(_enum(BroadcastSegment, "broadcast_segment"))
    tour_id: Mapped[int | None] = mapped_column(ForeignKey("tours.id", ondelete="SET NULL"))
    message: Mapped[str] = mapped_column(Text)
    # What each language actually received, so the history is not a lie about
    # the English copy being the only thing that went out.
    message_ru: Mapped[str | None] = mapped_column(Text)
    message_uz: Mapped[str | None] = mapped_column(Text)
    recipients: Mapped[int] = mapped_column(Integer, default=0)
    delivered: Mapped[int] = mapped_column(Integer, default=0)
    failed: Mapped[int] = mapped_column(Integer, default=0)
    blocked: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )



class TrackingLink(Base):
    """A saved `t.me/<bot>?start=<label>` attribution link."""

    __tablename__ = "tracking_links"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    label: Mapped[str] = mapped_column(String(120), unique=True, index=True)
    note: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )


class PaymentReceipt(Base):
    """A payment photo a client sent, awaiting an admin's yes or no.

    The Telegram file_id is the storage: Telegram keeps the bytes, we keep the
    handle. The dashboard streams it back through the bot token.
    """

    __tablename__ = "payment_receipts"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    booking_id: Mapped[int] = mapped_column(
        ForeignKey("bookings.id", ondelete="CASCADE"), index=True
    )
    client_id: Mapped[int] = mapped_column(
        ForeignKey("clients.id", ondelete="CASCADE"), index=True
    )
    telegram_file_id: Mapped[str] = mapped_column(String(256))
    telegram_unique_id: Mapped[str | None] = mapped_column(String(128))
    caption: Mapped[str | None] = mapped_column(Text)
    status: Mapped[ReceiptStatus] = mapped_column(
        _enum(ReceiptStatus, "receipt_status"), default=ReceiptStatus.pending, index=True
    )
    amount: Mapped[Decimal | None] = mapped_column(Numeric(12, 2))
    review_note: Mapped[str | None] = mapped_column(Text)
    reviewed_by: Mapped[str | None] = mapped_column(String(200))
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), index=True
    )

    booking: Mapped["Booking"] = relationship(back_populates="receipts", lazy="selectin")
    client: Mapped["Client"] = relationship(lazy="selectin")


class TourImage(Base):
    """Photos shown with a tour. Bytes live in Postgres; the Telegram file_id is
    cached after the first send so repeat sends are a handle, not an upload."""

    __tablename__ = "tour_images"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    tour_id: Mapped[int] = mapped_column(ForeignKey("tours.id", ondelete="CASCADE"), index=True)
    data: Mapped[bytes] = mapped_column(LargeBinary)
    content_type: Mapped[str] = mapped_column(String(80))
    filename: Mapped[str | None] = mapped_column(String(255))
    byte_size: Mapped[int] = mapped_column(Integer, default=0)
    sort_order: Mapped[int] = mapped_column(Integer, default=0)
    telegram_file_id: Mapped[str | None] = mapped_column(String(256))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )

    tour: Mapped["Tour"] = relationship(back_populates="images")


class Setting(Base):
    """Small key/value store for admin-tunable numbers, e.g. the referral rate."""

    __tablename__ = "settings"

    key: Mapped[str] = mapped_column(String(64), primary_key=True)
    value: Mapped[str] = mapped_column(Text)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )


class ReferralReward(Base):
    """One row per invited client who booked.

    Created `pending` on the invitee's booking and only flipped to `earned` once
    they have actually travelled — that is the rule the business asked for.
    """

    __tablename__ = "referral_rewards"
    __table_args__ = (
        UniqueConstraint("invitee_booking_id", name="uq_reward_per_invitee_booking"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    referrer_id: Mapped[int] = mapped_column(
        ForeignKey("clients.id", ondelete="CASCADE"), index=True
    )
    invitee_id: Mapped[int] = mapped_column(
        ForeignKey("clients.id", ondelete="CASCADE"), index=True
    )
    invitee_booking_id: Mapped[int] = mapped_column(
        ForeignKey("bookings.id", ondelete="CASCADE"), index=True
    )
    percent: Mapped[Decimal] = mapped_column(Numeric(5, 2), default=0)
    status: Mapped[RewardStatus] = mapped_column(
        _enum(RewardStatus, "reward_status"), default=RewardStatus.pending, index=True
    )
    earned_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    used_on_booking_id: Mapped[int | None] = mapped_column(
        ForeignKey("bookings.id", ondelete="SET NULL")
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )

    referrer: Mapped["Client"] = relationship(foreign_keys=[referrer_id], lazy="selectin")
    invitee: Mapped["Client"] = relationship(foreign_keys=[invitee_id], lazy="selectin")


class Transaction(Base):
    """Every movement of money, income and expense alike, in one ledger.

    Payments write a row automatically when a receipt is approved; costs are
    entered by hand. The P&L is built entirely from this table.
    """

    __tablename__ = "transactions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    type: Mapped[TransactionType] = mapped_column(
        _enum(TransactionType, "transaction_type"), index=True
    )
    category: Mapped[str] = mapped_column(String(60), index=True)
    amount: Mapped[Decimal] = mapped_column(Numeric(12, 2))
    currency: Mapped[str] = mapped_column(String(8), default="UZS")
    occurred_on: Mapped[date] = mapped_column(Date, index=True)
    description: Mapped[str | None] = mapped_column(Text)

    tour_id: Mapped[int | None] = mapped_column(
        ForeignKey("tours.id", ondelete="SET NULL"), index=True
    )
    client_id: Mapped[int | None] = mapped_column(
        ForeignKey("clients.id", ondelete="SET NULL"), index=True
    )
    booking_id: Mapped[int | None] = mapped_column(ForeignKey("bookings.id", ondelete="SET NULL"))
    receipt_id: Mapped[int | None] = mapped_column(
        ForeignKey("payment_receipts.id", ondelete="SET NULL"), unique=True
    )

    created_by: Mapped[str | None] = mapped_column(String(200))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )

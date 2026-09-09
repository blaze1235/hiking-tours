"""Request/response models for the admin API."""
from datetime import date, datetime
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.models import (
    AdminRole,
    BroadcastSegment,
    ClientStatus,
    Difficulty,
    InteractionType,
    Language,
    PaymentStatus,
    ReceiptStatus,
    RewardStatus,
    TourStatus,
    TransactionType,
)


class ORM(BaseModel):
    model_config = ConfigDict(from_attributes=True)


# --- auth ------------------------------------------------------------------
class LoginIn(BaseModel):
    email: str
    password: str


class TokenOut(BaseModel):
    access_token: str
    token_type: str = "bearer"
    email: str


# --- tours -----------------------------------------------------------------
class TourIn(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    route_description: str | None = None
    start_date: date
    end_date: date | None = None
    capacity: int = Field(ge=0, default=0)
    price: Decimal = Field(ge=0, default=Decimal(0))
    currency: str = "UZS"
    difficulty: Difficulty = Difficulty.moderate
    status: TourStatus = TourStatus.draft
    destination_id: int | None = None
    meeting_point_id: int | None = None
    meeting_point: str | None = None
    what_to_bring: str | None = None


class TourUpdate(BaseModel):
    name: str | None = None
    route_description: str | None = None
    start_date: date | None = None
    end_date: date | None = None
    capacity: int | None = Field(default=None, ge=0)
    price: Decimal | None = Field(default=None, ge=0)
    currency: str | None = None
    difficulty: Difficulty | None = None
    status: TourStatus | None = None
    destination_id: int | None = None
    meeting_point_id: int | None = None
    meeting_point: str | None = None
    what_to_bring: str | None = None


class TourOut(ORM):
    id: int
    name: str
    route_description: str | None
    start_date: date
    end_date: date | None
    capacity: int
    price: Decimal
    currency: str
    difficulty: Difficulty
    status: TourStatus
    destination_id: int | None
    destination_name: str | None = None
    meeting_point_id: int | None
    meeting_point: str | None
    what_to_bring: str | None
    created_at: datetime
    booked: int = 0
    spots_left: int = 0
    # What the bot actually shows. These fall back to the destination when the
    # tour has no text of its own, which is what makes translations work.
    resolved_meeting_point: str | None = None
    resolved_route_description: str | None = None
    resolved_what_to_bring: str | None = None
    # True when the text above comes from the destination rather than the tour.
    route_inherited: bool = False
    bring_inherited: bool = False


class RosterEntry(BaseModel):
    booking_id: int
    client_id: int
    full_name: str | None
    phone: str | None
    username: str | None
    payment_status: PaymentStatus
    amount_paid: Decimal
    registered_at: datetime
    price_due: Decimal = Decimal(0)
    deposit_due: Decimal = Decimal(0)
    balance_due: Decimal = Decimal(0)
    discount_percent: Decimal = Decimal(0)


class BookingUpdate(BaseModel):
    payment_status: PaymentStatus | None = None
    amount_paid: Decimal | None = Field(default=None, ge=0)


# --- clients ---------------------------------------------------------------
class ClientOut(ORM):
    id: int
    telegram_id: int
    full_name: str | None
    phone: str | None
    username: str | None
    source: str | None
    status: ClientStatus
    language: Language
    first_contact_at: datetime
    last_activity_at: datetime
    notes: str | None
    bot_blocked: bool = False
    bot_blocked_at: datetime | None = None
    bookings_count: int = 0


class ClientUpdate(BaseModel):
    status: ClientStatus | None = None
    language: Language | None = None
    notes: str | None = None
    full_name: str | None = None
    phone: str | None = None


class InteractionOut(ORM):
    id: int
    type: InteractionType
    content: str | None
    created_at: datetime


class ClientBookingOut(BaseModel):
    booking_id: int
    tour_id: int
    tour_name: str
    start_date: date
    payment_status: PaymentStatus
    amount_paid: Decimal
    registered_at: datetime
    price: Decimal = Decimal(0)
    discount_percent: Decimal = Decimal(0)
    price_due: Decimal = Decimal(0)
    balance_due: Decimal = Decimal(0)
    tour_status: TourStatus | None = None


class ClientDetailOut(BaseModel):
    client: ClientOut
    bookings: list[ClientBookingOut]
    interactions: list[InteractionOut]
    stats: "ClientStats"
    referral: "ClientReferralInfo"
    receipts: list["ReceiptOut"] = []


class NoteIn(BaseModel):
    content: str = Field(min_length=1)


# --- dashboard -------------------------------------------------------------
class SourceStat(BaseModel):
    source: str
    leads: int
    bookings: int
    conversion: float
    revenue: Decimal


class UpcomingTour(BaseModel):
    id: int
    name: str
    start_date: date
    capacity: int
    booked: int
    spots_left: int
    status: TourStatus


class ActionItem(BaseModel):
    """Something that needs a human, with a link to go and do it."""

    kind: str
    label: str
    count: int
    href: str


class DashboardOut(BaseModel):
    # money
    revenue_this_month: Decimal
    revenue_last_month: Decimal
    revenue_change: float
    expenses_this_month: Decimal
    net_this_month: Decimal
    outstanding: Decimal
    outstanding_bookings: int
    # people
    total_leads: int
    leads_this_week: int
    bookings_this_month: int
    conversion_rate: float
    repeat_rate: float
    # what needs doing
    actions: list[ActionItem]
    leads_by_source: list[SourceStat]
    upcoming_tours: list[UpcomingTour]
    by_month: list["MonthTotal"]
    # kept for compatibility with the old KPI tile
    revenue: Decimal


# --- broadcast -------------------------------------------------------------
class BroadcastIn(BaseModel):
    segment: BroadcastSegment
    message: str | None = None
    # Free-text broadcasts are written per language. Blank ones fall back to
    # whatever is filled, so a client never receives an empty message.
    message_ru: str | None = None
    message_uz: str | None = None
    tour_id: int | None = None
    include_register_button: bool = False

    def per_language(self) -> dict[str, str]:
        written = {
            "en": (self.message or "").strip(),
            "ru": (self.message_ru or "").strip(),
            "uz": (self.message_uz or "").strip(),
        }
        return {code: text for code, text in written.items() if text}


class BroadcastPreviewOut(BaseModel):
    segment: BroadcastSegment
    recipients: int
    message: str
    # What each language will receive.
    variants: dict[str, str] | None = None
    # How many recipients read each language, so the admin can see which
    # translations actually matter before sending.
    by_language: dict[str, int] = {}
    blocked: int = 0


class BroadcastResultOut(BaseModel):
    broadcast_id: int
    recipients: int
    delivered: int
    failed: int
    blocked: int = 0


class BroadcastOut(ORM):
    id: int
    segment: BroadcastSegment
    tour_id: int | None
    message: str
    message_ru: str | None = None
    message_uz: str | None = None
    recipients: int
    delivered: int
    failed: int
    blocked: int = 0
    created_at: datetime


# --- tracking links --------------------------------------------------------
class TrackingLinkIn(BaseModel):
    label: str = Field(min_length=1, max_length=120, pattern=r"^[A-Za-z0-9_-]+$")
    note: str | None = None


class TrackingLinkOut(ORM):
    id: int
    label: str
    note: str | None
    created_at: datetime
    url: str = ""
    leads: int = 0
    bookings: int = 0


# --- meeting points --------------------------------------------------------
class MeetingPointIn(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    address: str = Field(min_length=1)
    notes: str | None = None
    is_active: bool = True


class MeetingPointUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=200)
    address: str | None = Field(default=None, min_length=1)
    notes: str | None = None
    is_active: bool | None = None


class MeetingPointOut(ORM):
    id: int
    name: str
    address: str
    notes: str | None
    is_active: bool
    created_at: datetime
    tours_count: int = 0


# --- tour images -----------------------------------------------------------
class TourImageOut(ORM):
    id: int
    tour_id: int
    content_type: str
    filename: str | None
    byte_size: int
    sort_order: int
    created_at: datetime
    url: str = ""


# --- payment receipts ------------------------------------------------------
class ReceiptOut(BaseModel):
    id: int
    booking_id: int
    client_id: int
    client_name: str | None
    client_phone: str | None
    tour_id: int
    tour_name: str
    tour_price: Decimal
    currency: str
    payment_status: PaymentStatus
    amount_paid: Decimal
    status: ReceiptStatus
    amount: Decimal | None
    caption: str | None
    review_note: str | None
    reviewed_by: str | None
    reviewed_at: datetime | None
    created_at: datetime
    photo_url: str


class ReceiptDecision(BaseModel):
    status: ReceiptStatus
    amount: Decimal | None = Field(default=None, ge=0)
    note: str | None = None

    @field_validator("status")
    @classmethod
    def not_pending(cls, value: ReceiptStatus) -> ReceiptStatus:
        if value is ReceiptStatus.pending:
            raise ValueError("A decision must be approved or rejected")
        return value


# --- settings --------------------------------------------------------------
class SettingsOut(BaseModel):
    referral_discount_percent: Decimal
    deposit_percent: Decimal


class SettingsUpdate(BaseModel):
    referral_discount_percent: Decimal | None = Field(default=None, ge=0, le=100)
    # 1% would be a token deposit; 100% means pay in full to book.
    deposit_percent: Decimal | None = Field(default=None, ge=1, le=100)


# --- finance ---------------------------------------------------------------
class TransactionIn(BaseModel):
    type: TransactionType
    category: str = Field(min_length=1, max_length=60)
    amount: Decimal = Field(gt=0)
    currency: str = "UZS"
    occurred_on: date
    description: str | None = None
    tour_id: int | None = None
    client_id: int | None = None


class TransactionUpdate(BaseModel):
    category: str | None = Field(default=None, min_length=1, max_length=60)
    amount: Decimal | None = Field(default=None, gt=0)
    occurred_on: date | None = None
    description: str | None = None
    tour_id: int | None = None


class TransactionOut(ORM):
    id: int
    type: TransactionType
    category: str
    amount: Decimal
    currency: str
    occurred_on: date
    description: str | None
    tour_id: int | None
    client_id: int | None
    booking_id: int | None
    receipt_id: int | None
    created_by: str | None
    created_at: datetime
    tour_name: str | None = None
    client_name: str | None = None


class CategoryTotal(BaseModel):
    type: str
    category: str
    total: Decimal
    entries: int


class MonthTotal(BaseModel):
    month: str
    income: Decimal
    expenses: Decimal
    net: Decimal


class TourProfit(BaseModel):
    tour_id: int
    name: str
    start_date: date
    status: str
    currency: str
    booked: int
    income: Decimal
    expenses: Decimal
    net: Decimal


class ProfitAndLoss(BaseModel):
    income: Decimal
    expenses: Decimal
    net: Decimal
    margin: float
    entries: int
    outstanding: Decimal
    outstanding_bookings: int
    by_category: list[CategoryTotal]
    by_month: list[MonthTotal]
    by_tour: list[TourProfit]


# --- referrals -------------------------------------------------------------
class ReferralRewardOut(BaseModel):
    id: int
    referrer_id: int
    referrer_name: str | None
    invitee_id: int
    invitee_name: str | None
    tour_name: str | None
    percent: Decimal
    status: RewardStatus
    earned_at: datetime | None
    created_at: datetime


class ReferrerStat(BaseModel):
    client_id: int
    name: str | None
    invited: int
    travelled: int
    revenue_from_invitees: Decimal


# --- richer client page ----------------------------------------------------
class InvitedClient(BaseModel):
    id: int
    name: str | None
    status: ClientStatus
    joined_at: datetime
    bookings: int
    travelled: bool


class ClientReferralInfo(BaseModel):
    code: str | None
    link: str | None
    invited_by_id: int | None
    invited_by_name: str | None
    invited: list[InvitedClient]
    available_percent: Decimal
    rewards: list[ReferralRewardOut]


class ClientStats(BaseModel):
    ltv: Decimal
    bookings: int
    tours_completed: int
    outstanding: Decimal
    first_booking_at: datetime | None
    last_booking_at: datetime | None
    avg_order: Decimal

ClientDetailOut.model_rebuild()


# --- administrators --------------------------------------------------------
class AdminIn(BaseModel):
    email: str = Field(min_length=3, max_length=200)
    password: str = Field(min_length=8, max_length=200)
    full_name: str | None = Field(default=None, max_length=200)
    role: AdminRole = AdminRole.staff


class AdminUpdate(BaseModel):
    full_name: str | None = Field(default=None, max_length=200)
    role: AdminRole | None = None
    is_active: bool | None = None


class AdminPasswordReset(BaseModel):
    password: str = Field(min_length=8, max_length=200)


class AdminOut(ORM):
    id: int
    email: str
    full_name: str | None
    role: AdminRole
    is_active: bool
    last_login_at: datetime | None
    created_at: datetime


# --- destinations ----------------------------------------------------------
class DestinationIn(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    region: str | None = Field(default=None, max_length=200)
    summary: str | None = None
    route_description: str | None = None
    what_to_bring: str | None = None
    name_ru: str | None = None
    name_uz: str | None = None
    summary_ru: str | None = None
    summary_uz: str | None = None
    route_description_ru: str | None = None
    route_description_uz: str | None = None
    what_to_bring_ru: str | None = None
    what_to_bring_uz: str | None = None
    difficulty: Difficulty = Difficulty.moderate
    duration_days: int = Field(default=1, ge=1, le=60)
    default_price: Decimal | None = Field(default=None, ge=0)
    default_capacity: int | None = Field(default=None, ge=0)
    meeting_point_id: int | None = None
    notes: str | None = None
    is_active: bool = True


class DestinationUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=200)
    region: str | None = Field(default=None, max_length=200)
    summary: str | None = None
    route_description: str | None = None
    what_to_bring: str | None = None
    name_ru: str | None = None
    name_uz: str | None = None
    summary_ru: str | None = None
    summary_uz: str | None = None
    route_description_ru: str | None = None
    route_description_uz: str | None = None
    what_to_bring_ru: str | None = None
    what_to_bring_uz: str | None = None
    difficulty: Difficulty | None = None
    duration_days: int | None = Field(default=None, ge=1, le=60)
    default_price: Decimal | None = Field(default=None, ge=0)
    default_capacity: int | None = Field(default=None, ge=0)
    meeting_point_id: int | None = None
    notes: str | None = None
    is_active: bool | None = None


class DestinationOut(ORM):
    id: int
    name: str
    region: str | None
    summary: str | None
    route_description: str | None
    what_to_bring: str | None
    name_ru: str | None = None
    name_uz: str | None = None
    summary_ru: str | None = None
    summary_uz: str | None = None
    route_description_ru: str | None = None
    route_description_uz: str | None = None
    what_to_bring_ru: str | None = None
    what_to_bring_uz: str | None = None
    difficulty: Difficulty
    duration_days: int
    default_price: Decimal | None
    default_capacity: int | None
    meeting_point_id: int | None
    notes: str | None
    is_active: bool
    created_at: datetime
    tours_count: int = 0


# --- owner-only maintenance ------------------------------------------------
class ResetIn(BaseModel):
    """Wiping data is irreversible, so the caller must name what they mean and
    type the confirmation phrase."""

    scopes: list[str] = Field(min_length=1)
    confirm: str


class ResetOut(BaseModel):
    deleted: dict[str, int]

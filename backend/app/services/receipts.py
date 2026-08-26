"""Payment receipts: one decision path shared by the bot and the dashboard.

Approving in Telegram and approving in the dashboard call the same function, so
the two surfaces can never disagree about whether a booking is paid.
"""
import logging
from datetime import datetime, timezone
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.bot.i18n import t
from app.models import (
    Booking,
    Client,
    InteractionType,
    PaymentReceipt,
    PaymentStatus,
    ReceiptStatus,
    Tour,
    TourStatus,
)
from app.services import clients as client_service
from app.services import finance
from app.services import settings_store

log = logging.getLogger(__name__)


async def unpaid_bookings(session: AsyncSession, client_id: int) -> list[tuple[Booking, Tour]]:
    rows = (
        await session.execute(
            select(Booking, Tour)
            .join(Tour, Tour.id == Booking.tour_id)
            .where(
                Booking.client_id == client_id,
                Booking.payment_status != PaymentStatus.paid,
                Tour.status != TourStatus.cancelled,
            )
            .order_by(Tour.start_date)
        )
    ).all()
    return [(b, tr) for b, tr in rows]


async def record(
    session: AsyncSession,
    booking: Booking,
    *,
    file_id: str,
    unique_id: str | None,
    caption: str | None,
) -> PaymentReceipt:
    receipt = PaymentReceipt(
        booking_id=booking.id,
        client_id=booking.client_id,
        telegram_file_id=file_id,
        telegram_unique_id=unique_id,
        caption=caption,
    )
    session.add(receipt)
    await session.flush()
    await client_service.log(
        session,
        booking.client_id,
        InteractionType.message,
        f"Sent a payment receipt for booking #{booking.id}",
    )
    return receipt


async def decide(
    session: AsyncSession,
    receipt: PaymentReceipt,
    *,
    status: ReceiptStatus,
    reviewed_by: str,
    amount: Decimal | None = None,
    note: str | None = None,
) -> tuple[Booking, Tour, Client]:
    """Apply a decision and keep the booking in step. Returns what the caller
    needs to notify the client, in their language."""
    booking = await session.get(Booking, receipt.booking_id)
    tour = await session.get(Tour, booking.tour_id)
    client = await session.get(Client, receipt.client_id)

    receipt.status = status
    receipt.reviewed_by = reviewed_by
    receipt.reviewed_at = datetime.now(timezone.utc)
    receipt.review_note = note

    if status is ReceiptStatus.approved:
        # A deposit passes an explicit amount; full payment defaults to what
        # this client owes, which is the price minus any referral discount.
        due = booking.price_due
        paid = amount if amount is not None else due
        receipt.amount = paid

        # Payments accumulate: the second half adds to the first, it does not
        # replace it. Anything else would wipe out the deposit already banked.
        booking.amount_paid = (booking.amount_paid or Decimal(0)) + paid
        deposit_needed = booking.deposit_due(await settings_store.deposit_percent(session))
        if booking.amount_paid >= due:
            booking.payment_status = PaymentStatus.paid
        elif booking.amount_paid >= deposit_needed:
            booking.payment_status = PaymentStatus.deposit
        else:
            booking.payment_status = PaymentStatus.unpaid
        detail = f"{booking.payment_status.value}, +{paid} (total {booking.amount_paid})"

        # The ledger is the single source of truth for revenue, so post it here
        # rather than deriving money from bookings later.
        await finance.record_payment(
            session,
            booking=booking,
            tour=tour,
            client=client,
            amount=paid,
            receipt_id=receipt.id,
            created_by=reviewed_by,
        )
    else:
        detail = "rejected"

    await client_service.log(
        session,
        client.id,
        InteractionType.admin_note,
        f"Receipt #{receipt.id} for {tour.name}: {detail} by {reviewed_by}",
    )
    await session.flush()
    return booking, tour, client


def client_message(booking: Booking, tour: Tour, client: Client, status: ReceiptStatus) -> str:
    """What the client is told, in their own language."""
    if status is ReceiptStatus.rejected:
        return t("receipt_rejected", client.language, tour=tour.name)
    if booking.payment_status is PaymentStatus.deposit:
        # Say the number, so nobody has to ask what is still owed.
        return t(
            "deposit_received_balance",
            client.language,
            tour=tour.name,
            balance=f"{booking.balance_due:,.0f} {tour.currency}",
        )
    return t("receipt_approved", client.language, tour=tour.name)


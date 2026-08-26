"""The money ledger and the reports built from it.

Every payment writes an income row automatically when a receipt is approved;
costs are entered by hand. Nothing is computed from bookings directly, so the
P&L always reconciles to the ledger.
"""
from datetime import date
from decimal import Decimal

from sqlalchemy import case, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Booking, Client, Tour, TourStatus, Transaction, TransactionType

PAYMENT_CATEGORY = "tour_payment"

CENTS = Decimal("0.01")


def money(value) -> Decimal:
    """Every money figure leaves this module at two decimal places, so the API
    never emits "0" in one field and "0.00" in another."""
    return Decimal(value or 0).quantize(CENTS)

EXPENSE_CATEGORIES = [
    "transport",
    "guide",
    "food",
    "permits",
    "equipment",
    "marketing",
    "refund",
    "other",
]


async def record_payment(
    session: AsyncSession,
    *,
    booking: Booking,
    tour: Tour,
    client: Client,
    amount: Decimal,
    receipt_id: int | None,
    created_by: str,
    occurred_on: date | None = None,
) -> Transaction | None:
    """Post an approved payment to the ledger.

    Idempotent per receipt: the unique index on receipt_id means a second
    approval of the same receipt can never double-count revenue.
    """
    if amount is None or amount <= 0:
        return None
    if receipt_id is not None:
        existing = await session.scalar(
            select(Transaction).where(Transaction.receipt_id == receipt_id)
        )
        if existing is not None:
            existing.amount = amount
            await session.flush()
            return existing

    entry = Transaction(
        type=TransactionType.income,
        category=PAYMENT_CATEGORY,
        amount=amount,
        currency=tour.currency,
        occurred_on=occurred_on or date.today(),
        description=f"Payment from {client.full_name or client.telegram_id} for {tour.name}",
        tour_id=tour.id,
        client_id=client.id,
        booking_id=booking.id,
        receipt_id=receipt_id,
        created_by=created_by,
    )
    session.add(entry)
    await session.flush()
    return entry



async def totals(
    session: AsyncSession, date_from: date | None = None, date_to: date | None = None
) -> dict:
    stmt = select(
        func.coalesce(
            func.sum(
                case((Transaction.type == TransactionType.income, Transaction.amount), else_=0)
            ),
            0,
        ).label("income"),
        func.coalesce(
            func.sum(
                case((Transaction.type == TransactionType.expense, Transaction.amount), else_=0)
            ),
            0,
        ).label("expenses"),
        func.count(Transaction.id).label("entries"),
    )
    if date_from:
        stmt = stmt.where(Transaction.occurred_on >= date_from)
    if date_to:
        stmt = stmt.where(Transaction.occurred_on <= date_to)
    row = (await session.execute(stmt)).one()

    income, expenses = money(row.income), money(row.expenses)
    margin = float(round((income - expenses) / income * 100, 1)) if income else 0.0
    return {
        "income": income,
        "expenses": expenses,
        "net": money(income - expenses),
        "margin": margin,
        "entries": int(row.entries),
    }


async def by_category(
    session: AsyncSession, date_from: date | None = None, date_to: date | None = None
) -> list[dict]:
    stmt = (
        select(
            Transaction.type,
            Transaction.category,
            func.sum(Transaction.amount).label("total"),
            func.count(Transaction.id).label("entries"),
        )
        .group_by(Transaction.type, Transaction.category)
        .order_by(func.sum(Transaction.amount).desc())
    )
    if date_from:
        stmt = stmt.where(Transaction.occurred_on >= date_from)
    if date_to:
        stmt = stmt.where(Transaction.occurred_on <= date_to)
    rows = (await session.execute(stmt)).all()
    return [
        {
            "type": r.type.value,
            "category": r.category,
            "total": money(r.total),
            "entries": int(r.entries),
        }
        for r in rows
    ]


async def monthly(session: AsyncSession, months: int = 12) -> list[dict]:
    """Income, expenses and net per calendar month, newest last."""
    month = func.to_char(Transaction.occurred_on, "YYYY-MM")
    rows = (
        await session.execute(
            select(
                month.label("month"),
                func.coalesce(
                    func.sum(
                        case(
                            (Transaction.type == TransactionType.income, Transaction.amount),
                            else_=0,
                        )
                    ),
                    0,
                ).label("income"),
                func.coalesce(
                    func.sum(
                        case(
                            (Transaction.type == TransactionType.expense, Transaction.amount),
                            else_=0,
                        )
                    ),
                    0,
                ).label("expenses"),
            )
            .group_by(month)
            .order_by(month.desc())
            .limit(months)
        )
    ).all()
    out = [
        {
            "month": r.month,
            "income": money(r.income),
            "expenses": money(r.expenses),
            "net": money(Decimal(r.income) - Decimal(r.expenses)),
        }
        for r in rows
    ]
    return list(reversed(out))


async def by_tour(session: AsyncSession) -> list[dict]:
    """Profitability per tour — the report that decides which treks to repeat."""
    income = func.coalesce(
        func.sum(
            case((Transaction.type == TransactionType.income, Transaction.amount), else_=0)
        ),
        0,
    )
    expenses = func.coalesce(
        func.sum(
            case((Transaction.type == TransactionType.expense, Transaction.amount), else_=0)
        ),
        0,
    )
    rows = (
        await session.execute(
            select(
                Tour.id,
                Tour.name,
                Tour.start_date,
                Tour.status,
                Tour.currency,
                income.label("income"),
                expenses.label("expenses"),
            )
            .outerjoin(Transaction, Transaction.tour_id == Tour.id)
            .group_by(Tour.id, Tour.name, Tour.start_date, Tour.status, Tour.currency)
            .order_by(Tour.start_date.desc())
        )
    ).all()

    booked = dict(
        (
            await session.execute(
                select(Booking.tour_id, func.count(Booking.id)).group_by(Booking.tour_id)
            )
        ).all()
    )
    return [
        {
            "tour_id": r.id,
            "name": r.name,
            "start_date": r.start_date,
            "status": r.status.value,
            "currency": r.currency,
            "booked": int(booked.get(r.id, 0)),
            "income": money(r.income),
            "expenses": money(r.expenses),
            "net": money(Decimal(r.income) - Decimal(r.expenses)),
        }
        for r in rows
    ]


async def outstanding(session: AsyncSession) -> dict:
    """Money promised but not yet in the bank, net of referral discounts."""
    rows = (
        await session.execute(
            select(Booking, Tour)
            .join(Tour, Tour.id == Booking.tour_id)
            .where(Tour.status != TourStatus.cancelled)
        )
    ).all()
    total = Decimal(0)
    count = 0
    for booking, tour in rows:
        due = tour.price
        if booking.discount_percent:
            due = (due * (Decimal(100) - booking.discount_percent) / Decimal(100)).quantize(
                Decimal("1")
            )
        remaining = due - booking.amount_paid
        if remaining > 0:
            total += remaining
            count += 1
    return {"amount": money(total), "bookings": count}


async def client_ltv(session: AsyncSession, client_id: int) -> Decimal:
    """Lifetime value: everything this client has actually paid us."""
    total = await session.scalar(
        select(func.coalesce(func.sum(Transaction.amount), 0)).where(
            Transaction.client_id == client_id,
            Transaction.type == TransactionType.income,
        )
    )
    return money(total)


async def sync_manual_payment(
    session: AsyncSession,
    *,
    booking: Booking,
    tour: Tour,
    client: Client,
    total_paid: Decimal,
    created_by: str,
) -> Transaction | None:
    """Reconcile the ledger with a payment total typed on the roster.

    Cash handed over on the day never becomes a receipt, so without this the
    P&L silently under-reports. The roster gives an absolute total, not an
    increment, so this keeps exactly one manual row per booking and resizes it
    to whatever the receipts do not already cover — editing the figure corrects
    the ledger instead of adding to it.
    """
    from_receipts = Decimal(
        await session.scalar(
            select(func.coalesce(func.sum(Transaction.amount), 0)).where(
                Transaction.booking_id == booking.id,
                Transaction.receipt_id.isnot(None),
                Transaction.type == TransactionType.income,
            )
        )
        or 0
    )
    manual = await session.scalar(
        select(Transaction).where(
            Transaction.booking_id == booking.id,
            Transaction.receipt_id.is_(None),
            Transaction.type == TransactionType.income,
        )
    )

    remainder = money(Decimal(total_paid or 0) - from_receipts)
    if remainder <= 0:
        if manual is not None:
            await session.delete(manual)
            await session.flush()
        return None

    if manual is not None:
        manual.amount = remainder
        manual.created_by = created_by
        await session.flush()
        return manual

    entry = Transaction(
        type=TransactionType.income,
        category=PAYMENT_CATEGORY,
        amount=remainder,
        currency=tour.currency,
        occurred_on=date.today(),
        description=f"Payment from {client.full_name or client.telegram_id} for {tour.name}",
        tour_id=tour.id,
        client_id=client.id,
        booking_id=booking.id,
        created_by=created_by,
    )
    session.add(entry)
    await session.flush()
    return entry

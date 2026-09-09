"""The home screen: what happened, what is owed, and what needs doing today."""
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal

from fastapi import APIRouter
from sqlalchemy import case, func, select

from app.deps import AdminDep, SessionDep
from app.models import (
    Booking,
    Client,
    ClientStatus,
    PaymentReceipt,
    PaymentStatus,
    ReceiptStatus,
    Tour,
    TourStatus,
    Transaction,
    TransactionType,
)
from app.schemas import ActionItem, DashboardOut, MonthTotal, SourceStat, UpcomingTour
from app.services import finance
from app.services import tours as tour_service

router = APIRouter(prefix="/api/dashboard", tags=["dashboard"])

BOOKED_STATUSES = (ClientStatus.booked, ClientStatus.repeat)


def _month_bounds(today: date) -> tuple[date, date, date]:
    """(start of this month, start of last month, end of last month)"""
    this_start = today.replace(day=1)
    last_end = this_start - timedelta(days=1)
    return this_start, last_end.replace(day=1), last_end


async def _money_between(session, start: date, end: date, kind: TransactionType) -> Decimal:
    total = await session.scalar(
        select(func.coalesce(func.sum(Transaction.amount), 0)).where(
            Transaction.type == kind,
            Transaction.occurred_on >= start,
            Transaction.occurred_on <= end,
        )
    )
    return finance.money(total)


@router.get("", response_model=DashboardOut)
async def dashboard(session: SessionDep, admin: AdminDep) -> DashboardOut:
    today = date.today()
    now = datetime.now(timezone.utc)
    week_ago = now - timedelta(days=7)
    this_start, last_start, last_end = _month_bounds(today)

    # --- money -------------------------------------------------------------
    revenue_now = await _money_between(session, this_start, today, TransactionType.income)
    revenue_prev = await _money_between(session, last_start, last_end, TransactionType.income)
    expenses_now = await _money_between(session, this_start, today, TransactionType.expense)
    change = (
        float(round((revenue_now - revenue_prev) / revenue_prev * 100, 1))
        if revenue_prev
        else (100.0 if revenue_now else 0.0)
    )
    owed = await finance.outstanding(session)
    all_time_revenue = await session.scalar(
        select(func.coalesce(func.sum(Transaction.amount), 0)).where(
            Transaction.type == TransactionType.income
        )
    )

    # --- people ------------------------------------------------------------
    total_leads = await session.scalar(select(func.count(Client.id))) or 0
    leads_this_week = (
        await session.scalar(
            select(func.count(Client.id)).where(Client.first_contact_at >= week_ago)
        )
        or 0
    )
    bookings_this_month = (
        await session.scalar(
            select(func.count(Booking.id)).where(
                Booking.registered_at
                >= datetime.combine(this_start, datetime.min.time(), tzinfo=timezone.utc)
            )
        )
        or 0
    )
    booked_clients = (
        await session.scalar(
            select(func.count(Client.id)).where(Client.status.in_(BOOKED_STATUSES))
        )
        or 0
    )
    repeat_clients = (
        await session.scalar(
            select(func.count(Client.id)).where(Client.status == ClientStatus.repeat)
        )
        or 0
    )

    # --- what needs doing --------------------------------------------------
    pending_receipts = (
        await session.scalar(
            select(func.count(PaymentReceipt.id)).where(
                PaymentReceipt.status == ReceiptStatus.pending
            )
        )
        or 0
    )
    unpaid_soon = (
        await session.scalar(
            select(func.count(Booking.id))
            .join(Tour, Tour.id == Booking.tour_id)
            .where(
                Booking.payment_status == PaymentStatus.unpaid,
                Tour.status.in_([TourStatus.open, TourStatus.full]),
                Tour.start_date <= today + timedelta(days=7),
                Tour.start_date >= today,
            )
        )
        or 0
    )
    finished_not_marked = (
        await session.scalar(
            select(func.count(Tour.id)).where(
                Tour.status.in_([TourStatus.open, TourStatus.full]),
                Tour.start_date < today,
            )
        )
        or 0
    )
    draft_tours = (
        await session.scalar(
            select(func.count(Tour.id)).where(Tour.status == TourStatus.draft)
        )
        or 0
    )
    blocked_clients = (
        await session.scalar(
            select(func.count(Client.id)).where(Client.bot_blocked.is_(True))
        )
        or 0
    )

    actions: list[ActionItem] = []
    if pending_receipts:
        actions.append(
            ActionItem(
                kind="receipts",
                label="payment receipt(s) waiting for review",
                count=int(pending_receipts),
                href="#/receipts",
            )
        )
    if finished_not_marked:
        actions.append(
            ActionItem(
                kind="complete_tour",
                label="tour(s) finished but not marked completed — referral discounts wait on this",
                count=int(finished_not_marked),
                href="#/tours",
            )
        )
    if unpaid_soon:
        actions.append(
            ActionItem(
                kind="unpaid",
                label="unpaid booking(s) on treks leaving within a week",
                count=int(unpaid_soon),
                href="#/tours",
            )
        )
    if blocked_clients:
        actions.append(
            ActionItem(
                kind="blocked",
                label="client(s) have blocked the bot — they get no announcements",
                count=int(blocked_clients),
                href="#/clients?blocked=1",
            )
        )
    if draft_tours:
        actions.append(
            ActionItem(
                kind="draft",
                label="tour(s) still in draft — clients cannot see them",
                count=int(draft_tours),
                href="#/tours",
            )
        )

    # --- attribution -------------------------------------------------------
    source = func.coalesce(Client.source, "unknown")
    booked_flag = case((Client.status.in_(BOOKED_STATUSES), 1), else_=0)
    rows = (
        await session.execute(
            select(
                source.label("source"),
                func.count(func.distinct(Client.id)).label("leads"),
                func.coalesce(func.sum(booked_flag), 0).label("booked_clients"),
                func.count(Booking.id).label("bookings"),
                func.coalesce(func.sum(Booking.amount_paid), 0).label("revenue"),
            )
            .select_from(Client)
            .outerjoin(Booking, Booking.client_id == Client.id)
            .group_by(source)
            .order_by(func.count(func.distinct(Client.id)).desc())
        )
    ).all()
    leads_by_source = [
        SourceStat(
            source=r.source,
            leads=r.leads,
            bookings=r.bookings,
            conversion=round(r.booked_clients / r.leads * 100, 1) if r.leads else 0.0,
            revenue=Decimal(r.revenue),
        )
        for r in rows
    ]

    upcoming = [
        UpcomingTour(
            id=r["tour"].id,
            name=r["tour"].name,
            start_date=r["tour"].start_date,
            capacity=r["tour"].capacity,
            booked=int(r["taken"]),
            spots_left=int(r["spots_left"]),
            status=r["tour"].status,
        )
        for r in sorted(
            [
                row
                for row in await tour_service.list_tours(session)
                if row["tour"].start_date >= today
                and row["tour"].status in (TourStatus.open, TourStatus.full, TourStatus.draft)
            ],
            key=lambda row: row["tour"].start_date,
        )[:10]
    ]

    return DashboardOut(
        revenue_this_month=revenue_now,
        revenue_last_month=revenue_prev,
        revenue_change=change,
        expenses_this_month=expenses_now,
        net_this_month=finance.money(revenue_now - expenses_now),
        outstanding=owed["amount"],
        outstanding_bookings=owed["bookings"],
        total_leads=int(total_leads),
        leads_this_week=int(leads_this_week),
        bookings_this_month=int(bookings_this_month),
        conversion_rate=round(booked_clients / total_leads * 100, 1) if total_leads else 0.0,
        repeat_rate=round(repeat_clients / booked_clients * 100, 1) if booked_clients else 0.0,
        actions=actions,
        leads_by_source=leads_by_source,
        upcoming_tours=upcoming,
        by_month=[MonthTotal(**row) for row in await finance.monthly(session, months=6)],
        revenue=finance.money(all_time_revenue),
    )

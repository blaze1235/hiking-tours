"""KPIs and the marketing attribution view."""
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal

from fastapi import APIRouter
from sqlalchemy import case, func, select

from app.deps import AdminDep, SessionDep
from app.models import Booking, Client, ClientStatus, Tour, TourStatus
from app.schemas import DashboardOut, SourceStat, UpcomingTour
from app.services import tours as tour_service

router = APIRouter(prefix="/api/dashboard", tags=["dashboard"])

BOOKED_STATUSES = (ClientStatus.booked, ClientStatus.repeat)


@router.get("", response_model=DashboardOut)
async def dashboard(session: SessionDep, admin: AdminDep) -> DashboardOut:
    now = datetime.now(timezone.utc)
    week_ago = now - timedelta(days=7)
    month_start = now.replace(day=1, hour=0, minute=0, second=0, microsecond=0)

    total_leads = await session.scalar(select(func.count(Client.id))) or 0
    leads_this_week = (
        await session.scalar(
            select(func.count(Client.id)).where(Client.first_contact_at >= week_ago)
        )
        or 0
    )
    bookings_this_month = (
        await session.scalar(
            select(func.count(Booking.id)).where(Booking.registered_at >= month_start)
        )
        or 0
    )
    revenue = await session.scalar(select(func.coalesce(func.sum(Booking.amount_paid), 0))) or 0
    booked_clients = (
        await session.scalar(
            select(func.count(Client.id)).where(Client.status.in_(BOOKED_STATUSES))
        )
        or 0
    )

    # --- attribution: leads, bookings and revenue per source --------------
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
                if row["tour"].start_date >= date.today()
                and row["tour"].status in (TourStatus.open, TourStatus.full, TourStatus.draft)
            ],
            key=lambda row: row["tour"].start_date,
        )[:10]
    ]

    return DashboardOut(
        total_leads=total_leads,
        leads_this_week=leads_this_week,
        bookings_this_month=bookings_this_month,
        revenue=Decimal(revenue),
        conversion_rate=round(booked_clients / total_leads * 100, 1) if total_leads else 0.0,
        leads_by_source=leads_by_source,
        upcoming_tours=upcoming,
    )

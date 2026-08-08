"""Tour queries. `spots_left` is always computed from live booking counts."""
from sqlalchemy import Select, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Booking, Tour, TourStatus

booking_count = (
    select(Booking.tour_id, func.count(Booking.id).label("taken"))
    .group_by(Booking.tour_id)
    .subquery()
)


def with_spots_left() -> Select:
    """SELECT tours.*, spots_left — capacity minus active bookings, floored at 0.

    populate_existing because sessions are created with expire_on_commit=False:
    re-reading a tour after a write would otherwise return the identity-mapped
    object with stale relationships — a cleared meeting point still showing the
    old one.
    """
    taken = func.coalesce(booking_count.c.taken, 0)
    return (
        select(
            Tour,
            taken.label("taken"),
            func.greatest(Tour.capacity - taken, 0).label("spots_left"),
        )
        .outerjoin(booking_count, booking_count.c.tour_id == Tour.id)
        .execution_options(populate_existing=True)
    )


async def list_tours(session: AsyncSession, status: TourStatus | None = None) -> list[dict]:
    stmt = with_spots_left().order_by(Tour.start_date.desc())
    if status is not None:
        stmt = stmt.where(Tour.status == status)
    rows = (await session.execute(stmt)).all()
    return [{"tour": r[0], "taken": r[1], "spots_left": r[2]} for r in rows]


async def get_tour(session: AsyncSession, tour_id: int) -> dict | None:
    row = (await session.execute(with_spots_left().where(Tour.id == tour_id))).first()
    if row is None:
        return None
    return {"tour": row[0], "taken": row[1], "spots_left": row[2]}


async def list_bookable_tours(session: AsyncSession) -> list[dict]:
    """What the bot shows: open tours that still have room."""
    rows = await list_tours(session, status=TourStatus.open)
    return [r for r in rows if r["spots_left"] > 0]


async def spots_left(session: AsyncSession, tour_id: int) -> int:
    row = await get_tour(session, tour_id)
    return 0 if row is None else int(row["spots_left"])


async def is_overbooked(session: AsyncSession, tour_id: int) -> bool:
    """True when bookings now exceed capacity — the losing side of a registration race."""
    row = await get_tour(session, tour_id)
    return row is not None and int(row["taken"]) > int(row["tour"].capacity)


async def sync_full_status(session: AsyncSession, tour_id: int) -> None:
    """Flip open <-> full as the roster fills or frees up. Never touches other statuses."""
    row = await get_tour(session, tour_id)
    if row is None:
        return
    tour: Tour = row["tour"]
    if tour.status == TourStatus.open and row["spots_left"] <= 0:
        tour.status = TourStatus.full
    elif tour.status == TourStatus.full and row["spots_left"] > 0:
        tour.status = TourStatus.open

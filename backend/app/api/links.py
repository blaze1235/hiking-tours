"""Deep-link generator — a new trackable Instagram link in seconds."""
from fastapi import APIRouter, HTTPException, status
from sqlalchemy import case, func, select

from app.config import settings
from app.deps import AdminDep, SessionDep
from app.models import Booking, Client, ClientStatus, TrackingLink
from app.schemas import TrackingLinkIn, TrackingLinkOut

router = APIRouter(prefix="/api/links", tags=["links"])

BOOKED = (ClientStatus.booked, ClientStatus.repeat)


async def _performance(session) -> dict[str, tuple[int, int]]:
    """label -> (leads, bookings)"""
    rows = (
        await session.execute(
            select(
                Client.source,
                func.count(func.distinct(Client.id)),
                func.count(Booking.id),
            )
            .outerjoin(Booking, Booking.client_id == Client.id)
            .group_by(Client.source)
        )
    ).all()
    return {r[0]: (r[1], r[2]) for r in rows if r[0]}


@router.get("", response_model=list[TrackingLinkOut])
async def list_links(session: SessionDep, admin: AdminDep) -> list[TrackingLinkOut]:
    links = await session.scalars(select(TrackingLink).order_by(TrackingLink.created_at.desc()))
    perf = await _performance(session)
    out = []
    for link in links.all():
        leads, bookings = perf.get(link.label, (0, 0))
        out.append(
            TrackingLinkOut.model_validate(link).model_copy(
                update={
                    "url": settings.start_link(link.label),
                    "leads": leads,
                    "bookings": bookings,
                }
            )
        )
    return out


@router.post("", response_model=TrackingLinkOut, status_code=status.HTTP_201_CREATED)
async def create_link(
    payload: TrackingLinkIn, session: SessionDep, admin: AdminDep
) -> TrackingLinkOut:
    exists = await session.scalar(select(TrackingLink).where(TrackingLink.label == payload.label))
    if exists is not None:
        raise HTTPException(status_code=409, detail="That label already exists")
    link = TrackingLink(label=payload.label, note=payload.note)
    session.add(link)
    await session.commit()
    return TrackingLinkOut.model_validate(link).model_copy(
        update={"url": settings.start_link(link.label), "leads": 0, "bookings": 0}
    )


@router.delete("/{link_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_link(link_id: int, session: SessionDep, admin: AdminDep) -> None:
    """Removes the saved link only — client attribution already recorded is untouched."""
    link = await session.get(TrackingLink, link_id)
    if link is None:
        raise HTTPException(status_code=404, detail="Link not found")
    await session.delete(link)
    await session.commit()


@router.get("/performance")
async def source_performance(session: SessionDep, admin: AdminDep) -> list[dict]:
    """Every source that has produced a lead, ranked — including untracked/organic ones."""
    booked_flag = case((Client.status.in_(BOOKED), 1), else_=0)
    # One expression object, reused below. Calling coalesce() a second time
    # emits a separate bind param and Postgres then rejects the GROUP BY.
    source = func.coalesce(Client.source, "unknown")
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
    return [
        {
            "source": r.source,
            "leads": r.leads,
            "bookings": r.bookings,
            "conversion": round(r.booked_clients / r.leads * 100, 1) if r.leads else 0.0,
            "revenue": float(r.revenue),
            "url": settings.start_link(r.source),
        }
        for r in rows
    ]

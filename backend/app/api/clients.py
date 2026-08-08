"""CRM: searchable client list, detail view, notes and manual status changes."""
from datetime import date, datetime, time, timezone

from fastapi import APIRouter, HTTPException, Query
from sqlalchemy import func, or_, select

from app.deps import AdminDep, SessionDep
from app.models import Booking, Client, ClientStatus, Interaction, InteractionType, Tour
from app.schemas import (
    ClientBookingOut,
    ClientDetailOut,
    ClientOut,
    ClientUpdate,
    InteractionOut,
    NoteIn,
)
from app.services import clients as client_service

router = APIRouter(prefix="/api/clients", tags=["clients"])


@router.get("", response_model=list[ClientOut])
async def list_clients(
    session: SessionDep,
    admin: AdminDep,
    q: str | None = None,
    status: ClientStatus | None = None,
    source: str | None = None,
    date_from: date | None = None,
    date_to: date | None = None,
    limit: int = Query(100, le=500),
    offset: int = 0,
) -> list[ClientOut]:
    counts = (
        select(Booking.client_id, func.count(Booking.id).label("n"))
        .group_by(Booking.client_id)
        .subquery()
    )
    stmt = select(Client, func.coalesce(counts.c.n, 0)).outerjoin(
        counts, counts.c.client_id == Client.id
    )

    if q:
        like = f"%{q.strip()}%"
        stmt = stmt.where(
            or_(Client.full_name.ilike(like), Client.phone.ilike(like), Client.username.ilike(like))
        )
    if status is not None:
        stmt = stmt.where(Client.status == status)
    if source:
        stmt = stmt.where(Client.source == source)
    if date_from:
        stmt = stmt.where(
            Client.first_contact_at >= datetime.combine(date_from, time.min, tzinfo=timezone.utc)
        )
    if date_to:
        stmt = stmt.where(
            Client.first_contact_at <= datetime.combine(date_to, time.max, tzinfo=timezone.utc)
        )

    rows = (
        await session.execute(
            stmt.order_by(Client.last_activity_at.desc()).limit(limit).offset(offset)
        )
    ).all()
    return [
        ClientOut.model_validate(c).model_copy(update={"bookings_count": int(n)})
        for c, n in rows
    ]


@router.get("/sources", response_model=list[str])
async def list_sources(session: SessionDep, admin: AdminDep) -> list[str]:
    rows = await session.scalars(
        select(Client.source).where(Client.source.isnot(None)).distinct().order_by(Client.source)
    )
    return list(rows.all())


@router.get("/{client_id}", response_model=ClientDetailOut)
async def client_detail(client_id: int, session: SessionDep, admin: AdminDep) -> ClientDetailOut:
    client = await session.get(Client, client_id)
    if client is None:
        raise HTTPException(status_code=404, detail="Client not found")

    booking_rows = (
        await session.execute(
            select(Booking, Tour)
            .join(Tour, Tour.id == Booking.tour_id)
            .where(Booking.client_id == client_id)
            .order_by(Tour.start_date.desc())
        )
    ).all()
    interactions = (
        await session.scalars(
            select(Interaction)
            .where(Interaction.client_id == client_id)
            .order_by(Interaction.created_at.desc())
            .limit(200)
        )
    ).all()

    return ClientDetailOut(
        client=ClientOut.model_validate(client).model_copy(
            update={"bookings_count": len(booking_rows)}
        ),
        bookings=[
            ClientBookingOut(
                booking_id=b.id,
                tour_id=t.id,
                tour_name=t.name,
                start_date=t.start_date,
                payment_status=b.payment_status,
                amount_paid=b.amount_paid,
                registered_at=b.registered_at,
            )
            for b, t in booking_rows
        ],
        interactions=[InteractionOut.model_validate(i) for i in interactions],
    )


@router.patch("/{client_id}", response_model=ClientOut)
async def update_client(
    client_id: int, payload: ClientUpdate, session: SessionDep, admin: AdminDep
) -> ClientOut:
    client = await session.get(Client, client_id)
    if client is None:
        raise HTTPException(status_code=404, detail="Client not found")

    data = payload.model_dump(exclude_unset=True)
    if data.get("status") is not None:
        await client_service.set_status(session, client, data["status"], "changed by admin")
    for field in ("notes", "full_name", "phone", "language"):
        if field in data and data[field] is not None:
            setattr(client, field, data[field])
    await session.commit()

    count = await session.scalar(
        select(func.count(Booking.id)).where(Booking.client_id == client_id)
    )
    return ClientOut.model_validate(client).model_copy(
        update={"bookings_count": int(count or 0)}
    )


@router.post("/{client_id}/notes", response_model=InteractionOut)
async def add_note(
    client_id: int, payload: NoteIn, session: SessionDep, admin: AdminDep
) -> InteractionOut:
    client = await session.get(Client, client_id)
    if client is None:
        raise HTTPException(status_code=404, detail="Client not found")
    interaction = await client_service.log(
        session, client_id, InteractionType.admin_note, payload.content
    )
    await session.commit()
    return InteractionOut.model_validate(interaction)

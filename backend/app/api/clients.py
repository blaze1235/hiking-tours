"""CRM: searchable client list, detail view, notes and manual status changes."""
from datetime import date, datetime, time, timezone
from decimal import Decimal

from fastapi import APIRouter, HTTPException, Query, status
from sqlalchemy import func, or_, select

from app.deps import AdminDep, OwnerDep, SessionDep
from app.models import (
    Booking,
    Client,
    ClientStatus,
    Interaction,
    InteractionType,
    PaymentReceipt,
    ReferralReward,
    RewardStatus,
    Tour,
    TourStatus,
)
from app.schemas import (
    ClientBookingOut,
    ClientDetailOut,
    ClientOut,
    ClientReferralInfo,
    ClientStats,
    ClientUpdate,
    InteractionOut,
    InvitedClient,
    NoteIn,
    ReferralRewardOut,
)
from app.services import clients as client_service
from app.services import finance
from app.services import referrals as referral_service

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
    blocked: bool | None = None,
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
    if blocked is not None:
        stmt = stmt.where(Client.bot_blocked.is_(blocked))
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

    bookings = [
        ClientBookingOut(
            booking_id=b.id,
            tour_id=t.id,
            tour_name=t.name,
            start_date=t.start_date,
            payment_status=b.payment_status,
            amount_paid=b.amount_paid,
            registered_at=b.registered_at,
            price=t.price,
            discount_percent=b.discount_percent,
            price_due=b.price_due,
            balance_due=b.balance_due,
            tour_status=t.status,
        )
        for b, t in booking_rows
    ]

    # --- money -------------------------------------------------------------
    ltv = await finance.client_ltv(session, client_id)
    completed = sum(1 for b, t in booking_rows if t.status is TourStatus.completed)
    owed = sum(
        max(Decimal(0), b.price_due - b.amount_paid)
        for b, t in booking_rows
        if t.status is not TourStatus.cancelled
    )
    stats = ClientStats(
        ltv=finance.money(ltv),
        bookings=len(bookings),
        tours_completed=completed,
        outstanding=finance.money(owed),
        first_booking_at=min((b.registered_at for b, _ in booking_rows), default=None),
        last_booking_at=max((b.registered_at for b, _ in booking_rows), default=None),
        avg_order=finance.money(ltv / completed) if completed else finance.money(0),
    )

    # --- referrals ---------------------------------------------------------
    inviter = (
        await session.get(Client, client.referred_by_id) if client.referred_by_id else None
    )
    invited_rows = (
        await session.execute(
            select(Client, func.count(Booking.id))
            .outerjoin(Booking, Booking.client_id == Client.id)
            .where(Client.referred_by_id == client_id)
            .group_by(Client.id)
            .order_by(Client.first_contact_at.desc())
        )
    ).all()
    travelled_ids = set(
        (
            await session.scalars(
                select(ReferralReward.invitee_id).where(
                    ReferralReward.referrer_id == client_id,
                    ReferralReward.status.in_([RewardStatus.earned, RewardStatus.used]),
                )
            )
        ).all()
    )

    reward_rows = (
        await session.execute(
            select(ReferralReward, Client.full_name, Tour.name)
            .join(Client, Client.id == ReferralReward.invitee_id)
            .outerjoin(Booking, Booking.id == ReferralReward.invitee_booking_id)
            .outerjoin(Tour, Tour.id == Booking.tour_id)
            .where(ReferralReward.referrer_id == client_id)
            .order_by(ReferralReward.created_at.desc())
        )
    ).all()

    referral = ClientReferralInfo(
        code=client.referral_code,
        link=referral_service.link_for(client.referral_code) if client.referral_code else None,
        invited_by_id=inviter.id if inviter else None,
        invited_by_name=inviter.full_name if inviter else None,
        invited=[
            InvitedClient(
                id=person.id,
                name=person.full_name,
                status=person.status,
                joined_at=person.first_contact_at,
                bookings=int(count),
                travelled=person.id in travelled_ids,
            )
            for person, count in invited_rows
        ],
        available_percent=await referral_service.available_percent(session, client_id),
        rewards=[
            ReferralRewardOut(
                id=r.id,
                referrer_id=r.referrer_id,
                referrer_name=client.full_name,
                invitee_id=r.invitee_id,
                invitee_name=invitee_name,
                tour_name=tour_name,
                percent=r.percent,
                status=r.status,
                earned_at=r.earned_at,
                created_at=r.created_at,
            )
            for r, invitee_name, tour_name in reward_rows
        ],
    )

    # --- receipts ----------------------------------------------------------
    from app.api.receipts import _base_query, _out as receipt_out

    receipt_rows = (
        await session.execute(
            _base_query()
            .where(PaymentReceipt.client_id == client_id)
            .order_by(PaymentReceipt.created_at.desc())
        )
    ).all()

    return ClientDetailOut(
        client=ClientOut.model_validate(client).model_copy(
            update={"bookings_count": len(bookings)}
        ),
        bookings=bookings,
        interactions=[InteractionOut.model_validate(i) for i in interactions],
        stats=stats,
        referral=referral,
        receipts=[receipt_out(r, c, t, b) for r, c, t, b in receipt_rows],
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


@router.delete("/{client_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_client(client_id: int, session: SessionDep, owner: OwnerDep) -> None:
    """Erase a client and everything attached to them. Owner-only: their
    bookings, receipts and interaction history go too."""
    client = await session.get(Client, client_id)
    if client is None:
        raise HTTPException(status_code=404, detail="Client not found")
    await session.delete(client)
    await session.commit()

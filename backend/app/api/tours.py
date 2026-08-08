"""Tour CRUD, roster management, announcements and AI campaign kits."""
import json

from fastapi import APIRouter, HTTPException, Query, status
from sqlalchemy import select

from app.bot import broadcast as broadcast_service
from app.bot import texts
from app.bot.i18n import DEFAULT, LANGS
from app.deps import AdminDep, SessionDep
from app.models import (
    Booking,
    BroadcastSegment,
    CampaignKit,
    Client,
    InteractionType,
    Language,
    Tour,
    TourStatus,
)
from app.schemas import (
    BookingUpdate,
    BroadcastIn,
    BroadcastPreviewOut,
    BroadcastResultOut,
    CampaignKitOut,
    RosterEntry,
    TourIn,
    TourOut,
    TourUpdate,
)
from app.services import ai_campaign
from app.services import clients as client_service
from app.services import tours as tour_service

router = APIRouter(prefix="/api/tours", tags=["tours"])


def _out(row: dict) -> TourOut:
    return TourOut.model_validate(
        row["tour"], update={"booked": int(row["taken"]), "spots_left": int(row["spots_left"])}
    )


async def _load(session, tour_id: int) -> dict:
    row = await tour_service.get_tour(session, tour_id)
    if row is None:
        raise HTTPException(status_code=404, detail="Tour not found")
    return row


@router.get("", response_model=list[TourOut])
async def list_tours(
    session: SessionDep, admin: AdminDep, status_filter: TourStatus | None = Query(None, alias="status")
) -> list[TourOut]:
    return [_out(r) for r in await tour_service.list_tours(session, status_filter)]


@router.get("/{tour_id}", response_model=TourOut)
async def get_tour(tour_id: int, session: SessionDep, admin: AdminDep) -> TourOut:
    return _out(await _load(session, tour_id))


@router.post("", response_model=TourOut, status_code=status.HTTP_201_CREATED)
async def create_tour(payload: TourIn, session: SessionDep, admin: AdminDep) -> TourOut:
    tour = Tour(**payload.model_dump())
    session.add(tour)
    await session.commit()
    return _out(await _load(session, tour.id))


@router.patch("/{tour_id}", response_model=TourOut)
async def update_tour(
    tour_id: int, payload: TourUpdate, session: SessionDep, admin: AdminDep
) -> TourOut:
    tour: Tour = (await _load(session, tour_id))["tour"]
    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(tour, field, value)
    await session.commit()
    return _out(await _load(session, tour_id))


@router.post("/{tour_id}/cancel", response_model=TourOut)
async def cancel_tour(tour_id: int, session: SessionDep, admin: AdminDep) -> TourOut:
    tour: Tour = (await _load(session, tour_id))["tour"]
    tour.status = TourStatus.cancelled
    await session.commit()
    return _out(await _load(session, tour_id))


# --- roster ----------------------------------------------------------------
@router.get("/{tour_id}/roster", response_model=list[RosterEntry])
async def roster(tour_id: int, session: SessionDep, admin: AdminDep) -> list[RosterEntry]:
    await _load(session, tour_id)
    rows = (
        await session.execute(
            select(Booking, Client)
            .join(Client, Client.id == Booking.client_id)
            .where(Booking.tour_id == tour_id)
            .order_by(Booking.registered_at)
        )
    ).all()
    return [
        RosterEntry(
            booking_id=b.id,
            client_id=c.id,
            full_name=c.full_name,
            phone=c.phone,
            username=c.username,
            payment_status=b.payment_status,
            amount_paid=b.amount_paid,
            registered_at=b.registered_at,
        )
        for b, c in rows
    ]


@router.patch("/{tour_id}/roster/{booking_id}", response_model=RosterEntry)
async def update_booking(
    tour_id: int,
    booking_id: int,
    payload: BookingUpdate,
    session: SessionDep,
    admin: AdminDep,
) -> RosterEntry:
    booking = await session.scalar(
        select(Booking).where(Booking.id == booking_id, Booking.tour_id == tour_id)
    )
    if booking is None:
        raise HTTPException(status_code=404, detail="Booking not found")

    data = payload.model_dump(exclude_unset=True)
    if "payment_status" in data and data["payment_status"] is not None:
        booking.payment_status = data["payment_status"]
    if "amount_paid" in data and data["amount_paid"] is not None:
        booking.amount_paid = data["amount_paid"]

    await client_service.log(
        session,
        booking.client_id,
        InteractionType.admin_note,
        f"Payment updated → {booking.payment_status.value} ({booking.amount_paid})",
    )
    await session.commit()

    client = await session.get(Client, booking.client_id)
    return RosterEntry(
        booking_id=booking.id,
        client_id=client.id,
        full_name=client.full_name,
        phone=client.phone,
        username=client.username,
        payment_status=booking.payment_status,
        amount_paid=booking.amount_paid,
        registered_at=booking.registered_at,
    )


@router.delete("/{tour_id}/roster/{booking_id}", status_code=status.HTTP_204_NO_CONTENT)
async def remove_from_roster(
    tour_id: int, booking_id: int, session: SessionDep, admin: AdminDep
) -> None:
    booking = await session.scalar(
        select(Booking).where(Booking.id == booking_id, Booking.tour_id == tour_id)
    )
    if booking is None:
        raise HTTPException(status_code=404, detail="Booking not found")
    await client_service.log(
        session,
        booking.client_id,
        InteractionType.admin_note,
        f"Removed from tour #{tour_id} by admin",
    )
    await session.delete(booking)
    await session.flush()
    await tour_service.sync_full_status(session, tour_id)
    await session.commit()


# --- announce --------------------------------------------------------------
def _localised(row: dict) -> dict[Language, str]:
    """The announcement rendered once per language — each client gets their own."""
    return {
        lang: texts.announcement(row["tour"], int(row["spots_left"]), lang) for lang in LANGS
    }


@router.post("/{tour_id}/announce/preview", response_model=BroadcastPreviewOut)
async def announce_preview(
    tour_id: int, payload: BroadcastIn, session: SessionDep, admin: AdminDep
) -> BroadcastPreviewOut:
    row = await _load(session, tour_id)
    recipients = await broadcast_service.resolve_segment(session, payload.segment, tour_id)
    override = payload.message.strip() if payload.message and payload.message.strip() else None
    variants = _localised(row)
    return BroadcastPreviewOut(
        segment=payload.segment,
        recipients=len(recipients),
        message=override or variants[DEFAULT],
        # None when the admin overrode the copy — one text goes to everyone then.
        variants=None if override else {lang.value: text for lang, text in variants.items()},
    )


@router.post("/{tour_id}/announce", response_model=BroadcastResultOut)
async def announce(
    tour_id: int, payload: BroadcastIn, session: SessionDep, admin: AdminDep
) -> BroadcastResultOut:
    """Only ever reached from an explicit admin confirm click in the dashboard."""
    row = await _load(session, tour_id)
    override = payload.message.strip() if payload.message and payload.message.strip() else None
    variants = _localised(row)
    record = await broadcast_service.send(
        session,
        payload.segment,
        override or variants[DEFAULT],
        tour_id=tour_id if payload.segment is BroadcastSegment.tour_attendees else None,
        register_button_tour_id=tour_id,
        per_language=None if override else variants,
    )
    await session.commit()
    return BroadcastResultOut(
        broadcast_id=record.id,
        recipients=record.recipients,
        delivered=record.delivered,
        failed=record.failed,
    )


# --- AI campaign kits ------------------------------------------------------
def _kit_out(kit: CampaignKit) -> CampaignKitOut:
    return CampaignKitOut(
        id=kit.id,
        tour_id=kit.tour_id,
        model=kit.model,
        created_at=kit.created_at,
        kit=json.loads(kit.content),
    )


@router.get("/{tour_id}/campaigns", response_model=list[CampaignKitOut])
async def list_campaigns(tour_id: int, session: SessionDep, admin: AdminDep) -> list[CampaignKitOut]:
    kits = (
        await session.scalars(
            select(CampaignKit)
            .where(CampaignKit.tour_id == tour_id)
            .order_by(CampaignKit.created_at.desc())
        )
    ).all()
    return [_kit_out(k) for k in kits]


@router.post("/{tour_id}/campaigns", response_model=CampaignKitOut)
async def generate_campaign(tour_id: int, session: SessionDep, admin: AdminDep) -> CampaignKitOut:
    row = await _load(session, tour_id)
    try:
        kit = await ai_campaign.generate(session, row["tour"], int(row["spots_left"]))
    except ai_campaign.CampaignError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc
    await session.commit()
    return _kit_out(kit)

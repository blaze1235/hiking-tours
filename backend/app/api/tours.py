"""Tour CRUD, roster management and announcements."""
from fastapi import APIRouter, File, HTTPException, Query, Response, UploadFile, status
from sqlalchemy import func, select

from app.bot import broadcast as broadcast_service
from app.bot import texts
from app.bot.i18n import DEFAULT, LANGS
from app.deps import AdminDep, OwnerDep, SessionDep
from app.models import (
    Booking,
    BroadcastSegment,
    Client,
    InteractionType,
    Language,
    Destination,
    MeetingPoint,
    Tour,
    TourImage,
    TourStatus,
)
from app.schemas import (
    BookingUpdate,
    BroadcastIn,
    BroadcastPreviewOut,
    BroadcastResultOut,
    RosterEntry,
    TourIn,
    TourImageOut,
    TourOut,
    TourUpdate,
)
from app.config import settings
from app.services import clients as client_service
from app.services import finance
from app.services import referrals as referral_service
from app.services import settings_store
from app.services import tours as tour_service

router = APIRouter(prefix="/api/tours", tags=["tours"])


def _out(row: dict) -> TourOut:
    tour: Tour = row["tour"]
    # model_validate has no `update=`; that is model_copy. Build then copy.
    return TourOut.model_validate(tour).model_copy(
        update={
            "booked": int(row["taken"]),
            "spots_left": int(row["spots_left"]),
            "resolved_meeting_point": tour.resolved_meeting_point,
            "destination_name": tour.destination.name if tour.destination else None,
            # What clients actually read, and whether it came from the
            # destination — the admin needs to see both to edit confidently.
            "resolved_route_description": tour.localised_route(DEFAULT),
            "resolved_what_to_bring": tour.localised_what_to_bring(DEFAULT),
            "route_inherited": not tour.route_description and tour.destination is not None,
            "bring_inherited": not tour.what_to_bring and tour.destination is not None,
        }
    )


async def _check_destination(session, destination_id: int | None) -> None:
    if destination_id is None:
        return
    if await session.get(Destination, destination_id) is None:
        raise HTTPException(status_code=422, detail="That destination does not exist")


async def _check_meeting_point(session, meeting_point_id: int | None) -> None:
    """A dangling FK would 500 on the next read, so reject it at the door."""
    if meeting_point_id is None:
        return
    if await session.get(MeetingPoint, meeting_point_id) is None:
        raise HTTPException(status_code=422, detail="That meeting point does not exist")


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
    await _check_meeting_point(session, payload.meeting_point_id)
    await _check_destination(session, payload.destination_id)
    tour = Tour(**payload.model_dump())
    session.add(tour)
    await session.commit()
    return _out(await _load(session, tour.id))


@router.patch("/{tour_id}", response_model=TourOut)
async def update_tour(
    tour_id: int, payload: TourUpdate, session: SessionDep, admin: AdminDep
) -> TourOut:
    data = payload.model_dump(exclude_unset=True)
    if "meeting_point_id" in data:
        await _check_meeting_point(session, data["meeting_point_id"])
    if "destination_id" in data:
        await _check_destination(session, data["destination_id"])
    tour: Tour = (await _load(session, tour_id))["tour"]
    was_completed = tour.status is TourStatus.completed
    for field, value in data.items():
        setattr(tour, field, value)

    # Marking a tour completed is what turns pending referrals into real
    # discounts: the invited friend has now actually travelled.
    if tour.status is TourStatus.completed and not was_completed:
        await session.flush()
        await referral_service.settle_tour(session, tour_id)

    # Changing capacity has to move the tour between open and full, or raising
    # the limit on a sold-out trek would leave it closed to bookings.
    if "capacity" in data and tour.status in (TourStatus.open, TourStatus.full):
        await session.flush()
        await tour_service.sync_full_status(session, tour_id)

    await session.commit()
    return _out(await _load(session, tour_id))


@router.post("/{tour_id}/complete", response_model=TourOut)
async def complete_tour(tour_id: int, session: SessionDep, admin: AdminDep) -> TourOut:
    """Close a tour that has happened. This is also what settles referral
    rewards, which is why it deserves a one-click button rather than a status
    dropdown buried in the edit form."""
    tour: Tour = (await _load(session, tour_id))["tour"]
    if tour.status is TourStatus.cancelled:
        raise HTTPException(status_code=409, detail="A cancelled tour cannot be completed")
    if tour.status is TourStatus.completed:
        raise HTTPException(status_code=409, detail="That tour is already completed")

    tour.status = TourStatus.completed
    await session.flush()
    await referral_service.settle_tour(session, tour_id)
    await session.commit()
    return _out(await _load(session, tour_id))


@router.post("/{tour_id}/cancel", response_model=TourOut)
async def cancel_tour(tour_id: int, session: SessionDep, admin: AdminDep) -> TourOut:
    tour: Tour = (await _load(session, tour_id))["tour"]
    tour.status = TourStatus.cancelled
    await session.flush()

    # A trek that never happened earns nobody a referral discount.
    bookings = await session.scalars(select(Booking.id).where(Booking.tour_id == tour_id))
    for booking_id in bookings.all():
        await referral_service.void_for_booking(session, booking_id)

    await session.commit()
    return _out(await _load(session, tour_id))


@router.delete("/{tour_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_tour(tour_id: int, session: SessionDep, owner: OwnerDep) -> None:
    """Erase a tour completely — bookings, photos and ledger rows with it.

    Cancelling is almost always the right move; this exists for clearing test
    data, which is why it is owner-only.
    """
    tour = await session.get(Tour, tour_id)
    if tour is None:
        raise HTTPException(status_code=404, detail="Tour not found")
    await session.delete(tour)
    await session.commit()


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
    split = await settings_store.deposit_percent(session)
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
            price_due=b.price_due,
            deposit_due=b.deposit_due(split),
            balance_due=b.balance_due,
            discount_percent=b.discount_percent,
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
    # Cash taken on the day is recorded here, not as a receipt, so the ledger
    # has to follow or the P&L under-reports.
    tour_row = await session.get(Tour, booking.tour_id)
    person = await session.get(Client, booking.client_id)
    await finance.sync_manual_payment(
        session,
        booking=booking,
        tour=tour_row,
        client=person,
        total_paid=booking.amount_paid,
        created_by=admin.email,
    )
    await session.commit()

    client = await session.get(Client, booking.client_id)
    split = await settings_store.deposit_percent(session)
    return RosterEntry(
        booking_id=booking.id,
        client_id=client.id,
        full_name=client.full_name,
        phone=client.phone,
        username=client.username,
        payment_status=booking.payment_status,
        amount_paid=booking.amount_paid,
        registered_at=booking.registered_at,
        price_due=booking.price_due,
        deposit_due=booking.deposit_due(split),
        balance_due=booking.balance_due,
        discount_percent=booking.discount_percent,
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
    # Their referrer does not earn a discount for a booking that is gone.
    await referral_service.void_for_booking(session, booking.id)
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
    written = {Language(code): text for code, text in payload.per_language().items()}
    variants = written or _localised(row)
    return BroadcastPreviewOut(
        segment=payload.segment,
        recipients=len(recipients),
        message=broadcast_service.pick(variants, "", DEFAULT),
        variants={
            lang.value: broadcast_service.pick(variants, "", lang) for lang in LANGS
        },
        by_language=await broadcast_service.language_breakdown(
            session, payload.segment, tour_id
        ),
        blocked=sum(1 for person in recipients if person.bot_blocked),
    )


@router.post("/{tour_id}/announce", response_model=BroadcastResultOut)
async def announce(
    tour_id: int, payload: BroadcastIn, session: SessionDep, admin: AdminDep
) -> BroadcastResultOut:
    """Only ever reached from an explicit admin confirm click in the dashboard."""
    row = await _load(session, tour_id)
    written = {Language(code): text for code, text in payload.per_language().items()}
    variants = written or _localised(row)
    record = await broadcast_service.send(
        session,
        payload.segment,
        broadcast_service.pick(variants, "", DEFAULT),
        tour_id=tour_id if payload.segment is BroadcastSegment.tour_attendees else None,
        register_button_tour_id=tour_id,
        per_language=variants,
    )
    await session.commit()
    return BroadcastResultOut(
        broadcast_id=record.id,
        recipients=record.recipients,
        delivered=record.delivered,
        failed=record.failed,
        blocked=record.blocked,
    )


# --- photos ----------------------------------------------------------------
ALLOWED_IMAGE_TYPES = {"image/jpeg", "image/png", "image/webp"}


def _image_out(image: TourImage) -> TourImageOut:
    return TourImageOut.model_validate(image).model_copy(
        update={"url": f"/api/tours/{image.tour_id}/images/{image.id}"}
    )


@router.get("/{tour_id}/images", response_model=list[TourImageOut])
async def list_images(tour_id: int, session: SessionDep, admin: AdminDep) -> list[TourImageOut]:
    images = await session.scalars(
        select(TourImage)
        .where(TourImage.tour_id == tour_id)
        .order_by(TourImage.sort_order, TourImage.id)
    )
    return [_image_out(image) for image in images.all()]


@router.get("/{tour_id}/images/{image_id}")
async def get_image(
    tour_id: int, image_id: int, session: SessionDep, admin: AdminDep
) -> Response:
    image = await session.get(TourImage, image_id)
    if image is None or image.tour_id != tour_id:
        raise HTTPException(status_code=404, detail="Image not found")
    return Response(
        content=image.data,
        media_type=image.content_type,
        headers={"Cache-Control": "private, max-age=86400"},
    )


@router.post("/{tour_id}/images", response_model=TourImageOut, status_code=status.HTTP_201_CREATED)
async def upload_image(
    tour_id: int, session: SessionDep, admin: AdminDep, file: UploadFile = File(...)
) -> TourImageOut:
    await _load(session, tour_id)

    if file.content_type not in ALLOWED_IMAGE_TYPES:
        raise HTTPException(
            status_code=422,
            detail=f"Use a JPEG, PNG or WebP image (got {file.content_type or 'unknown'})",
        )

    data = await file.read()
    if not data:
        raise HTTPException(status_code=422, detail="That file is empty")
    if len(data) > settings.MAX_IMAGE_BYTES:
        limit_mb = settings.MAX_IMAGE_BYTES / 1024 / 1024
        raise HTTPException(status_code=413, detail=f"Images must be under {limit_mb:.0f} MB")

    count = await session.scalar(
        select(func.count(TourImage.id)).where(TourImage.tour_id == tour_id)
    )
    if (count or 0) >= settings.MAX_IMAGES_PER_TOUR:
        raise HTTPException(
            status_code=409,
            detail=f"A tour can hold {settings.MAX_IMAGES_PER_TOUR} photos. Delete one first.",
        )

    highest = await session.scalar(
        select(func.max(TourImage.sort_order)).where(TourImage.tour_id == tour_id)
    )
    image = TourImage(
        tour_id=tour_id,
        data=data,
        content_type=file.content_type,
        filename=(file.filename or "photo")[:255],
        byte_size=len(data),
        sort_order=(highest or 0) + 1,
    )
    session.add(image)
    await session.commit()
    return _image_out(image)


@router.delete("/{tour_id}/images/{image_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_image(
    tour_id: int, image_id: int, session: SessionDep, admin: AdminDep
) -> None:
    image = await session.get(TourImage, image_id)
    if image is None or image.tour_id != tour_id:
        raise HTTPException(status_code=404, detail="Image not found")
    await session.delete(image)
    await session.commit()

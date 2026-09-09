"""Standalone broadcasts — announce a tour, chase unpaid spots, fill an open trek."""
from fastapi import APIRouter, HTTPException
from sqlalchemy import select

from app.bot import broadcast as broadcast_service
from app.deps import AdminDep, SessionDep
from app.bot.i18n import DEFAULT, LANGS
from app.models import Broadcast, BroadcastSegment, Language
from app.schemas import BroadcastIn, BroadcastOut, BroadcastPreviewOut, BroadcastResultOut

router = APIRouter(prefix="/api/broadcasts", tags=["broadcasts"])


def _require_message(payload: BroadcastIn) -> dict[Language, str]:
    """At least one language must be written; the rest fall back to it."""
    written = payload.per_language()
    if not written:
        raise HTTPException(
            status_code=422, detail="Write the message in at least one language"
        )
    return {Language(code): text for code, text in written.items()}


@router.get("", response_model=list[BroadcastOut])
async def list_broadcasts(session: SessionDep, admin: AdminDep) -> list[BroadcastOut]:
    rows = await session.scalars(select(Broadcast).order_by(Broadcast.created_at.desc()).limit(100))
    return [BroadcastOut.model_validate(r) for r in rows.all()]


@router.post("/preview", response_model=BroadcastPreviewOut)
async def preview(
    payload: BroadcastIn, session: SessionDep, admin: AdminDep
) -> BroadcastPreviewOut:
    written = _require_message(payload)
    if payload.segment is BroadcastSegment.tour_attendees and payload.tour_id is None:
        raise HTTPException(status_code=422, detail="tour_id is required for this segment")

    recipients = await broadcast_service.resolve_segment(
        session, payload.segment, payload.tour_id
    )
    # Show what each language will actually receive, fallbacks included.
    variants = {
        lang.value: broadcast_service.pick(written, written[DEFAULT] if DEFAULT in written else "", lang)
        for lang in LANGS
    }
    return BroadcastPreviewOut(
        segment=payload.segment,
        recipients=len(recipients),
        message=variants[DEFAULT.value],
        variants=variants,
        by_language=await broadcast_service.language_breakdown(
            session, payload.segment, payload.tour_id
        ),
        blocked=sum(1 for person in recipients if person.bot_blocked),
    )


@router.post("", response_model=BroadcastResultOut)
async def send(payload: BroadcastIn, session: SessionDep, admin: AdminDep) -> BroadcastResultOut:
    written = _require_message(payload)
    if payload.segment is BroadcastSegment.tour_attendees and payload.tour_id is None:
        raise HTTPException(status_code=422, detail="tour_id is required for this segment")

    record = await broadcast_service.send(
        session,
        payload.segment,
        next(iter(written.values())),
        tour_id=payload.tour_id,
        register_button_tour_id=payload.tour_id if payload.include_register_button else None,
        per_language=written,
    )
    await session.commit()
    return BroadcastResultOut(
        broadcast_id=record.id,
        recipients=record.recipients,
        delivered=record.delivered,
        failed=record.failed,
        blocked=record.blocked,
    )

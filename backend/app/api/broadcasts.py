"""Standalone broadcasts — announce a tour, chase unpaid spots, fill an open trek."""
from fastapi import APIRouter, HTTPException
from sqlalchemy import select

from app.bot import broadcast as broadcast_service
from app.deps import AdminDep, SessionDep
from app.models import Broadcast, BroadcastSegment
from app.schemas import BroadcastIn, BroadcastOut, BroadcastPreviewOut, BroadcastResultOut

router = APIRouter(prefix="/api/broadcasts", tags=["broadcasts"])


def _require_message(payload: BroadcastIn) -> str:
    if not payload.message or not payload.message.strip():
        raise HTTPException(status_code=422, detail="Message is required")
    return payload.message.strip()


@router.get("", response_model=list[BroadcastOut])
async def list_broadcasts(session: SessionDep, admin: AdminDep) -> list[BroadcastOut]:
    rows = await session.scalars(select(Broadcast).order_by(Broadcast.created_at.desc()).limit(100))
    return [BroadcastOut.model_validate(r) for r in rows.all()]


@router.post("/preview", response_model=BroadcastPreviewOut)
async def preview(
    payload: BroadcastIn, session: SessionDep, admin: AdminDep
) -> BroadcastPreviewOut:
    message = _require_message(payload)
    if payload.segment is BroadcastSegment.tour_attendees and payload.tour_id is None:
        raise HTTPException(status_code=422, detail="tour_id is required for this segment")
    recipients = await broadcast_service.resolve_segment(
        session, payload.segment, payload.tour_id
    )
    return BroadcastPreviewOut(
        segment=payload.segment, recipients=len(recipients), message=message
    )


@router.post("", response_model=BroadcastResultOut)
async def send(payload: BroadcastIn, session: SessionDep, admin: AdminDep) -> BroadcastResultOut:
    message = _require_message(payload)
    if payload.segment is BroadcastSegment.tour_attendees and payload.tour_id is None:
        raise HTTPException(status_code=422, detail="tour_id is required for this segment")

    record = await broadcast_service.send(
        session,
        payload.segment,
        message,
        tour_id=payload.tour_id,
        register_button_tour_id=payload.tour_id if payload.include_register_button else None,
    )
    await session.commit()
    return BroadcastResultOut(
        broadcast_id=record.id,
        recipients=record.recipients,
        delivered=record.delivered,
        failed=record.failed,
    )

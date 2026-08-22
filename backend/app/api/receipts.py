"""Payment receipts in the dashboard — the same records the bot creates.

Approving here runs the identical service call the Telegram buttons run, so the
two surfaces cannot drift apart.
"""
import logging

from fastapi import APIRouter, HTTPException, Query, Response, status
from sqlalchemy import func, select

from app.deps import AdminDep, SessionDep
from app.models import Booking, Client, PaymentReceipt, ReceiptStatus, Tour
from app.schemas import ReceiptDecision, ReceiptOut
from app.services import receipts as receipt_service
from app.services import telegram_files

log = logging.getLogger(__name__)
router = APIRouter(prefix="/api/receipts", tags=["receipts"])


def _out(receipt: PaymentReceipt, client: Client, tour: Tour, booking: Booking) -> ReceiptOut:
    return ReceiptOut(
        id=receipt.id,
        booking_id=receipt.booking_id,
        client_id=receipt.client_id,
        client_name=client.full_name,
        client_phone=client.phone,
        tour_id=tour.id,
        tour_name=tour.name,
        tour_price=tour.price,
        currency=tour.currency,
        payment_status=booking.payment_status,
        amount_paid=booking.amount_paid,
        status=receipt.status,
        amount=receipt.amount,
        caption=receipt.caption,
        review_note=receipt.review_note,
        reviewed_by=receipt.reviewed_by,
        reviewed_at=receipt.reviewed_at,
        created_at=receipt.created_at,
        photo_url=f"/api/receipts/{receipt.id}/photo",
    )


def _base_query():
    return (
        select(PaymentReceipt, Client, Tour, Booking)
        .join(Client, Client.id == PaymentReceipt.client_id)
        .join(Booking, Booking.id == PaymentReceipt.booking_id)
        .join(Tour, Tour.id == Booking.tour_id)
    )


@router.get("", response_model=list[ReceiptOut])
async def list_receipts(
    session: SessionDep,
    admin: AdminDep,
    status_filter: ReceiptStatus | None = Query(None, alias="status"),
    tour_id: int | None = None,
    client_id: int | None = None,
) -> list[ReceiptOut]:
    stmt = _base_query()
    if status_filter is not None:
        stmt = stmt.where(PaymentReceipt.status == status_filter)
    if tour_id is not None:
        stmt = stmt.where(Booking.tour_id == tour_id)
    if client_id is not None:
        stmt = stmt.where(PaymentReceipt.client_id == client_id)
    rows = (await session.execute(stmt.order_by(PaymentReceipt.created_at.desc()))).all()
    return [_out(r, c, t, b) for r, c, t, b in rows]


@router.get("/pending/count")
async def pending_count(session: SessionDep, admin: AdminDep) -> dict:
    count = await session.scalar(
        select(func.count(PaymentReceipt.id)).where(
            PaymentReceipt.status == ReceiptStatus.pending
        )
    )
    return {"pending": int(count or 0)}


@router.get("/{receipt_id}/photo")
async def receipt_photo(receipt_id: int, session: SessionDep, admin: AdminDep) -> Response:
    """Stream the photo from Telegram. The bytes live there; we hold the handle."""
    receipt = await session.get(PaymentReceipt, receipt_id)
    if receipt is None:
        raise HTTPException(status_code=404, detail="Receipt not found")
    try:
        data, content_type = await telegram_files.download(receipt.telegram_file_id)
    except telegram_files.TelegramFileError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc
    return Response(
        content=data,
        media_type=content_type,
        headers={"Cache-Control": "private, max-age=3600"},
    )


@router.post("/{receipt_id}/decision", response_model=ReceiptOut)
async def decide(
    receipt_id: int, payload: ReceiptDecision, session: SessionDep, admin: AdminDep
) -> ReceiptOut:
    receipt = await session.get(PaymentReceipt, receipt_id)
    if receipt is None:
        raise HTTPException(status_code=404, detail="Receipt not found")
    if receipt.status is not ReceiptStatus.pending:
        raise HTTPException(
            status_code=409, detail=f"This receipt was already {receipt.status.value}"
        )

    booking, tour, client = await receipt_service.decide(
        session,
        receipt,
        status=payload.status,
        reviewed_by=admin.email,
        amount=payload.amount,
        note=payload.note,
    )
    text = receipt_service.client_message(booking, tour, client, payload.status)
    await session.commit()

    # Tell the client in Telegram, exactly as the in-bot flow does.
    from app.bot.bot import bot

    try:
        await bot.send_message(client.telegram_id, text)
    except Exception as exc:  # noqa: BLE001 - blocked bot must not fail the decision
        log.warning("Could not notify client %s: %s", client.telegram_id, exc)

    return _out(receipt, client, tour, booking)

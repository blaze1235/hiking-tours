"""Segment resolution and message fan-out through the bot."""
import asyncio
import logging

from aiogram.exceptions import TelegramRetryAfter
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.bot import keyboards as kb
from app.bot.bot import bot
from app.models import Booking, Broadcast, BroadcastSegment, Client, ClientStatus, InteractionType
from app.services import clients as client_service

log = logging.getLogger(__name__)

# Telegram tolerates ~30 messages/second to distinct chats.
SEND_DELAY = 0.05


async def resolve_segment(
    session: AsyncSession, segment: BroadcastSegment, tour_id: int | None = None
) -> list[Client]:
    stmt = select(Client)
    if segment is BroadcastSegment.past_clients:
        stmt = stmt.where(Client.status.in_([ClientStatus.booked, ClientStatus.repeat]))
    elif segment is BroadcastSegment.never_booked:
        stmt = stmt.where(Client.status.in_([ClientStatus.new, ClientStatus.contacted]))
    elif segment is BroadcastSegment.tour_attendees:
        if tour_id is None:
            return []
        stmt = stmt.join(Booking, Booking.client_id == Client.id).where(Booking.tour_id == tour_id)
    else:  # all
        stmt = stmt.where(Client.status != ClientStatus.lost)
    return list((await session.scalars(stmt.order_by(Client.id))).all())


async def send(
    session: AsyncSession,
    segment: BroadcastSegment,
    message: str,
    *,
    tour_id: int | None = None,
    register_button_tour_id: int | None = None,
) -> Broadcast:
    """Fan out to a segment and record the result. Callers must have an admin's confirm."""
    recipients = await resolve_segment(session, segment, tour_id)
    markup = kb.register_cta(register_button_tour_id) if register_button_tour_id else None

    delivered = failed = 0
    for client in recipients:
        try:
            await bot.send_message(client.telegram_id, message, reply_markup=markup)
            delivered += 1
            await client_service.log(
                session, client.id, InteractionType.message, f"[broadcast] {message[:500]}"
            )
        except TelegramRetryAfter as exc:
            await asyncio.sleep(exc.retry_after)
            try:
                await bot.send_message(client.telegram_id, message, reply_markup=markup)
                delivered += 1
            except Exception:  # noqa: BLE001 - one bad chat must not stop the batch
                failed += 1
        except Exception as exc:  # noqa: BLE001 - blocked bot, deleted account, etc.
            failed += 1
            log.warning("Broadcast to %s failed: %s", client.telegram_id, exc)
        await asyncio.sleep(SEND_DELAY)

    record = Broadcast(
        segment=segment,
        tour_id=tour_id or register_button_tour_id,
        message=message,
        recipients=len(recipients),
        delivered=delivered,
        failed=failed,
    )
    session.add(record)
    await session.flush()
    return record

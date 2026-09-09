"""Segment resolution and message fan-out through the bot."""
import asyncio
import logging
from datetime import datetime, timezone

from aiogram.exceptions import TelegramForbiddenError, TelegramRetryAfter
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.bot import keyboards as kb
from app.bot.bot import bot
from app.bot.i18n import DEFAULT, LANGS
from app.models import (
    Booking,
    Broadcast,
    BroadcastSegment,
    Client,
    ClientStatus,
    InteractionType,
    Language,
)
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


async def language_breakdown(
    session: AsyncSession, segment: BroadcastSegment, tour_id: int | None = None
) -> dict[str, int]:
    """How many recipients read each language, so the composer can say which
    translations actually matter before anything is sent."""
    people = await resolve_segment(session, segment, tour_id)
    counts = {lang.value: 0 for lang in LANGS}
    for person in people:
        counts[person.language.value] = counts.get(person.language.value, 0) + 1
    return counts


def pick(per_language: dict[Language, str] | None, fallback: str, language: Language) -> str:
    """The client's own language, then English, then whatever was written."""
    if not per_language:
        return fallback
    return (
        per_language.get(language)
        or per_language.get(DEFAULT)
        or next((text for text in per_language.values() if text), fallback)
    )


async def mark_blocked(session: AsyncSession, client: Client) -> None:
    if client.bot_blocked:
        return
    client.bot_blocked = True
    client.bot_blocked_at = datetime.now(timezone.utc)
    await client_service.log(
        session, client.id, InteractionType.status_change, "Blocked the bot"
    )
    await session.flush()


async def clear_blocked(session: AsyncSession, client: Client) -> None:
    """They are talking to us again, so the block is gone."""
    if not client.bot_blocked:
        return
    client.bot_blocked = False
    client.bot_blocked_at = None
    await client_service.log(
        session, client.id, InteractionType.status_change, "Unblocked the bot"
    )
    await session.flush()


async def send(
    session: AsyncSession,
    segment: BroadcastSegment,
    message: str,
    *,
    tour_id: int | None = None,
    register_button_tour_id: int | None = None,
    per_language: dict[Language, str] | None = None,
) -> Broadcast:
    """Fan out to a segment and record the result. Callers must have an admin's
    confirm.

    `per_language` carries the copy for each language; each client gets theirs,
    falling back to English and then to anything that was written, so nobody
    ever receives an empty message.
    """
    recipients = await resolve_segment(session, segment, tour_id)

    delivered = failed = blocked = 0
    for client in recipients:
        text = pick(per_language, message, client.language)
        markup = (
            kb.register_cta(register_button_tour_id, client.language)
            if register_button_tour_id
            else None
        )
        try:
            await bot.send_message(client.telegram_id, text, reply_markup=markup)
            delivered += 1
            await client_service.log(
                session, client.id, InteractionType.message, f"[broadcast] {text[:500]}"
            )
            await clear_blocked(session, client)
        except TelegramForbiddenError:
            # The one failure worth recording against the client: they blocked
            # us, so every future broadcast will fail the same way.
            blocked += 1
            failed += 1
            await mark_blocked(session, client)
        except TelegramRetryAfter as exc:
            await asyncio.sleep(exc.retry_after)
            try:
                await bot.send_message(client.telegram_id, text, reply_markup=markup)
                delivered += 1
            except TelegramForbiddenError:
                blocked += 1
                failed += 1
                await mark_blocked(session, client)
            except Exception:  # noqa: BLE001 - one bad chat must not stop the batch
                failed += 1
        except Exception as exc:  # noqa: BLE001 - deleted account, chat not found, etc.
            failed += 1
            log.warning("Broadcast to %s failed: %s", client.telegram_id, exc)
        await asyncio.sleep(SEND_DELAY)

    record = Broadcast(
        segment=segment,
        tour_id=tour_id or register_button_tour_id,
        message=pick(per_language, message, DEFAULT),
        message_ru=(per_language or {}).get(Language.ru),
        message_uz=(per_language or {}).get(Language.uz),
        recipients=len(recipients),
        delivered=delivered,
        failed=failed,
        blocked=blocked,
    )
    session.add(record)
    await session.flush()
    return record

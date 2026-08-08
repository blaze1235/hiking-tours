"""Client-facing bot flow: onboarding, browsing treks, registering."""
import logging
import re
from datetime import datetime, timezone

from aiogram import F, Router
from aiogram.filters import Command, CommandObject, CommandStart
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import CallbackQuery, Message
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.bot import keyboards as kb
from app.bot import texts
from app.db import SessionLocal
from app.models import Booking, Client, ClientStatus, InteractionType, Tour, TourStatus
from app.services import clients as client_service
from app.services import tours as tour_service

log = logging.getLogger(__name__)
router = Router()

SOURCE_RE = re.compile(r"^[A-Za-z0-9_-]{1,120}$")


class Onboarding(StatesGroup):
    name = State()
    phone = State()


def clean_source(payload: str | None) -> str:
    """Deep-link params are attacker-controllable — keep them to a safe label shape."""
    if payload and SOURCE_RE.match(payload):
        return payload
    return "direct"


async def _show_tours(message: Message, session: AsyncSession) -> None:
    rows = await tour_service.list_bookable_tours(session)
    if not rows:
        await message.answer(texts.NO_TOURS)
        return
    await message.answer("Open treks — tap one for details:", reply_markup=kb.tour_list(rows))


# --- /start ----------------------------------------------------------------
@router.message(CommandStart())
async def cmd_start(message: Message, command: CommandObject, state: FSMContext) -> None:
    await state.clear()
    source = clean_source(command.args)

    async with SessionLocal() as session:
        client, created = await client_service.get_or_create(
            session,
            telegram_id=message.from_user.id,
            username=message.from_user.username,
            source=source,
        )
        await client_service.log(
            session,
            client.id,
            InteractionType.message,
            f"/start (source={source})" if created else f"/start returning (link={source})",
        )
        needs_onboarding = not (client.full_name and client.phone)
        await session.commit()

        if needs_onboarding:
            await state.set_state(Onboarding.name)
            await message.answer(texts.WELCOME, reply_markup=kb.remove())
            return

        await message.answer(f"Welcome back, {client.full_name}! 👋")
        await _show_tours(message, session)


@router.message(Onboarding.name, F.text)
async def onboarding_name(message: Message, state: FSMContext) -> None:
    full_name = message.text.strip()[:200]
    if len(full_name) < 2:
        await message.answer("That looks too short — what's your full name?")
        return

    async with SessionLocal() as session:
        client = await client_service.get_by_telegram_id(session, message.from_user.id)
        if client is None:
            await state.clear()
            await message.answer("Something went wrong — send /start to try again.")
            return
        client.full_name = full_name
        await session.commit()

    await state.set_state(Onboarding.phone)
    await message.answer(texts.ASK_PHONE.format(name=full_name), reply_markup=kb.share_phone())


@router.message(Onboarding.phone, F.contact)
async def onboarding_phone(message: Message, state: FSMContext) -> None:
    if message.contact.user_id != message.from_user.id:
        await message.answer("Please share your own number 🙂", reply_markup=kb.share_phone())
        return

    await state.clear()
    async with SessionLocal() as session:
        client = await client_service.get_by_telegram_id(session, message.from_user.id)
        if client is None:
            await message.answer("Something went wrong — send /start to try again.")
            return
        client.phone = message.contact.phone_number[:40]
        client.last_activity_at = datetime.now(timezone.utc)
        await client_service.log(
            session, client.id, InteractionType.message, "Completed onboarding (name + phone)"
        )
        await session.commit()

        await message.answer(
            texts.REGISTERED.format(name=client.full_name), reply_markup=kb.remove()
        )
        await _show_tours(message, session)


@router.message(Onboarding.phone)
async def onboarding_phone_retry(message: Message) -> None:
    await message.answer(texts.ASK_PHONE_AGAIN, reply_markup=kb.share_phone())


# --- browsing --------------------------------------------------------------
@router.message(Command("tours"))
async def cmd_tours(message: Message) -> None:
    async with SessionLocal() as session:
        await _show_tours(message, session)


@router.callback_query(F.data == f"{kb.BACK}:tours")
async def back_to_tours(callback: CallbackQuery) -> None:
    async with SessionLocal() as session:
        rows = await tour_service.list_bookable_tours(session)
    if not rows:
        await callback.message.edit_text(texts.NO_TOURS)
    else:
        await callback.message.edit_text(
            "Open treks — tap one for details:", reply_markup=kb.tour_list(rows)
        )
    await callback.answer()


@router.callback_query(F.data.startswith(f"{kb.TOUR}:"))
async def show_tour(callback: CallbackQuery) -> None:
    tour_id = int(callback.data.split(":")[1])
    async with SessionLocal() as session:
        row = await tour_service.get_tour(session, tour_id)
        if row is None or row["tour"].status == TourStatus.cancelled:
            await callback.answer(texts.TOUR_CANCELLED, show_alert=True)
            return
        tour, left = row["tour"], row["spots_left"]

        client = await client_service.get_by_telegram_id(session, callback.from_user.id)
        if client is not None:
            await client_service.log(
                session, client.id, InteractionType.message, f"Viewed tour #{tour.id} {tour.name}"
            )
            client.last_activity_at = datetime.now(timezone.utc)
            if client.status == ClientStatus.new:
                await client_service.set_status(
                    session, client, ClientStatus.contacted, "viewed a tour"
                )
            await session.commit()

    await callback.message.answer(
        texts.tour_card(tour, left),
        reply_markup=kb.tour_detail(tour.id) if left > 0 else None,
    )
    await callback.answer()


# --- registering -----------------------------------------------------------
@router.callback_query(F.data.startswith(f"{kb.REGISTER}:"))
async def register(callback: CallbackQuery, state: FSMContext) -> None:
    tour_id = int(callback.data.split(":")[1])

    async with SessionLocal() as session:
        client = await client_service.get_by_telegram_id(session, callback.from_user.id)
        if client is None or not (client.full_name and client.phone):
            await callback.answer()
            await state.set_state(Onboarding.name)
            await callback.message.answer(texts.WELCOME, reply_markup=kb.remove())
            return

        row = await tour_service.get_tour(session, tour_id)
        if row is None:
            await callback.answer(texts.TOUR_GONE, show_alert=True)
            return
        tour: Tour = row["tour"]

        if tour.status == TourStatus.cancelled:
            await callback.answer(texts.TOUR_CANCELLED, show_alert=True)
            return
        if tour.status != TourStatus.open:
            await callback.answer(texts.TOUR_GONE, show_alert=True)
            return

        existing = await session.scalar(
            select(Booking).where(Booking.client_id == client.id, Booking.tour_id == tour.id)
        )
        if existing is not None:
            await callback.answer(texts.ALREADY_REGISTERED, show_alert=True)
            return

        # Re-check capacity at the moment of writing — it may have filled mid-flow.
        if row["spots_left"] <= 0:
            await tour_service.sync_full_status(session, tour.id)
            await session.commit()
            await callback.answer(texts.TOUR_FULL, show_alert=True)
            return

        session.add(Booking(client_id=client.id, tour_id=tour.id))
        try:
            await session.flush()
        except IntegrityError:
            await session.rollback()
            await callback.answer(texts.ALREADY_REGISTERED, show_alert=True)
            return

        # Two clients can pass the check above concurrently; the loser is rolled back here.
        if await tour_service.is_overbooked(session, tour.id):
            await session.rollback()
            await callback.answer(texts.TOUR_FULL, show_alert=True)
            return

        await client_service.log(
            session,
            client.id,
            InteractionType.booking,
            f"Registered for #{tour.id} {tour.name} ({tour.start_date})",
        )
        new_status = (
            ClientStatus.repeat
            if client.status in (ClientStatus.booked, ClientStatus.repeat)
            else ClientStatus.booked
        )
        await client_service.set_status(session, client, new_status, "registered for a tour")
        await tour_service.sync_full_status(session, tour.id)
        await session.commit()

        confirmation = texts.booking_confirmation(tour)

    await callback.message.answer(confirmation)
    await callback.answer("Registered ✅")


# --- /mytours, /help -------------------------------------------------------
@router.message(Command("mytours"))
async def cmd_mytours(message: Message) -> None:
    async with SessionLocal() as session:
        client = await client_service.get_by_telegram_id(session, message.from_user.id)
        if client is None:
            await message.answer(texts.NO_BOOKINGS)
            return
        rows = (
            await session.execute(
                select(Booking, Tour)
                .join(Tour, Tour.id == Booking.tour_id)
                .where(Booking.client_id == client.id)
                .order_by(Tour.start_date)
            )
        ).all()

    if not rows:
        await message.answer(texts.NO_BOOKINGS)
        return

    blocks = []
    for booking, tour in rows:
        block = texts.my_booking_line(booking, tour)
        if tour.status == TourStatus.cancelled:
            block += "\n⚠️ This trek was cancelled."
        blocks.append(block)
    await message.answer("<b>Your treks</b>\n\n" + "\n\n".join(blocks))


@router.message(Command("help"))
async def cmd_help(message: Message) -> None:
    await message.answer(texts.HELP)


# --- catch-all: keep the CRM history complete ------------------------------
@router.message(F.text)
async def fallback(message: Message) -> None:
    async with SessionLocal() as session:
        client, _ = await client_service.get_or_create(
            session,
            telegram_id=message.from_user.id,
            username=message.from_user.username,
            source="direct",
        )
        await client_service.log(
            session, client.id, InteractionType.message, message.text[:2000]
        )
        await session.commit()
    await message.answer(
        "Got it — we'll get back to you shortly. 🙂\n\n"
        "In the meantime: /tours to browse open treks, /mytours for your registrations."
    )

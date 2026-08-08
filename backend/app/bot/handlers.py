"""Client-facing bot flow: language, onboarding, browsing treks, registering."""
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
from app.bot.i18n import DEFAULT, TELEGRAM_CODE_MAP, t
from app.db import SessionLocal
from app.models import (
    Booking,
    Client,
    ClientStatus,
    InteractionType,
    Language,
    Tour,
    TourStatus,
)
from app.services import clients as client_service
from app.services import tours as tour_service

log = logging.getLogger(__name__)
router = Router()

SOURCE_RE = re.compile(r"^[A-Za-z0-9_-]{1,120}$")


class Onboarding(StatesGroup):
    language = State()
    name = State()
    phone = State()


def clean_source(payload: str | None) -> str:
    """Deep-link params are attacker-controllable — keep them to a safe label shape."""
    if payload and SOURCE_RE.match(payload):
        return payload
    return "direct"


def guess_language(code: str | None) -> Language:
    """Telegram tells us the client's app language — a decent first guess."""
    if not code:
        return DEFAULT
    return TELEGRAM_CODE_MAP.get(code.split("-")[0].lower(), DEFAULT)


async def _lang(session: AsyncSession, telegram_id: int) -> Language:
    client = await client_service.get_by_telegram_id(session, telegram_id)
    return client.language if client else DEFAULT


async def _show_tours(message: Message, session: AsyncSession, lang: Language) -> None:
    rows = await tour_service.list_bookable_tours(session)
    if not rows:
        await message.answer(t("no_tours", lang))
        return
    await message.answer(t("pick_a_trek", lang), reply_markup=kb.tour_list(rows, lang))


async def _start_onboarding(message: Message, state: FSMContext, lang: Language) -> None:
    await state.set_state(Onboarding.name)
    await message.answer(t("welcome", lang), reply_markup=kb.remove())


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
            language=guess_language(message.from_user.language_code),
        )
        await client_service.log(
            session,
            client.id,
            InteractionType.message,
            f"/start (source={source})" if created else f"/start returning (link={source})",
        )
        lang = client.language
        needs_onboarding = not (client.full_name and client.phone)
        await session.commit()

        # First contact always picks a language before anything else is said.
        if created:
            await state.set_state(Onboarding.language)
            await message.answer(t("choose_language", lang), reply_markup=kb.language_picker())
            return

        if needs_onboarding:
            await _start_onboarding(message, state, lang)
            return

        await message.answer(t("welcome_back", lang, name=client.full_name))
        await _show_tours(message, session, lang)


# --- language --------------------------------------------------------------
@router.message(Command("language"))
async def cmd_language(message: Message) -> None:
    async with SessionLocal() as session:
        lang = await _lang(session, message.from_user.id)
    await message.answer(t("choose_language", lang), reply_markup=kb.language_picker())


@router.callback_query(F.data.startswith(f"{kb.LANG}:"))
async def set_language(callback: CallbackQuery, state: FSMContext) -> None:
    try:
        lang = Language(callback.data.split(":")[1])
    except ValueError:
        await callback.answer()
        return

    async with SessionLocal() as session:
        client, _ = await client_service.get_or_create(
            session,
            telegram_id=callback.from_user.id,
            username=callback.from_user.username,
            source="direct",
        )
        client.language = lang
        client.last_activity_at = datetime.now(timezone.utc)
        await client_service.log(
            session, client.id, InteractionType.message, f"Language set to {lang.value}"
        )
        needs_onboarding = not (client.full_name and client.phone)
        await session.commit()

        await callback.message.edit_text(t("language_set", lang))
        await callback.answer()

        if needs_onboarding:
            await _start_onboarding(callback.message, state, lang)
        else:
            await _show_tours(callback.message, session, lang)


# --- onboarding ------------------------------------------------------------
@router.message(Onboarding.name, F.text)
async def onboarding_name(message: Message, state: FSMContext) -> None:
    full_name = message.text.strip()[:200]

    async with SessionLocal() as session:
        client = await client_service.get_by_telegram_id(session, message.from_user.id)
        if client is None:
            await state.clear()
            await message.answer(t("something_wrong", DEFAULT))
            return
        lang = client.language
        if len(full_name) < 2:
            await message.answer(t("name_too_short", lang))
            return
        client.full_name = full_name
        await session.commit()

    await state.set_state(Onboarding.phone)
    await message.answer(
        t("ask_phone", lang, name=full_name), reply_markup=kb.share_phone(lang)
    )


@router.message(Onboarding.phone, F.contact)
async def onboarding_phone(message: Message, state: FSMContext) -> None:
    async with SessionLocal() as session:
        client = await client_service.get_by_telegram_id(session, message.from_user.id)
        if client is None:
            await state.clear()
            await message.answer(t("something_wrong", DEFAULT))
            return
        lang = client.language

        if message.contact.user_id != message.from_user.id:
            await message.answer(t("share_own_number", lang), reply_markup=kb.share_phone(lang))
            return

        await state.clear()
        client.phone = message.contact.phone_number[:40]
        client.last_activity_at = datetime.now(timezone.utc)
        await client_service.log(
            session, client.id, InteractionType.message, "Completed onboarding (name + phone)"
        )
        await session.commit()

        await message.answer(
            t("registered", lang, name=client.full_name), reply_markup=kb.remove()
        )
        await _show_tours(message, session, lang)


@router.message(Onboarding.phone)
async def onboarding_phone_retry(message: Message) -> None:
    async with SessionLocal() as session:
        lang = await _lang(session, message.from_user.id)
    await message.answer(t("ask_phone_again", lang), reply_markup=kb.share_phone(lang))


# --- browsing --------------------------------------------------------------
@router.message(Command("tours"))
async def cmd_tours(message: Message) -> None:
    async with SessionLocal() as session:
        lang = await _lang(session, message.from_user.id)
        await _show_tours(message, session, lang)


@router.callback_query(F.data == f"{kb.BACK}:tours")
async def back_to_tours(callback: CallbackQuery) -> None:
    async with SessionLocal() as session:
        lang = await _lang(session, callback.from_user.id)
        rows = await tour_service.list_bookable_tours(session)
    if not rows:
        await callback.message.edit_text(t("no_tours", lang))
    else:
        await callback.message.edit_text(
            t("pick_a_trek", lang), reply_markup=kb.tour_list(rows, lang)
        )
    await callback.answer()


@router.callback_query(F.data.startswith(f"{kb.TOUR}:"))
async def show_tour(callback: CallbackQuery) -> None:
    tour_id = int(callback.data.split(":")[1])
    async with SessionLocal() as session:
        client = await client_service.get_by_telegram_id(session, callback.from_user.id)
        lang = client.language if client else DEFAULT

        row = await tour_service.get_tour(session, tour_id)
        if row is None or row["tour"].status == TourStatus.cancelled:
            await callback.answer(t("tour_cancelled", lang), show_alert=True)
            return
        tour, left = row["tour"], row["spots_left"]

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
        texts.tour_card(tour, left, lang),
        reply_markup=kb.tour_detail(tour.id, lang) if left > 0 else None,
    )
    await callback.answer()


# --- registering -----------------------------------------------------------
@router.callback_query(F.data.startswith(f"{kb.REGISTER}:"))
async def register(callback: CallbackQuery, state: FSMContext) -> None:
    tour_id = int(callback.data.split(":")[1])

    async with SessionLocal() as session:
        client = await client_service.get_by_telegram_id(session, callback.from_user.id)
        lang = client.language if client else DEFAULT

        if client is None or not (client.full_name and client.phone):
            await callback.answer()
            await _start_onboarding(callback.message, state, lang)
            return

        row = await tour_service.get_tour(session, tour_id)
        if row is None:
            await callback.answer(t("tour_gone", lang), show_alert=True)
            return
        tour: Tour = row["tour"]

        if tour.status == TourStatus.cancelled:
            await callback.answer(t("tour_cancelled", lang), show_alert=True)
            return
        # `full` before the generic case: a tour that filled up while the client
        # was reading should say so, not "no longer available".
        if tour.status == TourStatus.full:
            await callback.answer(t("tour_full", lang), show_alert=True)
            return
        if tour.status != TourStatus.open:
            await callback.answer(t("tour_gone", lang), show_alert=True)
            return

        existing = await session.scalar(
            select(Booking).where(Booking.client_id == client.id, Booking.tour_id == tour.id)
        )
        if existing is not None:
            await callback.answer(t("already_registered", lang), show_alert=True)
            return

        # Re-check capacity at the moment of writing — it may have filled mid-flow.
        if row["spots_left"] <= 0:
            await tour_service.sync_full_status(session, tour.id)
            await session.commit()
            await callback.answer(t("tour_full", lang), show_alert=True)
            return

        session.add(Booking(client_id=client.id, tour_id=tour.id))
        try:
            await session.flush()
        except IntegrityError:
            await session.rollback()
            await callback.answer(t("already_registered", lang), show_alert=True)
            return

        # Two clients can pass the check above concurrently; the loser is rolled back here.
        if await tour_service.is_overbooked(session, tour.id):
            await session.rollback()
            await callback.answer(t("tour_full", lang), show_alert=True)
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

        confirmation = texts.booking_confirmation(tour, lang)

    await callback.message.answer(confirmation)
    await callback.answer(t("registered_toast", lang))


# --- /mytours, /help -------------------------------------------------------
@router.message(Command("mytours"))
async def cmd_mytours(message: Message) -> None:
    async with SessionLocal() as session:
        client = await client_service.get_by_telegram_id(session, message.from_user.id)
        if client is None:
            await message.answer(t("no_bookings", DEFAULT))
            return
        lang = client.language
        rows = (
            await session.execute(
                select(Booking, Tour)
                .join(Tour, Tour.id == Booking.tour_id)
                .where(Booking.client_id == client.id)
                .order_by(Tour.start_date)
            )
        ).all()

    if not rows:
        await message.answer(t("no_bookings", lang))
        return

    blocks = []
    for booking, tour in rows:
        block = texts.my_booking_line(booking, tour, lang)
        if tour.status == TourStatus.cancelled:
            block += "\n" + t("tour_was_cancelled_note", lang)
        blocks.append(block)
    await message.answer(t("my_treks", lang) + "\n\n" + "\n\n".join(blocks))


@router.message(Command("help"))
async def cmd_help(message: Message) -> None:
    async with SessionLocal() as session:
        lang = await _lang(session, message.from_user.id)
    await message.answer(t("help", lang))


# --- catch-all: keep the CRM history complete ------------------------------
@router.message(F.text)
async def fallback(message: Message) -> None:
    async with SessionLocal() as session:
        client, _ = await client_service.get_or_create(
            session,
            telegram_id=message.from_user.id,
            username=message.from_user.username,
            source="direct",
            language=guess_language(message.from_user.language_code),
        )
        lang = client.language
        await client_service.log(
            session, client.id, InteractionType.message, message.text[:2000]
        )
        await session.commit()
    await message.answer(t("fallback", lang))

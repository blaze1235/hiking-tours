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
from app.config import settings
from app.models import (
    Booking,
    Client,
    ClientStatus,
    InteractionType,
    Language,
    PaymentReceipt,
    PaymentStatus,
    ReceiptStatus,
    Tour,
    TourStatus,
)
from app.services import clients as client_service
from app.services import receipts as receipt_service
from app.services import referrals as referral_service
from app.services import settings_store
from app.services import tours as tour_service

log = logging.getLogger(__name__)
router = Router()

SOURCE_RE = re.compile(r"^[A-Za-z0-9_-]{1,120}$")


class Onboarding(StatesGroup):
    language = State()
    name = State()
    phone = State()


class Receipt(StatesGroup):
    """Waiting for the photo after the client picked which booking it pays."""

    photo = State()


def is_admin(telegram_id: int) -> bool:
    return telegram_id in settings.admin_telegram_ids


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
        await message.answer(t("no_tours", lang), reply_markup=kb.main_menu(lang))
        return
    await message.answer(t("pick_a_trek", lang), reply_markup=kb.tour_list(rows, lang))


async def _start_onboarding(message: Message, state: FSMContext, lang: Language) -> None:
    await state.set_state(Onboarding.name)
    await message.answer(t("welcome", lang), reply_markup=kb.remove())


# --- /start ----------------------------------------------------------------
@router.message(CommandStart())
async def cmd_start(message: Message, command: CommandObject, state: FSMContext) -> None:
    await state.clear()
    referral_code = referral_service.code_from_payload(command.args)
    # A ref_ link is an invite, not a marketing campaign, so it should not
    # overwrite the attribution source with a meaningless label.
    source = "referral" if referral_code else clean_source(command.args)

    async with SessionLocal() as session:
        client, created = await client_service.get_or_create(
            session,
            telegram_id=message.from_user.id,
            username=message.from_user.username,
            source=source,
            language=guess_language(message.from_user.language_code),
        )

        referrer = None
        if created and referral_code:
            referrer = await referral_service.attach_referrer(session, client, referral_code)
        await client_service.log(
            session,
            client.id,
            InteractionType.message,
            f"/start (source={source})" if created else f"/start returning (link={source})",
        )
        lang = client.language
        needs_onboarding = not (client.full_name and client.phone)
        await session.commit()

        if referrer is not None:
            await message.answer(
                t("referred_welcome", client.language, name=referrer.full_name or "A friend")
            )

        # First contact always picks a language before anything else is said.
        if created:
            await state.set_state(Onboarding.language)
            await message.answer(t("choose_language", lang), reply_markup=kb.language_picker())
            return

        if needs_onboarding:
            await _start_onboarding(message, state, lang)
            return

        await message.answer(
            t("welcome_back", lang, name=client.full_name), reply_markup=kb.main_menu(lang)
        )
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
            await callback.message.answer(t("menu_ready", lang), reply_markup=kb.main_menu(lang))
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
            t("registered", lang, name=client.full_name), reply_markup=kb.main_menu(lang)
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

    await _send_tour_photos(callback.message, tour_id)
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

        booking = Booking(
            client_id=client.id, tour_id=tour.id, price_at_booking=tour.price
        )
        session.add(booking)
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

        # Spend any referral discount they have earned, locking the rate in.
        discount = await referral_service.spend(session, client.id, booking)
        # Their own referrer now has a pending reward riding on this trip.
        await referral_service.on_booking(session, booking)

        await client_service.log(
            session,
            client.id,
            InteractionType.booking,
            f"Registered for #{tour.id} {tour.name} ({tour.start_date})"
            + (f" with {discount}% referral discount" if discount else ""),
        )
        new_status = (
            ClientStatus.repeat
            if client.status in (ClientStatus.booked, ClientStatus.repeat)
            else ClientStatus.booked
        )
        await client_service.set_status(session, client, new_status, "registered for a tour")
        await tour_service.sync_full_status(session, tour.id)
        await session.commit()

        confirmation = texts.booking_confirmation(
            tour,
            lang,
            discount_percent=discount,
            deposit_percent=await settings_store.deposit_percent(session),
        )
        booking_id = booking.id

    await callback.message.answer(confirmation, reply_markup=kb.main_menu(lang))
    # Booking and paying should be one continuous motion, so offer the receipt
    # button immediately rather than making them find the menu.
    await callback.message.answer(
        t("receipt_send_photo", lang), reply_markup=kb.pay_now(booking_id, lang)
    )
    await state.set_state(Receipt.photo)
    await state.update_data(booking_id=booking_id)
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
    await message.answer(t("help", lang), reply_markup=kb.main_menu(lang))


# --- tour photos -----------------------------------------------------------
async def _send_tour_photos(message: Message, tour_id: int) -> None:
    """Send a tour's photos ahead of its card.

    First send uploads the bytes and caches Telegram's file_id; later sends
    reuse the handle, which is far faster and costs no bandwidth.
    """
    from aiogram.types import BufferedInputFile, InputMediaPhoto

    from app.models import TourImage

    async with SessionLocal() as session:
        images = list(
            await session.scalars(
                select(TourImage)
                .where(TourImage.tour_id == tour_id)
                .order_by(TourImage.sort_order, TourImage.id)
            )
        )
        if not images:
            return

        media, fresh = [], []
        for image in images[:10]:  # Telegram albums cap at 10
            if image.telegram_file_id:
                media.append(InputMediaPhoto(media=image.telegram_file_id))
            else:
                file = BufferedInputFile(image.data, filename=image.filename or "photo.jpg")
                media.append(InputMediaPhoto(media=file))
                fresh.append(image)

        try:
            sent = await message.answer_media_group(media)
        except Exception as exc:  # noqa: BLE001 - photos are a nice-to-have
            log.warning("Could not send photos for tour %s: %s", tour_id, exc)
            return

        # Cache the file_ids Telegram handed back for the ones we just uploaded.
        uploaded = [m for m in sent if m.photo]
        if fresh and len(uploaded) == len(media):
            by_index = {id(image): i for i, image in enumerate(images[:10])}
            for image in fresh:
                index = by_index[id(image)]
                image.telegram_file_id = uploaded[index].photo[-1].file_id
            await session.commit()


# --- persistent menu -------------------------------------------------------
@router.message(F.text.in_(set(kb.menu_labels())))
async def menu_button(message: Message, state: FSMContext) -> None:
    """Route a tapped keyboard button, whatever language its label is in."""
    action = kb.menu_labels()[message.text]
    if action == "menu_tours":
        await cmd_tours(message)
    elif action == "menu_my_tours":
        await cmd_mytours(message)
    elif action == "menu_receipt":
        await start_receipt(message, state)
    elif action == "menu_invite":
        await cmd_invite(message)
    elif action == "menu_language":
        await cmd_language(message)
    else:
        await cmd_help(message)


# --- receipts: the client side ---------------------------------------------
@router.message(Command("receipt"))
async def cmd_receipt(message: Message, state: FSMContext) -> None:
    await start_receipt(message, state)


async def start_receipt(message: Message, state: FSMContext) -> None:
    async with SessionLocal() as session:
        client = await client_service.get_by_telegram_id(session, message.from_user.id)
        if client is None:
            await message.answer(t("no_bookings", DEFAULT))
            return
        lang = client.language
        pending = await receipt_service.unpaid_bookings(session, client.id)

    if not pending:
        await message.answer(t("receipt_nothing_to_pay", lang), reply_markup=kb.main_menu(lang))
        return

    if len(pending) == 1:
        booking, tour = pending[0]
        await state.set_state(Receipt.photo)
        await state.update_data(booking_id=booking.id)
        await message.answer(t("receipt_send_photo", lang))
        return

    rows = [
        (booking.id, f"{tour.name} · {texts.short_date(tour.start_date, lang)}")
        for booking, tour in pending
    ]
    await message.answer(
        t("receipt_which_booking", lang), reply_markup=kb.receipt_booking_picker(rows, lang)
    )


@router.callback_query(F.data.startswith(f"{kb.RECEIPT_FOR}:"))
async def receipt_for_booking(callback: CallbackQuery, state: FSMContext) -> None:
    booking_id = int(callback.data.split(":")[1])
    data = await state.get_data()
    stashed_file = data.get("file_id")

    async with SessionLocal() as session:
        client = await client_service.get_by_telegram_id(session, callback.from_user.id)
        booking = await session.get(Booking, booking_id)
        # Never let a crafted callback attach a receipt to someone else's booking.
        if client is None or booking is None or booking.client_id != client.id:
            await callback.answer()
            return
        lang = client.language

        # They already sent the photo and we only asked which trek it pays for,
        # so file it now instead of asking for the same photo twice.
        if stashed_file:
            tour = await session.get(Tour, booking.tour_id)
            receipt = await receipt_service.record(
                session,
                booking,
                file_id=stashed_file,
                unique_id=data.get("unique_id"),
                caption=None,
            )
            receipt_id = receipt.id
            summary = _receipt_summary(client, tour, booking, None)
            tour_name = tour.name
            await session.commit()
            await state.clear()

            await callback.message.answer(
                t("receipt_received", lang, tour=tour_name), reply_markup=kb.main_menu(lang)
            )
            await callback.answer()
            await _notify_admins(stashed_file, summary, receipt_id)
            return

    await state.set_state(Receipt.photo)
    await state.update_data(booking_id=booking_id)
    await callback.message.answer(t("receipt_send_photo", lang))
    await callback.answer()


@router.message(Receipt.photo, F.photo)
async def receipt_photo(message: Message, state: FSMContext) -> None:
    data = await state.get_data()
    booking_id = data.get("booking_id")
    await state.clear()

    photo = message.photo[-1]  # largest rendition
    async with SessionLocal() as session:
        client = await client_service.get_by_telegram_id(session, message.from_user.id)
        booking = await session.get(Booking, booking_id) if booking_id else None
        if client is None or booking is None or booking.client_id != client.id:
            await message.answer(t("something_wrong", DEFAULT))
            return

        tour = await session.get(Tour, booking.tour_id)
        receipt = await receipt_service.record(
            session,
            booking,
            file_id=photo.file_id,
            unique_id=photo.file_unique_id,
            caption=message.caption,
        )
        lang = client.language
        receipt_id = receipt.id
        summary = _receipt_summary(client, tour, booking, message.caption)
        await session.commit()

    await message.answer(
        t("receipt_received", lang, tour=tour.name), reply_markup=kb.main_menu(lang)
    )
    await _notify_admins(photo.file_id, summary, receipt_id)


@router.message(Receipt.photo)
async def receipt_photo_retry(message: Message) -> None:
    async with SessionLocal() as session:
        lang = await _lang(session, message.from_user.id)
    await message.answer(t("receipt_photo_only", lang))


def _receipt_summary(client, tour, booking, caption: str | None) -> str:
    """The card an admin sees in Telegram alongside the photo."""
    lines = [
        "🧾 <b>New payment receipt</b>",
        "",
        f"👤 {client.full_name or client.telegram_id}"
        + (f" @{client.username}" if client.username else ""),
        f"📞 {client.phone or '—'}",
        f"🏔 {tour.name} · {tour.start_date:%d %b %Y}",
        f"💰 Price: {tour.price:,.0f} {tour.currency}",
    ]
    if booking.discount_percent:
        lines.append(
            f"🎁 Referral discount {booking.discount_percent:g}% "
            f"→ due {booking.price_due:,.0f} {tour.currency}"
        )
    if caption:
        lines.append(f"💬 {caption}")
    return "\n".join(lines)


async def _notify_admins(file_id: str, caption: str, receipt_id: int) -> None:
    from app.bot.bot import bot

    admins = settings.admin_telegram_ids
    if not admins:
        log.warning("Receipt %s has no admin to review it: ADMIN_TELEGRAM_IDS is empty", receipt_id)
        return
    for admin_id in admins:
        try:
            await bot.send_photo(
                admin_id,
                file_id,
                caption=caption,
                reply_markup=kb.receipt_review(receipt_id),
            )
        except Exception as exc:  # noqa: BLE001 - one unreachable admin is not fatal
            log.warning("Could not notify admin %s: %s", admin_id, exc)


# --- receipts: the admin side ----------------------------------------------
@router.message(Command("myid"))
async def cmd_myid(message: Message) -> None:
    """So the owner can find the id to put in ADMIN_TELEGRAM_IDS."""
    await message.answer(
        f"Your Telegram ID is <code>{message.from_user.id}</code>\n\n"
        + (
            "You are an admin — receipts will be sent here for review."
            if is_admin(message.from_user.id)
            else "Add it to ADMIN_TELEGRAM_IDS to review payments here."
        )
    )


@router.message(Command("pending"))
async def cmd_pending(message: Message) -> None:
    """Admin: list receipts still waiting on a decision."""
    if not is_admin(message.from_user.id):
        return
    async with SessionLocal() as session:
        rows = (
            await session.execute(
                select(PaymentReceipt, Client, Tour)
                .join(Client, Client.id == PaymentReceipt.client_id)
                .join(Booking, Booking.id == PaymentReceipt.booking_id)
                .join(Tour, Tour.id == Booking.tour_id)
                .where(PaymentReceipt.status == ReceiptStatus.pending)
                .order_by(PaymentReceipt.created_at)
            )
        ).all()

    if not rows:
        await message.answer("No receipts waiting. ✅")
        return

    from app.bot.bot import bot

    await message.answer(f"{len(rows)} receipt(s) waiting:")
    for receipt, client, tour in rows:
        caption = (
            f"🧾 #{receipt.id} · {client.full_name or client.telegram_id}\n"
            f"🏔 {tour.name} · {tour.start_date:%d %b %Y}\n"
            f"💰 {tour.price:,.0f} {tour.currency}"
        )
        try:
            await bot.send_photo(
                message.from_user.id,
                receipt.telegram_file_id,
                caption=caption,
                reply_markup=kb.receipt_review(receipt.id),
            )
        except Exception as exc:  # noqa: BLE001
            log.warning("Could not resend receipt %s: %s", receipt.id, exc)


@router.callback_query(F.data.regexp(rf"^({kb.APPROVE}|{kb.DEPOSIT}|{kb.REJECT}):\d+$"))
async def review_receipt(callback: CallbackQuery) -> None:
    if not is_admin(callback.from_user.id):
        await callback.answer("Not authorised.", show_alert=True)
        return

    action, raw_id = callback.data.split(":")
    receipt_id = int(raw_id)

    async with SessionLocal() as session:
        receipt = await session.get(PaymentReceipt, receipt_id)
        if receipt is None:
            await callback.answer("That receipt is gone.", show_alert=True)
            return
        if receipt.status is not ReceiptStatus.pending:
            await callback.answer(f"Already {receipt.status.value}.", show_alert=True)
            return

        if action == kb.REJECT:
            status, amount = ReceiptStatus.rejected, None
        elif action == kb.DEPOSIT:
            booking = await session.get(Booking, receipt.booking_id)
            # The house split, whatever it is currently set to.
            split = await settings_store.deposit_percent(session)
            status = ReceiptStatus.approved
            amount = booking.deposit_due(split)
        else:
            status, amount = ReceiptStatus.approved, None

        booking, tour, client = await receipt_service.decide(
            session,
            receipt,
            status=status,
            reviewed_by=f"telegram:{callback.from_user.id}",
            amount=amount,
        )
        message_to_client = receipt_service.client_message(booking, tour, client, status)
        client_telegram_id = client.telegram_id
        verdict = (
            "❌ Rejected"
            if status is ReceiptStatus.rejected
            else f"✅ {booking.payment_status.value.title()} · {booking.amount_paid:,.0f} {tour.currency}"
        )
        await session.commit()

    from app.bot.bot import bot

    try:
        await bot.send_message(client_telegram_id, message_to_client)
    except Exception as exc:  # noqa: BLE001 - client may have blocked the bot
        log.warning("Could not notify client %s: %s", client_telegram_id, exc)

    try:
        await callback.message.edit_caption(
            caption=f"{callback.message.caption or ''}\n\n<b>{verdict}</b>", reply_markup=None
        )
    except Exception:  # noqa: BLE001 - caption edit is cosmetic
        pass
    await callback.answer(verdict)


# --- referrals -------------------------------------------------------------
@router.message(Command("invite"))
async def cmd_invite(message: Message) -> None:
    async with SessionLocal() as session:
        client, _ = await client_service.get_or_create(
            session,
            telegram_id=message.from_user.id,
            username=message.from_user.username,
            source="direct",
            language=guess_language(message.from_user.language_code),
        )
        lang = client.language
        code = await referral_service.ensure_code(session, client)
        stats = await referral_service.summary(session, client.id)
        percent = await settings_store.referral_percent(session)
        await session.commit()

    link = referral_service.link_for(code)
    await message.answer(
        t(
            "referral_page",
            lang,
            percent=texts.percent(percent),
            link=link,
            invited=stats["invited"],
            booked=stats["booked"],
            travelled=stats["travelled"],
            available=texts.percent(stats["available_percent"]),
        ),
        reply_markup=kb.share_invite(link, t("referral_share", lang), lang),
    )


# --- a photo sent at any moment is treated as a receipt --------------------
@router.message(F.photo)
async def stray_photo(message: Message, state: FSMContext) -> None:
    """Clients send the receipt the second they have paid, not when we ask.

    Rather than ignoring a photo that arrives outside the receipt flow, attach
    it to their nearest unpaid booking. Only when there is genuine ambiguity do
    we ask which trek it is for.
    """
    await state.clear()
    photo = message.photo[-1]

    async with SessionLocal() as session:
        client = await client_service.get_by_telegram_id(session, message.from_user.id)
        if client is None:
            await message.answer(t("something_wrong", DEFAULT))
            return
        lang = client.language
        pending = await receipt_service.unpaid_bookings(session, client.id)

        if not pending:
            # Still log it — the team may want to see whatever they sent.
            await client_service.log(
                session, client.id, InteractionType.message, "Sent a photo (no unpaid booking)"
            )
            await session.commit()
            await message.answer(t("photo_no_booking", lang), reply_markup=kb.main_menu(lang))
            return

        if len(pending) > 1:
            rows = [
                (booking.id, f"{tour.name} · {texts.short_date(tour.start_date, lang)}")
                for booking, tour in pending
            ]
            await state.set_state(Receipt.photo)
            await state.update_data(file_id=photo.file_id, unique_id=photo.file_unique_id)
            await message.answer(
                t("receipt_which_booking", lang),
                reply_markup=kb.receipt_booking_picker(rows, lang),
            )
            return

        booking, tour = pending[0]
        receipt = await receipt_service.record(
            session,
            booking,
            file_id=photo.file_id,
            unique_id=photo.file_unique_id,
            caption=message.caption,
        )
        receipt_id = receipt.id
        summary = _receipt_summary(client, tour, booking, message.caption)
        tour_name = tour.name
        await session.commit()

    await message.answer(
        t("receipt_guessed", lang, tour=tour_name), reply_markup=kb.main_menu(lang)
    )
    await _notify_admins(photo.file_id, summary, receipt_id)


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

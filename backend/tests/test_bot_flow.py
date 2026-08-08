"""Bot conversation flow driven through the real aiogram handlers.

Messages are captured instead of sent, so this exercises the actual routing,
FSM transitions and database writes without touching Telegram.
"""
from dataclasses import dataclass, field
from datetime import date, timedelta
from decimal import Decimal

import pytest
from aiogram.fsm.context import FSMContext
from aiogram.fsm.storage.base import StorageKey
from aiogram.fsm.storage.memory import MemoryStorage

from app.bot import handlers
from app.bot.handlers import Onboarding
from app.db import SessionLocal
from app.models import (
    Booking,
    Client,
    ClientStatus,
    Difficulty,
    Language,
    MeetingPoint,
    Tour,
    TourStatus,
)

pytestmark = pytest.mark.asyncio

SOON = date.today() + timedelta(days=10)


# --- test doubles ----------------------------------------------------------
@dataclass
class FakeUser:
    id: int = 555
    username: str | None = "tester"
    language_code: str | None = "en"


@dataclass
class FakeContact:
    phone_number: str
    user_id: int


@dataclass
class Sent:
    text: str
    markup: object = None


@dataclass
class FakeMessage:
    text: str | None = None
    contact: FakeContact | None = None
    from_user: FakeUser = field(default_factory=FakeUser)
    sent: list = field(default_factory=list)
    edits: list = field(default_factory=list)

    async def answer(self, text, reply_markup=None, **kwargs):
        self.sent.append(Sent(text, reply_markup))
        return self

    async def edit_text(self, text, reply_markup=None, **kwargs):
        self.edits.append(Sent(text, reply_markup))
        return self


@dataclass
class FakeCallback:
    data: str
    from_user: FakeUser = field(default_factory=FakeUser)
    message: FakeMessage = field(default_factory=FakeMessage)
    answers: list = field(default_factory=list)

    async def answer(self, text=None, show_alert=False, **kwargs):
        self.answers.append((text, show_alert))


@dataclass
class FakeCommand:
    args: str | None = None


def make_state(user_id: int = 555) -> FSMContext:
    return FSMContext(
        storage=MemoryStorage(),
        key=StorageKey(bot_id=1, chat_id=user_id, user_id=user_id),
    )


async def make_tour(**overrides) -> int:
    values = dict(
        name="Chimgan Ridge",
        route_description="Ridge traverse",
        start_date=SOON,
        capacity=2,
        price=Decimal("450000"),
        currency="UZS",
        difficulty=Difficulty.moderate,
        status=TourStatus.open,
        what_to_bring="Boots",
    )
    values.update(overrides)
    async with SessionLocal() as session:
        tour = Tour(**values)
        session.add(tour)
        await session.commit()
        return tour.id


async def get_client(telegram_id: int = 555) -> Client | None:
    async with SessionLocal() as session:
        from sqlalchemy import select

        return await session.scalar(select(Client).where(Client.telegram_id == telegram_id))


def all_text(message: FakeMessage) -> str:
    return "\n".join(s.text for s in message.sent + message.edits)


# --- source attribution ----------------------------------------------------
async def test_start_captures_source():
    message, state = FakeMessage("/start"), make_state()
    await handlers.cmd_start(message, FakeCommand("reel_gulistan"), state)

    person = await get_client()
    assert person is not None
    assert person.source == "reel_gulistan"
    assert person.status is ClientStatus.new


async def test_returning_client_keeps_original_source():
    state = make_state()
    await handlers.cmd_start(FakeMessage(), FakeCommand("instagram_bio"), state)
    await handlers.cmd_start(FakeMessage(), FakeCommand("story_oct"), make_state())

    assert (await get_client()).source == "instagram_bio"


async def test_hostile_start_payload_falls_back_to_direct():
    await handlers.cmd_start(FakeMessage(), FakeCommand("../../etc/passwd"), make_state())
    assert (await get_client()).source == "direct"


# --- language --------------------------------------------------------------
async def test_first_contact_asks_for_language():
    message, state = FakeMessage(), make_state()
    await handlers.cmd_start(message, FakeCommand(), state)

    assert "Choose your language" in all_text(message)
    assert await state.get_state() == Onboarding.language.state


async def test_language_choice_starts_onboarding_in_that_language():
    state = make_state()
    await handlers.cmd_start(FakeMessage(), FakeCommand(), state)

    callback = FakeCallback("lang:ru")
    await handlers.set_language(callback, state)

    assert (await get_client()).language is Language.ru
    assert "Салом" in all_text(callback.message)
    assert await state.get_state() == Onboarding.name.state


async def test_language_command_offers_picker():
    await handlers.cmd_start(FakeMessage(), FakeCommand(), make_state())
    message = FakeMessage("/language")
    await handlers.cmd_language(message)
    assert "Tilni tanlang" in all_text(message)


async def test_telegram_language_code_preselects_uzbek():
    message = FakeMessage(from_user=FakeUser(language_code="uz"))
    await handlers.cmd_start(message, FakeCommand(), make_state())
    assert (await get_client()).language is Language.uz


# --- onboarding ------------------------------------------------------------
async def onboard(state, telegram_id=555, lang="en") -> None:
    user = FakeUser(id=telegram_id)
    await handlers.cmd_start(FakeMessage(from_user=user), FakeCommand("instagram_bio"), state)
    await handlers.set_language(FakeCallback(f"lang:{lang}", from_user=user), state)
    await handlers.onboarding_name(FakeMessage("Aziza Karimova", from_user=user), state)
    contact = FakeContact("+998901112233", telegram_id)
    await handlers.onboarding_phone(
        FakeMessage(contact=contact, from_user=user), state
    )


async def test_full_onboarding_saves_name_and_phone():
    state = make_state()
    await onboard(state)

    person = await get_client()
    assert person.full_name == "Aziza Karimova"
    assert person.phone == "+998901112233"
    assert await state.get_state() is None


async def test_short_name_is_rejected():
    state = make_state()
    await handlers.cmd_start(FakeMessage(), FakeCommand(), state)
    await handlers.set_language(FakeCallback("lang:en"), state)

    message = FakeMessage("A")
    await handlers.onboarding_name(message, state)
    assert "too short" in all_text(message)
    assert await state.get_state() == Onboarding.name.state


async def test_someone_elses_contact_is_refused():
    state = make_state()
    await handlers.cmd_start(FakeMessage(), FakeCommand(), state)
    await handlers.set_language(FakeCallback("lang:en"), state)
    await handlers.onboarding_name(FakeMessage("Aziza Karimova"), state)

    message = FakeMessage(contact=FakeContact("+998900000000", 999))
    await handlers.onboarding_phone(message, state)
    assert "your own number" in all_text(message)
    assert (await get_client()).phone is None


# --- browsing and registering ----------------------------------------------
async def test_register_creates_booking_and_promotes_status():
    tour_id = await make_tour()
    state = make_state()
    await onboard(state)

    callback = FakeCallback(f"reg:{tour_id}")
    await handlers.register(callback, state)

    person = await get_client()
    assert person.status is ClientStatus.booked
    async with SessionLocal() as session:
        from sqlalchemy import func, select

        assert await session.scalar(select(func.count(Booking.id))) == 1
    assert "You're registered" in all_text(callback.message)


async def test_second_registration_makes_client_repeat():
    first, second = await make_tour(), await make_tour(name="Gulkam")
    state = make_state()
    await onboard(state)

    await handlers.register(FakeCallback(f"reg:{first}"), state)
    await handlers.register(FakeCallback(f"reg:{second}"), state)
    assert (await get_client()).status is ClientStatus.repeat


async def test_duplicate_registration_is_blocked():
    tour_id = await make_tour()
    state = make_state()
    await onboard(state)

    await handlers.register(FakeCallback(f"reg:{tour_id}"), state)
    second = FakeCallback(f"reg:{tour_id}")
    await handlers.register(second, state)

    assert any("already registered" in (a[0] or "") for a in second.answers)
    async with SessionLocal() as session:
        from sqlalchemy import func, select

        assert await session.scalar(select(func.count(Booking.id))) == 1


async def test_full_tour_refuses_registration():
    tour_id = await make_tour(capacity=1)

    state_a = make_state(1001)
    await onboard(state_a, telegram_id=1001)
    await handlers.register(FakeCallback(f"reg:{tour_id}", from_user=FakeUser(id=1001)), state_a)

    state_b = make_state(1002)
    await onboard(state_b, telegram_id=1002)
    callback = FakeCallback(f"reg:{tour_id}", from_user=FakeUser(id=1002))
    await handlers.register(callback, state_b)

    assert any("filled up" in (a[0] or "") or "gone" in (a[0] or "").lower()
               for a in callback.answers), callback.answers
    async with SessionLocal() as session:
        from sqlalchemy import func, select

        assert await session.scalar(select(func.count(Booking.id))) == 1


async def test_cancelled_tour_refuses_registration():
    tour_id = await make_tour(status=TourStatus.cancelled)
    state = make_state()
    await onboard(state)

    callback = FakeCallback(f"reg:{tour_id}")
    await handlers.register(callback, state)
    assert any("cancelled" in (a[0] or "").lower() for a in callback.answers)


async def test_draft_tour_is_not_listed_or_bookable():
    draft = await make_tour(status=TourStatus.draft)
    state = make_state()
    await onboard(state)

    listing = FakeMessage()
    await handlers.cmd_tours(listing)
    assert "No open treks" in all_text(listing)

    callback = FakeCallback(f"reg:{draft}")
    await handlers.register(callback, state)
    assert any(a[1] for a in callback.answers)  # shown as an alert, i.e. refused


async def test_tour_card_shows_saved_meeting_point():
    async with SessionLocal() as session:
        point = MeetingPoint(name="Alay Bazaar", address="Amir Temur 45", notes="06:30")
        session.add(point)
        await session.commit()
        point_id = point.id

    tour_id = await make_tour(meeting_point_id=point_id)
    state = make_state()
    await onboard(state)

    callback = FakeCallback(f"tour:{tour_id}")
    await handlers.show_tour(callback)
    assert "Alay Bazaar — Amir Temur 45" in all_text(callback.message)


async def test_viewing_a_tour_promotes_new_to_contacted():
    tour_id = await make_tour()
    await handlers.cmd_start(FakeMessage(), FakeCommand(), make_state())
    assert (await get_client()).status is ClientStatus.new

    await handlers.show_tour(FakeCallback(f"tour:{tour_id}"))
    assert (await get_client()).status is ClientStatus.contacted


# --- /mytours, /help, fallback ---------------------------------------------
async def test_mytours_lists_registrations_in_client_language():
    tour_id = await make_tour()
    state = make_state()
    await onboard(state, lang="ru")
    await handlers.register(FakeCallback(f"reg:{tour_id}"), state)

    message = FakeMessage("/mytours")
    await handlers.cmd_mytours(message)
    text = all_text(message)
    assert "Ваши походы" in text
    assert "Ещё не оплачено" in text


async def test_mytours_flags_a_cancelled_tour():
    tour_id = await make_tour()
    state = make_state()
    await onboard(state)
    await handlers.register(FakeCallback(f"reg:{tour_id}"), state)

    async with SessionLocal() as session:
        tour = await session.get(Tour, tour_id)
        tour.status = TourStatus.cancelled
        await session.commit()

    message = FakeMessage("/mytours")
    await handlers.cmd_mytours(message)
    assert "was cancelled" in all_text(message)


async def test_unknown_message_is_logged_to_the_timeline():
    await handlers.cmd_start(FakeMessage(), FakeCommand(), make_state())
    await handlers.fallback(FakeMessage("Is the trek kid friendly?"))

    async with SessionLocal() as session:
        from sqlalchemy import select

        from app.models import Interaction

        contents = list(await session.scalars(select(Interaction.content)))
    assert any("kid friendly" in (c or "") for c in contents)


async def test_help_is_translated():
    await handlers.cmd_start(FakeMessage(), FakeCommand(), make_state())
    await handlers.set_language(FakeCallback("lang:uz"), make_state())

    message = FakeMessage("/help")
    await handlers.cmd_help(message)
    assert "Men nima qila olaman" in all_text(message)

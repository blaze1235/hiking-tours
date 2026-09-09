"""Broadcasts in every language, blocked-bot tracking, and editable tours."""
from datetime import date, timedelta
from decimal import Decimal

import pytest
from aiogram.exceptions import TelegramForbiddenError
from sqlalchemy import select

from app.bot import broadcast as broadcast_service
from app.bot import texts
from app.db import SessionLocal
from app.models import (
    Broadcast,
    BroadcastSegment,
    Client,
    ClientStatus,
    Destination,
    Difficulty,
    Language,
    Tour,
    TourStatus,
)

pytestmark = pytest.mark.asyncio

SOON = (date.today() + timedelta(days=10)).isoformat()


async def add_client(telegram_id, language=Language.uz, status=ClientStatus.new):
    async with SessionLocal() as session:
        person = Client(
            telegram_id=telegram_id,
            full_name=f"Client {telegram_id}",
            phone="+998900000000",
            language=language,
            status=status,
            source="direct",
        )
        session.add(person)
        await session.commit()
        return person.id


async def add_destination() -> int:
    async with SessionLocal() as session:
        destination = Destination(
            name="Great Chimgan",
            name_ru="Большой Чимган",
            name_uz="Katta Chimyon",
            route_description="A long steady climb on open slopes.",
            route_description_ru="Долгий равномерный набор по открытым склонам.",
            route_description_uz="Ochiq yonbag‘irlar bo‘ylab uzoq ko‘tarilish.",
            what_to_bring="Boots, 3 L water",
            what_to_bring_ru="Ботинки, 3 л воды",
            what_to_bring_uz="Botinka, 3 l suv",
            difficulty=Difficulty.hard,
        )
        session.add(destination)
        await session.commit()
        return destination.id


# --- 1. the reported bug: announcements arrived in English -----------------
async def test_a_tour_that_copied_english_text_is_english_only():
    """Reproduces the bug: the tour's own text beats the destination's
    translations, so copying English in pins every language to English."""
    destination_id = await add_destination()
    async with SessionLocal() as session:
        destination = await session.get(Destination, destination_id)
        tour = Tour(
            name="Great Chimgan",
            destination_id=destination_id,
            # what the old prefill did — copy the English text in
            route_description=destination.route_description,
            start_date=date.today() + timedelta(days=10),
            capacity=10,
            price=Decimal("500000"),
            status=TourStatus.open,
        )
        session.add(tour)
        await session.commit()
        await session.refresh(tour, ["destination"])
        announcement = texts.announcement(tour, 5, Language.uz)

    assert "A long steady climb" in announcement, "this is the bug being reproduced"


async def test_an_inheriting_tour_announces_in_every_language():
    """The fix: leave the tour's text blank and it inherits all three."""
    destination_id = await add_destination()
    async with SessionLocal() as session:
        tour = Tour(
            name="Great Chimgan",
            destination_id=destination_id,
            start_date=date.today() + timedelta(days=10),
            capacity=10,
            price=Decimal("500000"),
            status=TourStatus.open,
        )
        session.add(tour)
        await session.commit()
        await session.refresh(tour, ["destination"])

        uz = texts.announcement(tour, 5, Language.uz)
        ru = texts.announcement(tour, 5, Language.ru)
        en = texts.announcement(tour, 5, Language.en)

    assert "Katta Chimyon" in uz and "Ochiq yonbag‘irlar" in uz
    assert "A long steady climb" not in uz, "no English should leak into the Uzbek copy"
    assert "Большой Чимган" in ru and "Долгий равномерный" in ru
    assert "Great Chimgan" in en and "A long steady climb" in en


async def test_creating_a_tour_from_a_destination_leaves_the_text_inherited(client, auth):
    destination_id = await add_destination()
    tour = (
        await client.post(
            "/api/tours",
            json={
                "name": "Great Chimgan",
                "start_date": SOON,
                "capacity": 10,
                "price": "500000",
                "status": "open",
                "destination_id": destination_id,
            },
            headers=auth,
        )
    ).json()

    assert tour["route_description"] is None, "the tour must not carry a copy"
    assert tour["route_inherited"] is True
    assert tour["resolved_route_description"].startswith("A long steady climb")


async def test_announce_preview_shows_every_language(client, auth):
    destination_id = await add_destination()
    tour = (
        await client.post(
            "/api/tours",
            json={"name": "Great Chimgan", "start_date": SOON, "capacity": 10,
                  "price": "500000", "status": "open", "destination_id": destination_id},
            headers=auth,
        )
    ).json()
    await add_client(9001, Language.uz)
    await add_client(9002, Language.ru)

    preview = (
        await client.post(
            f"/api/tours/{tour['id']}/announce/preview", json={"segment": "all"}, headers=auth
        )
    ).json()

    assert preview["by_language"] == {"en": 0, "ru": 1, "uz": 1}
    assert "Ochiq yonbag‘irlar" in preview["variants"]["uz"]
    assert "Долгий равномерный" in preview["variants"]["ru"]


# --- 2. free-text broadcasts in three languages ----------------------------
async def test_each_client_receives_their_own_language(client, auth, monkeypatch):
    await add_client(9101, Language.uz)
    await add_client(9102, Language.ru)
    await add_client(9103, Language.en)

    sent: list[tuple[int, str]] = []

    async def fake_send(chat_id, text, **kwargs):
        sent.append((chat_id, text))

    monkeypatch.setattr(broadcast_service.bot, "send_message", fake_send)

    result = await client.post(
        "/api/broadcasts",
        json={
            "segment": "all",
            "message": "Two spots left",
            "message_ru": "Осталось два места",
            "message_uz": "Ikkita joy qoldi",
        },
        headers=auth,
    )
    assert result.status_code == 200, result.text
    assert result.json()["delivered"] == 3

    by_chat = dict(sent)
    assert by_chat[9101] == "Ikkita joy qoldi"
    assert by_chat[9102] == "Осталось два места"
    assert by_chat[9103] == "Two spots left"


async def test_a_missing_language_falls_back_rather_than_sending_nothing(
    client, auth, monkeypatch
):
    await add_client(9201, Language.uz)
    await add_client(9202, Language.ru)

    sent: list[tuple[int, str]] = []

    async def fake_send(chat_id, text, **kwargs):
        sent.append((chat_id, text))

    monkeypatch.setattr(broadcast_service.bot, "send_message", fake_send)

    # Only Uzbek written — Russian readers must still get something.
    await client.post(
        "/api/broadcasts",
        json={"segment": "all", "message_uz": "Ikkita joy qoldi"},
        headers=auth,
    )
    by_chat = dict(sent)
    assert by_chat[9201] == "Ikkita joy qoldi"
    assert by_chat[9202] == "Ikkita joy qoldi"


async def test_a_broadcast_needs_at_least_one_language(client, auth):
    response = await client.post(
        "/api/broadcasts", json={"segment": "all", "message": "   "}, headers=auth
    )
    assert response.status_code == 422
    assert "at least one language" in response.json()["detail"]


async def test_preview_reports_the_language_breakdown(client, auth):
    await add_client(9301, Language.uz)
    await add_client(9302, Language.uz)
    await add_client(9303, Language.ru)

    preview = (
        await client.post(
            "/api/broadcasts/preview",
            json={"segment": "all", "message_uz": "Salom", "message_ru": "Привет"},
            headers=auth,
        )
    ).json()

    assert preview["by_language"] == {"en": 0, "ru": 1, "uz": 2}
    assert preview["variants"]["uz"] == "Salom"
    assert preview["variants"]["ru"] == "Привет"
    assert preview["variants"]["en"] in ("Salom", "Привет"), "English falls back"


async def test_history_records_what_each_language_received(client, auth, monkeypatch):
    await add_client(9401, Language.uz)

    async def fake_send(chat_id, text, **kwargs):
        return None

    monkeypatch.setattr(broadcast_service.bot, "send_message", fake_send)
    await client.post(
        "/api/broadcasts",
        json={"segment": "all", "message": "Hello", "message_uz": "Salom"},
        headers=auth,
    )

    logged = (await client.get("/api/broadcasts", headers=auth)).json()[0]
    assert logged["message"] == "Hello"
    assert logged["message_uz"] == "Salom"


# --- 3. who blocked the bot ------------------------------------------------
async def test_a_block_is_recorded_against_the_client(client, auth, monkeypatch):
    good = await add_client(9501, Language.uz)
    blocked = await add_client(9502, Language.uz)

    async def fake_send(chat_id, text, **kwargs):
        if chat_id == 9502:
            raise TelegramForbiddenError(method=None, message="bot was blocked by the user")

    monkeypatch.setattr(broadcast_service.bot, "send_message", fake_send)

    result = (
        await client.post(
            "/api/broadcasts", json={"segment": "all", "message_uz": "Salom"}, headers=auth
        )
    ).json()

    assert result["delivered"] == 1
    assert result["blocked"] == 1

    async with SessionLocal() as session:
        assert (await session.get(Client, blocked)).bot_blocked is True
        assert (await session.get(Client, blocked)).bot_blocked_at is not None
        assert (await session.get(Client, good)).bot_blocked is False


async def test_the_clients_page_shows_and_filters_blocked(client, auth, monkeypatch):
    await add_client(9601, Language.uz)
    await add_client(9602, Language.uz)

    async def fake_send(chat_id, text, **kwargs):
        if chat_id == 9602:
            raise TelegramForbiddenError(method=None, message="blocked")

    monkeypatch.setattr(broadcast_service.bot, "send_message", fake_send)
    await client.post(
        "/api/broadcasts", json={"segment": "all", "message_uz": "Salom"}, headers=auth
    )

    everyone = (await client.get("/api/clients", headers=auth)).json()
    assert {c["telegram_id"]: c["bot_blocked"] for c in everyone} == {9601: False, 9602: True}

    only_blocked = (await client.get("/api/clients?blocked=true", headers=auth)).json()
    assert [c["telegram_id"] for c in only_blocked] == [9602]


async def test_talking_to_the_bot_again_clears_the_block():
    from app.bot import handlers
    from tests.test_bot_flow import FakeCommand, FakeMessage, FakeUser, make_state

    await add_client(9701, Language.uz)
    async with SessionLocal() as session:
        person = await session.scalar(select(Client).where(Client.telegram_id == 9701))
        await broadcast_service.mark_blocked(session, person)
        await session.commit()
        assert person.bot_blocked is True

    await handlers.cmd_start(
        FakeMessage(from_user=FakeUser(id=9701)), FakeCommand(), make_state(9701)
    )

    async with SessionLocal() as session:
        person = await session.scalar(select(Client).where(Client.telegram_id == 9701))
    assert person.bot_blocked is False
    assert person.bot_blocked_at is None


async def test_a_successful_send_also_clears_a_stale_block(client, auth, monkeypatch):
    person_id = await add_client(9801, Language.uz)
    async with SessionLocal() as session:
        person = await session.get(Client, person_id)
        await broadcast_service.mark_blocked(session, person)
        await session.commit()

    async def fake_send(chat_id, text, **kwargs):
        return None

    monkeypatch.setattr(broadcast_service.bot, "send_message", fake_send)
    await client.post(
        "/api/broadcasts", json={"segment": "all", "message_uz": "Salom"}, headers=auth
    )

    async with SessionLocal() as session:
        assert (await session.get(Client, person_id)).bot_blocked is False


async def test_the_dashboard_flags_blocked_clients(client, auth, monkeypatch):
    await add_client(9901, Language.uz)

    async def fake_send(chat_id, text, **kwargs):
        raise TelegramForbiddenError(method=None, message="blocked")

    monkeypatch.setattr(broadcast_service.bot, "send_message", fake_send)
    await client.post(
        "/api/broadcasts", json={"segment": "all", "message_uz": "Salom"}, headers=auth
    )

    data = (await client.get("/api/dashboard", headers=auth)).json()
    kinds = {a["kind"]: a for a in data["actions"]}
    assert "blocked" in kinds
    assert kinds["blocked"]["count"] == 1


async def test_broadcast_record_counts_blocks_separately(client, auth, monkeypatch):
    await add_client(9911, Language.uz)

    async def fake_send(chat_id, text, **kwargs):
        raise TelegramForbiddenError(method=None, message="blocked")

    monkeypatch.setattr(broadcast_service.bot, "send_message", fake_send)
    await client.post(
        "/api/broadcasts", json={"segment": "all", "message_uz": "Salom"}, headers=auth
    )

    async with SessionLocal() as session:
        record = await session.scalar(select(Broadcast))
    assert record.blocked == 1
    assert record.failed == 1


# --- 4. editing tour details -----------------------------------------------
async def test_editing_a_tour_overrides_the_destination_text(client, auth):
    destination_id = await add_destination()
    tour = (
        await client.post(
            "/api/tours",
            json={"name": "Great Chimgan", "start_date": SOON, "capacity": 10,
                  "price": "500000", "status": "open", "destination_id": destination_id},
            headers=auth,
        )
    ).json()

    edited = await client.patch(
        f"/api/tours/{tour['id']}",
        json={"route_description": "Shortened route because of the snow."},
        headers=auth,
    )
    assert edited.status_code == 200
    assert edited.json()["route_inherited"] is False
    assert edited.json()["resolved_route_description"] == "Shortened route because of the snow."

    async with SessionLocal() as session:
        row = await session.get(Tour, tour["id"])
        await session.refresh(row, ["destination"])
        assert "Shortened route" in texts.tour_card(row, 5, Language.uz)


async def test_clearing_a_tour_override_returns_to_the_destination(client, auth):
    destination_id = await add_destination()
    tour = (
        await client.post(
            "/api/tours",
            json={"name": "Great Chimgan", "start_date": SOON, "capacity": 10,
                  "price": "500000", "status": "open", "destination_id": destination_id,
                  "route_description": "One-off wording."},
            headers=auth,
        )
    ).json()
    assert tour["route_inherited"] is False

    cleared = await client.patch(
        f"/api/tours/{tour['id']}", json={"route_description": None}, headers=auth
    )
    assert cleared.json()["route_inherited"] is True
    assert cleared.json()["resolved_route_description"].startswith("A long steady climb")


async def test_every_editable_field_actually_saves(client, auth):
    tour = (
        await client.post(
            "/api/tours",
            json={"name": "Original", "start_date": SOON, "capacity": 10,
                  "price": "500000", "status": "draft"},
            headers=auth,
        )
    ).json()

    later = (date.today() + timedelta(days=40)).isoformat()
    edited = (
        await client.patch(
            f"/api/tours/{tour['id']}",
            json={
                "name": "Renamed",
                "start_date": later,
                "end_date": later,
                "capacity": 22,
                "price": "777000",
                "currency": "USD",
                "difficulty": "hard",
                "status": "open",
                "meeting_point": "Behind the bus stop",
                "what_to_bring": "Everything",
                "route_description": "New route",
            },
            headers=auth,
        )
    ).json()

    assert edited["name"] == "Renamed"
    assert edited["start_date"] == later
    assert edited["capacity"] == 22
    assert edited["price"] == "777000.00"
    assert edited["currency"] == "USD"
    assert edited["difficulty"] == "hard"
    assert edited["status"] == "open"
    assert edited["resolved_meeting_point"] == "Behind the bus stop"
    assert edited["resolved_what_to_bring"] == "Everything"
    assert edited["spots_left"] == 22


async def test_a_completed_tour_can_still_be_corrected(client, auth):
    """Fixing a typo after the fact must not be blocked."""
    tour = (
        await client.post(
            "/api/tours",
            json={"name": "Typo", "start_date": SOON, "capacity": 5,
                  "price": "100000", "status": "open"},
            headers=auth,
        )
    ).json()
    await client.post(f"/api/tours/{tour['id']}/complete", headers=auth)

    edited = await client.patch(
        f"/api/tours/{tour['id']}", json={"name": "Fixed"}, headers=auth
    )
    assert edited.status_code == 200
    assert edited.json()["name"] == "Fixed"
    assert edited.json()["status"] == "completed", "correcting must not reopen it"

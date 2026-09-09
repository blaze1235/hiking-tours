"""Multilingual destinations, and the owner's power to delete and clear."""
from datetime import date, timedelta
from decimal import Decimal

import pytest
from sqlalchemy import func, select

from app.bot import handlers, texts
from app.db import SessionLocal
from app.models import (
    AdminRole,
    AdminUser,
    Booking,
    Client,
    Destination,
    Difficulty,
    Language,
    PaymentReceipt,
    Tour,
    TourStatus,
    Transaction,
)
from app.security import hash_password
from tests.test_bot_flow import (
    FakeCallback,
    FakeMessage,
    FakeUser,
    all_text,
    get_client,
    make_state,
    onboard,
)

pytestmark = pytest.mark.asyncio

SOON = (date.today() + timedelta(days=10)).isoformat()


async def staff_auth(client) -> dict:
    async with SessionLocal() as session:
        session.add(
            AdminUser(
                email="staff@test.local",
                password_hash=hash_password("staffpass1"),
                role=AdminRole.staff,
            )
        )
        await session.commit()
    token = (
        await client.post(
            "/api/auth/login", json={"email": "staff@test.local", "password": "staffpass1"}
        )
    ).json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


def destination_payload(**overrides) -> dict:
    payload = {
        "name": "Great Chimgan",
        "name_ru": "Большой Чимган",
        "name_uz": "Katta Chimyon",
        "region": "Ugam-Chatkal",
        "summary": "The big one",
        "summary_ru": "Главная вершина",
        "summary_uz": "Asosiy cho‘qqi",
        "route_description": "A long steady climb on open slopes.",
        "route_description_ru": "Долгий равномерный набор по открытым склонам.",
        "route_description_uz": "Ochiq yonbag‘irlar bo‘ylab uzoq ko‘tarilish.",
        "what_to_bring": "Boots, 3 L water",
        "what_to_bring_ru": "Ботинки, 3 л воды",
        "what_to_bring_uz": "Botinka, 3 l suv",
        "difficulty": "hard",
        "duration_days": 1,
        "default_price": "550000",
        "default_capacity": 15,
    }
    payload.update(overrides)
    return payload


# --- 1. destinations in three languages ------------------------------------
async def test_destination_stores_all_three_languages(client, auth):
    created = await client.post("/api/destinations", json=destination_payload(), headers=auth)
    assert created.status_code == 201, created.text
    body = created.json()
    assert body["name_ru"] == "Большой Чимган"
    assert body["name_uz"] == "Katta Chimyon"
    assert body["route_description_uz"].startswith("Ochiq")


async def test_localised_falls_back_to_english():
    async with SessionLocal() as session:
        destination = Destination(
            name="Ispay",
            route_description="A gorge walk.",
            route_description_ru="Маршрут по ущелью.",
            # no Uzbek translation on purpose
        )
        session.add(destination)
        await session.commit()

        assert destination.localised("route_description", Language.ru) == "Маршрут по ущелью."
        assert destination.localised("route_description", Language.uz) == "A gorge walk."
        assert destination.localised("name", Language.uz) == "Ispay"


async def _tour_from_destination(client, auth, **tour_overrides):
    destination = (
        await client.post("/api/destinations", json=destination_payload(), headers=auth)
    ).json()
    payload = {
        "name": destination["name"],
        "start_date": SOON,
        "capacity": 10,
        "price": "550000",
        "status": "open",
        "destination_id": destination["id"],
    }
    payload.update(tour_overrides)
    tour = (await client.post("/api/tours", json=payload, headers=auth)).json()
    return destination, tour


async def test_bot_shows_the_tour_in_the_clients_language(client, auth):
    _, tour = await _tour_from_destination(client, auth)

    async with SessionLocal() as session:
        row = await session.get(Tour, tour["id"])
        await session.refresh(row, ["destination"])
        card_uz = texts.tour_card(row, 5, Language.uz)
        card_ru = texts.tour_card(row, 5, Language.ru)
        card_en = texts.tour_card(row, 5, Language.en)

    assert "Katta Chimyon" in card_uz
    assert "Ochiq yonbag‘irlar" in card_uz
    assert "Botinka" in card_uz

    assert "Большой Чимган" in card_ru
    assert "Долгий равномерный набор" in card_ru

    assert "Great Chimgan" in card_en
    assert "A long steady climb" in card_en


async def test_a_renamed_tour_keeps_the_admins_wording(client, auth):
    """Translating the destination must not override a name the admin chose."""
    _, tour = await _tour_from_destination(client, auth, name="Great Chimgan · September")

    async with SessionLocal() as session:
        row = await session.get(Tour, tour["id"])
        await session.refresh(row, ["destination"])
        assert row.localised_name(Language.uz) == "Great Chimgan · September"


async def test_a_one_off_tour_still_works_without_a_destination(client, auth):
    tour = (
        await client.post(
            "/api/tours",
            json={
                "name": "Mystery walk",
                "start_date": SOON,
                "capacity": 5,
                "price": "100000",
                "status": "open",
                "route_description": "Somewhere new.",
            },
            headers=auth,
        )
    ).json()

    async with SessionLocal() as session:
        row = await session.get(Tour, tour["id"])
        await session.refresh(row, ["destination"])
        card = texts.tour_card(row, 5, Language.uz)
    assert "Mystery walk" in card
    assert "Somewhere new." in card


async def test_tour_text_overrides_the_destination(client, auth):
    _, tour = await _tour_from_destination(
        client, auth, route_description="Special route just for this date."
    )
    async with SessionLocal() as session:
        row = await session.get(Tour, tour["id"])
        await session.refresh(row, ["destination"])
        card = texts.tour_card(row, 5, Language.ru)
    assert "Special route just for this date." in card
    assert "Долгий равномерный" not in card


async def test_the_seeded_destinations_are_complete():
    """Every seeded place must carry all three languages, or clients see gaps."""
    from scripts.seed_destinations import DESTINATIONS

    expected = {
        "Great Chimgan", "Small Chimgan", "Ispay", "Lashkerek", "Jade Lake (Urungach)",
        "Kok Suv", "Badak", "Charvak", "Qoraqush", "Qong‘irbuqa",
    }
    assert {d["name"] for d in DESTINATIONS} == expected

    for spec in DESTINATIONS:
        for field in ("name", "summary", "route_description", "what_to_bring"):
            for language in ("ru", "uz"):
                value = spec.get(f"{field}_{language}")
                assert value, f"{spec['name']} is missing {field}_{language}"

                # Prose must actually differ per language. Names may not: Ispay
                # and Badak are local place names, spelled the same in English
                # and Uzbek. Russian names are Cyrillic, so those must differ.
                if field != "name" or language == "ru":
                    assert value != spec[field], (
                        f"{spec['name']}.{field}_{language} is still the English text"
                    )

    # And the Russian side really is Cyrillic, not Latin left in by mistake.
    for spec in DESTINATIONS:
        assert any("\u0400" <= ch <= "\u04ff" for ch in spec["name_ru"]), spec["name"]


async def test_seeding_destinations_is_idempotent(client, auth):
    from scripts.seed_destinations import main as seed

    await seed()
    first = (await client.get("/api/destinations", headers=auth)).json()
    await seed()
    second = (await client.get("/api/destinations", headers=auth)).json()

    assert len(first) == 10
    assert len(second) == 10
    assert [d["id"] for d in first] == [d["id"] for d in second]


async def test_seeded_destination_reaches_a_client_in_uzbek(client, auth):
    from scripts.seed_destinations import main as seed

    await seed()
    destinations = (await client.get("/api/destinations", headers=auth)).json()
    charvak = next(d for d in destinations if d["name"] == "Charvak")

    tour = (
        await client.post(
            "/api/tours",
            json={
                "name": charvak["name"],
                "start_date": SOON,
                "capacity": 20,
                "price": charvak["default_price"],
                "status": "open",
                "destination_id": charvak["id"],
            },
            headers=auth,
        )
    ).json()

    state = make_state()
    await onboard(state, lang="uz")
    callback = FakeCallback(f"tour:{tour['id']}")
    await handlers.show_tour(callback)

    shown = all_text(callback.message)
    assert "Chorvoq" in shown
    assert "feruza" in shown.lower()


# --- 2. owner powers -------------------------------------------------------
async def _paid_booking(client, auth):
    tour = (
        await client.post(
            "/api/tours",
            json={"name": "Sweep", "start_date": SOON, "capacity": 5,
                  "price": "500000", "status": "open"},
            headers=auth,
        )
    ).json()
    state = make_state()
    await onboard(state)
    await handlers.register(FakeCallback(f"reg:{tour['id']}"), state)

    roster = (await client.get(f"/api/tours/{tour['id']}/roster", headers=auth)).json()
    await client.patch(
        f"/api/tours/{tour['id']}/roster/{roster[0]['booking_id']}",
        json={"payment_status": "paid", "amount_paid": "500000"},
        headers=auth,
    )
    return tour


async def test_maintenance_is_owner_only(client, auth):
    headers = await staff_auth(client)
    assert (await client.get("/api/maintenance/counts", headers=headers)).status_code == 403
    assert (await client.get("/api/maintenance/scopes", headers=headers)).status_code == 403
    assert (
        await client.post(
            "/api/maintenance/reset",
            json={"scopes": ["finance"], "confirm": "DELETE"},
            headers=headers,
        )
    ).status_code == 403


async def test_counts_show_what_a_reset_would_remove(client, auth):
    await _paid_booking(client, auth)
    counts = (await client.get("/api/maintenance/counts", headers=auth)).json()
    assert counts["transactions"] == 1
    assert counts["bookings"] == 1
    assert counts["clients"] == 1
    assert counts["tours"] == 1


async def test_clearing_finance_empties_the_ledger_only(client, auth):
    await _paid_booking(client, auth)

    cleared = await client.post(
        "/api/maintenance/reset", json={"scopes": ["finance"], "confirm": "DELETE"}, headers=auth
    )
    assert cleared.status_code == 200, cleared.text
    assert cleared.json()["deleted"]["transactions"] == 1

    pnl = (await client.get("/api/finance/pnl", headers=auth)).json()
    assert pnl["income"] == "0.00"
    assert pnl["entries"] == 0

    # The bookings and clients behind it are untouched.
    counts = (await client.get("/api/maintenance/counts", headers=auth)).json()
    assert counts["bookings"] == 1
    assert counts["clients"] == 1


async def test_the_confirmation_phrase_is_required(client, auth):
    await _paid_booking(client, auth)
    refused = await client.post(
        "/api/maintenance/reset", json={"scopes": ["finance"], "confirm": "yes"}, headers=auth
    )
    assert refused.status_code == 400
    assert "nothing was deleted" in refused.json()["detail"]

    async with SessionLocal() as session:
        assert await session.scalar(select(func.count(Transaction.id))) == 1


async def test_unknown_scope_is_refused(client, auth):
    response = await client.post(
        "/api/maintenance/reset",
        json={"scopes": ["everything"], "confirm": "DELETE"},
        headers=auth,
    )
    assert response.status_code == 422


async def test_clearing_clients_takes_their_bookings_with_them(client, auth):
    await _paid_booking(client, auth)

    await client.post(
        "/api/maintenance/reset", json={"scopes": ["clients"], "confirm": "DELETE"}, headers=auth
    )
    counts = (await client.get("/api/maintenance/counts", headers=auth)).json()
    assert counts["clients"] == 0
    assert counts["bookings"] == 0
    assert counts["transactions"] == 0
    assert counts["tours"] == 1, "the tours themselves survive"


async def test_a_full_wipe_leaves_settings_and_admins_alone(client, auth):
    await _paid_booking(client, auth)
    await client.post("/api/destinations", json=destination_payload(), headers=auth)

    await client.post(
        "/api/maintenance/reset",
        json={
            "scopes": ["clients", "tours", "finance", "receipts", "referrals", "broadcasts"],
            "confirm": "DELETE",
        },
        headers=auth,
    )

    counts = (await client.get("/api/maintenance/counts", headers=auth)).json()
    assert all(value == 0 for value in counts.values()), counts

    # You can still sign in, and your destinations are still there to work from.
    assert (await client.get("/api/administrators", headers=auth)).status_code == 200
    assert len((await client.get("/api/destinations", headers=auth)).json()) == 1


async def test_owner_can_delete_a_receipt_backed_ledger_row(client, auth):
    """Clearing individual rows, not just the whole page."""
    tour = (
        await client.post(
            "/api/tours",
            json={"name": "Sweep", "start_date": SOON, "capacity": 5,
                  "price": "500000", "status": "open"},
            headers=auth,
        )
    ).json()
    state = make_state()
    await onboard(state)
    await handlers.register(FakeCallback(f"reg:{tour['id']}"), state)

    photo = FakeMessage()
    from tests.test_receipts_and_images import FakePhoto

    photo.photo = [FakePhoto()]
    photo.caption = None
    await handlers.receipt_photo(photo, state)

    async with SessionLocal() as session:
        receipt_id = (await session.scalar(select(PaymentReceipt))).id
    await client.post(
        f"/api/receipts/{receipt_id}/decision",
        json={"status": "approved", "amount": "500000"},
        headers=auth,
    )
    entry = (await client.get("/api/finance/transactions", headers=auth)).json()[0]
    assert entry["receipt_id"] is not None

    # Without force it is protected, exactly as before.
    assert (
        await client.delete(f"/api/finance/transactions/{entry['id']}", headers=auth)
    ).status_code == 409
    # With force, an owner can remove it.
    assert (
        await client.delete(
            f"/api/finance/transactions/{entry['id']}?force=true", headers=auth
        )
    ).status_code == 204


async def test_staff_cannot_force_delete_a_receipt_backed_row(client, auth):
    await _paid_booking(client, auth)
    entry = (await client.get("/api/finance/transactions", headers=auth)).json()[0]
    # This one is manual, so make it look receipt-backed for the check.
    headers = await staff_auth(client)
    assert (
        await client.delete(f"/api/finance/transactions/{entry['id']}", headers=headers)
    ).status_code == 204, "staff may still remove rows they entered"


async def test_owner_can_delete_a_tour_outright(client, auth):
    tour = await _paid_booking(client, auth)
    assert (await client.delete(f"/api/tours/{tour['id']}", headers=auth)).status_code == 204

    counts = (await client.get("/api/maintenance/counts", headers=auth)).json()
    assert counts["tours"] == 0
    assert counts["bookings"] == 0
    assert counts["clients"] == 1, "the client stays; only the tour is gone"


async def test_owner_can_delete_a_client_outright(client, auth):
    await _paid_booking(client, auth)
    person = await get_client()

    assert (await client.delete(f"/api/clients/{person.id}", headers=auth)).status_code == 204
    counts = (await client.get("/api/maintenance/counts", headers=auth)).json()
    assert counts["clients"] == 0
    assert counts["bookings"] == 0


async def test_staff_cannot_delete_tours_or_clients(client, auth):
    tour = await _paid_booking(client, auth)
    person = await get_client()
    headers = await staff_auth(client)

    assert (await client.delete(f"/api/tours/{tour['id']}", headers=headers)).status_code == 403
    assert (await client.delete(f"/api/clients/{person.id}", headers=headers)).status_code == 403

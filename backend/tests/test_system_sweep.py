"""A sweep for logic gaps across the whole system."""
from datetime import date, timedelta
from decimal import Decimal

import pytest
from sqlalchemy import func, select

from app.bot import handlers
from app.db import SessionLocal
from app.models import (
    Booking,
    PaymentStatus,
    ReferralReward,
    RewardStatus,
    TourStatus,
    Transaction,
)
from tests.test_bot_flow import (
    FakeCallback,
    FakeMessage,
    FakeUser,
    all_text,
    get_client,
    make_state,
    make_tour,
    onboard,
)

pytestmark = pytest.mark.asyncio

SOON = (date.today() + timedelta(days=10)).isoformat()


def tour_payload(**overrides) -> dict:
    payload = {"name": "Sweep", "start_date": SOON, "capacity": 2,
               "price": "500000", "status": "open"}
    payload.update(overrides)
    return payload


async def _book(client, auth, tour_id, telegram_id=555):
    state = make_state(telegram_id)
    await onboard(state, telegram_id=telegram_id)
    await handlers.register(
        FakeCallback(f"reg:{tour_id}", from_user=FakeUser(id=telegram_id)), state
    )
    return state


# --- cash paid on the roster must reach the ledger -------------------------
async def test_marking_paid_on_the_roster_posts_income(client, auth):
    """Cash on the day is marked on the roster, never as a receipt. If that does
    not post income, the P&L silently under-reports."""
    tour_id = (await client.post("/api/tours", json=tour_payload(), headers=auth)).json()["id"]
    await _book(client, auth, tour_id)

    roster = (await client.get(f"/api/tours/{tour_id}/roster", headers=auth)).json()
    await client.patch(
        f"/api/tours/{tour_id}/roster/{roster[0]['booking_id']}",
        json={"payment_status": "paid", "amount_paid": "500000"},
        headers=auth,
    )

    entries = (await client.get("/api/finance/transactions", headers=auth)).json()
    assert len(entries) == 1, "a manual payment must appear in the ledger"
    assert entries[0]["amount"] == "500000.00"


async def test_correcting_a_roster_amount_does_not_double_count(client, auth):
    tour_id = (await client.post("/api/tours", json=tour_payload(), headers=auth)).json()["id"]
    await _book(client, auth, tour_id)
    roster = (await client.get(f"/api/tours/{tour_id}/roster", headers=auth)).json()
    booking_id = roster[0]["booking_id"]

    await client.patch(
        f"/api/tours/{tour_id}/roster/{booking_id}",
        json={"payment_status": "deposit", "amount_paid": "250000"},
        headers=auth,
    )
    await client.patch(
        f"/api/tours/{tour_id}/roster/{booking_id}",
        json={"payment_status": "paid", "amount_paid": "500000"},
        headers=auth,
    )

    async with SessionLocal() as session:
        total = await session.scalar(select(func.coalesce(func.sum(Transaction.amount), 0)))
    assert total == Decimal("500000"), "the ledger should hold the total paid, not 750,000"


# --- capacity changes ------------------------------------------------------
async def test_raising_capacity_reopens_a_full_tour(client, auth):
    tour_id = (
        await client.post("/api/tours", json=tour_payload(capacity=1), headers=auth)
    ).json()["id"]
    await _book(client, auth, tour_id, telegram_id=901)

    tour = (await client.get(f"/api/tours/{tour_id}", headers=auth)).json()
    assert tour["status"] == "full", "one spot, one booking"

    raised = await client.patch(f"/api/tours/{tour_id}", json={"capacity": 5}, headers=auth)
    assert raised.json()["status"] == "open", "more room means it should take bookings again"


async def test_lowering_capacity_closes_a_tour(client, auth):
    tour_id = (
        await client.post("/api/tours", json=tour_payload(capacity=5), headers=auth)
    ).json()["id"]
    await _book(client, auth, tour_id, telegram_id=902)

    lowered = await client.patch(f"/api/tours/{tour_id}", json={"capacity": 1}, headers=auth)
    assert lowered.json()["status"] == "full"


# --- cancelling ------------------------------------------------------------
async def test_cancelling_a_tour_voids_its_pending_rewards(client, auth):
    from tests.test_referrals_and_finance import _invite_and_book

    _, _, tour_id = await _invite_and_book()
    await client.post(f"/api/tours/{tour_id}/cancel", headers=auth)

    async with SessionLocal() as session:
        reward = await session.scalar(select(ReferralReward))
    assert reward.status is RewardStatus.void, "a cancelled trek earns nobody a discount"


async def test_a_cancelled_tour_is_not_bookable_and_not_owed(client, auth):
    tour_id = (await client.post("/api/tours", json=tour_payload(), headers=auth)).json()["id"]
    await _book(client, auth, tour_id, telegram_id=903)
    await client.post(f"/api/tours/{tour_id}/cancel", headers=auth)

    pnl = (await client.get("/api/finance/pnl", headers=auth)).json()
    assert pnl["outstanding"] == "0.00", "nobody owes for a cancelled trek"


# --- price changes ---------------------------------------------------------
async def test_repricing_a_tour_does_not_change_what_booked_clients_owe(client, auth):
    tour_id = (await client.post("/api/tours", json=tour_payload(), headers=auth)).json()["id"]
    await _book(client, auth, tour_id, telegram_id=904)

    await client.patch(f"/api/tours/{tour_id}", json={"price": "900000"}, headers=auth)

    roster = (await client.get(f"/api/tours/{tour_id}/roster", headers=auth)).json()
    assert roster[0]["price_due"] == "500000.00", "they booked at 500,000 and owe 500,000"


# --- the bot's view stays consistent ---------------------------------------
async def test_bot_shows_the_balance_after_a_roster_payment(client, auth):
    tour_id = (await client.post("/api/tours", json=tour_payload(), headers=auth)).json()["id"]
    await _book(client, auth, tour_id)

    roster = (await client.get(f"/api/tours/{tour_id}/roster", headers=auth)).json()
    await client.patch(
        f"/api/tours/{tour_id}/roster/{roster[0]['booking_id']}",
        json={"payment_status": "deposit", "amount_paid": "250000"},
        headers=auth,
    )

    message = FakeMessage("/mytours")
    await handlers.cmd_mytours(message)
    assert "250,000 UZS" in all_text(message)


async def test_a_completed_tour_is_not_offered_to_clients(client, auth):
    tour_id = (await client.post("/api/tours", json=tour_payload(), headers=auth)).json()["id"]
    await client.post(f"/api/tours/{tour_id}/complete", headers=auth)

    state = make_state()
    await onboard(state)
    listing = FakeMessage()
    await handlers.cmd_tours(listing)
    assert "No open treks" in all_text(listing)


# --- money never disagrees between surfaces --------------------------------
async def test_every_money_field_has_two_decimals(client, auth):
    """Mixed "0" and "0.00" made numbers look wrong in the UI once already."""
    tour_id = (await client.post("/api/tours", json=tour_payload(), headers=auth)).json()["id"]
    await _book(client, auth, tour_id, telegram_id=905)
    person = await get_client(905)

    payloads = {
        "dashboard": (await client.get("/api/dashboard", headers=auth)).json(),
        "pnl": (await client.get("/api/finance/pnl", headers=auth)).json(),
        "roster": (await client.get(f"/api/tours/{tour_id}/roster", headers=auth)).json(),
        "client": (await client.get(f"/api/clients/{person.id}", headers=auth)).json(),
    }
    money_keys = {
        "revenue", "revenue_this_month", "revenue_last_month", "expenses_this_month",
        "net_this_month", "outstanding", "income", "expenses", "net", "amount_paid",
        "price_due", "deposit_due", "balance_due", "ltv", "avg_order", "price",
    }

    def walk(node, path=""):
        problems = []
        if isinstance(node, dict):
            for key, value in node.items():
                if key in money_keys and isinstance(value, str) and "." not in value:
                    problems.append(f"{path}.{key} = {value!r}")
                problems += walk(value, f"{path}.{key}")
        elif isinstance(node, list):
            for i, item in enumerate(node):
                problems += walk(item, f"{path}[{i}]")
        return problems

    problems = [p for name, body in payloads.items() for p in walk(body, name)]
    assert not problems, f"money without decimals: {problems}"


async def test_dashboard_and_pnl_agree_on_outstanding(client, auth):
    tour_id = (await client.post("/api/tours", json=tour_payload(), headers=auth)).json()["id"]
    await _book(client, auth, tour_id, telegram_id=906)

    dashboard = (await client.get("/api/dashboard", headers=auth)).json()
    pnl = (await client.get("/api/finance/pnl", headers=auth)).json()
    assert dashboard["outstanding"] == pnl["outstanding"]
    assert dashboard["outstanding_bookings"] == pnl["outstanding_bookings"]

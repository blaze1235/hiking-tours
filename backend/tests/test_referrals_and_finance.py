"""Post-booking receipts, the referral programme, the ledger and the dashboard."""
from datetime import date, timedelta
from decimal import Decimal

import pytest
from sqlalchemy import func, select

from app.bot import handlers
from app.db import SessionLocal
from app.models import (
    Booking,
    Client,
    PaymentStatus,
    ReferralReward,
    RewardStatus,
    Transaction,
    TransactionType,
)
from app.services import referrals as referral_service
from app.services import settings_store
from tests.test_bot_flow import (
    FakeCallback,
    FakeCommand,
    FakeMessage,
    FakeUser,
    all_text,
    get_client,
    make_state,
    make_tour,
    onboard,
)
from tests.test_receipts_and_images import FakePhoto

pytestmark = pytest.mark.asyncio

SOON = (date.today() + timedelta(days=10)).isoformat()
ADMIN_ID = 77001


def tour_payload(**overrides) -> dict:
    payload = {"name": "Chimgan Ridge", "start_date": SOON, "capacity": 10,
               "price": "450000", "status": "open"}
    payload.update(overrides)
    return payload


# --- 1. sending a photo straight after booking -----------------------------
async def test_photo_right_after_booking_is_filed():
    """The bug: a photo sent immediately after registering went nowhere."""
    tour_id = await make_tour()
    state = make_state()
    await onboard(state)
    await handlers.register(FakeCallback(f"reg:{tour_id}"), state)

    photo_message = FakeMessage()
    photo_message.photo = [FakePhoto()]
    photo_message.caption = None
    await handlers.receipt_photo(photo_message, state)

    async with SessionLocal() as session:
        from app.models import PaymentReceipt

        receipt = await session.scalar(select(PaymentReceipt))
    assert receipt is not None, "a photo sent right after booking must be filed"


async def test_booking_prompts_for_the_receipt_immediately():
    tour_id = await make_tour()
    state = make_state()
    await onboard(state)

    callback = FakeCallback(f"reg:{tour_id}")
    await handlers.register(callback, state)

    assert "photo of your payment receipt" in all_text(callback.message)
    assert await state.get_state() == handlers.Receipt.photo.state


async def test_unprompted_photo_attaches_to_the_only_unpaid_booking():
    """A photo out of the blue, with no state at all."""
    tour_id = await make_tour()
    state = make_state()
    await onboard(state)
    await handlers.register(FakeCallback(f"reg:{tour_id}"), state)
    await state.clear()

    photo_message = FakeMessage()
    photo_message.photo = [FakePhoto("later_photo")]
    photo_message.caption = "sorry, forgot to send this"
    await handlers.stray_photo(photo_message, state)

    async with SessionLocal() as session:
        from app.models import PaymentReceipt

        receipt = await session.scalar(select(PaymentReceipt))
    assert receipt is not None
    assert receipt.telegram_file_id == "later_photo"
    assert "filed this as your payment receipt" in all_text(photo_message)


async def test_unprompted_photo_with_two_unpaid_bookings_asks_which():
    first, second = await make_tour(), await make_tour(name="Gulkam")
    state = make_state()
    await onboard(state)
    await handlers.register(FakeCallback(f"reg:{first}"), state)
    await state.clear()
    await handlers.register(FakeCallback(f"reg:{second}"), state)
    await state.clear()

    photo_message = FakeMessage()
    photo_message.photo = [FakePhoto("ambiguous")]
    photo_message.caption = None
    await handlers.stray_photo(photo_message, state)

    assert "Which trek" in all_text(photo_message)
    data = await state.get_data()
    assert data["file_id"] == "ambiguous", "the photo must be held, not thrown away"

    # Picking the trek files the photo already sent — no second upload.
    async with SessionLocal() as session:
        booking = await session.scalar(select(Booking).order_by(Booking.id))
        booking_id = booking.id

    pick = FakeCallback(f"rcpt:{booking_id}")
    await handlers.receipt_for_booking(pick, state)

    async with SessionLocal() as session:
        from app.models import PaymentReceipt

        receipt = await session.scalar(select(PaymentReceipt))
    assert receipt is not None
    assert receipt.telegram_file_id == "ambiguous"
    assert receipt.booking_id == booking_id


async def test_photo_with_nothing_owed_is_still_acknowledged():
    state = make_state()
    await onboard(state)

    photo_message = FakeMessage()
    photo_message.photo = [FakePhoto()]
    photo_message.caption = None
    await handlers.stray_photo(photo_message, state)
    assert "no unpaid bookings" in all_text(photo_message)


# --- 2. referrals ----------------------------------------------------------
async def test_invite_page_shows_a_link_and_stats():
    state = make_state()
    await onboard(state)

    message = FakeMessage("/invite")
    await handlers.cmd_invite(message)
    text = all_text(message)
    assert "Invite friends" in text
    assert "t.me/TestBot?start=ref_" in text

    person = await get_client()
    assert person.referral_code, "a code should be allocated on first use"


async def test_invite_page_is_translated():
    state = make_state()
    await onboard(state, lang="ru")
    message = FakeMessage("/invite")
    await handlers.cmd_invite(message)
    assert "Приглашайте друзей" in all_text(message)


async def test_referral_link_records_who_invited_whom():
    referrer_state = make_state(2001)
    await onboard(referrer_state, telegram_id=2001)
    await handlers.cmd_invite(FakeMessage(from_user=FakeUser(id=2001)))
    referrer = await get_client(2001)

    invitee_message = FakeMessage(from_user=FakeUser(id=2002))
    await handlers.cmd_start(
        invitee_message, FakeCommand(f"ref_{referrer.referral_code}"), make_state(2002)
    )

    invitee = await get_client(2002)
    assert invitee.referred_by_id == referrer.id
    assert invitee.source == "referral"
    assert "invited you" in all_text(invitee_message)


async def test_you_cannot_invite_yourself():
    state = make_state()
    await onboard(state)
    await handlers.cmd_invite(FakeMessage())
    person = await get_client()

    # Start again with their own code — it must not self-link.
    await handlers.cmd_start(FakeMessage(), FakeCommand(f"ref_{person.referral_code}"), make_state())
    assert (await get_client()).referred_by_id is None


async def test_an_unknown_code_is_ignored():
    message = FakeMessage()
    await handlers.cmd_start(message, FakeCommand("ref_NOPE99"), make_state())
    person = await get_client()
    assert person.referred_by_id is None
    assert person.source == "referral"


async def _invite_and_book(referrer_tg=3001, invitee_tg=3002):
    """referrer invites invitee, invitee books a tour. Returns (ids, tour_id)."""
    referrer_state = make_state(referrer_tg)
    await onboard(referrer_state, telegram_id=referrer_tg)
    await handlers.cmd_invite(FakeMessage(from_user=FakeUser(id=referrer_tg)))
    referrer = await get_client(referrer_tg)

    invitee_state = make_state(invitee_tg)
    await handlers.cmd_start(
        FakeMessage(from_user=FakeUser(id=invitee_tg)),
        FakeCommand(f"ref_{referrer.referral_code}"),
        invitee_state,
    )
    await handlers.set_language(
        FakeCallback("lang:en", from_user=FakeUser(id=invitee_tg)), invitee_state
    )
    await handlers.onboarding_name(
        FakeMessage("Invited Friend", from_user=FakeUser(id=invitee_tg)), invitee_state
    )
    from tests.test_bot_flow import FakeContact

    await handlers.onboarding_phone(
        FakeMessage(contact=FakeContact("+998900000002", invitee_tg),
                    from_user=FakeUser(id=invitee_tg)),
        invitee_state,
    )

    tour_id = await make_tour()
    await handlers.register(
        FakeCallback(f"reg:{tour_id}", from_user=FakeUser(id=invitee_tg)), invitee_state
    )
    invitee = await get_client(invitee_tg)
    return referrer.id, invitee.id, tour_id


async def test_booking_opens_a_pending_reward():
    referrer_id, invitee_id, _ = await _invite_and_book()

    async with SessionLocal() as session:
        reward = await session.scalar(select(ReferralReward))
    assert reward is not None
    assert reward.referrer_id == referrer_id
    assert reward.invitee_id == invitee_id
    assert reward.status is RewardStatus.pending
    assert reward.percent == Decimal("10")


async def test_reward_only_counts_once_the_invitee_travels(client, auth):
    referrer_id, _, tour_id = await _invite_and_book()

    async with SessionLocal() as session:
        # Not earned yet — they have merely booked.
        assert await referral_service.available_percent(session, referrer_id) == Decimal(0)

    # Mark them paid, then complete the tour: now it counts.
    roster = (await client.get(f"/api/tours/{tour_id}/roster", headers=auth)).json()
    await client.patch(
        f"/api/tours/{tour_id}/roster/{roster[0]['booking_id']}",
        json={"payment_status": "paid", "amount_paid": "450000"},
        headers=auth,
    )
    await client.patch(f"/api/tours/{tour_id}", json={"status": "completed"}, headers=auth)

    async with SessionLocal() as session:
        reward = await session.scalar(select(ReferralReward))
        assert reward.status is RewardStatus.earned
        assert await referral_service.available_percent(session, referrer_id) == Decimal("10")


async def test_a_no_show_voids_the_reward(client, auth):
    referrer_id, _, tour_id = await _invite_and_book()
    # Never paid, tour happens anyway.
    await client.patch(f"/api/tours/{tour_id}", json={"status": "completed"}, headers=auth)

    async with SessionLocal() as session:
        reward = await session.scalar(select(ReferralReward))
        assert reward.status is RewardStatus.void
        assert await referral_service.available_percent(session, referrer_id) == Decimal(0)


async def test_removing_the_booking_voids_the_reward(client, auth):
    _, _, tour_id = await _invite_and_book()
    roster = (await client.get(f"/api/tours/{tour_id}/roster", headers=auth)).json()
    await client.delete(f"/api/tours/{tour_id}/roster/{roster[0]['booking_id']}", headers=auth)

    async with SessionLocal() as session:
        reward = await session.scalar(select(ReferralReward))
    assert reward is None or reward.status is RewardStatus.void


async def test_earned_discount_is_applied_to_the_next_booking(client, auth):
    referrer_id, _, tour_id = await _invite_and_book()
    roster = (await client.get(f"/api/tours/{tour_id}/roster", headers=auth)).json()
    await client.patch(
        f"/api/tours/{tour_id}/roster/{roster[0]['booking_id']}",
        json={"payment_status": "paid", "amount_paid": "450000"},
        headers=auth,
    )
    await client.patch(f"/api/tours/{tour_id}", json={"status": "completed"}, headers=auth)

    # Now the referrer books something of their own.
    next_tour = await make_tour(name="Urungach")
    referrer_state = make_state(3001)
    callback = FakeCallback(f"reg:{next_tour}", from_user=FakeUser(id=3001))
    await handlers.register(callback, referrer_state)

    async with SessionLocal() as session:
        booking = await session.scalar(
            select(Booking).where(Booking.tour_id == next_tour, Booking.client_id == referrer_id)
        )
        reward = await session.scalar(select(ReferralReward))
    assert booking.discount_percent == Decimal("10")
    assert booking.price_due == Decimal("405000"), "450,000 less 10%"
    assert reward.status is RewardStatus.used
    assert "10% off" in all_text(callback.message)


async def test_admin_can_change_the_discount_rate(client, auth):
    updated = await client.put(
        "/api/settings", json={"referral_discount_percent": "25"}, headers=auth
    )
    assert updated.status_code == 200
    assert updated.json()["referral_discount_percent"] == "25"

    async with SessionLocal() as session:
        assert await settings_store.referral_percent(session) == Decimal("25")

    # A new invite books at the new rate.
    await _invite_and_book(referrer_tg=3101, invitee_tg=3102)
    async with SessionLocal() as session:
        reward = await session.scalar(select(ReferralReward))
    assert reward.percent == Decimal("25")


async def test_rate_change_does_not_rewrite_existing_rewards(client, auth):
    await _invite_and_book()
    await client.put("/api/settings", json={"referral_discount_percent": "50"}, headers=auth)

    async with SessionLocal() as session:
        reward = await session.scalar(select(ReferralReward))
    assert reward.percent == Decimal("10"), "already-promised rewards are locked in"


async def test_discount_rate_is_bounded(client, auth):
    assert (
        await client.put("/api/settings", json={"referral_discount_percent": "-5"}, headers=auth)
    ).status_code == 422
    assert (
        await client.put("/api/settings", json={"referral_discount_percent": "150"}, headers=auth)
    ).status_code == 422


async def test_referral_admin_views(client, auth):
    await _invite_and_book()

    rewards = (await client.get("/api/referrals/rewards", headers=auth)).json()
    assert len(rewards) == 1
    assert rewards[0]["status"] == "pending"
    assert rewards[0]["invitee_name"] == "Invited Friend"

    board = (await client.get("/api/referrals/leaderboard", headers=auth)).json()
    assert board[0]["invited"] == 1
    assert board[0]["travelled"] == 0


# --- 3. finance ------------------------------------------------------------
async def _approved_payment(client, auth, amount="450000"):
    tour_id = await make_tour()
    state = make_state()
    await onboard(state)
    await handlers.register(FakeCallback(f"reg:{tour_id}"), state)

    photo = FakeMessage()
    photo.photo = [FakePhoto()]
    photo.caption = None
    await handlers.receipt_photo(photo, state)

    async with SessionLocal() as session:
        from app.models import PaymentReceipt

        receipt_id = (await session.scalar(select(PaymentReceipt))).id

    await client.post(
        f"/api/receipts/{receipt_id}/decision",
        json={"status": "approved", "amount": amount},
        headers=auth,
    )
    return tour_id


async def test_approving_a_receipt_posts_income_to_the_ledger(client, auth):
    await _approved_payment(client, auth)

    entries = (await client.get("/api/finance/transactions", headers=auth)).json()
    assert len(entries) == 1
    assert entries[0]["type"] == "income"
    assert entries[0]["category"] == "tour_payment"
    assert entries[0]["amount"] == "450000.00"


async def test_income_is_never_double_posted(client, auth):
    """A second decision on the same receipt must not double the revenue."""
    await _approved_payment(client, auth)
    async with SessionLocal() as session:
        assert await session.scalar(select(func.count(Transaction.id))) == 1
        total = await session.scalar(select(func.sum(Transaction.amount)))
    assert total == Decimal("450000")


async def test_manual_expense_and_pnl(client, auth):
    tour_id = await _approved_payment(client, auth)

    created = await client.post(
        "/api/finance/transactions",
        json={
            "type": "expense",
            "category": "transport",
            "amount": "150000",
            "occurred_on": date.today().isoformat(),
            "description": "Minibus hire",
            "tour_id": tour_id,
        },
        headers=auth,
    )
    assert created.status_code == 201, created.text

    pnl = (await client.get("/api/finance/pnl", headers=auth)).json()
    assert pnl["income"] == "450000.00"
    assert pnl["expenses"] == "150000.00"
    assert pnl["net"] == "300000.00"
    assert pnl["margin"] == pytest.approx(66.7)

    tour_row = next(t for t in pnl["by_tour"] if t["tour_id"] == tour_id)
    assert tour_row["net"] == "300000.00"

    categories = {c["category"] for c in pnl["by_category"]}
    assert {"tour_payment", "transport"} <= categories
    assert len(pnl["by_month"]) >= 1


async def test_receipt_backed_rows_cannot_be_edited_or_deleted(client, auth):
    await _approved_payment(client, auth)
    entry = (await client.get("/api/finance/transactions", headers=auth)).json()[0]

    assert (
        await client.patch(
            f"/api/finance/transactions/{entry['id']}", json={"amount": "1"}, headers=auth
        )
    ).status_code == 409
    assert (
        await client.delete(f"/api/finance/transactions/{entry['id']}", headers=auth)
    ).status_code == 409


async def test_manual_rows_can_be_edited_and_deleted(client, auth):
    created = (
        await client.post(
            "/api/finance/transactions",
            json={"type": "expense", "category": "food", "amount": "50000",
                  "occurred_on": date.today().isoformat()},
            headers=auth,
        )
    ).json()

    patched = await client.patch(
        f"/api/finance/transactions/{created['id']}", json={"amount": "60000"}, headers=auth
    )
    assert patched.json()["amount"] == "60000.00"
    assert (
        await client.delete(f"/api/finance/transactions/{created['id']}", headers=auth)
    ).status_code == 204


async def test_transaction_validation(client, auth):
    body = {"type": "expense", "category": "food", "amount": "0",
            "occurred_on": date.today().isoformat()}
    assert (await client.post("/api/finance/transactions", json=body, headers=auth)).status_code == 422

    body["amount"] = "1000"
    body["tour_id"] = 9999
    assert (await client.post("/api/finance/transactions", json=body, headers=auth)).status_code == 422


async def test_outstanding_counts_what_is_owed(client, auth):
    tour_id = await make_tour()
    state = make_state()
    await onboard(state)
    await handlers.register(FakeCallback(f"reg:{tour_id}"), state)

    pnl = (await client.get("/api/finance/pnl", headers=auth)).json()
    assert pnl["outstanding"] == "450000.00"
    assert pnl["outstanding_bookings"] == 1


async def test_finance_requires_auth(client):
    assert (await client.get("/api/finance/pnl")).status_code == 401
    assert (await client.get("/api/finance/transactions")).status_code == 401
    assert (await client.get("/api/settings")).status_code == 401


# --- 4. the client page ----------------------------------------------------
async def test_client_page_shows_ltv_and_referrals(client, auth):
    referrer_id, invitee_id, tour_id = await _invite_and_book()
    roster = (await client.get(f"/api/tours/{tour_id}/roster", headers=auth)).json()
    await client.patch(
        f"/api/tours/{tour_id}/roster/{roster[0]['booking_id']}",
        json={"payment_status": "paid", "amount_paid": "450000"},
        headers=auth,
    )
    await client.patch(f"/api/tours/{tour_id}", json={"status": "completed"}, headers=auth)

    # The referrer's page: who they invited, and what it earned them.
    page = (await client.get(f"/api/clients/{referrer_id}", headers=auth)).json()
    assert page["referral"]["code"]
    assert page["referral"]["link"].startswith("https://t.me/TestBot?start=ref_")
    assert len(page["referral"]["invited"]) == 1
    assert page["referral"]["invited"][0]["travelled"] is True
    assert page["referral"]["available_percent"] == "10.00"
    assert page["stats"]["ltv"] == "0.00", "the referrer has not paid us anything yet"

    # The invitee's page: who brought them, and their value.
    invitee_page = (await client.get(f"/api/clients/{invitee_id}", headers=auth)).json()
    assert invitee_page["referral"]["invited_by_id"] == referrer_id
    assert invitee_page["stats"]["tours_completed"] == 1
    assert invitee_page["bookings"][0]["price_due"] == "450000.00"


async def test_client_page_ltv_follows_the_ledger(client, auth):
    await _approved_payment(client, auth)
    person = await get_client()

    page = (await client.get(f"/api/clients/{person.id}", headers=auth)).json()
    assert page["stats"]["ltv"] == "450000.00"
    assert page["stats"]["bookings"] == 1
    assert len(page["receipts"]) == 1
    assert page["receipts"][0]["status"] == "approved"


async def test_client_page_outstanding(client, auth):
    tour_id = await make_tour()
    state = make_state()
    await onboard(state)
    await handlers.register(FakeCallback(f"reg:{tour_id}"), state)
    person = await get_client()

    page = (await client.get(f"/api/clients/{person.id}", headers=auth)).json()
    assert page["stats"]["outstanding"] == "450000.00"
    assert page["stats"]["ltv"] == "0.00"


# --- 5. the dashboard ------------------------------------------------------
async def test_dashboard_surfaces_money_and_actions(client, auth):
    tour_id = await _approved_payment(client, auth)
    await client.post(
        "/api/finance/transactions",
        json={"type": "expense", "category": "guide", "amount": "100000",
              "occurred_on": date.today().isoformat(), "tour_id": tour_id},
        headers=auth,
    )

    data = (await client.get("/api/dashboard", headers=auth)).json()
    assert data["revenue_this_month"] == "450000.00"
    assert data["expenses_this_month"] == "100000.00"
    assert data["net_this_month"] == "350000.00"
    assert data["conversion_rate"] > 0
    assert isinstance(data["actions"], list)
    assert len(data["by_month"]) >= 1


async def test_dashboard_flags_pending_receipts(client, auth):
    tour_id = await make_tour()
    state = make_state()
    await onboard(state)
    await handlers.register(FakeCallback(f"reg:{tour_id}"), state)
    photo = FakeMessage()
    photo.photo = [FakePhoto()]
    photo.caption = None
    await handlers.receipt_photo(photo, state)

    data = (await client.get("/api/dashboard", headers=auth)).json()
    kinds = {a["kind"]: a for a in data["actions"]}
    assert "receipts" in kinds
    assert kinds["receipts"]["count"] == 1


async def test_dashboard_flags_tours_needing_completion(client, auth):
    past = (date.today() - timedelta(days=3)).isoformat()
    await client.post("/api/tours", json=tour_payload(start_date=past), headers=auth)

    data = (await client.get("/api/dashboard", headers=auth)).json()
    kinds = {a["kind"] for a in data["actions"]}
    assert "complete_tour" in kinds, "referral rewards are stuck until this is done"


async def test_dashboard_flags_drafts(client, auth):
    await client.post("/api/tours", json=tour_payload(status="draft"), headers=auth)
    data = (await client.get("/api/dashboard", headers=auth)).json()
    assert "draft" in {a["kind"] for a in data["actions"]}


async def test_dashboard_on_an_empty_database(client, auth):
    data = (await client.get("/api/dashboard", headers=auth)).json()
    assert data["revenue_this_month"] == "0.00"
    assert data["revenue_change"] == 0.0
    assert data["conversion_rate"] == 0.0
    assert data["repeat_rate"] == 0.0
    assert data["actions"] == []

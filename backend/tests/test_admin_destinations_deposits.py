"""Administrators, destinations, the finish button, and the 50/50 payment rule."""
from datetime import date, timedelta
from decimal import Decimal

import pytest
from sqlalchemy import func, select

from app.bot import handlers
from app.db import SessionLocal
from app.models import (
    AdminRole,
    AdminUser,
    Booking,
    PaymentReceipt,
    PaymentStatus,
    ReferralReward,
    RewardStatus,
    Transaction,
)
from app.security import hash_password
from app.services import settings_store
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
from tests.test_receipts_and_images import FakePhoto

pytestmark = pytest.mark.asyncio

SOON = (date.today() + timedelta(days=10)).isoformat()
ADMIN_ID = 77001


def tour_payload(**overrides) -> dict:
    payload = {"name": "Chimgan Ridge", "start_date": SOON, "capacity": 10,
               "price": "500000", "status": "open"}
    payload.update(overrides)
    return payload


async def staff_token(client) -> str:
    async with SessionLocal() as session:
        session.add(
            AdminUser(
                email="staff@test.local",
                password_hash=hash_password("staffpass1"),
                role=AdminRole.staff,
            )
        )
        await session.commit()
    response = await client.post(
        "/api/auth/login", json={"email": "staff@test.local", "password": "staffpass1"}
    )
    return response.json()["access_token"]


# --- 1. administrators -----------------------------------------------------
async def test_owner_can_add_and_list_staff(client, auth):
    created = await client.post(
        "/api/administrators",
        json={"email": "guide@club.uz", "password": "mountain99", "full_name": "Bek",
              "role": "staff"},
        headers=auth,
    )
    assert created.status_code == 201, created.text
    assert created.json()["role"] == "staff"
    assert created.json()["is_active"] is True

    listed = (await client.get("/api/administrators", headers=auth)).json()
    assert {a["email"] for a in listed} == {"admin@test.local", "guide@club.uz"}


async def test_new_staff_can_actually_sign_in(client, auth):
    await client.post(
        "/api/administrators",
        json={"email": "guide@club.uz", "password": "mountain99", "role": "staff"},
        headers=auth,
    )
    signed_in = await client.post(
        "/api/auth/login", json={"email": "guide@club.uz", "password": "mountain99"}
    )
    assert signed_in.status_code == 200
    assert signed_in.json()["email"] == "guide@club.uz"


async def test_login_records_last_seen(client, auth):
    listed = (await client.get("/api/administrators", headers=auth)).json()
    assert listed[0]["last_login_at"] is not None


async def test_duplicate_and_weak_passwords_rejected(client, auth):
    body = {"email": "guide@club.uz", "password": "mountain99", "role": "staff"}
    assert (await client.post("/api/administrators", json=body, headers=auth)).status_code == 201
    assert (await client.post("/api/administrators", json=body, headers=auth)).status_code == 409

    weak = {"email": "other@club.uz", "password": "short", "role": "staff"}
    assert (await client.post("/api/administrators", json=weak, headers=auth)).status_code == 422


async def test_deactivated_staff_cannot_sign_in(client, auth):
    created = (
        await client.post(
            "/api/administrators",
            json={"email": "guide@club.uz", "password": "mountain99", "role": "staff"},
            headers=auth,
        )
    ).json()

    await client.patch(
        f"/api/administrators/{created['id']}", json={"is_active": False}, headers=auth
    )
    blocked = await client.post(
        "/api/auth/login", json={"email": "guide@club.uz", "password": "mountain99"}
    )
    assert blocked.status_code == 401


async def test_password_reset_works(client, auth):
    created = (
        await client.post(
            "/api/administrators",
            json={"email": "guide@club.uz", "password": "mountain99", "role": "staff"},
            headers=auth,
        )
    ).json()

    await client.post(
        f"/api/administrators/{created['id']}/password",
        json={"password": "newpassword1"},
        headers=auth,
    )
    assert (
        await client.post(
            "/api/auth/login", json={"email": "guide@club.uz", "password": "mountain99"}
        )
    ).status_code == 401
    assert (
        await client.post(
            "/api/auth/login", json={"email": "guide@club.uz", "password": "newpassword1"}
        )
    ).status_code == 200


async def test_staff_cannot_manage_administrators(client, auth):
    token = await staff_token(client)
    staff_auth = {"Authorization": f"Bearer {token}"}

    assert (await client.get("/api/administrators", headers=staff_auth)).status_code == 403
    assert (
        await client.post(
            "/api/administrators",
            json={"email": "x@y.uz", "password": "password12"},
            headers=staff_auth,
        )
    ).status_code == 403
    # But they can still see themselves and run the business.
    assert (await client.get("/api/administrators/me", headers=staff_auth)).status_code == 200
    assert (await client.get("/api/tours", headers=staff_auth)).status_code == 200


async def test_staff_can_change_their_own_password_only(client, auth):
    token = await staff_token(client)
    staff_auth = {"Authorization": f"Bearer {token}"}
    me = (await client.get("/api/administrators/me", headers=staff_auth)).json()
    owner = (await client.get("/api/administrators", headers=auth)).json()[0]

    assert (
        await client.post(
            f"/api/administrators/{me['id']}/password",
            json={"password": "brandnew123"},
            headers=staff_auth,
        )
    ).status_code == 200
    assert (
        await client.post(
            f"/api/administrators/{owner['id']}/password",
            json={"password": "hijacked123"},
            headers=staff_auth,
        )
    ).status_code == 403


async def test_you_cannot_lock_yourself_out(client, auth):
    me = (await client.get("/api/administrators", headers=auth)).json()[0]

    assert (
        await client.patch(
            f"/api/administrators/{me['id']}", json={"is_active": False}, headers=auth
        )
    ).status_code == 409
    assert (await client.delete(f"/api/administrators/{me['id']}", headers=auth)).status_code == 409


async def test_the_last_owner_cannot_be_demoted(client, auth):
    owner = (await client.get("/api/administrators", headers=auth)).json()[0]
    response = await client.patch(
        f"/api/administrators/{owner['id']}", json={"role": "staff"}, headers=auth
    )
    assert response.status_code == 409
    assert "at least one active owner" in response.json()["detail"]


async def test_a_second_owner_can_be_removed(client, auth):
    second = (
        await client.post(
            "/api/administrators",
            json={"email": "co@club.uz", "password": "password12", "role": "owner"},
            headers=auth,
        )
    ).json()
    assert (await client.delete(f"/api/administrators/{second['id']}", headers=auth)).status_code == 204


# --- 2. the finish button --------------------------------------------------
async def test_complete_button_closes_a_tour(client, auth):
    tour_id = (await client.post("/api/tours", json=tour_payload(), headers=auth)).json()["id"]
    done = await client.post(f"/api/tours/{tour_id}/complete", headers=auth)
    assert done.status_code == 200
    assert done.json()["status"] == "completed"


async def test_complete_settles_referral_rewards(client, auth):
    from tests.test_referrals_and_finance import _invite_and_book

    referrer_id, _, tour_id = await _invite_and_book()
    roster = (await client.get(f"/api/tours/{tour_id}/roster", headers=auth)).json()
    await client.patch(
        f"/api/tours/{tour_id}/roster/{roster[0]['booking_id']}",
        json={"payment_status": "paid", "amount_paid": "450000"},
        headers=auth,
    )

    await client.post(f"/api/tours/{tour_id}/complete", headers=auth)
    async with SessionLocal() as session:
        reward = await session.scalar(select(ReferralReward))
    assert reward.status is RewardStatus.earned


async def test_completing_twice_is_refused(client, auth):
    tour_id = (await client.post("/api/tours", json=tour_payload(), headers=auth)).json()["id"]
    await client.post(f"/api/tours/{tour_id}/complete", headers=auth)
    again = await client.post(f"/api/tours/{tour_id}/complete", headers=auth)
    assert again.status_code == 409


async def test_a_cancelled_tour_cannot_be_completed(client, auth):
    tour_id = (await client.post("/api/tours", json=tour_payload(), headers=auth)).json()["id"]
    await client.post(f"/api/tours/{tour_id}/cancel", headers=auth)
    assert (await client.post(f"/api/tours/{tour_id}/complete", headers=auth)).status_code == 409


# --- 3. destinations -------------------------------------------------------
def destination_payload(**overrides) -> dict:
    payload = {
        "name": "Chimgan",
        "region": "Tashkent region",
        "summary": "Classic ridge day hike",
        "route_description": "Beldersay chairlift up, ridge traverse, forest descent.",
        "what_to_bring": "Boots, 2 L water, windbreaker",
        "difficulty": "moderate",
        "duration_days": 1,
        "default_price": "450000",
        "default_capacity": 20,
    }
    payload.update(overrides)
    return payload


async def test_destination_crud(client, auth):
    created = await client.post("/api/destinations", json=destination_payload(), headers=auth)
    assert created.status_code == 201, created.text
    destination = created.json()
    assert destination["route_description"].startswith("Beldersay")
    assert destination["tours_count"] == 0

    patched = await client.patch(
        f"/api/destinations/{destination['id']}", json={"region": "Chatkal"}, headers=auth
    )
    assert patched.json()["region"] == "Chatkal"

    assert (
        await client.delete(f"/api/destinations/{destination['id']}", headers=auth)
    ).status_code == 204


async def test_duplicate_destination_name_rejected(client, auth):
    assert (
        await client.post("/api/destinations", json=destination_payload(), headers=auth)
    ).status_code == 201
    assert (
        await client.post("/api/destinations", json=destination_payload(), headers=auth)
    ).status_code == 409


async def test_tour_can_be_built_from_a_destination(client, auth):
    destination = (
        await client.post("/api/destinations", json=destination_payload(), headers=auth)
    ).json()

    tour = (
        await client.post(
            "/api/tours",
            json=tour_payload(
                destination_id=destination["id"],
                route_description=destination["route_description"],
                what_to_bring=destination["what_to_bring"],
            ),
            headers=auth,
        )
    ).json()
    assert tour["destination_id"] == destination["id"]
    assert tour["destination_name"] == "Chimgan"
    assert tour["route_description"].startswith("Beldersay")

    listed = (await client.get("/api/destinations", headers=auth)).json()
    assert listed[0]["tours_count"] == 1


async def test_destination_in_use_cannot_be_deleted(client, auth):
    destination = (
        await client.post("/api/destinations", json=destination_payload(), headers=auth)
    ).json()
    await client.post(
        "/api/tours", json=tour_payload(destination_id=destination["id"]), headers=auth
    )

    response = await client.delete(f"/api/destinations/{destination['id']}", headers=auth)
    assert response.status_code == 409
    assert "Deactivate" in response.json()["detail"]


async def test_unknown_destination_rejected(client, auth):
    assert (
        await client.post("/api/tours", json=tour_payload(destination_id=4242), headers=auth)
    ).status_code == 422


async def test_inactive_destination_hidden_from_picker(client, auth):
    destination = (
        await client.post("/api/destinations", json=destination_payload(), headers=auth)
    ).json()
    await client.patch(
        f"/api/destinations/{destination['id']}", json={"is_active": False}, headers=auth
    )
    assert (
        await client.get("/api/destinations?include_inactive=false", headers=auth)
    ).json() == []


# --- 4. the 50/50 rule -----------------------------------------------------
async def _booked(price="500000"):
    tour_id = await make_tour(price=Decimal(price))
    state = make_state()
    await onboard(state)
    await handlers.register(FakeCallback(f"reg:{tour_id}"), state)
    return tour_id, state


async def _send_receipt(state):
    photo = FakeMessage()
    photo.photo = [FakePhoto()]
    photo.caption = None
    await handlers.receipt_photo(photo, state)
    async with SessionLocal() as session:
        return (
            await session.scalar(
                select(PaymentReceipt).order_by(PaymentReceipt.id.desc())
            )
        ).id


async def test_deposit_defaults_to_half(client, auth):
    async with SessionLocal() as session:
        assert await settings_store.deposit_percent(session) == Decimal("50")


async def test_booking_confirmation_asks_for_half():
    tour_id, state = await _booked()
    # Re-register a second client to capture a fresh confirmation message.
    state2 = make_state(8801)
    await onboard(state2, telegram_id=8801)
    callback = FakeCallback(f"reg:{tour_id}", from_user=FakeUser(id=8801))
    await handlers.register(callback, state2)

    text = all_text(callback.message)
    assert "250,000 UZS" in text, "half of 500,000 should be asked for up front"
    assert "50%" in text


async def test_half_payment_marks_deposit_not_paid(client, auth):
    _, state = await _booked()
    receipt_id = await _send_receipt(state)

    await client.post(
        f"/api/receipts/{receipt_id}/decision",
        json={"status": "approved", "amount": "250000"},
        headers=auth,
    )
    async with SessionLocal() as session:
        booking = await session.scalar(select(Booking))
    assert booking.payment_status is PaymentStatus.deposit
    assert booking.amount_paid == Decimal("250000")
    assert booking.balance_due == Decimal("250000")


async def test_second_half_adds_up_to_paid(client, auth):
    """The bug this guards: the second payment must not overwrite the first."""
    _, state = await _booked()
    first = await _send_receipt(state)
    await client.post(
        f"/api/receipts/{first}/decision",
        json={"status": "approved", "amount": "250000"},
        headers=auth,
    )

    await handlers.start_receipt(FakeMessage(), state)
    second = await _send_receipt(state)
    await client.post(
        f"/api/receipts/{second}/decision",
        json={"status": "approved", "amount": "250000"},
        headers=auth,
    )

    async with SessionLocal() as session:
        booking = await session.scalar(select(Booking))
        total = await session.scalar(select(func.sum(Transaction.amount)))
        entries = await session.scalar(select(func.count(Transaction.id)))
    assert booking.amount_paid == Decimal("500000"), "250k + 250k, not the last one only"
    assert booking.payment_status is PaymentStatus.paid
    assert booking.balance_due == Decimal(0)
    assert entries == 2, "each half is its own ledger entry"
    assert total == Decimal("500000")


async def test_under_the_deposit_stays_unpaid(client, auth):
    _, state = await _booked()
    receipt_id = await _send_receipt(state)
    await client.post(
        f"/api/receipts/{receipt_id}/decision",
        json={"status": "approved", "amount": "100000"},
        headers=auth,
    )
    async with SessionLocal() as session:
        booking = await session.scalar(select(Booking))
    assert booking.payment_status is PaymentStatus.unpaid
    assert booking.amount_paid == Decimal("100000")


async def test_telegram_deposit_button_uses_the_configured_split(client, auth):
    _, state = await _booked()
    receipt_id = await _send_receipt(state)

    await handlers.review_receipt(
        FakeCallback(f"dep:{receipt_id}", from_user=FakeUser(id=ADMIN_ID))
    )
    async with SessionLocal() as session:
        booking = await session.scalar(select(Booking))
    assert booking.amount_paid == Decimal("250000")
    assert booking.payment_status is PaymentStatus.deposit


async def test_admin_can_change_the_split(client, auth):
    updated = await client.put("/api/settings", json={"deposit_percent": "30"}, headers=auth)
    assert updated.status_code == 200
    assert updated.json()["deposit_percent"] == "30"

    _, state = await _booked()
    receipt_id = await _send_receipt(state)
    await client.post(
        f"/api/receipts/{receipt_id}/decision",
        json={"status": "approved", "amount": "150000"},
        headers=auth,
    )
    async with SessionLocal() as session:
        booking = await session.scalar(select(Booking))
    assert booking.payment_status is PaymentStatus.deposit, "150k is 30% of 500k"


async def test_split_is_bounded(client, auth):
    assert (
        await client.put("/api/settings", json={"deposit_percent": "0"}, headers=auth)
    ).status_code == 422
    assert (
        await client.put("/api/settings", json={"deposit_percent": "101"}, headers=auth)
    ).status_code == 422


async def test_settings_update_accepts_one_field(client, auth):
    response = await client.put("/api/settings", json={"deposit_percent": "40"}, headers=auth)
    assert response.status_code == 200
    # The other setting keeps its value rather than being reset.
    assert response.json()["referral_discount_percent"] == "10"
    assert (await client.put("/api/settings", json={}, headers=auth)).status_code == 422


async def test_roster_shows_the_split(client, auth):
    tour_id, state = await _booked()
    receipt_id = await _send_receipt(state)
    await client.post(
        f"/api/receipts/{receipt_id}/decision",
        json={"status": "approved", "amount": "250000"},
        headers=auth,
    )

    roster = (await client.get(f"/api/tours/{tour_id}/roster", headers=auth)).json()
    assert roster[0]["price_due"] == "500000.00"
    assert roster[0]["deposit_due"] == "250000.00"
    assert roster[0]["balance_due"] == "250000.00"


async def test_deposit_respects_a_referral_discount(client, auth):
    """A discounted booking should ask for half of the discounted price."""
    tour_id = await make_tour(price=Decimal("500000"))
    state = make_state()
    await onboard(state)

    async with SessionLocal() as session:
        person = await get_client()
        tour = await session.get(__import__("app.models", fromlist=["Tour"]).Tour, tour_id)
        booking = Booking(
            client_id=person.id,
            tour_id=tour_id,
            discount_percent=Decimal("20"),
            price_at_booking=tour.price,
        )
        session.add(booking)
        await session.commit()
        # 500,000 less 20% = 400,000; half of that is 200,000.
        assert booking.price_due == Decimal("400000.00")
        assert booking.deposit_due(Decimal("50")) == Decimal("200000.00")
        assert booking.balance_due == Decimal("400000.00")


async def test_mytours_shows_the_outstanding_balance(client, auth):
    _, state = await _booked()
    receipt_id = await _send_receipt(state)
    await client.post(
        f"/api/receipts/{receipt_id}/decision",
        json={"status": "approved", "amount": "250000"},
        headers=auth,
    )

    message = FakeMessage("/mytours")
    await handlers.cmd_mytours(message)
    text = all_text(message)
    assert "Still to pay" in text
    assert "250,000 UZS" in text


async def test_client_is_told_the_balance_after_a_deposit(client, auth):
    _, state = await _booked()
    receipt_id = await _send_receipt(state)

    from app.models import ReceiptStatus
    from app.services import receipts as receipt_service

    async with SessionLocal() as session:
        receipt = await session.get(PaymentReceipt, receipt_id)
        booking, tour, person = await receipt_service.decide(
            session, receipt, status=ReceiptStatus.approved,
            reviewed_by="test", amount=Decimal("250000"),
        )
        message = receipt_service.client_message(booking, tour, person, ReceiptStatus.approved)
        await session.commit()
    assert "Deposit received" in message
    assert "250,000" in message


# --- 5. the ledger backfill ------------------------------------------------
async def test_backfill_posts_income_for_older_approvals(client, auth):
    """Receipts approved before the ledger existed must not be lost."""
    _, state = await _booked()
    receipt_id = await _send_receipt(state)

    # Simulate the old world: approve the receipt without touching the ledger.
    async with SessionLocal() as session:
        receipt = await session.get(PaymentReceipt, receipt_id)
        booking = await session.scalar(select(Booking))
        from app.models import ReceiptStatus as RS

        receipt.status = RS.approved
        receipt.amount = Decimal("500000")
        receipt.reviewed_by = "ablaze"
        booking.amount_paid = Decimal("500000")
        booking.payment_status = PaymentStatus.paid
        await session.commit()
        assert await session.scalar(select(func.count(Transaction.id))) == 0

    # The backfill query from migration 0006.
    from sqlalchemy import text as sql

    async with SessionLocal() as session:
        await session.execute(
            sql(
                """
                INSERT INTO transactions (
                    type, category, amount, currency, occurred_on, description,
                    tour_id, client_id, booking_id, receipt_id, created_by, created_at
                )
                SELECT 'income', 'tour_payment', r.amount, t.currency,
                       COALESCE(r.reviewed_at::date, r.created_at::date),
                       'Backfilled from receipt #' || r.id,
                       b.tour_id, r.client_id, r.booking_id, r.id,
                       COALESCE(r.reviewed_by, 'backfill'), COALESCE(r.reviewed_at, now())
                FROM payment_receipts r
                JOIN bookings b ON b.id = r.booking_id
                JOIN tours t ON t.id = b.tour_id
                WHERE r.status = 'approved' AND r.amount > 0
                  AND NOT EXISTS (SELECT 1 FROM transactions x WHERE x.receipt_id = r.id)
                """
            )
        )
        await session.commit()

    entries = (await client.get("/api/finance/transactions", headers=auth)).json()
    assert len(entries) == 1
    assert entries[0]["amount"] == "500000.00"

    # And running it twice must not double-count.
    async with SessionLocal() as session:
        await session.execute(
            sql(
                """
                INSERT INTO transactions (type, category, amount, currency, occurred_on,
                    tour_id, client_id, booking_id, receipt_id, created_by)
                SELECT 'income', 'tour_payment', r.amount, t.currency, current_date,
                       b.tour_id, r.client_id, r.booking_id, r.id, 'backfill'
                FROM payment_receipts r
                JOIN bookings b ON b.id = r.booking_id
                JOIN tours t ON t.id = b.tour_id
                WHERE r.status = 'approved' AND r.amount > 0
                  AND NOT EXISTS (SELECT 1 FROM transactions x WHERE x.receipt_id = r.id)
                """
            )
        )
        await session.commit()
        assert await session.scalar(select(func.count(Transaction.id))) == 1

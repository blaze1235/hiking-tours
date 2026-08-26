"""Reply keyboard, payment receipts (bot + dashboard), and tour photos."""
import io
from datetime import date, timedelta
from decimal import Decimal

import pytest
from sqlalchemy import func, select

from app.bot import handlers, keyboards as kb
from app.bot.i18n import LANGS, t
from app.db import SessionLocal
from app.models import (
    Booking,
    PaymentReceipt,
    PaymentStatus,
    ReceiptStatus,
    TourImage,
    Language,
)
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

pytestmark = pytest.mark.asyncio

SOON = (date.today() + timedelta(days=10)).isoformat()
ADMIN_ID = 77001


def tour_payload(**overrides) -> dict:
    payload = {"name": "Chimgan Ridge", "start_date": SOON, "capacity": 5,
               "price": "450000", "status": "open"}
    payload.update(overrides)
    return payload


def make_png(width: int = 8, height: int = 8, rgb: tuple = (47, 111, 78)) -> bytes:
    """Build a real, decodable PNG.

    Generated rather than pasted as a hex blob: a blob that loses a byte still
    round-trips through the API and still passes a signature check, but no
    browser can display it. Building it means it is correct by construction.
    """
    import struct
    import zlib

    def chunk(tag: bytes, data: bytes) -> bytes:
        body = tag + data
        return struct.pack(">I", len(data)) + body + struct.pack(">I", zlib.crc32(body))

    scanlines = b"".join(b"\x00" + bytes(list(rgb) * width) for _ in range(height))
    return (
        b"\x89PNG\r\n\x1a\n"
        + chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0))
        + chunk(b"IDAT", zlib.compress(scanlines))
        + chunk(b"IEND", b"")
    )


PNG = make_png()


class FakePhoto:
    def __init__(self, file_id="AgACfileid", unique="uniq1"):
        self.file_id = file_id
        self.file_unique_id = unique


# --- 1. the persistent reply keyboard --------------------------------------
async def test_menu_labels_cover_every_language():
    labels = kb.menu_labels()
    actions = {"menu_tours", "menu_my_tours", "menu_receipt", "menu_invite",
               "menu_language", "menu_help"}
    # Every action reachable in every language, and no label collides.
    assert set(labels.values()) == actions
    assert len(labels) == len(actions) * len(LANGS)
    for lang in LANGS:
        assert t("menu_tours", lang) in labels
        assert labels[t("menu_receipt", lang)] == "menu_receipt"


async def test_keyboard_appears_after_onboarding():
    state = make_state()
    message = FakeMessage(from_user=FakeUser(id=555))
    await handlers.cmd_start(message, FakeCommand("instagram_bio"), state)
    await handlers.set_language(FakeCallback("lang:en"), state)
    await handlers.onboarding_name(FakeMessage("Aziza Karimova"), state)

    from tests.test_bot_flow import FakeContact

    done = FakeMessage(contact=FakeContact("+998901112233", 555))
    await handlers.onboarding_phone(done, state)

    markups = [s.markup for s in done.sent if s.markup is not None]
    keyboards = [m for m in markups if hasattr(m, "keyboard")]
    assert keyboards, "the persistent menu should be attached"
    flat = [b.text for row in keyboards[0].keyboard for b in row]
    assert t("menu_tours", Language.en) in flat
    assert t("menu_my_tours", Language.en) in flat


async def test_menu_button_opens_tours():
    await make_tour()
    state = make_state()
    await onboard(state)

    message = FakeMessage(t("menu_tours", Language.en))
    await handlers.menu_button(message, state)
    assert "tap one for details" in all_text(message).lower()


async def test_menu_button_works_in_russian():
    await make_tour()
    state = make_state()
    await onboard(state, lang="ru")

    message = FakeMessage(t("menu_tours", Language.ru))
    await handlers.menu_button(message, state)
    assert "Открытые походы" in all_text(message)


# --- 2. receipts: the client side ------------------------------------------
async def _register(state, telegram_id=555, lang="en"):
    tour_id = await make_tour()
    await onboard(state, telegram_id=telegram_id, lang=lang)
    await handlers.register(
        FakeCallback(f"reg:{tour_id}", from_user=FakeUser(id=telegram_id)), state
    )
    return tour_id


async def test_receipt_flow_saves_the_photo():
    state = make_state()
    await _register(state)

    prompt = FakeMessage()
    await handlers.start_receipt(prompt, state)
    assert "photo of your payment receipt" in all_text(prompt)

    photo_message = FakeMessage()
    photo_message.photo = [FakePhoto()]
    photo_message.caption = "Paid via Click"
    await handlers.receipt_photo(photo_message, state)

    async with SessionLocal() as session:
        receipt = await session.scalar(select(PaymentReceipt))
    assert receipt is not None
    assert receipt.telegram_file_id == "AgACfileid"
    assert receipt.caption == "Paid via Click"
    assert receipt.status is ReceiptStatus.pending
    assert "Got your receipt" in all_text(photo_message)


async def test_receipt_without_a_booking_is_refused():
    state = make_state()
    await onboard(state)

    message = FakeMessage()
    await handlers.start_receipt(message, state)
    assert "no unpaid bookings" in all_text(message)


async def test_non_photo_during_receipt_is_rejected():
    state = make_state()
    await _register(state)
    await handlers.start_receipt(FakeMessage(), state)

    message = FakeMessage("here is my receipt, trust me")
    await handlers.receipt_photo_retry(message)
    assert "as a photo" in all_text(message)


async def test_cannot_attach_a_receipt_to_someone_elses_booking():
    state_a = make_state(6001)
    await _register(state_a, telegram_id=6001)
    async with SessionLocal() as session:
        booking_id = (await session.scalar(select(Booking))).id

    state_b = make_state(6002)
    await onboard(state_b, telegram_id=6002)
    callback = FakeCallback(f"rcpt:{booking_id}", from_user=FakeUser(id=6002))
    await handlers.receipt_for_booking(callback, state_b)

    assert await state_b.get_state() is None, "must not enter the photo state"


async def test_receipt_prompt_is_translated():
    state = make_state()
    await _register(state, lang="uz")

    message = FakeMessage()
    await handlers.start_receipt(message, state)
    assert "chekining rasmini" in all_text(message)


# --- 3. receipts: the admin side in Telegram -------------------------------
async def _pending_receipt(lang="en"):
    state = make_state()
    await _register(state, lang=lang)
    await handlers.start_receipt(FakeMessage(), state)
    photo_message = FakeMessage()
    photo_message.photo = [FakePhoto()]
    photo_message.caption = None
    await handlers.receipt_photo(photo_message, state)
    async with SessionLocal() as session:
        return (await session.scalar(select(PaymentReceipt))).id


async def test_admin_approval_marks_the_booking_paid():
    receipt_id = await _pending_receipt()
    callback = FakeCallback(f"ok:{receipt_id}", from_user=FakeUser(id=ADMIN_ID))
    await handlers.review_receipt(callback)

    async with SessionLocal() as session:
        booking = await session.scalar(select(Booking))
        receipt = await session.get(PaymentReceipt, receipt_id)
    assert receipt.status is ReceiptStatus.approved
    assert booking.payment_status is PaymentStatus.paid
    assert booking.amount_paid == Decimal("450000")
    assert receipt.reviewed_by == f"telegram:{ADMIN_ID}"


async def test_admin_deposit_marks_partial_payment():
    receipt_id = await _pending_receipt()
    await handlers.review_receipt(
        FakeCallback(f"dep:{receipt_id}", from_user=FakeUser(id=ADMIN_ID))
    )

    async with SessionLocal() as session:
        booking = await session.scalar(select(Booking))
    assert booking.payment_status is PaymentStatus.deposit
    assert booking.amount_paid == Decimal("225000")


async def test_admin_rejection_leaves_the_booking_unpaid():
    receipt_id = await _pending_receipt()
    await handlers.review_receipt(
        FakeCallback(f"no:{receipt_id}", from_user=FakeUser(id=ADMIN_ID))
    )

    async with SessionLocal() as session:
        booking = await session.scalar(select(Booking))
        receipt = await session.get(PaymentReceipt, receipt_id)
    assert receipt.status is ReceiptStatus.rejected
    assert booking.payment_status is PaymentStatus.unpaid


async def test_non_admin_cannot_approve():
    receipt_id = await _pending_receipt()
    callback = FakeCallback(f"ok:{receipt_id}", from_user=FakeUser(id=999999))
    await handlers.review_receipt(callback)

    async with SessionLocal() as session:
        receipt = await session.get(PaymentReceipt, receipt_id)
    assert receipt.status is ReceiptStatus.pending
    assert any("Not authorised" in (a[0] or "") for a in callback.answers)


async def test_a_receipt_cannot_be_decided_twice():
    receipt_id = await _pending_receipt()
    await handlers.review_receipt(
        FakeCallback(f"ok:{receipt_id}", from_user=FakeUser(id=ADMIN_ID))
    )
    second = FakeCallback(f"no:{receipt_id}", from_user=FakeUser(id=ADMIN_ID))
    await handlers.review_receipt(second)

    async with SessionLocal() as session:
        receipt = await session.get(PaymentReceipt, receipt_id)
    assert receipt.status is ReceiptStatus.approved
    assert any("Already approved" in (a[0] or "") for a in second.answers)


async def test_myid_tells_an_admin_they_are_one():
    message = FakeMessage("/myid", from_user=FakeUser(id=ADMIN_ID))
    await handlers.cmd_myid(message)
    assert str(ADMIN_ID) in all_text(message)
    assert "You are an admin" in all_text(message)


async def test_myid_for_a_normal_client():
    message = FakeMessage("/myid", from_user=FakeUser(id=4242))
    await handlers.cmd_myid(message)
    assert "ADMIN_TELEGRAM_IDS" in all_text(message)


# --- 4. receipts: the dashboard side ---------------------------------------
async def test_dashboard_sees_the_bots_receipts(client, auth):
    await _pending_receipt()

    listed = (await client.get("/api/receipts", headers=auth)).json()
    assert len(listed) == 1
    assert listed[0]["status"] == "pending"
    assert listed[0]["tour_name"] == "Chimgan Ridge"
    assert listed[0]["photo_url"].endswith("/photo")

    counted = (await client.get("/api/receipts/pending/count", headers=auth)).json()
    assert counted["pending"] == 1


async def test_dashboard_approval_updates_the_same_booking(client, auth):
    receipt_id = await _pending_receipt()

    response = await client.post(
        f"/api/receipts/{receipt_id}/decision",
        json={"status": "approved", "amount": "450000"},
        headers=auth,
    )
    assert response.status_code == 200, response.text
    assert response.json()["payment_status"] == "paid"

    async with SessionLocal() as session:
        booking = await session.scalar(select(Booking))
    assert booking.payment_status is PaymentStatus.paid
    assert booking.amount_paid == Decimal("450000")


async def test_bot_approval_is_visible_in_the_dashboard(client, auth):
    """The two surfaces are one record — this is the connection that matters."""
    receipt_id = await _pending_receipt()
    await handlers.review_receipt(
        FakeCallback(f"ok:{receipt_id}", from_user=FakeUser(id=ADMIN_ID))
    )

    listed = (await client.get("/api/receipts", headers=auth)).json()
    assert listed[0]["status"] == "approved"
    assert listed[0]["reviewed_by"] == f"telegram:{ADMIN_ID}"
    assert listed[0]["payment_status"] == "paid"

    assert (await client.get("/api/receipts/pending/count", headers=auth)).json()["pending"] == 0


async def test_dashboard_cannot_decide_twice(client, auth):
    receipt_id = await _pending_receipt()
    body = {"status": "approved"}
    assert (
        await client.post(f"/api/receipts/{receipt_id}/decision", json=body, headers=auth)
    ).status_code == 200
    conflict = await client.post(
        f"/api/receipts/{receipt_id}/decision", json=body, headers=auth
    )
    assert conflict.status_code == 409


async def test_pending_is_not_a_valid_decision(client, auth):
    receipt_id = await _pending_receipt()
    response = await client.post(
        f"/api/receipts/{receipt_id}/decision", json={"status": "pending"}, headers=auth
    )
    assert response.status_code == 422


async def test_receipts_require_auth(client):
    assert (await client.get("/api/receipts")).status_code == 401
    assert (await client.get("/api/receipts/1/photo")).status_code == 401


async def test_receipt_filters(client, auth):
    await _pending_receipt()
    async with SessionLocal() as session:
        booking = await session.scalar(select(Booking))
        tour_id, client_id = booking.tour_id, booking.client_id

    assert len((await client.get(f"/api/receipts?tour_id={tour_id}", headers=auth)).json()) == 1
    assert len((await client.get("/api/receipts?tour_id=9999", headers=auth)).json()) == 0
    assert len(
        (await client.get(f"/api/receipts?client_id={client_id}", headers=auth)).json()
    ) == 1
    assert len((await client.get("/api/receipts?status=approved", headers=auth)).json()) == 0


# --- 5. tour images --------------------------------------------------------
def png_upload(name="ridge.png"):
    return {"file": (name, io.BytesIO(PNG), "image/png")}


async def test_the_png_fixture_is_a_real_image():
    """Guards the guard: a malformed fixture round-trips fine through the API
    but cannot be displayed, so verify the bytes actually decode."""
    assert PNG.startswith(b"\x89PNG\r\n\x1a\n")
    assert PNG[12:16] == b"IHDR"

    import struct

    width, height = struct.unpack(">II", PNG[16:24])
    assert (width, height) == (8, 8)

    # Every chunk length and CRC must line up, or a browser rejects the file.
    import zlib

    offset, tags = 8, []
    while offset < len(PNG):
        length = struct.unpack(">I", PNG[offset : offset + 4])[0]
        tag = PNG[offset + 4 : offset + 8]
        body = PNG[offset + 4 : offset + 8 + length]
        crc = struct.unpack(">I", PNG[offset + 8 + length : offset + 12 + length])[0]
        assert zlib.crc32(body) == crc, f"bad CRC on {tag!r}"
        tags.append(tag)
        offset += 12 + length
    assert tags == [b"IHDR", b"IDAT", b"IEND"]
    assert offset == len(PNG), "trailing or missing bytes"


async def test_upload_list_and_delete_images(client, auth):
    tour_id = (await client.post("/api/tours", json=tour_payload(), headers=auth)).json()["id"]

    uploaded = await client.post(f"/api/tours/{tour_id}/images", files=png_upload(), headers=auth)
    assert uploaded.status_code == 201, uploaded.text
    image = uploaded.json()
    assert image["content_type"] == "image/png"
    assert image["byte_size"] == len(PNG)
    assert image["url"] == f"/api/tours/{tour_id}/images/{image['id']}"

    listed = (await client.get(f"/api/tours/{tour_id}/images", headers=auth)).json()
    assert len(listed) == 1

    fetched = await client.get(image["url"], headers=auth)
    assert fetched.status_code == 200
    assert fetched.content == PNG
    assert fetched.headers["content-type"] == "image/png"

    assert (await client.delete(image["url"], headers=auth)).status_code == 204
    assert (await client.get(f"/api/tours/{tour_id}/images", headers=auth)).json() == []


async def test_non_image_upload_is_rejected(client, auth):
    tour_id = (await client.post("/api/tours", json=tour_payload(), headers=auth)).json()["id"]
    response = await client.post(
        f"/api/tours/{tour_id}/images",
        files={"file": ("notes.txt", io.BytesIO(b"hello"), "text/plain")},
        headers=auth,
    )
    assert response.status_code == 422


async def test_oversized_image_is_rejected(client, auth):
    from app.config import settings

    tour_id = (await client.post("/api/tours", json=tour_payload(), headers=auth)).json()["id"]
    big = b"\x89PNG" + b"0" * (settings.MAX_IMAGE_BYTES + 10)
    response = await client.post(
        f"/api/tours/{tour_id}/images",
        files={"file": ("big.png", io.BytesIO(big), "image/png")},
        headers=auth,
    )
    assert response.status_code == 413


async def test_image_limit_per_tour(client, auth):
    from app.config import settings

    tour_id = (await client.post("/api/tours", json=tour_payload(), headers=auth)).json()["id"]
    for i in range(settings.MAX_IMAGES_PER_TOUR):
        assert (
            await client.post(
                f"/api/tours/{tour_id}/images", files=png_upload(f"p{i}.png"), headers=auth
            )
        ).status_code == 201

    over = await client.post(f"/api/tours/{tour_id}/images", files=png_upload(), headers=auth)
    assert over.status_code == 409


async def test_images_are_scoped_to_their_tour(client, auth):
    a = (await client.post("/api/tours", json=tour_payload(), headers=auth)).json()["id"]
    b = (await client.post("/api/tours", json=tour_payload(name="Other"), headers=auth)).json()["id"]
    image = (
        await client.post(f"/api/tours/{a}/images", files=png_upload(), headers=auth)
    ).json()

    assert (await client.get(f"/api/tours/{b}/images/{image['id']}", headers=auth)).status_code == 404
    assert (
        await client.delete(f"/api/tours/{b}/images/{image['id']}", headers=auth)
    ).status_code == 404


async def test_deleting_a_tour_removes_its_images(client, auth):
    from app.models import Tour

    tour_id = (await client.post("/api/tours", json=tour_payload(), headers=auth)).json()["id"]
    await client.post(f"/api/tours/{tour_id}/images", files=png_upload(), headers=auth)

    async with SessionLocal() as session:
        await session.delete(await session.get(Tour, tour_id))
        await session.commit()
        assert await session.scalar(select(func.count(TourImage.id))) == 0


async def test_images_keep_their_upload_order(client, auth):
    tour_id = (await client.post("/api/tours", json=tour_payload(), headers=auth)).json()["id"]
    for name in ("first.png", "second.png", "third.png"):
        await client.post(f"/api/tours/{tour_id}/images", files=png_upload(name), headers=auth)

    listed = (await client.get(f"/api/tours/{tour_id}/images", headers=auth)).json()
    assert [i["filename"] for i in listed] == ["first.png", "second.png", "third.png"]
    assert [i["sort_order"] for i in listed] == [1, 2, 3]

"""Edge cases and flow logic: capacity changes, segments, races, cleanup."""
import asyncio
from datetime import date, timedelta
from decimal import Decimal

import pytest
from sqlalchemy import func, select

from app.bot import broadcast as broadcast_service
from app.db import SessionLocal
from app.models import (
    Booking,
    BroadcastSegment,
    Client,
    ClientStatus,
    Difficulty,
    Language,
    MeetingPoint,
    Tour,
    TourStatus,
)
from app.services import tours as tour_service

pytestmark = pytest.mark.asyncio

SOON = (date.today() + timedelta(days=10)).isoformat()


def tour_payload(**overrides) -> dict:
    payload = {
        "name": "Chimgan Ridge",
        "start_date": SOON,
        "capacity": 3,
        "price": "450000",
        "status": "open",
    }
    payload.update(overrides)
    return payload


async def add_client(telegram_id, status=ClientStatus.new, language=Language.en, source="direct"):
    async with SessionLocal() as session:
        person = Client(
            telegram_id=telegram_id,
            full_name=f"Client {telegram_id}",
            phone="+998900000000",
            status=status,
            language=language,
            source=source,
        )
        session.add(person)
        await session.commit()
        return person.id


# --- capacity arithmetic ---------------------------------------------------
async def test_zero_capacity_tour_has_no_spots(client, auth):
    tour = (await client.post("/api/tours", json=tour_payload(capacity=0), headers=auth)).json()
    assert tour["spots_left"] == 0


async def test_spots_left_never_goes_negative_when_capacity_is_cut(client, auth):
    tour_id = (await client.post("/api/tours", json=tour_payload(capacity=3), headers=auth)).json()["id"]
    for tg in (101, 102, 103):
        person_id = await add_client(tg)
        async with SessionLocal() as session:
            session.add(Booking(client_id=person_id, tour_id=tour_id))
            await session.commit()

    # Admin shrinks the tour below what is already booked.
    patched = await client.patch(f"/api/tours/{tour_id}", json={"capacity": 1}, headers=auth)
    assert patched.status_code == 200
    assert patched.json()["booked"] == 3
    assert patched.json()["spots_left"] == 0, "spots_left must floor at zero"


async def test_overbooked_tour_is_detected(client, auth):
    tour_id = (await client.post("/api/tours", json=tour_payload(capacity=1), headers=auth)).json()["id"]
    for tg in (201, 202):
        person_id = await add_client(tg)
        async with SessionLocal() as session:
            session.add(Booking(client_id=person_id, tour_id=tour_id))
            await session.commit()

    async with SessionLocal() as session:
        assert await tour_service.is_overbooked(session, tour_id) is True


async def test_bookable_list_excludes_full_and_draft(client, auth):
    full_id = (await client.post("/api/tours", json=tour_payload(capacity=1), headers=auth)).json()["id"]
    await client.post("/api/tours", json=tour_payload(name="Draft", status="draft"), headers=auth)
    open_id = (await client.post("/api/tours", json=tour_payload(name="Open"), headers=auth)).json()["id"]

    person_id = await add_client(301)
    async with SessionLocal() as session:
        session.add(Booking(client_id=person_id, tour_id=full_id))
        await session.commit()

    async with SessionLocal() as session:
        bookable = await tour_service.list_bookable_tours(session)
    assert [r["tour"].id for r in bookable] == [open_id]


# --- concurrent registration ----------------------------------------------
async def test_unique_constraint_blocks_double_booking():
    person_id = await add_client(401)
    async with SessionLocal() as session:
        tour = Tour(name="T", start_date=date.today(), capacity=5, price=Decimal(0),
                    difficulty=Difficulty.easy, status=TourStatus.open)
        session.add(tour)
        await session.flush()
        session.add(Booking(client_id=person_id, tour_id=tour.id))
        await session.commit()
        tour_id = tour.id

    from sqlalchemy.exc import IntegrityError

    with pytest.raises(IntegrityError):
        async with SessionLocal() as session:
            session.add(Booking(client_id=person_id, tour_id=tour_id))
            await session.commit()


async def test_two_clients_racing_for_one_spot():
    """Both pass the capacity check, then the loser is rolled back."""
    from app.bot import handlers
    from tests.test_bot_flow import FakeCallback, FakeUser, make_state, onboard

    async with SessionLocal() as session:
        tour = Tour(name="One spot", start_date=date.today() + timedelta(days=5), capacity=1,
                    price=Decimal(0), difficulty=Difficulty.easy, status=TourStatus.open)
        session.add(tour)
        await session.commit()
        tour_id = tour.id

    state_a, state_b = make_state(501), make_state(502)
    await onboard(state_a, telegram_id=501)
    await onboard(state_b, telegram_id=502)

    a = FakeCallback(f"reg:{tour_id}", from_user=FakeUser(id=501))
    b = FakeCallback(f"reg:{tour_id}", from_user=FakeUser(id=502))
    await asyncio.gather(handlers.register(a, state_a), handlers.register(b, state_b))

    async with SessionLocal() as session:
        count = await session.scalar(
            select(func.count(Booking.id)).where(Booking.tour_id == tour_id)
        )
    assert count == 1, "capacity of 1 must never yield 2 bookings"


# --- broadcast segments ----------------------------------------------------
async def test_segments_select_the_right_people():
    await add_client(601, status=ClientStatus.new)
    await add_client(602, status=ClientStatus.contacted)
    await add_client(603, status=ClientStatus.booked)
    await add_client(604, status=ClientStatus.repeat)
    await add_client(605, status=ClientStatus.lost)

    async with SessionLocal() as session:
        everyone = await broadcast_service.resolve_segment(session, BroadcastSegment.all)
        past = await broadcast_service.resolve_segment(session, BroadcastSegment.past_clients)
        never = await broadcast_service.resolve_segment(session, BroadcastSegment.never_booked)

    assert {c.telegram_id for c in everyone} == {601, 602, 603, 604}, "lost clients are excluded"
    assert {c.telegram_id for c in past} == {603, 604}
    assert {c.telegram_id for c in never} == {601, 602}


async def test_tour_attendees_segment_needs_a_tour_id():
    async with SessionLocal() as session:
        assert await broadcast_service.resolve_segment(
            session, BroadcastSegment.tour_attendees, None
        ) == []


async def test_tour_attendees_segment(client, auth):
    tour_id = (await client.post("/api/tours", json=tour_payload(), headers=auth)).json()["id"]
    attendee = await add_client(701)
    await add_client(702)
    async with SessionLocal() as session:
        session.add(Booking(client_id=attendee, tour_id=tour_id))
        await session.commit()

    async with SessionLocal() as session:
        people = await broadcast_service.resolve_segment(
            session, BroadcastSegment.tour_attendees, tour_id
        )
    assert [c.telegram_id for c in people] == [701]


async def test_broadcast_requires_tour_id_for_attendee_segment(client, auth):
    response = await client.post(
        "/api/broadcasts", json={"segment": "tour_attendees", "message": "Hi"}, headers=auth
    )
    assert response.status_code == 422


# --- meeting points --------------------------------------------------------
async def test_clearing_a_meeting_point_falls_back_to_free_text(client, auth):
    point = (
        await client.post(
            "/api/meeting-points", json={"name": "Alay", "address": "Amir Temur 45"}, headers=auth
        )
    ).json()
    tour_id = (
        await client.post(
            "/api/tours",
            json=tour_payload(meeting_point_id=point["id"], meeting_point="Fallback spot"),
            headers=auth,
        )
    ).json()["id"]

    tour = (await client.get(f"/api/tours/{tour_id}", headers=auth)).json()
    assert tour["resolved_meeting_point"].startswith("Alay —")

    cleared = await client.patch(
        f"/api/tours/{tour_id}", json={"meeting_point_id": None}, headers=auth
    )
    assert cleared.json()["resolved_meeting_point"] == "Fallback spot"


async def test_inactive_meeting_point_hidden_from_picker(client, auth):
    point = (
        await client.post(
            "/api/meeting-points", json={"name": "Old spot", "address": "x"}, headers=auth
        )
    ).json()
    await client.patch(f"/api/meeting-points/{point['id']}", json={"is_active": False}, headers=auth)

    assert len((await client.get("/api/meeting-points", headers=auth)).json()) == 1
    active = (
        await client.get("/api/meeting-points?include_inactive=false", headers=auth)
    ).json()
    assert active == []


async def test_meeting_point_rename_conflict(client, auth):
    a = (await client.post("/api/meeting-points", json={"name": "A", "address": "x"}, headers=auth)).json()
    await client.post("/api/meeting-points", json={"name": "B", "address": "y"}, headers=auth)

    response = await client.patch(f"/api/meeting-points/{a['id']}", json={"name": "B"}, headers=auth)
    assert response.status_code == 409


# --- CRM / dashboard maths -------------------------------------------------
async def test_conversion_rate_maths(client, auth):
    await add_client(801, status=ClientStatus.booked)
    await add_client(802, status=ClientStatus.new)
    await add_client(803, status=ClientStatus.new)
    await add_client(804, status=ClientStatus.repeat)

    data = (await client.get("/api/dashboard", headers=auth)).json()
    assert data["total_leads"] == 4
    assert data["conversion_rate"] == 50.0


async def test_deleting_a_client_removes_their_bookings(client, auth):
    tour_id = (await client.post("/api/tours", json=tour_payload(), headers=auth)).json()["id"]
    person_id = await add_client(901)
    async with SessionLocal() as session:
        session.add(Booking(client_id=person_id, tour_id=tour_id))
        await session.commit()

    async with SessionLocal() as session:
        person = await session.get(Client, person_id)
        await session.delete(person)
        await session.commit()

    async with SessionLocal() as session:
        assert await session.scalar(select(func.count(Booking.id))) == 0


async def test_deleting_a_tour_cascades_to_bookings(client, auth):
    tour_id = (await client.post("/api/tours", json=tour_payload(), headers=auth)).json()["id"]
    person_id = await add_client(902)
    async with SessionLocal() as session:
        session.add(Booking(client_id=person_id, tour_id=tour_id))
        await session.commit()

    async with SessionLocal() as session:
        await session.delete(await session.get(Tour, tour_id))
        await session.commit()

    async with SessionLocal() as session:
        assert await session.scalar(select(func.count(Booking.id))) == 0
        # The client survives; only their booking is gone.
        assert await session.scalar(select(func.count(Client.id))) == 1


async def test_dashboard_ignores_past_tours(client, auth):
    past = (date.today() - timedelta(days=30)).isoformat()
    await client.post("/api/tours", json=tour_payload(name="Old", start_date=past), headers=auth)
    await client.post("/api/tours", json=tour_payload(name="Upcoming"), headers=auth)

    data = (await client.get("/api/dashboard", headers=auth)).json()
    assert [t["name"] for t in data["upcoming_tours"]] == ["Upcoming"]


# --- validation ------------------------------------------------------------
async def test_negative_price_and_capacity_are_rejected(client, auth):
    assert (
        await client.post("/api/tours", json=tour_payload(price="-1"), headers=auth)
    ).status_code == 422
    assert (
        await client.post("/api/tours", json=tour_payload(capacity=-5), headers=auth)
    ).status_code == 422


async def test_empty_tour_name_rejected(client, auth):
    assert (
        await client.post("/api/tours", json=tour_payload(name=""), headers=auth)
    ).status_code == 422


async def test_note_cannot_be_empty(client, auth):
    person_id = await add_client(903)
    assert (
        await client.post(f"/api/clients/{person_id}/notes", json={"content": ""}, headers=auth)
    ).status_code == 422

"""Admin API: auth, tours, meeting points, roster, CRM, links, dashboard."""
from datetime import date, timedelta

import pytest

TODAY = date.today()
SOON = (TODAY + timedelta(days=10)).isoformat()

pytestmark = pytest.mark.asyncio


def tour_payload(**overrides) -> dict:
    payload = {
        "name": "Chimgan Ridge",
        "route_description": "Ridge traverse",
        "start_date": SOON,
        "capacity": 3,
        "price": "450000",
        "currency": "UZS",
        "difficulty": "moderate",
        "status": "open",
        "what_to_bring": "Boots",
    }
    payload.update(overrides)
    return payload


# --- auth ------------------------------------------------------------------
async def test_endpoints_require_auth(client):
    for path in ("/api/tours", "/api/clients", "/api/dashboard", "/api/links",
                 "/api/meeting-points", "/api/broadcasts"):
        assert (await client.get(path)).status_code == 401, path


async def test_login_rejects_bad_password(client, admin_token):
    response = await client.post(
        "/api/auth/login", json={"email": "admin@test.local", "password": "wrong"}
    )
    assert response.status_code == 401


async def test_login_is_case_insensitive_on_email(client, admin_token):
    response = await client.post(
        "/api/auth/login", json={"email": "ADMIN@test.local", "password": "secret123"}
    )
    assert response.status_code == 200


# --- tours -----------------------------------------------------------------
async def test_create_and_list_tour(client, auth):
    created = await client.post("/api/tours", json=tour_payload(), headers=auth)
    assert created.status_code == 201, created.text
    assert created.json()["spots_left"] == 3

    listed = await client.get("/api/tours", headers=auth)
    assert listed.status_code == 200, listed.text
    body = listed.json()
    assert len(body) == 1
    assert body[0]["name"] == "Chimgan Ridge"
    assert body[0]["booked"] == 0
    assert body[0]["spots_left"] == 3


async def test_tour_status_filter(client, auth):
    await client.post("/api/tours", json=tour_payload(status="open"), headers=auth)
    await client.post("/api/tours", json=tour_payload(name="Draft one", status="draft"), headers=auth)

    assert len((await client.get("/api/tours", headers=auth)).json()) == 2
    open_only = (await client.get("/api/tours?status=open", headers=auth)).json()
    assert [t["name"] for t in open_only] == ["Chimgan Ridge"]


async def test_update_and_cancel_tour(client, auth):
    tour_id = (await client.post("/api/tours", json=tour_payload(), headers=auth)).json()["id"]

    patched = await client.patch(
        f"/api/tours/{tour_id}", json={"capacity": 10, "name": "Renamed"}, headers=auth
    )
    assert patched.status_code == 200
    assert patched.json()["capacity"] == 10
    assert patched.json()["spots_left"] == 10
    assert patched.json()["name"] == "Renamed"

    cancelled = await client.post(f"/api/tours/{tour_id}/cancel", headers=auth)
    assert cancelled.json()["status"] == "cancelled"


async def test_missing_tour_is_404(client, auth):
    assert (await client.get("/api/tours/9999", headers=auth)).status_code == 404


# --- meeting points --------------------------------------------------------
async def test_meeting_point_crud(client, auth):
    created = await client.post(
        "/api/meeting-points",
        json={"name": "Alay Bazaar", "address": "Amir Temur 45", "notes": "By the west gate"},
        headers=auth,
    )
    assert created.status_code == 201, created.text
    point_id = created.json()["id"]

    listed = (await client.get("/api/meeting-points", headers=auth)).json()
    assert len(listed) == 1
    assert listed[0]["tours_count"] == 0

    patched = await client.patch(
        f"/api/meeting-points/{point_id}", json={"address": "Amir Temur 47"}, headers=auth
    )
    assert patched.json()["address"] == "Amir Temur 47"

    assert (await client.delete(f"/api/meeting-points/{point_id}", headers=auth)).status_code == 204
    assert (await client.get("/api/meeting-points", headers=auth)).json() == []


async def test_duplicate_meeting_point_name_rejected(client, auth):
    body = {"name": "Alay Bazaar", "address": "somewhere"}
    assert (await client.post("/api/meeting-points", json=body, headers=auth)).status_code == 201
    assert (await client.post("/api/meeting-points", json=body, headers=auth)).status_code == 409


async def test_tour_uses_saved_meeting_point(client, auth):
    point = (
        await client.post(
            "/api/meeting-points",
            json={"name": "Alay Bazaar", "address": "Amir Temur 45", "notes": "06:30 sharp"},
            headers=auth,
        )
    ).json()

    tour = (
        await client.post(
            "/api/tours", json=tour_payload(meeting_point_id=point["id"]), headers=auth
        )
    ).json()
    assert tour["meeting_point_id"] == point["id"]
    assert tour["resolved_meeting_point"] == "Alay Bazaar — Amir Temur 45\n06:30 sharp"

    listed = (await client.get("/api/meeting-points", headers=auth)).json()
    assert listed[0]["tours_count"] == 1


async def test_meeting_point_in_use_cannot_be_deleted(client, auth):
    point = (
        await client.post(
            "/api/meeting-points", json={"name": "Alay", "address": "x"}, headers=auth
        )
    ).json()
    await client.post("/api/tours", json=tour_payload(meeting_point_id=point["id"]), headers=auth)

    response = await client.delete(f"/api/meeting-points/{point['id']}", headers=auth)
    assert response.status_code == 409
    assert "Deactivate" in response.json()["detail"]


async def test_unknown_meeting_point_rejected(client, auth):
    response = await client.post(
        "/api/tours", json=tour_payload(meeting_point_id=4242), headers=auth
    )
    assert response.status_code == 422


async def test_free_text_meeting_point_still_works(client, auth):
    tour = (
        await client.post(
            "/api/tours", json=tour_payload(meeting_point="Behind the bus stop"), headers=auth
        )
    ).json()
    assert tour["resolved_meeting_point"] == "Behind the bus stop"


# --- roster ----------------------------------------------------------------
async def _book(client, auth, tour_id, telegram_id=111, name="Aziza"):
    from app.db import SessionLocal
    from app.models import Booking, Client

    async with SessionLocal() as session:
        person = Client(telegram_id=telegram_id, full_name=name, phone="+998901112233",
                        source="instagram_bio")
        session.add(person)
        await session.flush()
        session.add(Booking(client_id=person.id, tour_id=tour_id))
        await session.commit()
        return person.id


async def test_roster_and_payment(client, auth):
    tour_id = (await client.post("/api/tours", json=tour_payload(), headers=auth)).json()["id"]
    await _book(client, auth, tour_id)

    roster = (await client.get(f"/api/tours/{tour_id}/roster", headers=auth)).json()
    assert len(roster) == 1
    assert roster[0]["payment_status"] == "unpaid"
    booking_id = roster[0]["booking_id"]

    paid = await client.patch(
        f"/api/tours/{tour_id}/roster/{booking_id}",
        json={"payment_status": "paid", "amount_paid": "450000"},
        headers=auth,
    )
    assert paid.json()["payment_status"] == "paid"

    tour = (await client.get(f"/api/tours/{tour_id}", headers=auth)).json()
    assert tour["booked"] == 1 and tour["spots_left"] == 2

    assert (
        await client.delete(f"/api/tours/{tour_id}/roster/{booking_id}", headers=auth)
    ).status_code == 204
    assert (await client.get(f"/api/tours/{tour_id}", headers=auth)).json()["spots_left"] == 3


async def test_roster_reopens_a_full_tour_on_removal(client, auth):
    tour_id = (
        await client.post("/api/tours", json=tour_payload(capacity=1), headers=auth)
    ).json()["id"]
    await _book(client, auth, tour_id)

    from app.db import SessionLocal
    from app.services import tours as tour_service

    async with SessionLocal() as session:
        await tour_service.sync_full_status(session, tour_id)
        await session.commit()
    assert (await client.get(f"/api/tours/{tour_id}", headers=auth)).json()["status"] == "full"

    roster = (await client.get(f"/api/tours/{tour_id}/roster", headers=auth)).json()
    await client.delete(f"/api/tours/{tour_id}/roster/{roster[0]['booking_id']}", headers=auth)
    assert (await client.get(f"/api/tours/{tour_id}", headers=auth)).json()["status"] == "open"


# --- CRM -------------------------------------------------------------------
async def test_client_list_detail_and_notes(client, auth):
    tour_id = (await client.post("/api/tours", json=tour_payload(), headers=auth)).json()["id"]
    client_id = await _book(client, auth, tour_id)

    listed = (await client.get("/api/clients", headers=auth)).json()
    assert len(listed) == 1
    assert listed[0]["bookings_count"] == 1
    assert listed[0]["language"] == "en"

    detail = (await client.get(f"/api/clients/{client_id}", headers=auth)).json()
    assert detail["client"]["full_name"] == "Aziza"
    assert len(detail["bookings"]) == 1

    await client.post(f"/api/clients/{client_id}/notes", json={"content": "Called"}, headers=auth)
    detail = (await client.get(f"/api/clients/{client_id}", headers=auth)).json()
    assert any(i["content"] == "Called" for i in detail["interactions"])


async def test_client_filters(client, auth):
    tour_id = (await client.post("/api/tours", json=tour_payload(), headers=auth)).json()["id"]
    await _book(client, auth, tour_id, telegram_id=111, name="Aziza Karimova")
    await _book(client, auth, tour_id + 0, telegram_id=222, name="Sardor Yusupov")

    assert len((await client.get("/api/clients?q=Aziza", headers=auth)).json()) == 1
    assert len((await client.get("/api/clients?source=instagram_bio", headers=auth)).json()) == 2
    assert len((await client.get("/api/clients?status=lost", headers=auth)).json()) == 0
    assert (await client.get("/api/clients/sources", headers=auth)).json() == ["instagram_bio"]


async def test_client_status_and_language_change(client, auth):
    tour_id = (await client.post("/api/tours", json=tour_payload(), headers=auth)).json()["id"]
    client_id = await _book(client, auth, tour_id)

    patched = await client.patch(
        f"/api/clients/{client_id}", json={"status": "lost", "language": "ru"}, headers=auth
    )
    assert patched.status_code == 200, patched.text
    assert patched.json()["status"] == "lost"
    assert patched.json()["language"] == "ru"

    detail = (await client.get(f"/api/clients/{client_id}", headers=auth)).json()
    assert any("lost" in (i["content"] or "") for i in detail["interactions"])


# --- links / attribution ---------------------------------------------------
async def test_tracking_links(client, auth):
    created = await client.post(
        "/api/links", json={"label": "reel_gulkam", "note": "August reel"}, headers=auth
    )
    assert created.status_code == 201, created.text
    assert created.json()["url"] == "https://t.me/TestBot?start=reel_gulkam"

    assert (
        await client.post("/api/links", json={"label": "reel_gulkam"}, headers=auth)
    ).status_code == 409

    bad = await client.post("/api/links", json={"label": "has spaces"}, headers=auth)
    assert bad.status_code == 422


async def test_source_performance(client, auth):
    tour_id = (await client.post("/api/tours", json=tour_payload(), headers=auth)).json()["id"]
    await _book(client, auth, tour_id)

    rows = (await client.get("/api/links/performance", headers=auth)).json()
    assert rows[0]["source"] == "instagram_bio"
    assert rows[0]["leads"] == 1
    assert rows[0]["bookings"] == 1


# --- dashboard -------------------------------------------------------------
async def test_dashboard(client, auth):
    tour_id = (await client.post("/api/tours", json=tour_payload(), headers=auth)).json()["id"]
    await _book(client, auth, tour_id)

    data = (await client.get("/api/dashboard", headers=auth)).json()
    assert data["total_leads"] == 1
    assert data["leads_this_week"] == 1
    assert data["bookings_this_month"] == 1
    assert any(s["source"] == "instagram_bio" for s in data["leads_by_source"])
    assert data["upcoming_tours"][0]["id"] == tour_id


async def test_dashboard_on_empty_database(client, auth):
    data = (await client.get("/api/dashboard", headers=auth)).json()
    assert data["total_leads"] == 0
    assert data["conversion_rate"] == 0.0
    assert data["leads_by_source"] == []


# --- broadcast -------------------------------------------------------------
async def test_broadcast_preview_counts_segments(client, auth):
    tour_id = (await client.post("/api/tours", json=tour_payload(), headers=auth)).json()["id"]
    await _book(client, auth, tour_id)

    preview = await client.post(
        "/api/broadcasts/preview", json={"segment": "all", "message": "Hello"}, headers=auth
    )
    assert preview.status_code == 200, preview.text
    assert preview.json()["recipients"] == 1

    empty = await client.post("/api/broadcasts/preview", json={"segment": "all"}, headers=auth)
    assert empty.status_code == 422


async def test_announce_preview_is_localised(client, auth):
    tour_id = (await client.post("/api/tours", json=tour_payload(), headers=auth)).json()["id"]
    preview = await client.post(
        f"/api/tours/{tour_id}/announce/preview", json={"segment": "all"}, headers=auth
    )
    assert preview.status_code == 200, preview.text
    variants = preview.json()["variants"]
    assert set(variants) == {"en", "ru", "uz"}
    assert "New trek open" in variants["en"]
    assert "Открыта запись" in variants["ru"]
    assert "yozilish ochildi" in variants["uz"]


async def test_announce_override_replaces_the_generated_copy(client, auth):
    """An override still goes out per language: written languages get their own
    text, the rest fall back to it rather than to the generated announcement."""
    tour_id = (await client.post("/api/tours", json=tour_payload(), headers=auth)).json()["id"]
    preview = (
        await client.post(
            f"/api/tours/{tour_id}/announce/preview",
            json={"segment": "all", "message": "Custom text", "message_uz": "Maxsus matn"},
            headers=auth,
        )
    ).json()

    assert preview["message"] == "Custom text"
    assert preview["variants"]["en"] == "Custom text"
    assert preview["variants"]["uz"] == "Maxsus matn"
    assert preview["variants"]["ru"] == "Custom text", "unwritten languages fall back"
    assert "New trek open" not in preview["variants"]["en"], "the override wins"


# --- the AI campaign generator is gone -------------------------------------
async def test_campaign_endpoints_are_removed(client, auth):
    tour_id = (await client.post("/api/tours", json=tour_payload(), headers=auth)).json()["id"]
    # GET 404s; POST 405s, since the GET-only SPA catch-all matches the path but
    # not the method. Either way the endpoint is gone.
    assert (await client.get(f"/api/tours/{tour_id}/campaigns", headers=auth)).status_code == 404
    assert (
        await client.post(f"/api/tours/{tour_id}/campaigns", headers=auth)
    ).status_code in (404, 405)


async def test_no_anthropic_dependency_remains():
    import importlib.util
    from pathlib import Path

    assert importlib.util.find_spec("app.services.ai_campaign") is None
    backend = Path(__file__).resolve().parents[1]
    assert "anthropic" not in (backend / "requirements.txt").read_text().lower()
    sources = [
        p.read_text()
        for p in (backend / "app").rglob("*.py")
    ]
    assert not any("anthropic" in text.lower() for text in sources)


async def test_unknown_api_path_404s_instead_of_serving_the_spa(client, auth):
    response = await client.get("/api/nope", headers=auth)
    assert response.status_code == 404
    assert "text/html" not in response.headers.get("content-type", "")


async def test_path_traversal_cannot_escape_the_build_directory(client):
    response = await client.get("/../../backend/app/config.py")
    assert "SECRET" not in response.text and "DATABASE_URL" not in response.text

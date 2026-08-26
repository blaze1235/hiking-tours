"""Test fixtures. Runs against a real Postgres — the app uses Postgres-only SQL
(greatest(), enums), so SQLite would prove nothing.

The schema is built by running the actual Alembic migrations, so every test run
also verifies that migrations apply cleanly from scratch.
"""
import asyncio
import os
import subprocess
from pathlib import Path

import pytest
import pytest_asyncio

BACKEND = Path(__file__).resolve().parents[1]
ADMIN_URL = os.environ.get("TEST_ADMIN_DB", "postgresql://localhost:5432/postgres")
TEST_DB = os.environ.get("TEST_DB_NAME", "hiking_test")
TEST_URL = f"postgresql://localhost:5432/{TEST_DB}"

os.environ["DATABASE_URL"] = TEST_URL
os.environ["ADMIN_JWT_SECRET"] = "test-secret"
os.environ["BOT_TOKEN"] = ""
os.environ["BOT_USERNAME"] = "TestBot"
os.environ["ADMIN_TELEGRAM_IDS"] = "77001,77002"
os.environ["PUBLIC_URL"] = ""


def _recreate_database() -> None:
    import psycopg2
    from psycopg2.extensions import ISOLATION_LEVEL_AUTOCOMMIT

    conn = psycopg2.connect(ADMIN_URL)
    conn.set_isolation_level(ISOLATION_LEVEL_AUTOCOMMIT)
    with conn.cursor() as cur:
        cur.execute(
            "SELECT pg_terminate_backend(pid) FROM pg_stat_activity "
            "WHERE datname = %s AND pid <> pg_backend_pid()",
            (TEST_DB,),
        )
        cur.execute(f'DROP DATABASE IF EXISTS "{TEST_DB}"')
        cur.execute(f'CREATE DATABASE "{TEST_DB}"')
    conn.close()


@pytest.fixture(scope="session", autouse=True)
def database() -> None:
    _recreate_database()
    result = subprocess.run(
        [str(BACKEND / ".venv/bin/alembic"), "upgrade", "head"],
        cwd=BACKEND,
        capture_output=True,
        text=True,
        env={**os.environ, "DATABASE_URL": TEST_URL},
    )
    assert result.returncode == 0, f"alembic failed:\n{result.stdout}\n{result.stderr}"


@pytest.fixture(scope="session")
def event_loop():
    loop = asyncio.new_event_loop()
    yield loop
    loop.close()


@pytest_asyncio.fixture(autouse=True)
async def clean_tables():
    """Every test starts from an empty database but keeps the migrated schema.

    The engine is disposed afterwards: pytest-asyncio gives each test its own
    event loop, and a pooled asyncpg connection outliving its loop raises
    "Event loop is closed" during teardown.
    """
    from sqlalchemy import text

    from app.db import SessionLocal, engine

    async with SessionLocal() as session:
        await session.execute(
            text(
                # settings included: a test that changes the referral rate must
                # not leak that rate into the next test. Cleared means the
                # service falls back to its documented default.
                "TRUNCATE transactions, referral_rewards, payment_receipts, "
                "tour_images, bookings, interactions, broadcasts, clients, tours, "
                "meeting_points, destinations, tracking_links, settings, admin_users "
                "RESTART IDENTITY CASCADE"
            )
        )
        await session.commit()
    yield
    await engine.dispose()


@pytest_asyncio.fixture
async def client():
    import httpx

    from app.main import app

    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as c:
        yield c


@pytest_asyncio.fixture
async def admin_token(client):
    from app.db import SessionLocal
    from app.models import AdminUser
    from app.security import hash_password

    async with SessionLocal() as session:
        from app.models import AdminRole

        session.add(
            AdminUser(
                email="admin@test.local",
                password_hash=hash_password("secret123"),
                role=AdminRole.owner,
            )
        )
        await session.commit()

    response = await client.post(
        "/api/auth/login", json={"email": "admin@test.local", "password": "secret123"}
    )
    assert response.status_code == 200, response.text
    return response.json()["access_token"]


@pytest_asyncio.fixture
async def auth(admin_token):
    return {"Authorization": f"Bearer {admin_token}"}

"""Admin-tunable numbers, kept in the database rather than in env vars so they
can be changed from the dashboard without a redeploy."""
from decimal import Decimal, InvalidOperation

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Setting

REFERRAL_DISCOUNT = "referral_discount_percent"
DEPOSIT_PERCENT = "deposit_percent"

DEFAULTS: dict[str, str] = {
    REFERRAL_DISCOUNT: "10",
    # The house rule: half up front to hold the spot, half before departure.
    DEPOSIT_PERCENT: "50",
}


async def get(session: AsyncSession, key: str) -> str:
    value = await session.scalar(select(Setting.value).where(Setting.key == key))
    return value if value is not None else DEFAULTS.get(key, "")


async def set_value(session: AsyncSession, key: str, value: str) -> None:
    setting = await session.get(Setting, key)
    if setting is None:
        session.add(Setting(key=key, value=value))
    else:
        setting.value = value
    await session.flush()


async def referral_percent(session: AsyncSession) -> Decimal:
    """The discount an invite earns, clamped to something sane."""
    try:
        percent = Decimal(await get(session, REFERRAL_DISCOUNT))
    except (InvalidOperation, TypeError):
        percent = Decimal(DEFAULTS[REFERRAL_DISCOUNT])
    return max(Decimal(0), min(percent, Decimal(100)))


async def deposit_percent(session: AsyncSession) -> Decimal:
    """How much of the price must be paid to secure a booking."""
    try:
        percent = Decimal(await get(session, DEPOSIT_PERCENT))
    except (InvalidOperation, TypeError):
        percent = Decimal(DEFAULTS[DEPOSIT_PERCENT])
    # A 0% deposit would mean nothing is owed to book; 100% means pay in full.
    return max(Decimal(1), min(percent, Decimal(100)))


async def all_settings(session: AsyncSession) -> dict[str, str]:
    rows = (await session.execute(select(Setting.key, Setting.value))).all()
    stored = {k: v for k, v in rows}
    return {**DEFAULTS, **stored}

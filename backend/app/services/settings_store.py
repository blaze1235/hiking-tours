"""Admin-tunable numbers, kept in the database rather than in env vars so they
can be changed from the dashboard without a redeploy."""
from decimal import Decimal, InvalidOperation

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Setting

REFERRAL_DISCOUNT = "referral_discount_percent"

DEFAULTS: dict[str, str] = {
    REFERRAL_DISCOUNT: "10",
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


async def all_settings(session: AsyncSession) -> dict[str, str]:
    rows = (await session.execute(select(Setting.key, Setting.value))).all()
    stored = {k: v for k, v in rows}
    return {**DEFAULTS, **stored}

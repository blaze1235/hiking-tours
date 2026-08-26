"""Admin-tunable numbers — currently the referral discount rate."""
from decimal import Decimal

from fastapi import APIRouter

from app.deps import AdminDep, SessionDep
from app.schemas import SettingsOut, SettingsUpdate
from app.services import settings_store

router = APIRouter(prefix="/api/settings", tags=["settings"])


@router.get("", response_model=SettingsOut)
async def read_settings(session: SessionDep, admin: AdminDep) -> SettingsOut:
    return SettingsOut(referral_discount_percent=await settings_store.referral_percent(session))


@router.put("", response_model=SettingsOut)
async def update_settings(
    payload: SettingsUpdate, session: SessionDep, admin: AdminDep
) -> SettingsOut:
    # Stored as text so the table stays generic; normalised on the way in.
    await settings_store.set_value(
        session,
        settings_store.REFERRAL_DISCOUNT,
        f"{Decimal(payload.referral_discount_percent):g}",
    )
    await session.commit()
    return SettingsOut(referral_discount_percent=await settings_store.referral_percent(session))

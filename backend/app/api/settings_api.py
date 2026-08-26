"""Admin-tunable numbers: the referral discount and the deposit split."""
from decimal import Decimal

from fastapi import APIRouter, HTTPException

from app.deps import AdminDep, SessionDep
from app.schemas import SettingsOut, SettingsUpdate
from app.services import settings_store

router = APIRouter(prefix="/api/settings", tags=["settings"])


async def _current(session) -> SettingsOut:
    return SettingsOut(
        referral_discount_percent=await settings_store.referral_percent(session),
        deposit_percent=await settings_store.deposit_percent(session),
    )


@router.get("", response_model=SettingsOut)
async def read_settings(session: SessionDep, admin: AdminDep) -> SettingsOut:
    return await _current(session)


@router.put("", response_model=SettingsOut)
async def update_settings(
    payload: SettingsUpdate, session: SessionDep, admin: AdminDep
) -> SettingsOut:
    data = payload.model_dump(exclude_unset=True)
    if not any(value is not None for value in data.values()):
        raise HTTPException(status_code=422, detail="Nothing to update")

    # Stored as text so the table stays generic; normalised on the way in.
    keys = {
        "referral_discount_percent": settings_store.REFERRAL_DISCOUNT,
        "deposit_percent": settings_store.DEPOSIT_PERCENT,
    }
    for field, key in keys.items():
        if data.get(field) is not None:
            await settings_store.set_value(session, key, f"{Decimal(data[field]):g}")
    await session.commit()
    return await _current(session)

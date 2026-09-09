"""Owner-only clean-up: wiping test data so the system can start for real.

Everything here is irreversible, so every endpoint is owner-only and the bulk
reset needs the confirmation phrase typed out.
"""
import logging

from fastapi import APIRouter, HTTPException, status
from sqlalchemy import delete, func, select

from app.deps import OwnerDep, SessionDep
from app.models import (
    Booking,
    Broadcast,
    Client,
    Interaction,
    PaymentReceipt,
    ReferralReward,
    Tour,
    TourImage,
    TrackingLink,
    Transaction,
)
from app.schemas import ResetIn, ResetOut

log = logging.getLogger(__name__)
router = APIRouter(prefix="/api/maintenance", tags=["maintenance"])

CONFIRM_PHRASE = "DELETE"

# What each scope clears. Order matters: children before parents, so foreign
# keys never block the delete.
SCOPES: dict[str, list] = {
    "finance": [Transaction],
    "receipts": [PaymentReceipt],
    "bookings": [ReferralReward, PaymentReceipt, Transaction, Booking],
    "clients": [ReferralReward, PaymentReceipt, Transaction, Booking, Interaction, Client],
    "tours": [ReferralReward, PaymentReceipt, Transaction, Booking, TourImage, Tour],
    "referrals": [ReferralReward],
    "broadcasts": [Broadcast],
    "tracking_links": [TrackingLink],
}

SCOPE_HELP = {
    "finance": "every ledger entry, including rows created from approved receipts",
    "receipts": "every payment receipt photo and decision",
    "bookings": "every booking, plus the receipts, rewards and ledger rows tied to them",
    "clients": "every client and everything attached to them",
    "tours": "every tour, its photos, and every booking on it",
    "referrals": "every referral reward (invite links and who-invited-whom are kept)",
    "broadcasts": "the broadcast history",
    "tracking_links": "saved tracking links (client attribution is kept)",
}


@router.get("/scopes")
async def list_scopes(owner: OwnerDep) -> dict:
    """What can be cleared, and what each one takes with it."""
    return {
        "confirm_phrase": CONFIRM_PHRASE,
        "scopes": [{"key": key, "clears": SCOPE_HELP[key]} for key in SCOPES],
    }


@router.get("/counts")
async def counts(session: SessionDep, owner: OwnerDep) -> dict:
    """Row counts, so the owner can see what a reset would actually remove."""
    tables = {
        "transactions": Transaction,
        "receipts": PaymentReceipt,
        "bookings": Booking,
        "clients": Client,
        "tours": Tour,
        "referral_rewards": ReferralReward,
        "broadcasts": Broadcast,
        "tracking_links": TrackingLink,
        "tour_images": TourImage,
        "interactions": Interaction,
    }
    return {
        name: int(await session.scalar(select(func.count(model.id))) or 0)
        for name, model in tables.items()
    }


@router.post("/reset", response_model=ResetOut)
async def reset(payload: ResetIn, session: SessionDep, owner: OwnerDep) -> ResetOut:
    if payload.confirm != CONFIRM_PHRASE:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f'Type "{CONFIRM_PHRASE}" to confirm — nothing was deleted',
        )

    unknown = [scope for scope in payload.scopes if scope not in SCOPES]
    if unknown:
        raise HTTPException(status_code=422, detail=f"Unknown scope(s): {', '.join(unknown)}")

    # Collect the models once so overlapping scopes do not delete twice.
    models: list = []
    for scope in payload.scopes:
        for model in SCOPES[scope]:
            if model not in models:
                models.append(model)

    deleted: dict[str, int] = {}
    for model in models:
        result = await session.execute(delete(model))
        if result.rowcount:
            deleted[model.__tablename__] = result.rowcount
    await session.commit()

    log.warning(
        "MAINTENANCE RESET by %s — scopes=%s deleted=%s",
        owner.email,
        ",".join(payload.scopes),
        deleted,
    )
    return ResetOut(deleted=deleted)

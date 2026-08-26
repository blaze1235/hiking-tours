"""Referrals: a client invites friends, and earns a discount once an invited
friend actually travels — not merely when they book."""
import secrets
from datetime import datetime, timezone
from decimal import Decimal

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings as app_settings
from app.models import (
    Booking,
    Client,
    InteractionType,
    PaymentStatus,
    ReferralReward,
    RewardStatus,
    Tour,
    TourStatus,
)
from app.bot import texts
from app.services import clients as client_service
from app.services import settings_store

ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"  # no look-alike characters
CODE_LENGTH = 6
PREFIX = "ref_"


async def ensure_code(session: AsyncSession, client: Client) -> str:
    """Every client gets a code the first time they need one."""
    if client.referral_code:
        return client.referral_code
    for _ in range(10):
        candidate = "".join(secrets.choice(ALPHABET) for _ in range(CODE_LENGTH))
        clash = await session.scalar(
            select(Client.id).where(Client.referral_code == candidate)
        )
        if clash is None:
            client.referral_code = candidate
            await session.flush()
            return candidate
    raise RuntimeError("Could not allocate a referral code")


def link_for(code: str) -> str:
    return app_settings.start_link(f"{PREFIX}{code}")


def code_from_payload(payload: str | None) -> str | None:
    """`ref_ABC123` in a /start deep link means someone invited this person."""
    if not payload or not payload.startswith(PREFIX):
        return None
    code = payload[len(PREFIX) :]
    return code if code else None


async def attach_referrer(session: AsyncSession, client: Client, code: str) -> Client | None:
    """Record who invited a brand-new client. Never overwrites an existing link,
    and a client can never invite themselves."""
    if client.referred_by_id is not None:
        return None
    referrer = await session.scalar(select(Client).where(Client.referral_code == code))
    if referrer is None or referrer.id == client.id:
        return None
    client.referred_by_id = referrer.id
    await session.flush()
    await client_service.log(
        session,
        client.id,
        InteractionType.message,
        f"Invited by {referrer.full_name or referrer.telegram_id} (code {code})",
    )
    return referrer


async def on_booking(session: AsyncSession, booking: Booking) -> ReferralReward | None:
    """The invitee booked: open a pending reward for whoever invited them."""
    invitee = await session.get(Client, booking.client_id)
    if invitee is None or invitee.referred_by_id is None:
        return None

    existing = await session.scalar(
        select(ReferralReward).where(ReferralReward.invitee_booking_id == booking.id)
    )
    if existing is not None:
        return existing

    reward = ReferralReward(
        referrer_id=invitee.referred_by_id,
        invitee_id=invitee.id,
        invitee_booking_id=booking.id,
        percent=await settings_store.referral_percent(session),
    )
    session.add(reward)
    await session.flush()
    return reward


async def settle_tour(session: AsyncSession, tour_id: int) -> int:
    """A tour finished: every pending reward from it becomes earned.

    "Counts only if the invited person goes to the tour" — so this runs when the
    tour is marked completed, and only for people who actually paid something.
    """
    rows = (
        await session.execute(
            select(ReferralReward, Booking)
            .join(Booking, Booking.id == ReferralReward.invitee_booking_id)
            .where(
                Booking.tour_id == tour_id,
                ReferralReward.status == RewardStatus.pending,
            )
        )
    ).all()

    settled = 0
    now = datetime.now(timezone.utc)
    for reward, booking in rows:
        if booking.payment_status is PaymentStatus.unpaid:
            # Never showed up / never paid — the invite does not count.
            reward.status = RewardStatus.void
            continue
        reward.status = RewardStatus.earned
        reward.earned_at = now
        settled += 1
        await client_service.log(
            session,
            reward.referrer_id,
            InteractionType.admin_note,
            f"Referral reward earned: {texts.percent(reward.percent)}% off the next trek",
        )
    await session.flush()
    return settled


async def void_for_booking(session: AsyncSession, booking_id: int) -> None:
    """The invitee's booking was removed, so the pending reward dies with it."""
    reward = await session.scalar(
        select(ReferralReward).where(ReferralReward.invitee_booking_id == booking_id)
    )
    if reward is not None and reward.status is RewardStatus.pending:
        reward.status = RewardStatus.void
        await session.flush()


async def available_percent(session: AsyncSession, client_id: int) -> Decimal:
    """Total discount a client can spend right now, capped at 100%."""
    total = await session.scalar(
        select(func.coalesce(func.sum(ReferralReward.percent), 0)).where(
            ReferralReward.referrer_id == client_id,
            ReferralReward.status == RewardStatus.earned,
        )
    )
    return min(Decimal(total or 0), Decimal(100))


async def spend(session: AsyncSession, client_id: int, booking: Booking) -> Decimal:
    """Apply every earned reward to this booking and mark them used."""
    rewards = list(
        await session.scalars(
            select(ReferralReward)
            .where(
                ReferralReward.referrer_id == client_id,
                ReferralReward.status == RewardStatus.earned,
            )
            .order_by(ReferralReward.earned_at)
        )
    )
    if not rewards:
        return Decimal(0)

    used = Decimal(0)
    for reward in rewards:
        if used >= Decimal(100):
            break
        reward.status = RewardStatus.used
        reward.used_on_booking_id = booking.id
        used = min(Decimal(100), used + reward.percent)

    booking.discount_percent = used
    await session.flush()
    return used


async def summary(session: AsyncSession, client_id: int) -> dict:
    """What the bot's referral page and the client page both show."""
    invited = await session.scalar(
        select(func.count(Client.id)).where(Client.referred_by_id == client_id)
    )
    counts = dict(
        (
            await session.execute(
                select(ReferralReward.status, func.count(ReferralReward.id))
                .where(ReferralReward.referrer_id == client_id)
                .group_by(ReferralReward.status)
            )
        ).all()
    )
    travelled = await session.scalar(
        select(func.count(ReferralReward.id)).where(
            ReferralReward.referrer_id == client_id,
            ReferralReward.status.in_([RewardStatus.earned, RewardStatus.used]),
        )
    )
    return {
        "invited": int(invited or 0),
        "booked": int(counts.get(RewardStatus.pending, 0)),
        "travelled": int(travelled or 0),
        "available_percent": await available_percent(session, client_id),
        "used": int(counts.get(RewardStatus.used, 0)),
    }

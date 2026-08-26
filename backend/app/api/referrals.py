"""Referral programme: who invited whom, and which invites have paid off."""
from fastapi import APIRouter, Query
from sqlalchemy import func, select

from app.deps import AdminDep, SessionDep
from app.models import (
    Booking,
    Client,
    ReferralReward,
    RewardStatus,
    Tour,
    Transaction,
    TransactionType,
)
from app.schemas import ReferralRewardOut, ReferrerStat

router = APIRouter(prefix="/api/referrals", tags=["referrals"])


@router.get("/rewards", response_model=list[ReferralRewardOut])
async def list_rewards(
    session: SessionDep,
    admin: AdminDep,
    status_filter: RewardStatus | None = Query(None, alias="status"),
) -> list[ReferralRewardOut]:
    referrer = Client.__table__.alias("referrer")
    invitee = Client.__table__.alias("invitee")
    stmt = (
        select(
            ReferralReward,
            referrer.c.full_name.label("referrer_name"),
            invitee.c.full_name.label("invitee_name"),
            Tour.name.label("tour_name"),
        )
        .join(referrer, referrer.c.id == ReferralReward.referrer_id)
        .join(invitee, invitee.c.id == ReferralReward.invitee_id)
        .outerjoin(Booking, Booking.id == ReferralReward.invitee_booking_id)
        .outerjoin(Tour, Tour.id == Booking.tour_id)
        .order_by(ReferralReward.created_at.desc())
    )
    if status_filter is not None:
        stmt = stmt.where(ReferralReward.status == status_filter)

    rows = (await session.execute(stmt)).all()
    return [
        ReferralRewardOut(
            id=r.id,
            referrer_id=r.referrer_id,
            referrer_name=referrer_name,
            invitee_id=r.invitee_id,
            invitee_name=invitee_name,
            tour_name=tour_name,
            percent=r.percent,
            status=r.status,
            earned_at=r.earned_at,
            created_at=r.created_at,
        )
        for r, referrer_name, invitee_name, tour_name in rows
    ]


@router.get("/leaderboard", response_model=list[ReferrerStat])
async def leaderboard(session: SessionDep, admin: AdminDep) -> list[ReferrerStat]:
    """Who actually brings people in — and how much money those people spend."""
    invited = (
        select(Client.referred_by_id.label("referrer_id"), func.count(Client.id).label("invited"))
        .where(Client.referred_by_id.isnot(None))
        .group_by(Client.referred_by_id)
        .subquery()
    )
    travelled = (
        select(
            ReferralReward.referrer_id,
            func.count(ReferralReward.id).label("travelled"),
        )
        .where(ReferralReward.status.in_([RewardStatus.earned, RewardStatus.used]))
        .group_by(ReferralReward.referrer_id)
        .subquery()
    )
    # Revenue earned from the people a referrer brought in.
    revenue = (
        select(
            Client.referred_by_id.label("referrer_id"),
            func.coalesce(func.sum(Transaction.amount), 0).label("revenue"),
        )
        .join(Transaction, Transaction.client_id == Client.id)
        .where(
            Client.referred_by_id.isnot(None),
            Transaction.type == TransactionType.income,
        )
        .group_by(Client.referred_by_id)
        .subquery()
    )

    rows = (
        await session.execute(
            select(
                Client.id,
                Client.full_name,
                invited.c.invited,
                func.coalesce(travelled.c.travelled, 0).label("travelled"),
                func.coalesce(revenue.c.revenue, 0).label("revenue"),
            )
            .join(invited, invited.c.referrer_id == Client.id)
            .outerjoin(travelled, travelled.c.referrer_id == Client.id)
            .outerjoin(revenue, revenue.c.referrer_id == Client.id)
            .order_by(invited.c.invited.desc())
            .limit(50)
        )
    ).all()
    return [
        ReferrerStat(
            client_id=r.id,
            name=r.full_name,
            invited=int(r.invited),
            travelled=int(r.travelled),
            revenue_from_invitees=r.revenue,
        )
        for r in rows
    ]

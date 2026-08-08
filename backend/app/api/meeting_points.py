"""Saved meeting points — the pickup spots you use over and over."""
from fastapi import APIRouter, HTTPException, status
from sqlalchemy import func, select

from app.deps import AdminDep, SessionDep
from app.models import MeetingPoint, Tour
from app.schemas import MeetingPointIn, MeetingPointOut, MeetingPointUpdate

router = APIRouter(prefix="/api/meeting-points", tags=["meeting-points"])


def _out(point: MeetingPoint, tours_count: int = 0) -> MeetingPointOut:
    return MeetingPointOut.model_validate(point).model_copy(
        update={"tours_count": int(tours_count)}
    )


@router.get("", response_model=list[MeetingPointOut])
async def list_points(
    session: SessionDep, admin: AdminDep, include_inactive: bool = True
) -> list[MeetingPointOut]:
    counts = (
        select(Tour.meeting_point_id, func.count(Tour.id).label("n"))
        .where(Tour.meeting_point_id.isnot(None))
        .group_by(Tour.meeting_point_id)
        .subquery()
    )
    stmt = select(MeetingPoint, func.coalesce(counts.c.n, 0)).outerjoin(
        counts, counts.c.meeting_point_id == MeetingPoint.id
    )
    if not include_inactive:
        stmt = stmt.where(MeetingPoint.is_active.is_(True))
    rows = (await session.execute(stmt.order_by(MeetingPoint.name))).all()
    return [_out(point, n) for point, n in rows]


@router.post("", response_model=MeetingPointOut, status_code=status.HTTP_201_CREATED)
async def create_point(
    payload: MeetingPointIn, session: SessionDep, admin: AdminDep
) -> MeetingPointOut:
    exists = await session.scalar(
        select(MeetingPoint).where(MeetingPoint.name == payload.name.strip())
    )
    if exists is not None:
        raise HTTPException(status_code=409, detail="A meeting point with that name exists")
    point = MeetingPoint(
        name=payload.name.strip(),
        address=payload.address.strip(),
        notes=payload.notes,
        is_active=payload.is_active,
    )
    session.add(point)
    await session.commit()
    return _out(point)


@router.patch("/{point_id}", response_model=MeetingPointOut)
async def update_point(
    point_id: int, payload: MeetingPointUpdate, session: SessionDep, admin: AdminDep
) -> MeetingPointOut:
    point = await session.get(MeetingPoint, point_id)
    if point is None:
        raise HTTPException(status_code=404, detail="Meeting point not found")

    data = payload.model_dump(exclude_unset=True)
    if data.get("name"):
        clash = await session.scalar(
            select(MeetingPoint).where(
                MeetingPoint.name == data["name"].strip(), MeetingPoint.id != point_id
            )
        )
        if clash is not None:
            raise HTTPException(status_code=409, detail="A meeting point with that name exists")
    for field, value in data.items():
        if value is not None:
            setattr(point, field, value.strip() if isinstance(value, str) else value)
    await session.commit()

    count = await session.scalar(
        select(func.count(Tour.id)).where(Tour.meeting_point_id == point_id)
    )
    return _out(point, count or 0)


@router.delete("/{point_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_point(point_id: int, session: SessionDep, admin: AdminDep) -> None:
    """Only unused points can be deleted. A point a tour depends on is
    deactivated instead — deleting it would strip that tour's meeting point and
    quietly change what registered clients were told."""
    point = await session.get(MeetingPoint, point_id)
    if point is None:
        raise HTTPException(status_code=404, detail="Meeting point not found")

    in_use = await session.scalar(
        select(func.count(Tour.id)).where(Tour.meeting_point_id == point_id)
    )
    if in_use:
        raise HTTPException(
            status_code=409,
            detail=(
                f"{in_use} tour(s) use this meeting point. "
                "Deactivate it instead to hide it from the picker."
            ),
        )
    await session.delete(point)
    await session.commit()

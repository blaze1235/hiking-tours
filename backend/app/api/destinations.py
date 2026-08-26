"""Destinations: the reusable write-up behind a tour, so nothing is retyped."""
from fastapi import APIRouter, HTTPException, status
from sqlalchemy import func, select

from app.deps import AdminDep, SessionDep
from app.models import Destination, MeetingPoint, Tour
from app.schemas import DestinationIn, DestinationOut, DestinationUpdate

router = APIRouter(prefix="/api/destinations", tags=["destinations"])


def _out(destination: Destination, tours_count: int = 0) -> DestinationOut:
    return DestinationOut.model_validate(destination).model_copy(
        update={"tours_count": int(tours_count)}
    )


async def _check_meeting_point(session, meeting_point_id: int | None) -> None:
    if meeting_point_id is None:
        return
    if await session.get(MeetingPoint, meeting_point_id) is None:
        raise HTTPException(status_code=422, detail="That meeting point does not exist")


@router.get("", response_model=list[DestinationOut])
async def list_destinations(
    session: SessionDep, admin: AdminDep, include_inactive: bool = True
) -> list[DestinationOut]:
    counts = (
        select(Tour.destination_id, func.count(Tour.id).label("n"))
        .where(Tour.destination_id.isnot(None))
        .group_by(Tour.destination_id)
        .subquery()
    )
    stmt = select(Destination, func.coalesce(counts.c.n, 0)).outerjoin(
        counts, counts.c.destination_id == Destination.id
    )
    if not include_inactive:
        stmt = stmt.where(Destination.is_active.is_(True))
    rows = (await session.execute(stmt.order_by(Destination.name))).all()
    return [_out(destination, n) for destination, n in rows]


@router.post("", response_model=DestinationOut, status_code=status.HTTP_201_CREATED)
async def create_destination(
    payload: DestinationIn, session: SessionDep, admin: AdminDep
) -> DestinationOut:
    name = payload.name.strip()
    if await session.scalar(select(Destination).where(Destination.name == name)):
        raise HTTPException(status_code=409, detail="A destination with that name exists")
    await _check_meeting_point(session, payload.meeting_point_id)

    destination = Destination(**{**payload.model_dump(), "name": name})
    session.add(destination)
    await session.commit()
    return _out(destination)


@router.patch("/{destination_id}", response_model=DestinationOut)
async def update_destination(
    destination_id: int, payload: DestinationUpdate, session: SessionDep, admin: AdminDep
) -> DestinationOut:
    destination = await session.get(Destination, destination_id)
    if destination is None:
        raise HTTPException(status_code=404, detail="Destination not found")

    data = payload.model_dump(exclude_unset=True)
    if data.get("name"):
        clash = await session.scalar(
            select(Destination).where(
                Destination.name == data["name"].strip(), Destination.id != destination_id
            )
        )
        if clash is not None:
            raise HTTPException(status_code=409, detail="A destination with that name exists")
    if "meeting_point_id" in data:
        await _check_meeting_point(session, data["meeting_point_id"])

    for field, value in data.items():
        if value is not None:
            setattr(destination, field, value.strip() if isinstance(value, str) else value)
    await session.commit()

    count = await session.scalar(
        select(func.count(Tour.id)).where(Tour.destination_id == destination_id)
    )
    return _out(destination, count or 0)


@router.delete("/{destination_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_destination(
    destination_id: int, session: SessionDep, admin: AdminDep
) -> None:
    """A destination a tour was built from is deactivated, not deleted — the
    tours keep their own copy of the text, but the history stays intact."""
    destination = await session.get(Destination, destination_id)
    if destination is None:
        raise HTTPException(status_code=404, detail="Destination not found")

    in_use = await session.scalar(
        select(func.count(Tour.id)).where(Tour.destination_id == destination_id)
    )
    if in_use:
        raise HTTPException(
            status_code=409,
            detail=f"{in_use} tour(s) came from this destination. Deactivate it instead.",
        )
    await session.delete(destination)
    await session.commit()

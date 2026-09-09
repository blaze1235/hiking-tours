"""The money side: the ledger, and the P&L built from it."""
from datetime import date

from fastapi import APIRouter, HTTPException, Query, status
from sqlalchemy import select

from app.deps import AdminDep, OwnerDep, SessionDep
from app.models import AdminRole, Client, Tour, Transaction, TransactionType
from app.schemas import (
    CategoryTotal,
    MonthTotal,
    ProfitAndLoss,
    TourProfit,
    TransactionIn,
    TransactionOut,
    TransactionUpdate,
)
from app.services import finance

router = APIRouter(prefix="/api/finance", tags=["finance"])


def _out(entry: Transaction, tour_name: str | None, client_name: str | None) -> TransactionOut:
    return TransactionOut.model_validate(entry).model_copy(
        update={"tour_name": tour_name, "client_name": client_name}
    )


@router.get("/categories")
async def categories(admin: AdminDep) -> dict:
    return {
        "expense": finance.EXPENSE_CATEGORIES,
        "income": [finance.PAYMENT_CATEGORY, "sponsorship", "merchandise", "other"],
    }


@router.get("/transactions", response_model=list[TransactionOut])
async def list_transactions(
    session: SessionDep,
    admin: AdminDep,
    type_filter: TransactionType | None = Query(None, alias="type"),
    tour_id: int | None = None,
    client_id: int | None = None,
    category: str | None = None,
    date_from: date | None = None,
    date_to: date | None = None,
    limit: int = Query(200, le=1000),
) -> list[TransactionOut]:
    stmt = (
        select(Transaction, Tour.name, Client.full_name)
        .outerjoin(Tour, Tour.id == Transaction.tour_id)
        .outerjoin(Client, Client.id == Transaction.client_id)
    )
    if type_filter is not None:
        stmt = stmt.where(Transaction.type == type_filter)
    if tour_id is not None:
        stmt = stmt.where(Transaction.tour_id == tour_id)
    if client_id is not None:
        stmt = stmt.where(Transaction.client_id == client_id)
    if category:
        stmt = stmt.where(Transaction.category == category)
    if date_from:
        stmt = stmt.where(Transaction.occurred_on >= date_from)
    if date_to:
        stmt = stmt.where(Transaction.occurred_on <= date_to)

    rows = (
        await session.execute(
            stmt.order_by(Transaction.occurred_on.desc(), Transaction.id.desc()).limit(limit)
        )
    ).all()
    return [_out(entry, tour_name, client_name) for entry, tour_name, client_name in rows]


@router.post("/transactions", response_model=TransactionOut, status_code=status.HTTP_201_CREATED)
async def create_transaction(
    payload: TransactionIn, session: SessionDep, admin: AdminDep
) -> TransactionOut:
    if payload.tour_id is not None and await session.get(Tour, payload.tour_id) is None:
        raise HTTPException(status_code=422, detail="That tour does not exist")
    if payload.client_id is not None and await session.get(Client, payload.client_id) is None:
        raise HTTPException(status_code=422, detail="That client does not exist")

    entry = Transaction(**payload.model_dump(), created_by=admin.email)
    session.add(entry)
    await session.commit()

    tour = await session.get(Tour, entry.tour_id) if entry.tour_id else None
    client = await session.get(Client, entry.client_id) if entry.client_id else None
    return _out(entry, tour.name if tour else None, client.full_name if client else None)


@router.patch("/transactions/{entry_id}", response_model=TransactionOut)
async def update_transaction(
    entry_id: int, payload: TransactionUpdate, session: SessionDep, admin: AdminDep
) -> TransactionOut:
    entry = await session.get(Transaction, entry_id)
    if entry is None:
        raise HTTPException(status_code=404, detail="Transaction not found")
    if entry.receipt_id is not None:
        raise HTTPException(
            status_code=409,
            detail="This row came from an approved receipt. Change the receipt instead.",
        )
    for field, value in payload.model_dump(exclude_unset=True).items():
        if value is not None:
            setattr(entry, field, value)
    await session.commit()
    # Read the stored value back so numeric scale matches every other response.
    await session.refresh(entry)

    tour = await session.get(Tour, entry.tour_id) if entry.tour_id else None
    client = await session.get(Client, entry.client_id) if entry.client_id else None
    return _out(entry, tour.name if tour else None, client.full_name if client else None)


@router.delete("/transactions/{entry_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_transaction(
    entry_id: int, session: SessionDep, admin: AdminDep, force: bool = False
) -> None:
    """Staff may delete rows they entered. Removing a row that came from an
    approved receipt needs `force=true` and an owner, since it breaks the tie
    between the receipt and the ledger."""
    entry = await session.get(Transaction, entry_id)
    if entry is None:
        raise HTTPException(status_code=404, detail="Transaction not found")

    if entry.receipt_id is not None:
        if not force:
            raise HTTPException(
                status_code=409,
                detail=(
                    "This row came from an approved receipt. Change the receipt, or "
                    "delete it with force=true as an owner."
                ),
            )
        if admin.role is not AdminRole.owner:
            raise HTTPException(
                status_code=403, detail="Only an owner can delete a receipt-backed row"
            )

    await session.delete(entry)
    await session.commit()


@router.get("/pnl", response_model=ProfitAndLoss)
async def profit_and_loss(
    session: SessionDep,
    admin: AdminDep,
    date_from: date | None = None,
    date_to: date | None = None,
) -> ProfitAndLoss:
    totals = await finance.totals(session, date_from, date_to)
    owed = await finance.outstanding(session)
    return ProfitAndLoss(
        **totals,
        outstanding=owed["amount"],
        outstanding_bookings=owed["bookings"],
        by_category=[CategoryTotal(**row) for row in await finance.by_category(session, date_from, date_to)],
        by_month=[MonthTotal(**row) for row in await finance.monthly(session)],
        by_tour=[TourProfit(**row) for row in await finance.by_tour(session)],
    )

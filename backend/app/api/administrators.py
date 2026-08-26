"""Staff accounts. Owners manage the team; staff run the day to day."""
from datetime import datetime, timezone

from fastapi import APIRouter, HTTPException, status
from sqlalchemy import func, select

from app.deps import AdminDep, SessionDep
from app.models import AdminRole, AdminUser
from app.schemas import AdminIn, AdminOut, AdminPasswordReset, AdminUpdate
from app.security import hash_password

router = APIRouter(prefix="/api/administrators", tags=["administrators"])

MIN_PASSWORD = 8


def _require_owner(admin: AdminUser) -> None:
    if admin.role is not AdminRole.owner:
        raise HTTPException(
            status_code=403, detail="Only an owner can manage administrator accounts"
        )


async def _owner_count(session, exclude_id: int | None = None) -> int:
    stmt = select(func.count(AdminUser.id)).where(
        AdminUser.role == AdminRole.owner, AdminUser.is_active.is_(True)
    )
    if exclude_id is not None:
        stmt = stmt.where(AdminUser.id != exclude_id)
    return int(await session.scalar(stmt) or 0)


@router.get("", response_model=list[AdminOut])
async def list_admins(session: SessionDep, admin: AdminDep) -> list[AdminOut]:
    _require_owner(admin)
    rows = await session.scalars(select(AdminUser).order_by(AdminUser.created_at))
    return [AdminOut.model_validate(row) for row in rows.all()]


@router.get("/me", response_model=AdminOut)
async def me(admin: AdminDep) -> AdminOut:
    """Any signed-in admin can see their own account, owner or not."""
    return AdminOut.model_validate(admin)


@router.post("", response_model=AdminOut, status_code=status.HTTP_201_CREATED)
async def create_admin(payload: AdminIn, session: SessionDep, admin: AdminDep) -> AdminOut:
    _require_owner(admin)
    login = payload.email.lower().strip()

    if await session.scalar(select(AdminUser).where(AdminUser.email == login)):
        raise HTTPException(status_code=409, detail="That login is already taken")
    if len(payload.password) < MIN_PASSWORD:
        raise HTTPException(
            status_code=422, detail=f"Use at least {MIN_PASSWORD} characters for the password"
        )

    account = AdminUser(
        email=login,
        full_name=payload.full_name,
        role=payload.role,
        password_hash=hash_password(payload.password),
    )
    session.add(account)
    await session.commit()
    return AdminOut.model_validate(account)


@router.patch("/{admin_id}", response_model=AdminOut)
async def update_admin(
    admin_id: int, payload: AdminUpdate, session: SessionDep, admin: AdminDep
) -> AdminOut:
    _require_owner(admin)
    account = await session.get(AdminUser, admin_id)
    if account is None:
        raise HTTPException(status_code=404, detail="Administrator not found")

    data = payload.model_dump(exclude_unset=True)

    # Locking yourself out, or removing the last owner, is never what you meant.
    if account.id == admin.id and data.get("is_active") is False:
        raise HTTPException(status_code=409, detail="You cannot deactivate your own account")
    losing_owner = (data.get("role") is not None and data["role"] is not AdminRole.owner) or (
        data.get("is_active") is False
    )
    if account.role is AdminRole.owner and losing_owner and await _owner_count(
        session, exclude_id=account.id
    ) == 0:
        raise HTTPException(
            status_code=409, detail="There must always be at least one active owner"
        )

    for field, value in data.items():
        if value is not None:
            setattr(account, field, value)
    await session.commit()
    return AdminOut.model_validate(account)


@router.post("/{admin_id}/password", response_model=AdminOut)
async def reset_password(
    admin_id: int, payload: AdminPasswordReset, session: SessionDep, admin: AdminDep
) -> AdminOut:
    """Owners reset anyone's password; anyone may change their own."""
    account = await session.get(AdminUser, admin_id)
    if account is None:
        raise HTTPException(status_code=404, detail="Administrator not found")
    if admin.role is not AdminRole.owner and account.id != admin.id:
        raise HTTPException(status_code=403, detail="You can only change your own password")
    if len(payload.password) < MIN_PASSWORD:
        raise HTTPException(
            status_code=422, detail=f"Use at least {MIN_PASSWORD} characters for the password"
        )

    account.password_hash = hash_password(payload.password)
    await session.commit()
    return AdminOut.model_validate(account)


@router.delete("/{admin_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_admin(admin_id: int, session: SessionDep, admin: AdminDep) -> None:
    _require_owner(admin)
    account = await session.get(AdminUser, admin_id)
    if account is None:
        raise HTTPException(status_code=404, detail="Administrator not found")
    if account.id == admin.id:
        raise HTTPException(status_code=409, detail="You cannot delete your own account")
    if account.role is AdminRole.owner and await _owner_count(session, exclude_id=account.id) == 0:
        raise HTTPException(
            status_code=409, detail="There must always be at least one active owner"
        )
    await session.delete(account)
    await session.commit()

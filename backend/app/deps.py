"""Shared FastAPI dependencies."""
from typing import Annotated

from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db import get_session
from app.models import AdminRole, AdminUser
from app.security import decode_access_token

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/auth/login")

SessionDep = Annotated[AsyncSession, Depends(get_session)]


async def current_admin(
    token: Annotated[str, Depends(oauth2_scheme)], session: SessionDep
) -> AdminUser:
    unauthorized = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Not authenticated",
        headers={"WWW-Authenticate": "Bearer"},
    )
    email = decode_access_token(token)
    if email is None:
        raise unauthorized
    admin = await session.scalar(select(AdminUser).where(AdminUser.email == email))
    if admin is None or not admin.is_active:
        raise unauthorized
    return admin


AdminDep = Annotated[AdminUser, Depends(current_admin)]


async def current_owner(admin: "AdminDep") -> AdminUser:
    """Destructive and irreversible actions are owner-only."""
    if admin.role is not AdminRole.owner:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only an owner can do that",
        )
    return admin


OwnerDep = Annotated[AdminUser, Depends(current_owner)]

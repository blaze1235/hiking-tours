"""Admin login for the whole team."""
from datetime import datetime, timezone

from fastapi import APIRouter, HTTPException, status
from sqlalchemy import select

from app.deps import AdminDep, SessionDep
from app.models import AdminUser
from app.schemas import LoginIn, TokenOut
from app.security import create_access_token, verify_password

router = APIRouter(prefix="/api/auth", tags=["auth"])


@router.post("/login", response_model=TokenOut)
async def login(payload: LoginIn, session: SessionDep) -> TokenOut:
    admin = await session.scalar(
        select(AdminUser).where(AdminUser.email == payload.email.lower().strip())
    )
    if admin is None or not admin.is_active or not verify_password(
        payload.password, admin.password_hash
    ):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid email or password"
        )
    # Useful on the Administrators page: who is actually using their account.
    admin.last_login_at = datetime.now(timezone.utc)
    await session.commit()
    return TokenOut(access_token=create_access_token(admin.email), email=admin.email)


@router.get("/me")
async def me(admin: AdminDep) -> dict:
    return {"email": admin.email}

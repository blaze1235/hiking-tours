"""Create (or reset the password of) an admin user.

    python -m scripts.create_admin ablaze 'a-strong-password'

The login name can be an email or a plain username — it is just an identifier.

With no arguments it prompts, so the password never lands in shell history. That
needs a real terminal: over `railway ssh <command>` there is no TTY and the
prompt would hang forever, so we detect that and say so instead.
"""
import asyncio
import getpass
import sys

from sqlalchemy import func, select

from app.db import SessionLocal
from app.models import AdminRole, AdminUser
from app.security import hash_password


NO_TTY_HELP = """No terminal attached, so there is nothing to prompt on.

Either open an interactive shell first:

    railway ssh --service hiking-app
    python -m scripts.create_admin

or pass the credentials as arguments (they land in your shell history):

    railway ssh --service hiking-app "python -m scripts.create_admin ablaze 'your-password'"
"""


async def main(email: str, password: str) -> None:
    email = email.lower().strip()
    async with SessionLocal() as session:
        admin = await session.scalar(select(AdminUser).where(AdminUser.email == email))
        if admin is None:
            # The very first account must be an owner, or nobody could ever add
            # the rest of the team. Later ones default to staff.
            existing = await session.scalar(select(func.count(AdminUser.id))) or 0
            role = AdminRole.owner if existing == 0 else AdminRole.staff
            session.add(
                AdminUser(email=email, password_hash=hash_password(password), role=role)
            )
            action = f"created ({role.value})"
        else:
            admin.password_hash = hash_password(password)
            admin.is_active = True
            action = f"password reset for ({admin.role.value})"
        await session.commit()
    print(f"Admin {action}: {email}")


if __name__ == "__main__":
    if len(sys.argv) >= 3:
        asyncio.run(main(sys.argv[1], sys.argv[2]))
    else:
        if not sys.stdin.isatty():
            sys.exit(NO_TTY_HELP)
        addr = input("Admin login name: ")
        pwd = getpass.getpass("Password: ")
        if getpass.getpass("Repeat password: ") != pwd:
            sys.exit("Passwords do not match.")
        if len(pwd) < 8:
            sys.exit("Use at least 8 characters.")
        asyncio.run(main(addr, pwd))

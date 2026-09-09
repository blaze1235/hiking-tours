"""Client lookup/creation and the interaction log."""
from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Client, ClientStatus, Interaction, InteractionType, Language


async def get_by_telegram_id(session: AsyncSession, telegram_id: int) -> Client | None:
    return await session.scalar(select(Client).where(Client.telegram_id == telegram_id))


async def get_or_create(
    session: AsyncSession,
    telegram_id: int,
    *,
    username: str | None = None,
    full_name: str | None = None,
    source: str | None = None,
    language: Language | None = None,
) -> tuple[Client, bool]:
    """Returns (client, created). An existing client keeps their original source."""
    client = await get_by_telegram_id(session, telegram_id)
    if client is not None:
        client.last_activity_at = datetime.now(timezone.utc)
        if username and client.username != username:
            client.username = username
        # Any message proves the bot is not blocked any more.
        if client.bot_blocked:
            client.bot_blocked = False
            client.bot_blocked_at = None
            await log(
                session, client.id, InteractionType.status_change, "Unblocked the bot"
            )
        # source is deliberately not updated — first touch owns the attribution.
        await session.flush()
        return client, False

    client = Client(
        telegram_id=telegram_id,
        username=username,
        full_name=full_name,
        source=source or "direct",
        status=ClientStatus.new,
        language=language or Language.en,
    )
    session.add(client)
    await session.flush()
    return client, True


async def log(
    session: AsyncSession,
    client_id: int,
    type_: InteractionType,
    content: str,
) -> Interaction:
    interaction = Interaction(client_id=client_id, type=type_, content=content)
    session.add(interaction)
    await session.flush()
    return interaction


async def set_status(
    session: AsyncSession, client: Client, status: ClientStatus, note: str = ""
) -> None:
    if client.status == status:
        return
    previous = client.status.value
    client.status = status
    client.last_activity_at = datetime.now(timezone.utc)
    await session.flush()
    await log(
        session,
        client.id,
        InteractionType.status_change,
        f"{previous} → {status.value}" + (f" ({note})" if note else ""),
    )

"""FastAPI app: admin API + Telegram webhook, one Railway service."""
import asyncio
import logging
from contextlib import asynccontextmanager
from pathlib import Path

from aiogram.types import BotCommand, Update
from fastapi import APIRouter, FastAPI, Header, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from app.api import (
    administrators,
    auth,
    broadcasts,
    clients,
    dashboard,
    destinations,
    finance,
    links,
    maintenance,
    meeting_points,
    receipts,
    referrals,
    settings_api,
    tours,
)
from app.bot.bot import bot, dp, register_handlers
from app.bot.i18n import COMMAND_MENU, DEFAULT
from app.config import settings

logging.basicConfig(level=logging.INFO)
log = logging.getLogger(__name__)

FRONTEND_DIST = Path(__file__).resolve().parents[2] / "frontend" / "dist"


async def _publish_command_menu() -> None:
    """Telegram picks the menu matching the user's app language, so /language is
    discoverable before they have ever talked to the bot."""
    for lang, entries in COMMAND_MENU.items():
        commands = [BotCommand(command=name, description=label) for name, label in entries]
        try:
            if lang is DEFAULT:
                await bot.set_my_commands(commands)  # fallback for every other locale
            await bot.set_my_commands(commands, language_code=lang.value)
        except Exception as exc:  # noqa: BLE001 - a cosmetic menu must not block boot
            log.warning("Could not set the %s command menu: %s", lang.value, exc)


async def _start_bot() -> asyncio.Task | None:
    if not settings.BOT_TOKEN:
        log.warning("BOT_TOKEN is not set — the bot is disabled.")
        return None

    register_handlers()
    await _publish_command_menu()
    if settings.BOT_POLLING or not settings.PUBLIC_URL:
        await bot.delete_webhook(drop_pending_updates=True)
        log.info("Bot started in polling mode.")
        return asyncio.create_task(dp.start_polling(bot, handle_signals=False))

    url = settings.PUBLIC_URL.rstrip("/") + settings.webhook_path
    await bot.set_webhook(
        url,
        secret_token=settings.WEBHOOK_SECRET,
        drop_pending_updates=True,
        allowed_updates=dp.resolve_used_update_types(),
    )
    log.info("Webhook set to %s", url)
    return None


@asynccontextmanager
async def lifespan(app: FastAPI):
    task = await _start_bot()
    try:
        yield
    finally:
        if task is not None:
            task.cancel()
        await bot.session.close()


app = FastAPI(title="Hiking Tours Admin API", lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    # Auth rides in the Authorization header, not cookies — and `*` origins are
    # only legal when credentials are off.
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)

for module in (
    auth,
    dashboard,
    tours,
    clients,
    broadcasts,
    links,
    maintenance,
    meeting_points,
    receipts,
    finance,
    referrals,
    settings_api,
    administrators,
    destinations,
):
    app.include_router(module.router)

telegram = APIRouter(tags=["telegram"])


@telegram.post(settings.webhook_path)
async def telegram_webhook(
    request: Request, x_telegram_bot_api_secret_token: str = Header(default="")
) -> dict:
    if x_telegram_bot_api_secret_token != settings.WEBHOOK_SECRET:
        raise HTTPException(status_code=403, detail="Bad webhook secret")
    register_handlers()
    await dp.feed_update(bot, Update.model_validate(await request.json(), context={"bot": bot}))
    return {"ok": True}


app.include_router(telegram)


@app.get("/health")
async def health() -> dict:
    return {"status": "ok"}


# Serve the built dashboard from the same service when it has been built.
if FRONTEND_DIST.is_dir():
    app.mount("/assets", StaticFiles(directory=FRONTEND_DIST / "assets"), name="assets")

    # Anything the API owns must 404 as JSON. Without this the catch-all below
    # answers an unknown /api/... path with index.html and a 200, so a typo or a
    # removed endpoint looks like a success that returns HTML.
    API_PREFIXES = ("api", "telegram", "docs", "redoc", "openapi.json", "health")

    @app.get("/{full_path:path}", include_in_schema=False)
    async def spa(full_path: str) -> FileResponse:
        if full_path.split("/", 1)[0] in API_PREFIXES:
            raise HTTPException(status_code=404, detail="Not found")
        candidate = (FRONTEND_DIST / full_path).resolve()
        # Never serve outside the build directory, whatever the path contains.
        if (
            full_path
            and candidate.is_file()
            and candidate.is_relative_to(FRONTEND_DIST.resolve())
        ):
            return FileResponse(candidate)
        return FileResponse(FRONTEND_DIST / "index.html")

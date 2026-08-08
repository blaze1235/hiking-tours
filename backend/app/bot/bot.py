"""aiogram Bot/Dispatcher singletons, shared by the webhook route and the poller."""
from aiogram import Bot, Dispatcher
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode
from aiogram.fsm.storage.memory import MemoryStorage

from app.config import settings

bot = Bot(
    token=settings.BOT_TOKEN or "0:placeholder",
    default=DefaultBotProperties(parse_mode=ParseMode.HTML),
)
dp = Dispatcher(storage=MemoryStorage())


def register_handlers() -> None:
    from app.bot import handlers

    if handlers.router not in dp.sub_routers:
        dp.include_router(handlers.router)

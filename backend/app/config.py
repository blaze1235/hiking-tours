"""Application settings, read from environment variables."""
from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


def _normalize(url: str, driver: str) -> str:
    """Railway hands out `postgres://...`; SQLAlchemy wants an explicit driver."""
    if url.startswith("postgres://"):
        url = url.replace("postgres://", "postgresql://", 1)
    if url.startswith("postgresql://"):
        url = url.replace("postgresql://", f"postgresql+{driver}://", 1)
    return url


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    DATABASE_URL: str = "postgresql://postgres:postgres@localhost:5432/hiking"
    BOT_TOKEN: str = ""
    BOT_USERNAME: str = "YourBot"
    ADMIN_JWT_SECRET: str = "change-me"
    # Telegram user IDs allowed to approve receipts from inside the bot.
    # Comma separated, e.g. "123456789,987654321". Send /myid to the bot to
    # find yours.
    ADMIN_TELEGRAM_IDS: str = ""

    # Guard rails for tour photo uploads.
    MAX_IMAGE_BYTES: int = 5 * 1024 * 1024
    MAX_IMAGES_PER_TOUR: int = 8

    # Public https URL of this service. Set on Railway to enable webhook mode.
    PUBLIC_URL: str = ""
    # Shared secret Telegram echoes back on every webhook call.
    WEBHOOK_SECRET: str = "hiking-webhook-secret"
    # Run the bot with long polling instead of a webhook (local development).
    BOT_POLLING: bool = False

    JWT_ALGORITHM: str = "HS256"
    JWT_EXPIRE_MINUTES: int = 60 * 12
    CORS_ORIGINS: str = "*"

    @property
    def async_database_url(self) -> str:
        return _normalize(self.DATABASE_URL, "asyncpg")

    @property
    def sync_database_url(self) -> str:
        return _normalize(self.DATABASE_URL, "psycopg2")

    @property
    def webhook_path(self) -> str:
        return "/telegram/webhook"

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.CORS_ORIGINS.split(",") if o.strip()]

    @property
    def admin_telegram_ids(self) -> set[int]:
        ids = set()
        for chunk in self.ADMIN_TELEGRAM_IDS.replace(" ", "").split(","):
            if chunk.isdigit():
                ids.add(int(chunk))
        return ids

    def start_link(self, label: str) -> str:
        return f"https://t.me/{self.BOT_USERNAME}?start={label}"


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()

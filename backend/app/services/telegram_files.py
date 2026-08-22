"""Fetch a file from Telegram by file_id, so the dashboard can show receipts."""
import httpx

from app.config import settings

API = "https://api.telegram.org"

EXT_TYPES = {
    "jpg": "image/jpeg",
    "jpeg": "image/jpeg",
    "png": "image/png",
    "webp": "image/webp",
    "gif": "image/gif",
    "pdf": "application/pdf",
}


class TelegramFileError(RuntimeError):
    pass


async def download(file_id: str) -> tuple[bytes, str]:
    if not settings.BOT_TOKEN:
        raise TelegramFileError("BOT_TOKEN is not set, so receipt photos cannot be fetched")

    async with httpx.AsyncClient(timeout=20) as client:
        meta = await client.get(
            f"{API}/bot{settings.BOT_TOKEN}/getFile", params={"file_id": file_id}
        )
        payload = meta.json()
        if not payload.get("ok"):
            raise TelegramFileError(payload.get("description", "Telegram rejected getFile"))

        path = payload["result"]["file_path"]
        file = await client.get(f"{API}/file/bot{settings.BOT_TOKEN}/{path}")
        if file.status_code != 200:
            raise TelegramFileError(f"Telegram returned {file.status_code} for the file")

    extension = path.rsplit(".", 1)[-1].lower() if "." in path else "jpg"
    return file.content, EXT_TYPES.get(extension, "application/octet-stream")

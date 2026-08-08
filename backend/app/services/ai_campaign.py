"""Calls the Anthropic API to build an Instagram campaign kit for a tour."""
import json
import re

from anthropic import AsyncAnthropic
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.models import CampaignKit, Tour
from app.services import ai_campaign_prompt as prompt


class CampaignError(RuntimeError):
    pass


def _season(month: int) -> str:
    return {12: "winter", 1: "winter", 2: "winter",
            3: "spring", 4: "spring", 5: "spring",
            6: "summer", 7: "summer", 8: "summer"}.get(month, "autumn")


def tour_brief(tour: Tour, spots_left: int) -> dict:
    return {
        "name": tour.name,
        "start_date": tour.start_date.isoformat(),
        "end_date": tour.end_date.isoformat() if tour.end_date else tour.start_date.isoformat(),
        "season": _season(tour.start_date.month),
        "route_description": tour.route_description or "not specified",
        "difficulty": tour.difficulty.value,
        "price": f"{tour.price:,.0f}",
        "currency": tour.currency,
        "capacity": tour.capacity,
        "spots_left": spots_left,
        "meeting_point": tour.meeting_point or "not specified",
        "what_to_bring": tour.what_to_bring or "not specified",
    }


def _parse(raw: str) -> dict:
    """The prompt asks for bare JSON, but strip fences defensively."""
    text = raw.strip()
    fenced = re.match(r"^```(?:json)?\s*(.*?)\s*```$", text, re.DOTALL)
    if fenced:
        text = fenced.group(1)
    try:
        data = json.loads(text)
    except json.JSONDecodeError as exc:
        raise CampaignError(f"Model did not return valid JSON: {exc}") from exc
    for key in ("captions", "hooks", "reel_concept", "hashtags", "best_time_to_post"):
        if key not in data:
            raise CampaignError(f"Campaign kit is missing '{key}'")
    return data


async def generate(session: AsyncSession, tour: Tour, spots_left: int) -> CampaignKit:
    if not settings.ANTHROPIC_API_KEY:
        raise CampaignError("ANTHROPIC_API_KEY is not set")

    client = AsyncAnthropic(api_key=settings.ANTHROPIC_API_KEY)
    response = await client.messages.create(
        model=prompt.MODEL,
        max_tokens=prompt.MAX_TOKENS,
        system=prompt.SYSTEM_PROMPT,
        messages=[{"role": "user", "content": prompt.build_user_prompt(tour_brief(tour, spots_left))}],
    )
    raw = "".join(block.text for block in response.content if block.type == "text")
    kit = CampaignKit(tour_id=tour.id, model=prompt.MODEL, content=json.dumps(_parse(raw)))
    session.add(kit)
    await session.flush()
    return kit

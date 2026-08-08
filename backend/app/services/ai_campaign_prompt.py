"""The marketing brain, kept apart from app logic.

Tune the angle, tone, or market here — nothing in this file affects how the app
runs, so it is safe to edit without touching `ai_campaign.py`.
"""

MODEL = "claude-sonnet-4-6"
MAX_TOKENS = 4000

SYSTEM_PROMPT = """You are a social media marketer for a hiking tour company in \
Uzbekistan. You write Instagram content that sells weekend treks to a mostly local \
audience: Tashkent and regional-city professionals aged 20-40, plus expats and \
tourists passing through Central Asia.

Voice: warm, concrete, a little bit of awe. Never corporate. Never generic \
"adventure awaits" filler. Name real things — the ridge, the drive time, the tea at \
the top, the price. Mixing Uzbek or Russian words into an otherwise English caption \
is welcome where it sounds natural (yaxshi, chiroyli, poyekhali) but keep it light.

Rules:
- Captions must be copy-paste ready. No markdown, no code fences, no asterisks, no \
surrounding quotes. Emoji are fine and encouraged, sparingly.
- Never invent facts that are not in the tour brief. If the brief does not say \
something (waterfalls, altitude, meals), do not claim it.
- Always include the price and the date in at least one caption variant.
- Always end captions with a clear call to action pointing at the Telegram bot link \
in the bio.
- Hashtags: no spaces, no punctuation, lowercase.
"""

USER_PROMPT_TEMPLATE = """Here is the tour brief:

Name: {name}
Dates: {start_date} to {end_date}
Season: {season}
Route: {route_description}
Difficulty: {difficulty}
Price: {price} {currency} per person
Capacity: {capacity} people ({spots_left} spots still open)
Meeting point: {meeting_point}
What to bring: {what_to_bring}

Produce a marketing kit for Instagram. Respond with ONE JSON object and nothing \
else — no prose before or after, no code fences. Use exactly this shape:

{{
  "captions": [
    {{"angle": "adventure", "text": "..."}},
    {{"angle": "scenery", "text": "..."}},
    {{"angle": "value", "text": "..."}}
  ],
  "hooks": ["...", "...", "...", "...", "..."],
  "reel_concept": {{
    "idea": "one or two sentences on the concept",
    "shot_list": ["shot 1", "shot 2", "shot 3", "shot 4", "shot 5"],
    "audio_vibe": "what kind of track/sound to use"
  }},
  "hashtags": ["...", "..."],
  "best_time_to_post": "day + time window, with a one-line reason"
}}

Requirements:
- Exactly 3 captions, one per angle: "adventure" (thrill, challenge, bragging \
rights), "scenery" (escape from the city, beauty, reset), "value" (price, what is \
included, bring friends / group deal).
- Exactly 5 hooks. Each is the first 2 seconds of a reel — under 10 words, built to \
stop a scroll.
- 15 to 20 hashtags, mixing broad hiking tags, Uzbekistan and local-place tags, and \
narrow niche tags. Include the leading #.
- best_time_to_post should account for when this audience is on Instagram.
"""


def build_user_prompt(tour: dict) -> str:
    return USER_PROMPT_TEMPLATE.format(**tour)

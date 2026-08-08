# Uzbekistan Hiking Tours — Telegram bot + admin dashboard

Lead capture and tour management for a hiking tour business. A client-facing
Telegram bot collects leads with per-campaign attribution, and an admin web
dashboard runs the tours, the CRM and the marketing. Both share one Postgres
database.

```
hiking-tours/
├── backend/            FastAPI + aiogram + SQLAlchemy
│   ├── app/
│   │   ├── api/        admin REST API (auth, dashboard, tours, clients, broadcasts, links)
│   │   ├── bot/        aiogram handlers, keyboards, copy, broadcast engine
│   │   ├── services/   tours, clients, AI campaign generation
│   │   ├── main.py     app factory, Telegram webhook, static frontend
│   │   └── models.py   the schema
│   ├── alembic/        migrations
│   └── scripts/        create_admin.py, seed.py
├── frontend/           React + TypeScript (Vite)
├── Dockerfile          builds both, serves both from one process
└── railway.json
```

## What it does

**Bot** — `/start` captures a deep-link source label, collects name and phone
(via Telegram's contact-share button), lists open tours with live spot counts,
shows full tour details, and registers clients with payment instructions.
`/tours`, `/mytours`, `/help`. Capacity is re-checked at the moment of writing,
so a tour that fills up mid-flow can't be overbooked.

**Dashboard** — KPIs and a prominent leads-by-source view, tour CRUD with
per-tour rosters and payment marking, a searchable CRM with full interaction
timelines, segment broadcasts, an AI Instagram campaign generator, and a
one-input tracking-link generator.

**Attribution** — every client is tagged with the source label from the link
they arrived through, on first contact only. Returning clients keep their
original source, so the numbers stay honest.

## Local setup

Requirements: Python 3.12, Node 20+, Postgres 14+.

```bash
createdb hiking
cp .env.example .env      # then fill in BOT_TOKEN, BOT_USERNAME, ADMIN_JWT_SECRET
```

Backend:

```bash
cd backend
python3.12 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
alembic upgrade head
python -m scripts.create_admin        # prompts for email + password
python -m scripts.seed                # 3 example tours, 5 clients, 3 bookings
uvicorn app.main:app --reload
```

The API is on http://localhost:8000, interactive docs at `/docs`. With
`PUBLIC_URL` empty the bot starts in long-polling mode — no tunnel needed.

Frontend, in a second terminal:

```bash
cd frontend
npm install
npm run dev
```

The dashboard is on http://localhost:5173 and proxies `/api` to port 8000.

> The `.env` file is read from the directory you run `uvicorn` and `alembic`
> from, i.e. `backend/`. Either put a copy there or export the vars.

## Creating the first admin user

```bash
cd backend && python -m scripts.create_admin
```

It prompts for the email and password so neither lands in shell history. Passing
them as arguments works too — `python -m scripts.create_admin you@example.com 'pw'`
— and re-running with an existing email resets that admin's password.

On Railway, run it from the service shell:

```bash
railway run python -m scripts.create_admin
```

## Railway deploy

1. Push this repo to GitHub.
2. **New Project → Deploy from GitHub repo.** If `hiking-tours/` is not the repo
   root, set the service's **Root Directory** to `hiking-tours`.
3. **New → Database → PostgreSQL** in the same project. Railway injects
   `DATABASE_URL` automatically.
4. Set the remaining variables on the service:

   | Variable | Value |
   | --- | --- |
   | `BOT_TOKEN` | from @BotFather |
   | `BOT_USERNAME` | your bot's username, no `@` |
   | `ADMIN_JWT_SECRET` | `openssl rand -hex 32` |
   | `WEBHOOK_SECRET` | `openssl rand -hex 16` |
   | `ANTHROPIC_API_KEY` | from console.anthropic.com |
   | `PUBLIC_URL` | see step 6 |

5. Deploy. The Dockerfile builds the dashboard, installs the backend, runs
   `alembic upgrade head` on boot and starts uvicorn.
6. **Settings → Networking → Generate Domain.** Copy the URL, set it as
   `PUBLIC_URL` (no trailing slash), and redeploy.
7. Create the admin user (see above), then open the domain and sign in.

### The webhook

You do not need to call the Telegram API by hand. On boot, if `PUBLIC_URL` is
set and `BOT_POLLING` is false, the app registers
`https://<PUBLIC_URL>/telegram/webhook` with `WEBHOOK_SECRET` as the secret
token. Every incoming update is rejected unless Telegram echoes that secret back
in the `X-Telegram-Bot-Api-Secret-Token` header.

To check or reset it manually:

```bash
curl "https://api.telegram.org/bot$BOT_TOKEN/getWebhookInfo"
```

```bash
curl "https://api.telegram.org/bot$BOT_TOKEN/deleteWebhook"
```

Leaving `PUBLIC_URL` empty makes the app long-poll instead. Only ever run one
instance in polling mode.

## Marketing attribution

Generate a link per campaign on the **Tracking links** page — type a label, get
`t.me/YourBot?start=<label>` to paste into an Instagram bio, story or reel.
Anyone who arrives through it is tagged with that label permanently.

Labels are limited to letters, numbers, `-` and `_` (a Telegram deep-link
constraint). Anything else, or no parameter at all, is recorded as `direct`.

The dashboard's **Leads by source** table and the **Source performance** table
on the links page rank every source by leads, bookings, conversion and revenue —
including organic sources that never had a saved link.

## AI campaign generator

The **Generate Instagram campaign** button on a tour page calls the Anthropic
API with that tour's details and returns 3 caption variants (adventure, scenery,
value), 5 reel hooks, a reel concept with a shot list, 15–20 hashtags and a
best-time-to-post suggestion. Kits are stored against the tour, so you can
review old ones or regenerate.

The prompt lives in
[`backend/app/services/ai_campaign_prompt.py`](backend/app/services/ai_campaign_prompt.py)
— tone, audience, angles and output shape are all editable there without
touching app logic.

## Broadcasts

Nothing ever sends without a confirm click. Creating a tour with status `open`
opens an announce prompt with segment options and a preview; you pick a segment,
see the message and the recipient count, and click send. The **Broadcast** page
does the same for free-text messages, with the same preview-then-send flow.
Every broadcast is logged with delivered/failed counts.

Segments: all clients, past attendees (`booked`/`repeat`), leads who never
booked (`new`/`contacted`), and attendees of a specific tour.

## Schema notes

`spots_left` is never stored — it is computed as `capacity − COUNT(bookings)` on
every read, so it cannot drift. `sync_full_status` flips a tour between `open`
and `full` as the roster fills and frees up; other statuses are left alone.

`bookings` has a unique constraint on `(client_id, tour_id)`, which is what makes
duplicate registration impossible even under a race.

Every meaningful bot event lands in `interactions`, which is what the client
timeline in the CRM renders.

## Migrations

```bash
cd backend
alembic revision --autogenerate -m "what changed"
alembic upgrade head
```

`alembic/env.py` reads `DATABASE_URL` from the same settings object as the app
and swaps in the sync driver, so no separate config is needed.

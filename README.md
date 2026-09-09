# Uzbekistan Hiking Tours — Telegram bot + admin dashboard

Lead capture and tour management for a hiking tour business. A client-facing
Telegram bot collects leads with per-campaign attribution, and an admin web
dashboard runs the tours, the CRM and the marketing. Both share one Postgres
database.

```
hiking-tours/
├── backend/            FastAPI + aiogram + SQLAlchemy
│   ├── app/
│   │   ├── api/        admin REST API (auth, dashboard, tours, clients,
│   │   │                broadcasts, links, meeting points)
│   │   ├── bot/        aiogram handlers, keyboards, copy, broadcast engine
│   │   ├── services/   tours, clients
│   │   ├── main.py     app factory, Telegram webhook, static frontend
│   │   └── models.py   the schema
│   ├── alembic/        migrations
│   ├── scripts/        create_admin.py, seed.py
│   └── tests/          pytest suite (needs a local Postgres)
├── frontend/           React + TypeScript (Vite)
├── Dockerfile          builds both, serves both from one process
└── railway.json
```

## What it does

**Bot** — `/start` captures a deep-link source label, collects name and phone
(via Telegram's contact-share button), lists open tours with live spot counts and
photos, shows full tour details, and registers clients with payment instructions.
A persistent keyboard sits under the input box, so booking is always one tap away
with no command to remember. Clients send a photo of their payment receipt and
you approve it — in Telegram or in the dashboard. Capacity is re-checked at the
moment of writing, so a tour that fills up mid-flow can't be overbooked.

**Dashboard** — a "needs you" list and money KPIs on the home screen, tour CRUD
with per-tour rosters, photos and payment marking, a searchable CRM where each
client page shows lifetime value, who invited them and who they invited, a
finance ledger with P&L, the referral programme, segment broadcasts, reusable
meeting points, and a one-input tracking-link generator.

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
   | `ADMIN_TELEGRAM_IDS` | your Telegram ID — send `/myid` to the bot |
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


## Administrators

Staff get their own logins under **Administrators**. Two roles:

- **owner** — everything, including managing accounts
- **staff** — everything except managing accounts

The first account created by `scripts/create_admin.py` is always an owner;
later ones default to staff. Guard rails: you cannot deactivate or delete your
own account, and the last active owner cannot be demoted or removed — otherwise
nobody could ever add staff again.

Owner-only, beyond managing accounts: the Danger zone, deleting a tour or a
client outright, and force-deleting a receipt-backed ledger row.

Passwords are shown in plain text in the create form so you can copy one to a
colleague; they can change it themselves afterwards. Anyone may change their own
password, only owners may change someone else's.

## Destinations

Write up each place once — route, kit list, difficulty, usual price and
capacity — and creating a tour becomes picking a destination and a date.

Selecting a destination fills the **blank** fields on the tour form and leaves
anything you have already typed alone, so it never overwrites your work. A
destination a tour was built from is deactivated rather than deleted; tours keep
their own copy of the text either way.

### In three languages

Every destination carries English, Russian and Uzbek: name, summary, route and
kit list. The edit form has a tab per language, with a dot on any tab that has
no translation yet. English is the base — leave a field blank in another
language and clients reading in that language see the English text rather than
an empty section.

Clients see their own language automatically. A tour shows the destination's
translated name only while it still carries the name the destination gave it;
rename a tour and your wording is shown verbatim, in every language.

Ten Tashkent-region destinations ship ready to use:

```bash
cd backend && python -m scripts.seed_destinations
```

Great Chimgan, Small Chimgan, Ispay, Lashkerek, Jade Lake (Urungach), Kok Suv,
Badak, Charvak, Qoraqush and Qong'irbuqa — each with all three languages, a
difficulty, a duration and a suggested price. Re-running updates them in place
rather than duplicating. **Check the prices, durations and route details against
your own trips and edit them** — they are sensible starting points, not gospel.

## Clearing data to go live

Test bookings and practice payments have to go before the real numbers mean
anything. **Administrators → Danger zone** (owner only) clears them by scope:

| Scope | Clears |
| --- | --- |
| `finance` | every ledger entry, including rows from approved receipts |
| `receipts` | every payment receipt photo and decision |
| `bookings` | bookings, and the receipts, rewards and ledger rows tied to them |
| `clients` | every client and everything attached to them |
| `tours` | tours, their photos, and every booking on them |
| `referrals` | referral rewards (invite links and who-invited-whom are kept) |
| `broadcasts` | the broadcast history |
| `tracking_links` | saved tracking links (client attribution is kept) |

It shows current row counts, needs a tick per scope and the word `DELETE` typed
out, and logs who ran it. Your logins, destinations, meeting points and settings
are never touched, so the system stays usable afterwards.

Owners can also delete individual things staff cannot: a whole tour, a whole
client, or a ledger row that came from a receipt (`?force=true`). Staff keep
every day-to-day power, including removing ledger rows they entered themselves.

## Meeting points

The spots you use over and over live under **Meeting points** — name, address and
optional notes. When creating a tour, pick one from the dropdown instead of
retyping it; the bot shows `Name — Address` plus the notes.

Editing a saved point updates every tour that uses it, which is the point: if a
pickup spot moves, you change it once. A tour can still take a one-off address
via **Custom / one-off…**, stored on the tour itself.

A point that a tour depends on cannot be deleted — deleting it would strip that
tour's meeting point and quietly change what registered clients were told.
Deactivate it instead: it disappears from the picker but existing tours keep it.

## Payment receipts

A client taps **🧾 Send receipt** (or `/receipt`), picks which trek the payment
is for if they have more than one unpaid, and sends a photo. Every admin listed
in `ADMIN_TELEGRAM_IDS` gets the photo in Telegram with three buttons: **Paid in
full**, **Deposit**, **Reject**.

The same receipt appears under **Receipts** in the dashboard, with the same three
actions. Both surfaces call one function, so they cannot disagree about whether a
booking is paid. Whichever way you decide, the client is told in their language,
the booking's payment status updates, and the decision is logged on their
timeline with who made it.

Telegram stores the photo; the database stores the `file_id`. The dashboard
streams it back through the bot token, so nothing is duplicated.

### Making yourself an admin in the bot

1. Message the bot `/myid` — it replies with your Telegram user ID.
2. Set `ADMIN_TELEGRAM_IDS` to that number on Railway (comma-separate several).
3. Redeploy. Send `/myid` again and it should confirm you are an admin.

`/pending` re-sends every receipt still awaiting a decision, in case one scrolled
past.

## Tour photos

Upload photos on the tour page — JPEG, PNG or WebP, up to 5 MB each, 8 per tour.
Clients see them as an album just before the tour details.

Bytes live in Postgres, so there is no object store to configure. The first time
the bot sends a photo it uploads the bytes and caches Telegram's `file_id`; every
later send reuses that handle instead of re-uploading.

## Referrals

Every client gets a personal invite link from the bot (🎁 Invite & save, or
`/invite`). The rule the business asked for is enforced literally: a referrer
earns their discount **only once the friend they invited has actually
travelled** — not when the friend books.

The lifecycle, visible on the **Referrals** page:

| Status | Meaning |
| --- | --- |
| `pending` | the invited friend booked, but has not travelled yet |
| `earned` | their tour was marked **completed** and they had paid — the discount is live |
| `used` | the referrer spent it on one of their own bookings |
| `void` | the friend never paid, or their booking was removed |

Marking a tour **completed** is what settles rewards, so the dashboard nags you
about tours whose date has passed but which are still `open`.

The rate is set on the Referrals page and applies to new invites only —
discounts already promised keep the rate they were created at, and the
percentage is copied onto the booking when it is spent, so later changes never
rewrite what a client was told. A client cannot invite themselves, and unknown
codes are ignored.

## Finance

Every approved receipt posts an income row automatically; costs are entered by
hand under **Finance**. The P&L is built entirely from that ledger, so the
numbers always reconcile — nothing is inferred from bookings.

- Income, expenses, net and margin, with month-by-month bars
- Spend by category (transport, guide, food, permits, equipment, marketing…)
- **Profit per tour**, which is the report that decides which treks to repeat
- Outstanding: what is booked but not yet paid, net of referral discounts

Rows created from a receipt are marked `auto` and cannot be edited or deleted in
the ledger — change the receipt instead, so the two can never disagree. A unique
index on `receipt_id` means a receipt can never post income twice.

Cash taken on the day is marked on the **roster**, not as a receipt, and that
posts to the ledger too: one manual row per booking, resized to whatever the
receipts do not already cover. Correcting the figure corrects the ledger rather
than adding to it.

## Paying in two halves

The house rule is 50/50: half up front to hold the spot, the balance before
departure. The split is set on the **Referrals** page and applies to new
bookings.

The bot tells clients both numbers when they book, `/mytours` shows what is
still owed, and the roster shows Due / Paid / Balance per person. A payment is
only marked `paid` once the full amount is in; anything from the deposit
threshold up is `deposit`, anything below stays `unpaid`.

Payments **accumulate** — approving the second half adds to the first rather
than replacing it, and each half is its own ledger entry.

A referral discount is applied before the split, so a 20%-off booking on a
500,000 trek owes 400,000, with a 200,000 deposit.

## Broadcasts

Nothing ever sends without a confirm click. Creating a tour with status `open`
opens an announce prompt with segment options and a preview; you pick a segment,
see the message and the recipient count, and click send. The **Broadcast** page
does the same for free-text messages, with the same preview-then-send flow.
Every broadcast is logged with delivered/failed counts.

Segments: all clients, past attendees (`booked`/`repeat`), leads who never
booked (`new`/`contacted`), and attendees of a specific tour.

## The client page

Each client's page answers the questions that matter about one person:

- **Lifetime value** — summed from the ledger, not from bookings
- **Outstanding** — what they still owe, after any referral discount
- **Who invited them**, and **everyone they have invited**, with a tick against
  the ones who actually travelled
- Their reward history, their invite link, and the discount they can spend now
- Every booking with its price, discount and payment state
- Their payment receipts, reviewable in place
- The full interaction timeline

## Schema notes

`spots_left` is never stored — it is computed as `capacity − COUNT(bookings)` on
every read, so it cannot drift. `sync_full_status` flips a tour between `open`
and `full` as the roster fills and frees up; other statuses are left alone.

`bookings` has a unique constraint on `(client_id, tour_id)`, which is what makes
duplicate registration impossible even under a race.

Every meaningful bot event lands in `interactions`, which is what the client
timeline in the CRM renders.

## Tests

The suite runs against a real Postgres — the app uses Postgres-only SQL
(`greatest()`, enum types), so SQLite would prove nothing. The schema is built
by running the actual migrations, so each run also verifies they apply cleanly
from scratch.

```bash
cd backend && .venv/bin/python -m pytest
```

It expects a local Postgres on `localhost:5432` with permission to create a
`hiking_test` database. Override with `TEST_ADMIN_DB` and `TEST_DB_NAME`.

Coverage: auth, tour CRUD and filtering, meeting points, rosters and payment,
the CRM, tracking links and attribution maths, dashboard KPIs, broadcast
segments, tour photo upload limits and scoping, the receipt flow end to end
(including that a bot approval shows up in the dashboard and that one client
cannot attach a receipt to another's booking), and the full bot conversation —
language selection, onboarding, registration, duplicate and full-tour handling,
and a concurrent race for the last spot.

## Migrations

```bash
cd backend
alembic revision --autogenerate -m "what changed"
alembic upgrade head
```

`alembic/env.py` reads `DATABASE_URL` from the same settings object as the app
and swaps in the sync driver, so no separate config is needed.

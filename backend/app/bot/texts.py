"""All user-facing bot copy in one place, so it can be reworded without touching logic."""
from html import escape

from app.models import Booking, Tour

DIFFICULTY_LABEL = {
    "easy": "🟢 Easy",
    "moderate": "🟡 Moderate",
    "hard": "🔴 Hard",
}

PAYMENT_LABEL = {
    "unpaid": "❌ Not paid yet",
    "deposit": "🟡 Deposit received",
    "paid": "✅ Paid",
}

WELCOME = (
    "Salom! 👋 Welcome to our hiking club.\n\n"
    "We run weekend treks across Uzbekistan — mountains, lakes, ridges and a lot of tea.\n\n"
    "Let's get you signed up. What's your full name?"
)

ASK_PHONE = (
    "Thanks, {name}! 📱\n\n"
    "Now share your phone number so we can reach you about the trek. "
    "Tap the button below — it's one tap, no typing."
)

ASK_PHONE_AGAIN = "Please tap the “Share my phone number” button below 👇"

REGISTERED = "You're all set, {name}! ✅\n\nHere's what's coming up:"

HELP = (
    "<b>What I can do</b>\n\n"
    "/tours — browse open treks\n"
    "/mytours — your registrations\n"
    "/help — this message\n\n"
    "Questions about a trek? Just message us here and we'll reply."
)

NO_TOURS = (
    "No open treks right now. 🏔\n\n"
    "New dates go up regularly — you'll get a message here as soon as the next one opens."
)

NO_BOOKINGS = "You haven't registered for a trek yet. Tap /tours to see what's open."

TOUR_GONE = "Sorry — that trek is no longer available. Tap /tours to see what else is open."
TOUR_FULL = "😔 That trek just filled up. Tap /tours — we may have another date that works."
TOUR_CANCELLED = "That trek has been cancelled. Sorry about that! Tap /tours for other dates."
ALREADY_REGISTERED = "You're already registered for this trek. ✅ See /mytours for the details."


def money(amount, currency: str) -> str:
    return f"{amount:,.0f} {currency}"


def tour_button_label(tour: Tour, spots_left: int) -> str:
    return (
        f"{tour.name} · {tour.start_date.strftime('%d %b')} · "
        f"{money(tour.price, tour.currency)} · {spots_left} left"
    )


def tour_card(tour: Tour, spots_left: int) -> str:
    dates = tour.start_date.strftime("%d %B %Y")
    if tour.end_date and tour.end_date != tour.start_date:
        dates += f" – {tour.end_date.strftime('%d %B %Y')}"

    lines = [
        f"🏔 <b>{escape(tour.name)}</b>",
        f"📅 {dates}",
        f"⛰ Difficulty: {DIFFICULTY_LABEL.get(tour.difficulty.value, tour.difficulty.value)}",
        f"💰 {money(tour.price, tour.currency)} per person",
        f"👥 {spots_left} of {tour.capacity} spots left",
    ]
    if tour.route_description:
        lines += ["", f"<b>Route</b>\n{escape(tour.route_description)}"]
    if tour.meeting_point:
        lines += ["", f"<b>Meeting point</b>\n{escape(tour.meeting_point)}"]
    if tour.what_to_bring:
        lines += ["", f"<b>What to bring</b>\n{escape(tour.what_to_bring)}"]
    return "\n".join(lines)


def booking_confirmation(tour: Tour) -> str:
    lines = [
        "🎉 <b>You're registered!</b>",
        "",
        f"🏔 {escape(tour.name)}",
        f"📅 {tour.start_date.strftime('%d %B %Y')}",
        f"💰 {money(tour.price, tour.currency)}",
    ]
    if tour.meeting_point:
        lines += ["", f"📍 <b>Meeting point</b>\n{escape(tour.meeting_point)}"]
    if tour.what_to_bring:
        lines += ["", f"🎒 <b>Bring</b>\n{escape(tour.what_to_bring)}"]
    lines += [
        "",
        "💳 <b>Payment</b>",
        f"Your spot is held as <b>unpaid</b>. Send {money(tour.price, tour.currency)} "
        "to the card below and reply here with the receipt to confirm it:",
        "<code>8600 1234 5678 9012</code> — Hiking Club",
        "",
        "We'll message you a couple of days before with the final details. Ko'rishguncha! 👋",
    ]
    return "\n".join(lines)


def my_booking_line(booking: Booking, tour: Tour) -> str:
    return (
        f"🏔 <b>{escape(tour.name)}</b>\n"
        f"📅 {tour.start_date.strftime('%d %B %Y')}\n"
        f"💳 {PAYMENT_LABEL.get(booking.payment_status.value, booking.payment_status.value)}\n"
        f"💰 {money(tour.price, tour.currency)}"
    )


def announcement(tour: Tour, spots_left: int) -> str:
    dates = tour.start_date.strftime("%d %B")
    if tour.end_date and tour.end_date != tour.start_date:
        dates += f"–{tour.end_date.strftime('%d %B')}"
    lines = [
        "📣 <b>New trek open for registration!</b>",
        "",
        f"🏔 <b>{escape(tour.name)}</b>",
        f"📅 {dates}",
        f"⛰ {DIFFICULTY_LABEL.get(tour.difficulty.value, tour.difficulty.value)}",
        f"💰 {money(tour.price, tour.currency)} per person",
        f"👥 {spots_left} spots",
    ]
    if tour.route_description:
        lines += ["", escape(tour.route_description)]
    lines += ["", "Tap below to grab a spot 👇"]
    return "\n".join(lines)

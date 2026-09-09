"""Renders bot messages for a given language. Wording lives in i18n.py."""
from datetime import date
from html import escape

from app.bot.i18n import MONTHS, MONTHS_SHORT, t
from app.models import Booking, Language, Tour

DIFFICULTY_EMOJI = {"easy": "🟢", "moderate": "🟡", "hard": "🔴"}

PAYMENT_KEY = {"unpaid": "pay_unpaid", "deposit": "pay_deposit", "paid": "pay_paid"}

CARD_NUMBER = "8600 1234 5678 9012"


def long_date(value: date, lang: Language) -> str:
    month = MONTHS[lang][value.month - 1]
    # Russian dates read "12 сентября 2026 г."; English wants the year bare.
    suffix = " г." if lang is Language.ru else ""
    return f"{value.day} {month} {value.year}{suffix}"


def short_date(value: date, lang: Language) -> str:
    return f"{value.day} {MONTHS_SHORT[lang][value.month - 1]}"


def date_range(tour: Tour, lang: Language, *, short: bool = False) -> str:
    fmt = short_date if short else long_date
    text = fmt(tour.start_date, lang)
    if tour.end_date and tour.end_date != tour.start_date:
        text += f" – {fmt(tour.end_date, lang)}"
    return text


def money(amount, currency: str) -> str:
    return f"{amount:,.0f} {currency}"


def percent(value) -> str:
    """10.00 -> "10", 12.50 -> "12.5". Trailing zeros read like a bug."""
    from decimal import Decimal

    number = Decimal(value or 0).normalize()
    return f"{number:f}"


def difficulty(tour: Tour, lang: Language) -> str:
    emoji = DIFFICULTY_EMOJI.get(tour.difficulty.value, "")
    return f"{emoji} {t(tour.difficulty.value, lang)}".strip()


def tour_button_label(tour: Tour, spots_left: int, lang: Language) -> str:
    return (
        f"{tour.localised_name(lang)} · {short_date(tour.start_date, lang)} · "
        f"{money(tour.price, tour.currency)} · {t('spots_short', lang, left=spots_left)}"
    )


def tour_card(tour: Tour, spots_left: int, lang: Language) -> str:
    route = tour.localised_route(lang)
    bring = tour.localised_what_to_bring(lang)
    lines = [
        f"🏔 <b>{escape(tour.localised_name(lang))}</b>",
        f"📅 {date_range(tour, lang)}",
        f"⛰ {t('difficulty', lang)}: {difficulty(tour, lang)}",
        f"💰 {money(tour.price, tour.currency)} {t('per_person', lang)}",
        f"👥 {t('spots_of', lang, left=spots_left, capacity=tour.capacity)}",
    ]
    if route:
        lines += ["", f"<b>{t('route', lang)}</b>\n{escape(route)}"]
    if tour.resolved_meeting_point:
        lines += ["", f"<b>{t('meeting_point', lang)}</b>\n{escape(tour.resolved_meeting_point)}"]
    if bring:
        lines += ["", f"<b>{t('what_to_bring', lang)}</b>\n{escape(bring)}"]
    return "\n".join(lines)


def booking_confirmation(
    tour: Tour, lang: Language, discount_percent=0, deposit_percent=100
) -> str:
    from decimal import Decimal

    rate = Decimal(discount_percent or 0)
    due = tour.price
    if rate:
        due = (tour.price * (Decimal(100) - rate) / Decimal(100)).quantize(Decimal("1"))
    amount = money(due, tour.currency)

    lines = [
        t("confirmed_title", lang),
        "",
        f"🏔 {escape(tour.localised_name(lang))}",
        f"📅 {long_date(tour.start_date, lang)}",
        f"💰 {amount}",
    ]
    if rate:
        lines.append(t("discount_applied", lang, percent=percent(rate), amount=amount))
    if tour.resolved_meeting_point:
        lines += ["", f"📍 <b>{t('meeting_point', lang)}</b>\n{escape(tour.resolved_meeting_point)}"]
    bring = tour.localised_what_to_bring(lang)
    if bring:
        lines += ["", f"🎒 <b>{t('bring', lang)}</b>\n{escape(bring)}"]
    split = Decimal(deposit_percent or 100)
    deposit = (due * split / Decimal(100)).quantize(Decimal("1"))
    balance = due - deposit

    lines += ["", f"💳 <b>{t('payment', lang)}</b>"]
    if balance > 0:
        lines.append(
            t(
                "payment_split",
                lang,
                deposit=money(deposit, tour.currency),
                percent=percent(split),
                balance=money(balance, tour.currency),
            )
        )
    else:
        lines.append(t("payment_instructions", lang, amount=amount))
    lines += [
        f"<code>{CARD_NUMBER}</code> — {t('card_holder', lang)}",
        "",
        t("see_you", lang),
    ]
    return "\n".join(lines)


def my_booking_line(booking: Booking, tour: Tour, lang: Language) -> str:
    payment = t(PAYMENT_KEY.get(booking.payment_status.value, "pay_unpaid"), lang)
    lines = [
        f"🏔 <b>{escape(tour.localised_name(lang))}</b>",
        f"📅 {long_date(tour.start_date, lang)}",
        f"💳 {payment}",
        f"💰 {money(booking.price_due, tour.currency)}",
    ]
    # The half-paid case is the one clients actually need reminding about.
    if booking.balance_due > 0 and booking.amount_paid > 0:
        lines.append(
            t("balance_remaining", lang, amount=money(booking.balance_due, tour.currency))
        )
    return "\n".join(lines)


def announcement(tour: Tour, spots_left: int, lang: Language) -> str:
    lines = [
        t("announce_title", lang),
        "",
        f"🏔 <b>{escape(tour.localised_name(lang))}</b>",
        f"📅 {date_range(tour, lang, short=True)}",
        f"⛰ {difficulty(tour, lang)}",
        f"💰 {money(tour.price, tour.currency)} {t('per_person', lang)}",
        f"👥 {t('spots_count', lang, left=spots_left)}",
    ]
    route = tour.localised_route(lang)
    if route:
        lines += ["", escape(route)]
    lines += ["", t("announce_cta", lang)]
    return "\n".join(lines)

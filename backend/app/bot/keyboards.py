"""Inline and reply keyboards. Every label is rendered in the client's language."""
from aiogram.types import (
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    KeyboardButton,
    ReplyKeyboardMarkup,
    ReplyKeyboardRemove,
)

from app.bot import texts
from app.bot.i18n import LANG_NAME, LANGS, t
from app.models import Language

# callback_data namespaces
TOUR = "tour"
REGISTER = "reg"
BACK = "back"
LANG = "lang"
RECEIPT_FOR = "rcpt"
PAY_NOW = "pay"
APPROVE = "ok"
REJECT = "no"
DEPOSIT = "dep"


def main_menu(lang: Language) -> ReplyKeyboardMarkup:
    """The persistent keyboard. It sits under the input box so booking a trek is
    always one tap away, with no command to remember."""
    return ReplyKeyboardMarkup(
        keyboard=[
            [
                KeyboardButton(text=t("menu_tours", lang)),
                KeyboardButton(text=t("menu_my_tours", lang)),
            ],
            [
                KeyboardButton(text=t("menu_receipt", lang)),
                KeyboardButton(text=t("menu_invite", lang)),
            ],
            [
                KeyboardButton(text=t("menu_language", lang)),
                KeyboardButton(text=t("menu_help", lang)),
            ],
        ],
        resize_keyboard=True,
        is_persistent=True,
    )


def menu_labels() -> dict[str, str]:
    """Every menu label in every language -> the action it maps to. Lets the
    handler match a tapped button without knowing the client's language first."""
    actions = (
        "menu_tours",
        "menu_my_tours",
        "menu_receipt",
        "menu_invite",
        "menu_language",
        "menu_help",
    )
    return {t(key, lang): key for key in actions for lang in LANGS}


def receipt_booking_picker(rows: list[tuple[int, str]], lang: Language) -> InlineKeyboardMarkup:
    """rows: (booking_id, label) for each unpaid booking."""
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text=label, callback_data=f"{RECEIPT_FOR}:{booking_id}")]
            for booking_id, label in rows
        ]
    )


def receipt_review(receipt_id: int) -> InlineKeyboardMarkup:
    """Admin-only, sent with the receipt photo. English: it is for the owner."""
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(text="✅ Paid in full", callback_data=f"{APPROVE}:{receipt_id}"),
                InlineKeyboardButton(text="🟡 Deposit", callback_data=f"{DEPOSIT}:{receipt_id}"),
            ],
            [InlineKeyboardButton(text="❌ Reject", callback_data=f"{REJECT}:{receipt_id}")],
        ]
    )


def language_picker() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text=LANG_NAME[lang], callback_data=f"{LANG}:{lang.value}")]
            for lang in LANGS
        ]
    )


def share_phone(lang: Language) -> ReplyKeyboardMarkup:
    return ReplyKeyboardMarkup(
        keyboard=[[KeyboardButton(text=t("btn_share_phone", lang), request_contact=True)]],
        resize_keyboard=True,
        one_time_keyboard=True,
    )


def remove() -> ReplyKeyboardRemove:
    return ReplyKeyboardRemove()


def tour_list(rows: list[dict], lang: Language) -> InlineKeyboardMarkup:
    buttons = [
        [
            InlineKeyboardButton(
                text=texts.tour_button_label(r["tour"], r["spots_left"], lang),
                callback_data=f"{TOUR}:{r['tour'].id}",
            )
        ]
        for r in rows
    ]
    return InlineKeyboardMarkup(inline_keyboard=buttons)


def tour_detail(tour_id: int, lang: Language) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text=t("btn_register", lang), callback_data=f"{REGISTER}:{tour_id}")],
            [InlineKeyboardButton(text=t("btn_back", lang), callback_data=f"{BACK}:tours")],
        ]
    )


def register_cta(tour_id: int, lang: Language) -> InlineKeyboardMarkup:
    """Used in broadcasts — jumps straight to the tour card."""
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text=t("btn_details", lang), callback_data=f"{TOUR}:{tour_id}")]
        ]
    )


def share_invite(link: str, message: str, lang: Language) -> InlineKeyboardMarkup:
    """A one-tap forward of the client's own invite link."""
    from urllib.parse import quote

    share_url = f"https://t.me/share/url?url={quote(link)}&text={quote(message)}"
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text=t("btn_share_invite", lang), url=share_url)]
        ]
    )


def pay_now(booking_id: int, lang: Language) -> InlineKeyboardMarkup:
    """Shown right after booking, so the receipt is one tap away."""
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text=t("menu_receipt", lang), callback_data=f"{RECEIPT_FOR}:{booking_id}"
                )
            ]
        ]
    )

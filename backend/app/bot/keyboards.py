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

"""Inline and reply keyboards."""
from aiogram.types import (
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    KeyboardButton,
    ReplyKeyboardMarkup,
    ReplyKeyboardRemove,
)

from app.bot import texts

# callback_data namespaces
TOUR = "tour"
REGISTER = "reg"
BACK = "back"


def share_phone() -> ReplyKeyboardMarkup:
    return ReplyKeyboardMarkup(
        keyboard=[[KeyboardButton(text="📱 Share my phone number", request_contact=True)]],
        resize_keyboard=True,
        one_time_keyboard=True,
    )


def remove() -> ReplyKeyboardRemove:
    return ReplyKeyboardRemove()


def tour_list(rows: list[dict]) -> InlineKeyboardMarkup:
    buttons = [
        [
            InlineKeyboardButton(
                text=texts.tour_button_label(r["tour"], r["spots_left"]),
                callback_data=f"{TOUR}:{r['tour'].id}",
            )
        ]
        for r in rows
    ]
    return InlineKeyboardMarkup(inline_keyboard=buttons)


def tour_detail(tour_id: int) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="✅ Register", callback_data=f"{REGISTER}:{tour_id}")],
            [InlineKeyboardButton(text="⬅️ Back to treks", callback_data=f"{BACK}:tours")],
        ]
    )


def register_cta(tour_id: int) -> InlineKeyboardMarkup:
    """Used in broadcasts — jumps straight to the tour card."""
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="🏔 See details & register", callback_data=f"{TOUR}:{tour_id}")]
        ]
    )

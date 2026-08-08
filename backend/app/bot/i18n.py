"""Bot copy in English, Russian and Uzbek.

Everything the client ever sees lives here. `t(key, lang)` falls back to English
if a key is ever missing a translation, so a gap degrades instead of crashing.
"""
from app.models import Language

DEFAULT = Language.en
LANGS: tuple[Language, ...] = (Language.en, Language.ru, Language.uz)

LANG_NAME = {
    Language.en: "🇬🇧 English",
    Language.ru: "🇷🇺 Русский",
    Language.uz: "🇺🇿 O‘zbekcha",
}

# Telegram's own language codes, used to preselect a sensible default.
TELEGRAM_CODE_MAP = {"ru": Language.ru, "uz": Language.uz, "en": Language.en}

MONTHS = {
    Language.en: [
        "January", "February", "March", "April", "May", "June",
        "July", "August", "September", "October", "November", "December",
    ],
    Language.ru: [
        "января", "февраля", "марта", "апреля", "мая", "июня",
        "июля", "августа", "сентября", "октября", "ноября", "декабря",
    ],
    Language.uz: [
        "yanvar", "fevral", "mart", "aprel", "may", "iyun",
        "iyul", "avgust", "sentabr", "oktabr", "noyabr", "dekabr",
    ],
}

MONTHS_SHORT = {
    Language.en: ["Jan", "Feb", "Mar", "Apr", "May", "Jun",
                  "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"],
    Language.ru: ["янв", "фев", "мар", "апр", "мая", "июн",
                  "июл", "авг", "сен", "окт", "ноя", "дек"],
    Language.uz: ["yan", "fev", "mar", "apr", "may", "iyn",
                  "iyl", "avg", "sen", "okt", "noy", "dek"],
}

STRINGS: dict[str, dict[Language, str]] = {
    # --- language selection ------------------------------------------------
    "choose_language": {
        Language.en: "Choose your language / Выберите язык / Tilni tanlang 🌐",
        Language.ru: "Choose your language / Выберите язык / Tilni tanlang 🌐",
        Language.uz: "Choose your language / Выберите язык / Tilni tanlang 🌐",
    },
    "language_set": {
        Language.en: "Language set to English 🇬🇧",
        Language.ru: "Язык изменён на русский 🇷🇺",
        Language.uz: "Til o‘zbekchaga o‘zgartirildi 🇺🇿",
    },
    # --- onboarding --------------------------------------------------------
    "welcome": {
        Language.en: (
            "Salom! 👋 Welcome to our hiking club.\n\n"
            "We run weekend treks across Uzbekistan — mountains, lakes, ridges "
            "and a lot of tea.\n\n"
            "Let's get you signed up. What's your full name?"
        ),
        Language.ru: (
            "Салом! 👋 Добро пожаловать в наш походный клуб.\n\n"
            "Мы устраиваем походы выходного дня по Узбекистану — горы, озёра, "
            "хребты и много чая.\n\n"
            "Давайте зарегистрируем вас. Как вас зовут?"
        ),
        Language.uz: (
            "Salom! 👋 Bizning piyoda sayohat klubimizga xush kelibsiz.\n\n"
            "Biz O‘zbekiston bo‘ylab dam olish kunlari yurishlar tashkil qilamiz — "
            "tog‘lar, ko‘llar, qirralar va ko‘p choy.\n\n"
            "Keling, ro‘yxatdan o‘tkazamiz. Ismingiz va familiyangiz?"
        ),
    },
    "name_too_short": {
        Language.en: "That looks too short — what's your full name?",
        Language.ru: "Слишком коротко — как ваше полное имя?",
        Language.uz: "Juda qisqa — to‘liq ismingizni yozing.",
    },
    "ask_phone": {
        Language.en: (
            "Thanks, {name}! 📱\n\n"
            "Now share your phone number so we can reach you about the trek. "
            "Tap the button below — it's one tap, no typing."
        ),
        Language.ru: (
            "Спасибо, {name}! 📱\n\n"
            "Теперь поделитесь номером телефона, чтобы мы могли связаться с вами "
            "по поводу похода. Нажмите кнопку ниже — одно нажатие, без набора."
        ),
        Language.uz: (
            "Rahmat, {name}! 📱\n\n"
            "Endi telefon raqamingizni ulashing, yurish bo‘yicha siz bilan "
            "bog‘lanishimiz uchun. Pastdagi tugmani bosing — bir marta bosish kifoya."
        ),
    },
    "ask_phone_again": {
        Language.en: "Please tap the “Share my phone number” button below 👇",
        Language.ru: "Пожалуйста, нажмите кнопку «Поделиться номером» ниже 👇",
        Language.uz: "Iltimos, pastdagi “Raqamimni ulashish” tugmasini bosing 👇",
    },
    "share_own_number": {
        Language.en: "Please share your own number 🙂",
        Language.ru: "Пожалуйста, поделитесь своим номером 🙂",
        Language.uz: "Iltimos, o‘z raqamingizni ulashing 🙂",
    },
    "registered": {
        Language.en: "You're all set, {name}! ✅\n\nHere's what's coming up:",
        Language.ru: "Готово, {name}! ✅\n\nВот что у нас впереди:",
        Language.uz: "Tayyor, {name}! ✅\n\nMana yaqin kunlardagi yurishlar:",
    },
    "welcome_back": {
        Language.en: "Welcome back, {name}! 👋",
        Language.ru: "С возвращением, {name}! 👋",
        Language.uz: "Yana xush kelibsiz, {name}! 👋",
    },
    "something_wrong": {
        Language.en: "Something went wrong — send /start to try again.",
        Language.ru: "Что-то пошло не так — отправьте /start, чтобы начать заново.",
        Language.uz: "Nimadir xato ketdi — qaytadan boshlash uchun /start yuboring.",
    },
    # --- browsing ----------------------------------------------------------
    "pick_a_trek": {
        Language.en: "Open treks — tap one for details:",
        Language.ru: "Открытые походы — нажмите для подробностей:",
        Language.uz: "Ochiq yurishlar — batafsil ma’lumot uchun bosing:",
    },
    "no_tours": {
        Language.en: (
            "No open treks right now. 🏔\n\n"
            "New dates go up regularly — you'll get a message here as soon as the "
            "next one opens."
        ),
        Language.ru: (
            "Сейчас открытых походов нет. 🏔\n\n"
            "Новые даты появляются регулярно — мы напишем вам, как только "
            "откроется следующий."
        ),
        Language.uz: (
            "Hozircha ochiq yurishlar yo‘q. 🏔\n\n"
            "Yangi sanalar muntazam qo‘shiladi — keyingisi ochilishi bilan sizga "
            "shu yerda xabar beramiz."
        ),
    },
    "no_bookings": {
        Language.en: "You haven't registered for a trek yet. Tap /tours to see what's open.",
        Language.ru: "Вы ещё не записались ни на один поход. Нажмите /tours, чтобы посмотреть открытые.",
        Language.uz: "Siz hali birorta yurishga yozilmagansiz. Ochiqlarini ko‘rish uchun /tours bosing.",
    },
    "my_treks": {
        Language.en: "<b>Your treks</b>",
        Language.ru: "<b>Ваши походы</b>",
        Language.uz: "<b>Sizning yurishlaringiz</b>",
    },
    "tour_was_cancelled_note": {
        Language.en: "⚠️ This trek was cancelled.",
        Language.ru: "⚠️ Этот поход отменён.",
        Language.uz: "⚠️ Bu yurish bekor qilindi.",
    },
    # --- edge cases --------------------------------------------------------
    "tour_gone": {
        Language.en: "Sorry — that trek is no longer available. Tap /tours to see what else is open.",
        Language.ru: "Извините — этот поход больше недоступен. Нажмите /tours, чтобы посмотреть другие.",
        Language.uz: "Kechirasiz — bu yurish endi mavjud emas. Boshqalarini ko‘rish uchun /tours bosing.",
    },
    "tour_full": {
        Language.en: "😔 That trek just filled up. Tap /tours — we may have another date that works.",
        Language.ru: "😔 На этот поход только что закончились места. Нажмите /tours — возможно, подойдёт другая дата.",
        Language.uz: "😔 Bu yurishda joylar endigina tugadi. /tours bosing — boshqa sana mos kelishi mumkin.",
    },
    "tour_cancelled": {
        Language.en: "That trek has been cancelled. Sorry about that! Tap /tours for other dates.",
        Language.ru: "Этот поход отменён. Извините! Нажмите /tours, чтобы посмотреть другие даты.",
        Language.uz: "Bu yurish bekor qilindi. Uzr! Boshqa sanalar uchun /tours bosing.",
    },
    "already_registered": {
        Language.en: "You're already registered for this trek. ✅ See /mytours for the details.",
        Language.ru: "Вы уже записаны на этот поход. ✅ Подробности — /mytours.",
        Language.uz: "Siz bu yurishga allaqachon yozilgansiz. ✅ Tafsilotlar — /mytours.",
    },
    "registered_toast": {
        Language.en: "Registered ✅",
        Language.ru: "Записаны ✅",
        Language.uz: "Yozildingiz ✅",
    },
    # --- help / fallback ---------------------------------------------------
    "help": {
        Language.en: (
            "<b>What I can do</b>\n\n"
            "/tours — browse open treks\n"
            "/mytours — your registrations\n"
            "/language — change language\n"
            "/help — this message\n\n"
            "Questions about a trek? Just message us here and we'll reply."
        ),
        Language.ru: (
            "<b>Что я умею</b>\n\n"
            "/tours — открытые походы\n"
            "/mytours — ваши записи\n"
            "/language — сменить язык\n"
            "/help — это сообщение\n\n"
            "Вопросы по походу? Просто напишите нам здесь, и мы ответим."
        ),
        Language.uz: (
            "<b>Men nima qila olaman</b>\n\n"
            "/tours — ochiq yurishlar\n"
            "/mytours — sizning yozuvlaringiz\n"
            "/language — tilni o‘zgartirish\n"
            "/help — shu xabar\n\n"
            "Yurish haqida savolingiz bormi? Shu yerga yozing, javob beramiz."
        ),
    },
    "fallback": {
        Language.en: (
            "Got it — we'll get back to you shortly. 🙂\n\n"
            "In the meantime: /tours to browse open treks, /mytours for your registrations."
        ),
        Language.ru: (
            "Принято — скоро ответим. 🙂\n\n"
            "А пока: /tours — открытые походы, /mytours — ваши записи."
        ),
        Language.uz: (
            "Qabul qilindi — tez orada javob beramiz. 🙂\n\n"
            "Shu orada: /tours — ochiq yurishlar, /mytours — yozuvlaringiz."
        ),
    },
    # --- tour card labels --------------------------------------------------
    "difficulty": {Language.en: "Difficulty", Language.ru: "Сложность", Language.uz: "Qiyinlik"},
    "easy": {Language.en: "Easy", Language.ru: "Лёгкий", Language.uz: "Oson"},
    "moderate": {Language.en: "Moderate", Language.ru: "Средний", Language.uz: "O‘rtacha"},
    "hard": {Language.en: "Hard", Language.ru: "Сложный", Language.uz: "Qiyin"},
    "per_person": {Language.en: "per person", Language.ru: "с человека", Language.uz: "kishi boshiga"},
    "spots_of": {
        Language.en: "{left} of {capacity} spots left",
        Language.ru: "{left} из {capacity} мест свободно",
        Language.uz: "{capacity} tadan {left} ta joy bo‘sh",
    },
    "spots_short": {Language.en: "{left} left", Language.ru: "{left} мест", Language.uz: "{left} joy"},
    "spots_count": {Language.en: "{left} spots", Language.ru: "{left} мест", Language.uz: "{left} ta joy"},
    "route": {Language.en: "Route", Language.ru: "Маршрут", Language.uz: "Marshrut"},
    "meeting_point": {Language.en: "Meeting point", Language.ru: "Место сбора", Language.uz: "Yig‘ilish joyi"},
    "what_to_bring": {Language.en: "What to bring", Language.ru: "Что взять с собой", Language.uz: "Nima olib kelish kerak"},
    # --- buttons -----------------------------------------------------------
    "btn_register": {Language.en: "✅ Register", Language.ru: "✅ Записаться", Language.uz: "✅ Yozilish"},
    "btn_back": {Language.en: "⬅️ Back to treks", Language.ru: "⬅️ К походам", Language.uz: "⬅️ Yurishlarga"},
    "btn_share_phone": {
        Language.en: "📱 Share my phone number",
        Language.ru: "📱 Поделиться номером",
        Language.uz: "📱 Raqamimni ulashish",
    },
    "btn_details": {
        Language.en: "🏔 See details & register",
        Language.ru: "🏔 Подробности и запись",
        Language.uz: "🏔 Batafsil va yozilish",
    },
    # --- booking confirmation ---------------------------------------------
    "confirmed_title": {
        Language.en: "🎉 <b>You're registered!</b>",
        Language.ru: "🎉 <b>Вы записаны!</b>",
        Language.uz: "🎉 <b>Siz yozildingiz!</b>",
    },
    "bring": {Language.en: "Bring", Language.ru: "Взять с собой", Language.uz: "Olib keling"},
    "payment": {Language.en: "Payment", Language.ru: "Оплата", Language.uz: "To‘lov"},
    "payment_instructions": {
        Language.en: (
            "Your spot is held as <b>unpaid</b>. Send {amount} to the card below "
            "and reply here with the receipt to confirm it:"
        ),
        Language.ru: (
            "Ваше место забронировано как <b>неоплаченное</b>. Переведите {amount} "
            "на карту ниже и пришлите сюда чек для подтверждения:"
        ),
        Language.uz: (
            "Joyingiz <b>to‘lanmagan</b> holatda band qilindi. Quyidagi kartaga "
            "{amount} o‘tkazing va tasdiqlash uchun chekni shu yerga yuboring:"
        ),
    },
    "card_holder": {
        Language.en: "Hiking Club",
        Language.ru: "Hiking Club",
        Language.uz: "Hiking Club",
    },
    "see_you": {
        Language.en: "We'll message you a couple of days before with the final details. Ko'rishguncha! 👋",
        Language.ru: "За пару дней до похода напишем вам финальные детали. Ko'rishguncha! 👋",
        Language.uz: "Yurishdan bir necha kun oldin yakuniy tafsilotlarni yozamiz. Ko‘rishguncha! 👋",
    },
    # --- payment statuses (in /mytours) -----------------------------------
    "pay_unpaid": {Language.en: "❌ Not paid yet", Language.ru: "❌ Ещё не оплачено", Language.uz: "❌ Hali to‘lanmagan"},
    "pay_deposit": {Language.en: "🟡 Deposit received", Language.ru: "🟡 Получен задаток", Language.uz: "🟡 Oldindan to‘lov olindi"},
    "pay_paid": {Language.en: "✅ Paid", Language.ru: "✅ Оплачено", Language.uz: "✅ To‘langan"},
    # --- announcements -----------------------------------------------------
    "announce_title": {
        Language.en: "📣 <b>New trek open for registration!</b>",
        Language.ru: "📣 <b>Открыта запись на новый поход!</b>",
        Language.uz: "📣 <b>Yangi yurishga yozilish ochildi!</b>",
    },
    "announce_cta": {
        Language.en: "Tap below to grab a spot 👇",
        Language.ru: "Нажмите ниже, чтобы занять место 👇",
        Language.uz: "Joy egallash uchun pastga bosing 👇",
    },
}


# The command menu Telegram shows next to the input box, per language.
COMMAND_MENU: dict[Language, list[tuple[str, str]]] = {
    Language.en: [
        ("tours", "Browse open treks"),
        ("mytours", "Your registrations"),
        ("language", "Change language"),
        ("help", "How this bot works"),
    ],
    Language.ru: [
        ("tours", "Открытые походы"),
        ("mytours", "Ваши записи"),
        ("language", "Сменить язык"),
        ("help", "Как работает бот"),
    ],
    Language.uz: [
        ("tours", "Ochiq yurishlar"),
        ("mytours", "Sizning yozuvlaringiz"),
        ("language", "Tilni o‘zgartirish"),
        ("help", "Bot qanday ishlaydi"),
    ],
}


def t(key: str, lang: Language, **kwargs) -> str:
    entry = STRINGS.get(key, {})
    text = entry.get(lang) or entry.get(DEFAULT) or key
    return text.format(**kwargs) if kwargs else text

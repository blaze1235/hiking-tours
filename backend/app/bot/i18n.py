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
            "/receipt — send a payment receipt\n"
            "/invite — invite friends and get a discount\n"
            "/language — change language\n"
            "/help — this message\n\n"
            "Questions about a trek? Just message us here and we'll reply."
        ),
        Language.ru: (
            "<b>Что я умею</b>\n\n"
            "/tours — открытые походы\n"
            "/mytours — ваши записи\n"
            "/receipt — отправить чек об оплате\n"
            "/invite — пригласить друзей и получить скидку\n"
            "/language — сменить язык\n"
            "/help — это сообщение\n\n"
            "Вопросы по походу? Просто напишите нам здесь, и мы ответим."
        ),
        Language.uz: (
            "<b>Men nima qila olaman</b>\n\n"
            "/tours — ochiq yurishlar\n"
            "/mytours — sizning yozuvlaringiz\n"
            "/receipt — to‘lov chekini yuborish\n"
            "/invite — do‘stlarni taklif qiling va chegirma oling\n"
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
    # --- persistent reply keyboard ----------------------------------------
    "menu_tours": {
        Language.en: "🏔 Tours",
        Language.ru: "🏔 Походы",
        Language.uz: "🏔 Yurishlar",
    },
    "menu_my_tours": {
        Language.en: "🎒 My bookings",
        Language.ru: "🎒 Мои записи",
        Language.uz: "🎒 Yozuvlarim",
    },
    "menu_receipt": {
        Language.en: "🧾 Send receipt",
        Language.ru: "🧾 Отправить чек",
        Language.uz: "🧾 Chek yuborish",
    },
    "menu_language": {
        Language.en: "🌐 Language",
        Language.ru: "🌐 Язык",
        Language.uz: "🌐 Til",
    },
    "menu_help": {
        Language.en: "❓ Help",
        Language.ru: "❓ Помощь",
        Language.uz: "❓ Yordam",
    },
    "menu_ready": {
        Language.en: "Use the buttons below any time 👇",
        Language.ru: "Пользуйтесь кнопками ниже в любой момент 👇",
        Language.uz: "Pastdagi tugmalardan istalgan vaqtda foydalaning 👇",
    },
    # --- receipts ----------------------------------------------------------
    "receipt_which_booking": {
        Language.en: "Which trek is this payment for?",
        Language.ru: "За какой поход этот платёж?",
        Language.uz: "Bu to‘lov qaysi yurish uchun?",
    },
    "receipt_send_photo": {
        Language.en: (
            "Send a photo of your payment receipt 📸\n\n"
            "Just attach the screenshot or photo here and we'll check it."
        ),
        Language.ru: (
            "Отправьте фото чека об оплате 📸\n\n"
            "Просто прикрепите скриншот или фото сюда, и мы проверим."
        ),
        Language.uz: (
            "To‘lov chekining rasmini yuboring 📸\n\n"
            "Skrinshot yoki rasmni shu yerga biriktiring, biz tekshiramiz."
        ),
    },
    "receipt_nothing_to_pay": {
        Language.en: "You have no unpaid bookings. Tap /tours to register for a trek first.",
        Language.ru: "У вас нет неоплаченных записей. Нажмите /tours, чтобы записаться на поход.",
        Language.uz: "To‘lanmagan yozuvlaringiz yo‘q. Avval /tours orqali yurishga yoziling.",
    },
    "receipt_received": {
        Language.en: (
            "Got your receipt for <b>{tour}</b> ✅\n\n"
            "We'll check it and confirm shortly. You'll get a message here either way."
        ),
        Language.ru: (
            "Чек за <b>{tour}</b> получен ✅\n\n"
            "Мы проверим его и скоро подтвердим. В любом случае напишем вам сюда."
        ),
        Language.uz: (
            "<b>{tour}</b> uchun chek qabul qilindi ✅\n\n"
            "Tekshirib, tez orada tasdiqlaymiz. Har holda shu yerga xabar beramiz."
        ),
    },
    "receipt_photo_only": {
        Language.en: "Please send the receipt as a photo 📸",
        Language.ru: "Пожалуйста, отправьте чек фотографией 📸",
        Language.uz: "Iltimos, chekni rasm sifatida yuboring 📸",
    },
    "receipt_approved": {
        Language.en: (
            "✅ Your payment for <b>{tour}</b> is confirmed. Your spot is secured — "
            "see you on the trail!"
        ),
        Language.ru: (
            "✅ Ваша оплата за <b>{tour}</b> подтверждена. Место закреплено — "
            "увидимся на маршруте!"
        ),
        Language.uz: (
            "✅ <b>{tour}</b> uchun to‘lovingiz tasdiqlandi. Joyingiz kafolatlangan — "
            "yo‘lda ko‘rishguncha!"
        ),
    },
    "receipt_rejected": {
        Language.en: (
            "❌ We could not confirm your payment for <b>{tour}</b>.\n\n"
            "Please check the amount and send the receipt again, or message us here."
        ),
        Language.ru: (
            "❌ Не удалось подтвердить вашу оплату за <b>{tour}</b>.\n\n"
            "Проверьте сумму и отправьте чек ещё раз или напишите нам здесь."
        ),
        Language.uz: (
            "❌ <b>{tour}</b> uchun to‘lovingizni tasdiqlay olmadik.\n\n"
            "Summani tekshirib, chekni qayta yuboring yoki bu yerga yozing."
        ),
    },
    "receipt_deposit_ok": {
        Language.en: "🟡 Deposit received for <b>{tour}</b>. The balance is due before we set off.",
        Language.ru: "🟡 Задаток за <b>{tour}</b> получен. Остаток — до выезда.",
        Language.uz: "🟡 <b>{tour}</b> uchun oldindan to‘lov olindi. Qolgani jo‘nashdan oldin.",
    },
    # --- referrals ---------------------------------------------------------
    "menu_invite": {
        Language.en: "🎁 Invite & save",
        Language.ru: "🎁 Пригласить и сэкономить",
        Language.uz: "🎁 Taklif qiling va tejang",
    },
    "referral_page": {
        Language.en: (
            "🎁 <b>Invite friends, hike cheaper</b>\n\n"
            "Share your personal link. When a friend joins through it and "
            "actually comes on a trek, you get <b>{percent}% off</b> your next one.\n\n"
            "🔗 <code>{link}</code>\n\n"
            "👥 Invited: <b>{invited}</b>\n"
            "📝 Booked, not yet travelled: <b>{booked}</b>\n"
            "🏔 Travelled: <b>{travelled}</b>\n"
            "💰 Your discount right now: <b>{available}%</b>"
        ),
        Language.ru: (
            "🎁 <b>Приглашайте друзей — ходите дешевле</b>\n\n"
            "Поделитесь своей ссылкой. Когда друг придёт по ней и реально "
            "сходит в поход, вы получите <b>{percent}% скидки</b> на следующий.\n\n"
            "🔗 <code>{link}</code>\n\n"
            "👥 Приглашено: <b>{invited}</b>\n"
            "📝 Записались, ещё не сходили: <b>{booked}</b>\n"
            "🏔 Сходили: <b>{travelled}</b>\n"
            "💰 Ваша скидка сейчас: <b>{available}%</b>"
        ),
        Language.uz: (
            "🎁 <b>Do‘stlaringizni taklif qiling — arzonroq yuring</b>\n\n"
            "Shaxsiy havolangizni ulashing. Do‘stingiz shu havola orqali kelib, "
            "haqiqatan yurishga chiqsa, siz keyingisiga <b>{percent}% chegirma</b> "
            "olasiz.\n\n"
            "🔗 <code>{link}</code>\n\n"
            "👥 Taklif qilingan: <b>{invited}</b>\n"
            "📝 Yozilgan, hali bormagan: <b>{booked}</b>\n"
            "🏔 Borgan: <b>{travelled}</b>\n"
            "💰 Hozirgi chegirmangiz: <b>{available}%</b>"
        ),
    },
    "referral_share": {
        Language.en: (
            "Come hiking with me! 🏔 Weekend treks across Uzbekistan — "
            "mountains, lakes and a lot of tea. Sign up here:"
        ),
        Language.ru: (
            "Пойдём в поход вместе! 🏔 Походы выходного дня по Узбекистану — "
            "горы, озёра и много чая. Записывайся здесь:"
        ),
        Language.uz: (
            "Yuring, birga yuramiz! 🏔 O‘zbekiston bo‘ylab dam olish kunlari "
            "yurishlari — tog‘lar, ko‘llar va ko‘p choy. Shu yerda yoziling:"
        ),
    },
    "btn_share_invite": {
        Language.en: "📤 Share my link",
        Language.ru: "📤 Поделиться ссылкой",
        Language.uz: "📤 Havolani ulashish",
    },
    "referred_welcome": {
        Language.en: "🎁 {name} invited you — welcome aboard!",
        Language.ru: "🎁 {name} пригласил(а) вас — добро пожаловать!",
        Language.uz: "🎁 Sizni {name} taklif qildi — xush kelibsiz!",
    },
    "discount_applied": {
        Language.en: "🎁 Referral discount applied: <b>{percent}% off</b> — you pay {amount}",
        Language.ru: "🎁 Применена скидка за приглашение: <b>{percent}%</b> — к оплате {amount}",
        Language.uz: "🎁 Taklif chegirmasi qo‘llandi: <b>{percent}%</b> — to‘lovingiz {amount}",
    },
    # --- receipts sent without being asked ---------------------------------
    "receipt_guessed": {
        Language.en: (
            "Thanks! We've filed this as your payment receipt for <b>{tour}</b>. "
            "We'll confirm shortly."
        ),
        Language.ru: (
            "Спасибо! Мы записали это как чек об оплате за <b>{tour}</b>. "
            "Скоро подтвердим."
        ),
        Language.uz: (
            "Rahmat! Buni <b>{tour}</b> uchun to‘lov cheki sifatida qabul qildik. "
            "Tez orada tasdiqlaymiz."
        ),
    },
    "photo_no_booking": {
        Language.en: (
            "Thanks for the photo! You have no unpaid bookings right now, so we've "
            "just passed it to the team."
        ),
        Language.ru: (
            "Спасибо за фото! Сейчас у вас нет неоплаченных записей, поэтому мы "
            "просто передали его команде."
        ),
        Language.uz: (
            "Rasm uchun rahmat! Hozir to‘lanmagan yozuvingiz yo‘q, shuning uchun "
            "uni jamoaga uzatdik."
        ),
    },
    # --- the 50/50 payment rule --------------------------------------------
    "payment_split": {
        Language.en: (
            "Pay <b>{deposit}</b> now to secure your spot ({percent}%), and the "
            "remaining <b>{balance}</b> before we set off."
        ),
        Language.ru: (
            "Оплатите <b>{deposit}</b> сейчас, чтобы забронировать место ({percent}%), "
            "а оставшиеся <b>{balance}</b> — до выезда."
        ),
        Language.uz: (
            "Joyni band qilish uchun hozir <b>{deposit}</b> to‘lang ({percent}%), "
            "qolgan <b>{balance}</b> esa jo‘nashdan oldin."
        ),
    },
    "balance_remaining": {
        Language.en: "Still to pay: <b>{amount}</b>",
        Language.ru: "Осталось оплатить: <b>{amount}</b>",
        Language.uz: "To‘lanishi kerak: <b>{amount}</b>",
    },
    "deposit_received_balance": {
        Language.en: (
            "🟡 Deposit received for <b>{tour}</b> — thank you!\n\n"
            "Still to pay before we set off: <b>{balance}</b>"
        ),
        Language.ru: (
            "🟡 Задаток за <b>{tour}</b> получен — спасибо!\n\n"
            "Осталось оплатить до выезда: <b>{balance}</b>"
        ),
        Language.uz: (
            "🟡 <b>{tour}</b> uchun oldindan to‘lov olindi — rahmat!\n\n"
            "Jo‘nashdan oldin to‘lanishi kerak: <b>{balance}</b>"
        ),
    },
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
        ("receipt", "Send a payment receipt"),
        ("invite", "Invite friends, get a discount"),
        ("language", "Change language"),
        ("help", "How this bot works"),
    ],
    Language.ru: [
        ("tours", "Открытые походы"),
        ("mytours", "Ваши записи"),
        ("receipt", "Отправить чек об оплате"),
        ("invite", "Пригласить друзей, получить скидку"),
        ("language", "Сменить язык"),
        ("help", "Как работает бот"),
    ],
    Language.uz: [
        ("tours", "Ochiq yurishlar"),
        ("mytours", "Sizning yozuvlaringiz"),
        ("receipt", "To‘lov chekini yuborish"),
        ("invite", "Do‘stlarni taklif qilish, chegirma"),
        ("language", "Tilni o‘zgartirish"),
        ("help", "Bot qanday ishlaydi"),
    ],
}


def t(key: str, lang: Language, **kwargs) -> str:
    entry = STRINGS.get(key, {})
    text = entry.get(lang) or entry.get(DEFAULT) or key
    return text.format(**kwargs) if kwargs else text

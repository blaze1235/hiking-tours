"""Seed the Tashkent-region destinations the club actually runs.

    python -m scripts.seed_destinations

Idempotent: matched by English name, and existing rows are updated rather than
duplicated. Numbers are deliberately given as ranges — check them against your
own routes and edit on the Destinations page.
"""
import asyncio
from decimal import Decimal

from sqlalchemy import select

from app.db import SessionLocal
from app.models import Destination, Difficulty

REGION_UGAM = "Ugam-Chatkal, Tashkent region"

DESTINATIONS = [
    {
        "name": "Great Chimgan",
        "name_ru": "Большой Чимган",
        "name_uz": "Katta Chimyon",
        "region": REGION_UGAM,
        "difficulty": Difficulty.hard,
        "duration_days": 1,
        "default_price": Decimal("550000"),
        "default_capacity": 15,
        "summary": "The big one — the landmark peak above Chimgan, a long day out.",
        "summary_ru": "Главная вершина над Чимганом — длинный день в горах.",
        "summary_uz": "Chimyon tepasidagi asosiy cho‘qqi — uzoq va to‘kis kun.",
        "route_description": (
            "The highest summit of the Chimgan massif and the classic hard day out of "
            "Tashkent. A long steady climb on open slopes and scree, with the whole Chatkal "
            "range opening up as you gain height. Expect a full day on the move, an early "
            "start, and real altitude — this one is for hikers who have done a few."
        ),
        "route_description_ru": (
            "Высшая точка Чимганского массива и классический сложный выход из Ташкента. "
            "Долгий равномерный набор по открытым склонам и осыпям, а с высотой "
            "раскрывается весь Чаткальский хребет. Полный день на ногах, ранний старт и "
            "настоящая высота — маршрут для тех, кто уже ходил."
        ),
        "route_description_uz": (
            "Chimyon massivining eng baland nuqtasi va Toshkentdan chiqiladigan mumtoz "
            "og‘ir yurish. Ochiq yonbag‘irlar va shag‘al bo‘ylab uzoq, bir maromdagi "
            "ko‘tarilish; balandlik ortgani sari butun Chotqol tizmasi ko‘rinadi. To‘liq "
            "kun yo‘lda, erta chiqish va haqiqiy balandlik — tajribali yuruvchilar uchun."
        ),
        "what_to_bring": (
            "Proper boots with ankle support, 2.5–3 L water, packed lunch and snacks, "
            "windproof layer, warm layer for the summit, sun hat, sunglasses, high-factor "
            "sunscreen, trekking poles."
        ),
        "what_to_bring_ru": (
            "Ботинки с поддержкой голеностопа, 2,5–3 л воды, обед и перекусы, ветровка, "
            "тёплый слой на вершину, панама, очки, крем от солнца с высоким SPF, палки."
        ),
        "what_to_bring_uz": (
            "To‘piqni ushlab turadigan botinka, 2,5–3 l suv, tushlik va yengil taomlar, "
            "shamoldan himoya kurtka, cho‘qqi uchun issiq kiyim, panama, ko‘zoynak, "
            "yuqori SPF quyoshdan himoya krem, tayoqchalar."
        ),
    },
    {
        "name": "Small Chimgan",
        "name_ru": "Малый Чимган",
        "name_uz": "Kichik Chimyon",
        "region": REGION_UGAM,
        "difficulty": Difficulty.moderate,
        "duration_days": 1,
        "default_price": Decimal("420000"),
        "default_capacity": 20,
        "summary": "Great Chimgan's shorter neighbour — the best first summit.",
        "summary_ru": "Сосед Большого Чимгана и лучшая первая вершина.",
        "summary_uz": "Katta Chimyonning qo‘shnisi — birinchi cho‘qqi uchun eng qulayi.",
        "route_description": (
            "The friendly summit of the Chimgan area and the one we recommend first. A "
            "steady climb through meadows and juniper onto an open ridge, with views across "
            "to Great Chimgan and down to the Charvak reservoir. Manageable for anyone "
            "reasonably fit, with plenty of places to stop."
        ),
        "route_description_ru": (
            "Дружелюбная вершина Чимганского района — с неё мы советуем начинать. "
            "Ровный подъём по лугам и арче на открытый гребень, вид на Большой Чимган и "
            "вниз на Чарвакское водохранилище. По силам любому в нормальной форме, "
            "с местами для отдыха."
        ),
        "route_description_uz": (
            "Chimyon hududidagi eng qulay cho‘qqi — biz aynan shundan boshlashni maslahat "
            "beramiz. O‘tloqlar va archazor orqali ochiq qirraga bir maromda ko‘tarilish, "
            "Katta Chimyon va Chorvoq suv omboriga qaraydigan manzara. O‘rtacha jismoniy "
            "tayyorgarlikdagi har kimga mos, dam olish joylari ko‘p."
        ),
        "what_to_bring": (
            "Trail shoes or boots, 2 L water, packed lunch, windbreaker, sun hat, "
            "sunscreen, light warm layer."
        ),
        "what_to_bring_ru": (
            "Трекинговые кроссовки или ботинки, 2 л воды, обед, ветровка, панама, "
            "крем от солнца, лёгкий тёплый слой."
        ),
        "what_to_bring_uz": (
            "Yurish krossovkasi yoki botinka, 2 l suv, tushlik, shamoldan himoya kurtka, "
            "panama, quyoshdan himoya krem, yengil issiq kiyim."
        ),
    },
    {
        "name": "Ispay",
        "name_ru": "Испай",
        "name_uz": "Ispay",
        "region": REGION_UGAM,
        "difficulty": Difficulty.moderate,
        "duration_days": 1,
        "default_price": Decimal("380000"),
        "default_capacity": 20,
        "summary": "A shaded gorge walk to the Ispay waterfall.",
        "summary_ru": "Прогулка по тенистому ущелью к водопаду Испай.",
        "summary_uz": "Ispay sharsharasiga soyali daradan yurish.",
        "route_description": (
            "A gorge walk that follows the stream up through shade and rock to the Ispay "
            "waterfall. Cooler than the open ridges, which makes it a good choice in high "
            "summer. Some scrambling over boulders and a few stream crossings — nothing "
            "technical, but you will get your feet wet."
        ),
        "route_description_ru": (
            "Маршрут по ущелью вдоль ручья, в тени и среди скал, к водопаду Испай. "
            "Прохладнее, чем на открытых гребнях, поэтому хорош в разгар лета. "
            "Немного лазания по валунам и несколько бродов — ничего технического, "
            "но ноги промокнут."
        ),
        "route_description_uz": (
            "Soy bo‘ylab, soya va qoyalar orasidan Ispay sharsharasiga boradigan dara "
            "yurishi. Ochiq qirralarga qaraganda salqinroq, shu bois yoz qizigan paytda "
            "ayni muddao. Toshlardan bir oz o‘rmalash va bir necha kechuv bor — texnik "
            "qiyinchilik yo‘q, lekin oyoq ho‘l bo‘ladi."
        ),
        "what_to_bring": (
            "Shoes that can get wet, spare socks, 2 L water, snacks, quick-dry towel, "
            "swimwear if you fancy the pools."
        ),
        "what_to_bring_ru": (
            "Обувь, которую не жалко замочить, запасные носки, 2 л воды, перекус, "
            "быстросохнущее полотенце, купальник — если захотите в воду."
        ),
        "what_to_bring_uz": (
            "Ho‘l bo‘lsa mayli bo‘lgan poyabzal, zaxira paypoq, 2 l suv, yengil taom, "
            "tez quriydigan sochiq, suvga tushmoqchi bo‘lsangiz — cho‘milish kiyimi."
        ),
    },
    {
        "name": "Lashkerek",
        "name_ru": "Лашкерек",
        "name_uz": "Lashkarak",
        "region": REGION_UGAM,
        "difficulty": Difficulty.moderate,
        "duration_days": 1,
        "default_price": Decimal("450000"),
        "default_capacity": 18,
        "summary": "Open ridges and wide valley views above the Lashkerek road.",
        "summary_ru": "Открытые гребни и широкие виды долины над лашкерекской дорогой.",
        "summary_uz": "Lashkarak yo‘li tepasidagi ochiq qirralar va keng manzaralar.",
        "route_description": (
            "A walk on the open hills around Lashkerek, with the reservoir and the valley "
            "laid out below and the high Chatkal peaks on the skyline. Grassy slopes and "
            "gentle ridgelines rather than rock, so it stays enjoyable rather than punishing "
            "— a good middle-distance day."
        ),
        "route_description_ru": (
            "Маршрут по открытым холмам в районе Лашкерека: внизу водохранилище и долина, "
            "на горизонте — высокие вершины Чаткала. Травянистые склоны и мягкие гребни "
            "вместо скал, поэтому день получается приятным, а не изматывающим."
        ),
        "route_description_uz": (
            "Lashkarak atrofidagi ochiq tepaliklar bo‘ylab yurish: pastda suv ombori va "
            "vodiy, ufqda Chotqolning baland cho‘qqilari. Qoya emas, o‘tloq yonbag‘irlar "
            "va yumshoq qirralar — shuning uchun kun charchatmaydi, zavq beradi."
        ),
        "what_to_bring": (
            "Trail shoes, 2 L water, packed lunch, windbreaker, sun hat, sunscreen."
        ),
        "what_to_bring_ru": (
            "Трекинговые кроссовки, 2 л воды, обед, ветровка, панама, крем от солнца."
        ),
        "what_to_bring_uz": (
            "Yurish krossovkasi, 2 l suv, tushlik, shamoldan himoya kurtka, panama, "
            "quyoshdan himoya krem."
        ),
    },
    {
        "name": "Jade Lake (Urungach)",
        "name_ru": "Нефритовое озеро (Урунгач)",
        "name_uz": "Nefrit ko‘li (Urungach)",
        "region": "Ugam-Chatkal, near Nanay",
        "difficulty": Difficulty.hard,
        "duration_days": 2,
        "default_price": Decimal("890000"),
        "default_capacity": 14,
        "summary": "The jade-green lakes above Nanay — our signature weekend.",
        "summary_ru": "Нефритово-зелёные озёра над Нанаем — наш фирменный выезд на выходные.",
        "summary_uz": "Nanay tepasidagi nefrit-yashil ko‘llar — bizning eng mashhur dam olish chiqishimiz.",
        "route_description": (
            "Two days to the Urungach lakes, whose meltwater turns an extraordinary jade "
            "green in the right light. Day one: drive out past Nanay and walk in to the "
            "lower lake, then camp by the water. Day two: up to the upper lake and back "
            "out. A border-zone permit area, so bring your passport."
        ),
        "route_description_ru": (
            "Два дня к Урунгачским озёрам: талая вода при правильном свете становится "
            "невероятно нефритово-зелёной. Первый день — переезд за Нанай и подход к "
            "нижнему озеру, ночёвка у воды. Второй день — подъём к верхнему озеру и "
            "обратно. Погранзона, поэтому обязательно возьмите паспорт."
        ),
        "route_description_uz": (
            "Urungach ko‘llariga ikki kunlik chiqish: qor suvi mos yorug‘likda hayratlanarli "
            "nefrit-yashil tusga kiradi. Birinchi kun — Nanaydan o‘tib, quyi ko‘lgacha "
            "yurish va suv bo‘yida tunash. Ikkinchi kun — yuqori ko‘lga chiqib, qaytish. "
            "Chegara hududi, shuning uchun pasport shart."
        ),
        "what_to_bring": (
            "Sleeping bag rated to about 0 °C, headlamp, 3 L water capacity, warm layer for "
            "the night, boots, swimwear, and your passport for the border-zone checkpoint. "
            "Tents are provided."
        ),
        "what_to_bring_ru": (
            "Спальник с комфортом около 0 °C, налобный фонарь, ёмкости на 3 л воды, "
            "тёплый слой на ночь, ботинки, купальник и паспорт для погранконтроля. "
            "Палатки предоставляем."
        ),
        "what_to_bring_uz": (
            "Taxminan 0 °C ga mo‘ljallangan uyqu xalta, boshga taqiladigan fonar, 3 l suv "
            "sig‘imi, tun uchun issiq kiyim, botinka, cho‘milish kiyimi va chegara nazorati "
            "uchun pasport. Chodirlarni biz beramiz."
        ),
    },
    {
        "name": "Kok Suv",
        "name_ru": "Коксув",
        "name_uz": "Ko‘ksuv",
        "region": REGION_UGAM,
        "difficulty": Difficulty.moderate,
        "duration_days": 1,
        "default_price": Decimal("400000"),
        "default_capacity": 20,
        "summary": "A river valley walk — green, watery and shaded.",
        "summary_ru": "Прогулка по речной долине — зелёной, водной и тенистой.",
        "summary_uz": "Daryo vodiysi bo‘ylab yurish — yashil, sershovqin va soyali.",
        "route_description": (
            "A valley route following the Kok Suv water up through green meadows and "
            "willow, with the river never far from the path. Gentler underfoot than the "
            "summits and pleasantly cool, which makes it one of the best options when "
            "Tashkent is at its hottest."
        ),
        "route_description_ru": (
            "Долинный маршрут вдоль воды Коксува: зелёные луга, ивы, река почти всё время "
            "рядом с тропой. Идти мягче, чем на вершины, и заметно прохладнее — один из "
            "лучших вариантов, когда в Ташкенте пекло."
        ),
        "route_description_uz": (
            "Ko‘ksuv suvi bo‘ylab yashil o‘tloqlar va tollar orasidan boradigan vodiy "
            "marshruti; daryo deyarli doim yo‘l yonida. Cho‘qqilarga qaraganda yengilroq "
            "va sezilarli salqin — Toshkent jazirama bo‘lganda eng yaxshi tanlovlardan."
        ),
        "what_to_bring": (
            "Shoes that can get wet, spare socks, 2 L water, packed lunch, sun hat, towel."
        ),
        "what_to_bring_ru": (
            "Обувь, которую не жалко замочить, запасные носки, 2 л воды, обед, панама, "
            "полотенце."
        ),
        "what_to_bring_uz": (
            "Ho‘l bo‘lsa mayli bo‘lgan poyabzal, zaxira paypoq, 2 l suv, tushlik, panama, "
            "sochiq."
        ),
    },
    {
        "name": "Badak",
        "name_ru": "Бадак",
        "name_uz": "Badak",
        "region": REGION_UGAM,
        "difficulty": Difficulty.moderate,
        "duration_days": 1,
        "default_price": Decimal("390000"),
        "default_capacity": 20,
        "summary": "A narrow gorge with waterfalls and cold, clear pools.",
        "summary_ru": "Узкое ущелье с водопадами и холодными прозрачными ваннами.",
        "summary_uz": "Sharsharalar va sovuq, tiniq hovuzlari bor tor dara.",
        "route_description": (
            "The Badak gorge narrows as you go, with waterfalls and clear pools between "
            "the rock walls. Boulder-hopping and stream crossings all the way up, so it is "
            "more of a scramble than a stroll — and the water is properly cold, which is "
            "exactly the point in July."
        ),
        "route_description_ru": (
            "Ущелье Бадак сужается по мере подъёма: водопады и прозрачные ванны между "
            "скальными стенами. Всю дорогу — прыжки по валунам и броды, так что это "
            "скорее лазание, чем прогулка. Вода по-настоящему холодная — в июле это "
            "ровно то, что нужно."
        ),
        "route_description_uz": (
            "Badak darasi yuqoriga borgan sari torayadi: qoya devorlar orasida sharsharalar "
            "va tiniq hovuzlar. Yo‘l davomida toshdan toshga o‘tish va kechuvlar — bu "
            "sayrdan ko‘ra ko‘proq o‘rmalash. Suv rostakam sovuq, iyulda esa aynan shu kerak."
        ),
        "what_to_bring": (
            "Shoes with grip that can get wet, spare socks, 2 L water, snacks, towel, "
            "swimwear, dry bag for your phone."
        ),
        "what_to_bring_ru": (
            "Обувь с цепкой подошвой, которую не жалко замочить, запасные носки, 2 л воды, "
            "перекус, полотенце, купальник, гермопакет для телефона."
        ),
        "what_to_bring_uz": (
            "Yaxshi ilashadigan, ho‘l bo‘lsa mayli poyabzal, zaxira paypoq, 2 l suv, yengil "
            "taom, sochiq, cho‘milish kiyimi, telefon uchun suv o‘tkazmas paket."
        ),
    },
    {
        "name": "Charvak",
        "name_ru": "Чарвак",
        "name_uz": "Chorvoq",
        "region": "Charvak reservoir, Tashkent region",
        "difficulty": Difficulty.easy,
        "duration_days": 1,
        "default_price": Decimal("320000"),
        "default_capacity": 25,
        "summary": "An easy day by the turquoise reservoir — good for first-timers.",
        "summary_ru": "Лёгкий день у бирюзового водохранилища — хорошо для новичков.",
        "summary_uz": "Feruza rangli suv ombori bo‘yida yengil kun — yangi boshlovchilarga.",
        "route_description": (
            "A relaxed day around the Charvak reservoir, walking the shoreline hills with "
            "the turquoise water below and the Chatkal range behind it. Short, gentle and "
            "swimmable in season — the trip we send people on when they are not sure "
            "hiking is for them, and the one families ask for."
        ),
        "route_description_ru": (
            "Спокойный день вокруг Чарвакского водохранилища: холмы вдоль берега, "
            "бирюзовая вода внизу и Чаткальский хребет за ней. Коротко, мягко и с "
            "купанием в сезон — маршрут для тех, кто ещё не уверен, что походы для них, "
            "и для семей."
        ),
        "route_description_uz": (
            "Chorvoq suv ombori atrofida osoyishta kun: qirg‘oq tepaliklari, pastda feruza "
            "suv, orqada Chotqol tizmasi. Qisqa, yengil va mavsumda cho‘milsa bo‘ladi — "
            "yurish o‘ziga mosligiga ishonchi komil bo‘lmaganlar va oilalar uchun."
        ),
        "what_to_bring": (
            "Comfortable shoes, 1.5 L water, snacks, sun hat, sunscreen, swimwear and a "
            "towel in season."
        ),
        "what_to_bring_ru": (
            "Удобная обувь, 1,5 л воды, перекус, панама, крем от солнца, купальник и "
            "полотенце в сезон."
        ),
        "what_to_bring_uz": (
            "Qulay poyabzal, 1,5 l suv, yengil taom, panama, quyoshdan himoya krem, "
            "mavsumda cho‘milish kiyimi va sochiq."
        ),
    },
    {
        "name": "Qoraqush",
        "name_ru": "Каракуш",
        "name_uz": "Qoraqush",
        "region": REGION_UGAM,
        "difficulty": Difficulty.hard,
        "duration_days": 1,
        "default_price": Decimal("520000"),
        "default_capacity": 15,
        "summary": "A steep, quiet summit for people who want the hard version.",
        "summary_ru": "Крутая тихая вершина для тех, кому нужен сложный вариант.",
        "summary_uz": "Qiyinroq variantni istaganlar uchun tik va sokin cho‘qqi.",
        "route_description": (
            "Qoraqush — 'black bird' — is the steep, quiet alternative to the busy Chimgan "
            "trails. Sustained climbing on rough ground with very few people about, and a "
            "summit view that pays for all of it. Best kept for the fit and the "
            "well-shod; there is little shade and no easy way to shorten the day."
        ),
        "route_description_ru": (
            "Каракуш — «чёрная птица» — крутая и тихая альтернатива людным чимганским "
            "тропам. Долгий набор по неровному рельефу, людей почти нет, а вид с вершины "
            "окупает всё. Для тех, кто в форме и в нормальной обуви: тени мало, "
            "сократить день негде."
        ),
        "route_description_uz": (
            "Qoraqush — gavjum Chimyon so‘qmoqlariga tik va sokin muqobil. Notekis "
            "yer bo‘ylab uzluksiz ko‘tarilish, odam deyarli yo‘q, cho‘qqidagi manzara esa "
            "hamma mashaqqatni oqlaydi. Jismonan tayyor va yaxshi poyabzalli yuruvchilar "
            "uchun: soya kam, kunni qisqartirishning oson yo‘li yo‘q."
        ),
        "what_to_bring": (
            "Boots with ankle support, 3 L water, packed lunch, windproof and warm layers, "
            "sun hat, sunglasses, sunscreen, trekking poles."
        ),
        "what_to_bring_ru": (
            "Ботинки с поддержкой голеностопа, 3 л воды, обед, ветрозащита и тёплый слой, "
            "панама, очки, крем от солнца, палки."
        ),
        "what_to_bring_uz": (
            "To‘piqni ushlaydigan botinka, 3 l suv, tushlik, shamoldan himoya va issiq "
            "kiyim, panama, ko‘zoynak, quyoshdan himoya krem, tayoqchalar."
        ),
    },
    {
        "name": "Qong‘irbuqa",
        "name_ru": "Кунгурбука",
        "name_uz": "Qo‘ng‘irbuqa",
        "region": REGION_UGAM,
        "difficulty": Difficulty.hard,
        "duration_days": 1,
        "default_price": Decimal("520000"),
        "default_capacity": 15,
        "summary": "A long ridge day with the Chatkal range on show throughout.",
        "summary_ru": "Длинный гребневой день с видом на Чаткальский хребет.",
        "summary_uz": "Chotqol tizmasi butun yo‘l davomida ko‘rinib turadigan uzun qirra kuni.",
        "route_description": (
            "A long day on the Qong‘irbuqa ridge, high and open almost the whole way, with "
            "the Chatkal peaks in view from start to finish. Serious distance and ascent "
            "rather than technical difficulty — the challenge is keeping going, not the "
            "ground under your feet."
        ),
        "route_description_ru": (
            "Длинный день по гребню Кунгурбуки: почти всю дорогу высоко и открыто, "
            "чаткальские вершины видны от старта до финиша. Сложность в расстоянии и "
            "наборе высоты, а не в технике — держать темп труднее, чем идти."
        ),
        "route_description_uz": (
            "Qo‘ng‘irbuqa qirrasida uzun kun: deyarli butun yo‘l baland va ochiq, Chotqol "
            "cho‘qqilari boshidan oxirigacha ko‘rinib turadi. Qiyinlik texnikada emas, "
            "masofa va ko‘tarilishda — yurishdan ko‘ra sur’atni saqlash qiyinroq."
        ),
        "what_to_bring": (
            "Boots, 3 L water, packed lunch and extra snacks, windproof and warm layers, "
            "sun hat, sunglasses, sunscreen, trekking poles, head torch in case of a late "
            "finish."
        ),
        "what_to_bring_ru": (
            "Ботинки, 3 л воды, обед и дополнительные перекусы, ветрозащита и тёплый слой, "
            "панама, очки, крем от солнца, палки, налобный фонарь на случай позднего финиша."
        ),
        "what_to_bring_uz": (
            "Botinka, 3 l suv, tushlik va qo‘shimcha yengil taomlar, shamoldan himoya va "
            "issiq kiyim, panama, ko‘zoynak, quyoshdan himoya krem, tayoqchalar, kech "
            "tugashi ehtimoliga qarshi boshga taqiladigan fonar."
        ),
    },
]


async def main() -> None:
    created = updated = 0
    async with SessionLocal() as session:
        for spec in DESTINATIONS:
            existing = await session.scalar(
                select(Destination).where(Destination.name == spec["name"])
            )
            if existing is None:
                session.add(Destination(**spec))
                created += 1
            else:
                for field, value in spec.items():
                    setattr(existing, field, value)
                updated += 1
        await session.commit()
    print(f"Destinations: {created} created, {updated} updated.")


if __name__ == "__main__":
    asyncio.run(main())

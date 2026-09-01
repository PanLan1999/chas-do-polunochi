#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Строит каталог брони — данные/armor.yaml.

    python скрипты/derive_armor.py

## Зачем это понадобилось

До сих пор брони в проекте не было вообще: ни файла, ни таблицы. При этом
разговор о том, адекватен ли урон, без брони беспредметен — «пробивает или
нет» это всегда пара «урон и DR». Обсуждение гаусса упёрлось ровно в это:
спорили о DR 70, которого в данных не существовало.

## Откуда берутся числа

Из основной книги Ultra-Tech, стр. 172-186, шестнадцать таблиц. Сводного
приложения «Armor Tables» издательство не выпускало, поэтому это
единственное место в проекте, где читается основная книга, а не сводные
таблицы. Разбор всё равно идёт через скрипты/book_guns.py тем же сборщиком
строк: двух разборов книг в проекте быть не должно.

## Раздельный DR — это не украшение, а половина смысла

У большинства брони DR записан парой: «24/10». Что означает вторая цифра,
у каждой таблицы своё, и разница огромная:

    баллистическая      полный DR против КОЛЮЩЕГО и режущего
    биопласт            полный против жгучего и колющего, треть против прочего
    рефлек              полный против лазера, против остального НОЛЬ
    шлемы               полный по черепу, пониженный по лицу и глазам
    доспехи             полный по торсу, пониженный по конечностям
    экзоскелеты         полный против замаха, падений и столкновений

Для пули это значит, что баллистический жилет работает полным числом:
против DR 24 пуля видит 24, а не 10. Поэтому семантика лежит в данных
блоком split_dr со ссылкой на страницу, а не в чьей-то голове.

## Пошив брони, стр. 175

Оттуда же читается «Coverage Table» — множители по местам попадания, —
а стиль и крой напечатаны прозой и вписаны здесь с указанием страницы.
Это механизм, которым из книжного комбинезона собирается что угодно:
броневечернее платье, куртка с прикрытой только спиной, бронелиф. Для
киберпанка это не экзотика, а норма, поэтому правило лежит в данных.
"""
import sys, re
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from book_guns import load_armor, load_coverage, ARMOR_TABLES

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "данные" / "armor.yaml"

# Порядок разделов в файле и их русские заголовки.
SECTIONS = [
    ("ballistic",       "Скрытая баллистическая броня (ТУ9-11)"),
    ("tactical_vest",   "Тактические жилеты (ТУ9-11)"),
    ("boots",           "Штурмовые боты (ТУ9-12)"),
    ("laser_resistant", "Противолазерная броня (ТУ9-11)"),
    ("bioplas",         "Биопластовая броня (ТУ10)"),
    ("energy_cloth",    "Энерготкань (ТУ12)"),
    ("rigid",           "Жёсткая броня: шлемы и очки (ТУ9-12)"),
    ("clamshell",       "Кирасы (ТУ9-12)"),
    ("tacsuit",         "Тактические костюмы (ТУ9-12)"),
    ("sealed_combat",   "Герметичная боевая броня (ТУ9-12)"),
    ("helmets",         "Герметичные шлемы (ТУ9-12)"),
    ("exoskeleton",     "Силовые экзоскелеты (ТУ9-12)"),
    ("battlesuit",      "Боевые доспехи (ТУ9-12)"),
    ("vacc",            "Вакуумные костюмы (ТУ9-12)"),
    ("survival",        "Гражданские костюмы выживания (ТУ9-10)"),
    ("environmental",   "Дыхательное снаряжение (ТУ9-11)"),
]

# Семантика раздельного DR. Каждая строка подтверждена страницей: цитаты
# лежат в аудит/books_index/ultra-tech.txt, искать по «split DR».
SPLIT = {
    "ballistic": (172, "колющий и режущий", "всё остальное", ""),
    "tactical_vest": (173, "колющий и режущий", "всё остальное",
                      "бронепластины дают полный DR против ЛЮБОГО типа урона"),
    "boots": (173, "удар в подошву (кол, мина нажимного действия)",
              "любой другой угол — половина DR",
              "на ТУ12 полный DR со всех углов"),
    "laser_resistant": (173, "жгучий и ударный урон лазера любого типа",
                        "всё остальное",
                        "абляционная броня полуразрушаема: каждые 10 очков "
                        "базового урона лазера снимают 1 DR с задетого места, "
                        "независимо от того, пробила атака или нет; "
                        "рефлек против всего, кроме лазера и микроволн, "
                        "не защищает вовсе"),
    "bioplas": (174, "жгучий и колющий", "треть DR против прочих типов", ""),
    "energy_cloth": (174, "все типы урона", "—", "раздельного DR нет"),
    "rigid": (176, "—", "—", "жёсткая броня, раздельного DR нет"),
    "clamshell": (176, "—", "—", "жёсткая броня, раздельного DR нет"),
    "tacsuit": (178, "колющий и режущий", "половина DR против прочего",
                "энерготканевый костюм даёт полный DR против всего"),
    "sealed_combat": (180, "попадания в торс", "прочие места", ""),
    "helmets": (180, "попадания в череп", "лицо и глаза", ""),
    "exoskeleton": (182, "замах в рукопашной, падения, столкновения",
                    "всё остальное", ""),
    "battlesuit": (186, "торс (и череп у доспехов, кроющих всё)",
                   "прочие места", ""),
    "vacc": (179, "колющий и режущий", "всё остальное",
             "у космического биокостюма наоборот: высокий DR против "
             "большинства атак, низкий против коррозии, ударного и токсичного"),
    "survival": (178, "—", "—", "гибкая, раздельного DR нет"),
    "environmental": (177, "—", "—", ""),
}

# Стиль и крой пошива — Ultra-Tech стр. 175, проза.
TAILORING_PROSE = """  # Стиль одежды: множитель к DR, весу и цене сразу.
  style:
    heavy:      {name: "Тяжёлый (плащ, зимнее)", mult: 1.5,      lc_shift: -1}
    normal:     {name: "Обычный (рубашка, куртка, брюки)", mult: 1.0, lc_shift: 0}
    light:      {name: "Лёгкий (футболка, вечернее, бельё)", mult: 0.6667, lc_shift: +1}
    diaphanous: {name: "Прозрачный (лифчик, купальник)", mult: 0.5, lc_shift: +1}
  # Крой: множитель только к цене.
  cut:
    average:  {name: "Обычный", cost_mult: 1}
    stylish:  {name: "Стильный", cost_mult: 4}
    original: {name: "Фэшн-оригинал", cost_mult: 20}
  # Частичное покрытие места.
  partial:
    front_or_back: {name: "Только спереди или только сзади", mult: 0.5}
    half:          {name: "Половина места", mult: 0.5}
    skimpy:        {name: "Четверть места", mult: 0.25}
"""

RU = {
    "Ablative Jacket": "Абляционная куртка",
    "Ablative Suit": "Абляционный комбинезон",
    "Ablative Trousers": "Абляционные штаны",
    "Ablative Nanoplas Jacket": "Куртка из абляционного нанопласта",
    "Ablative Nanoplas Suit": "Комбинезон из абляционного нанопласта",
    "Ablative Nanoplas Trousers": "Штаны из абляционного нанопласта",
    "Air Mask": "Дыхательная маска",
    "Armored Shades": "Бронеочки",
    "Artificial Gill": "Искусственная жабра",
    "Assault Boots": "Штурмовые боты",
    "Bioplas Bodysuit": "Биопластовое трико",
    "Bioplas Gloves": "Биопластовые перчатки",
    "Bioplas Suit": "Биопластовый комбинезон",
    "Bubble Helmet": "Пузырьковый шлем",
    "Civilian Vacc Suit": "Гражданский вакуумный костюм",
    "Combat Hardsuit": "Боевой хардсьют",
    "Combat Infantry Helmet": "Шлем боевой пехоты",
    "Combat Walker": "Боевой шагоход",
    "Commando Battlesuit": "Штурмовой боевой доспех",
    "Cybersuit": "Киберсьют",
    "Desert Environment Suit": "Пустынный костюм",
    "Dreadnought Battlesuit": "Боевой доспех «Дредноут»",
    "Drysuit": "Гидрокостюм",
    "Energy Cloth Bodysuit": "Энерготканевое трико",
    "Energy Cloth Gloves": "Энерготканевые перчатки",
    "Energy Cloth Jacket": "Энерготканевая куртка",
    "Energy Cloth Suit": "Энерготканевый комбинезон",
    "Energy Cloth Trousers": "Энерготканевые штаны",
    "Energy Cloth Vest": "Энерготканевый жилет",
    "Energy Tacsuit": "Энерготканевый тактический костюм",
    "Energy Vacc Suit": "Энерготканевый вакуумный костюм",
    "Exofield Belt": "Пояс экзополя",
    "Expedition Suit": "Экспедиционный костюм",
    "Filter Mask": "Фильтрующая маска",
    "Filter Skin": "Фильтрующая кожа",
    "Flexible Space Helmet": "Гибкий космический шлем",
    "Gill Suit": "Жаберный костюм",
    "HEX Suit": "Костюм HEX",
    "Heatsuit": "Теплозащитный костюм",
    "Heavy Battlesuit": "Тяжёлый боевой доспех",
    "Heavy Clamshell": "Тяжёлая кираса",
    "Heavy Exoskeleton": "Тяжёлый экзоскелет",
    "Helmet": "Шлем доспеха",
    "Light Clamshell": "Лёгкая кираса",
    "Light Exoskeleton": "Лёгкий экзоскелет",
    "Light Infantry Helmet": "Лёгкий пехотный шлем",
    "Lower Body Exoskeleton": "Экзоскелет нижней части тела",
    "Marine Combat Walker": "Морской боевой шагоход",
    "Military Cybersuit": "Военный киберсьют",
    "Monocrys Bodysuit": "Монокризовое трико",
    "Monocrys Gloves": "Монокризовые перчатки",
    "Monocrys Jacket": "Монокризовая куртка",
    "Monocrys Suit": "Монокризовый комбинезон",
    "Monocrys Tacsuit": "Монокризовый тактический костюм",
    "Monocrys Tactical Vest": "Монокризовый тактический жилет",
    "Monocrys Trousers": "Монокризовые штаны",
    "Monocrys Vacc Suit": "Монокризовый вакуумный костюм",
    "Monocrys Vest": "Монокризовый жилет",
    "Nanosuit": "Наносьют",
    "Nanoweave Bodysuit": "Нановолоконное трико",
    "Nanoweave Gloves": "Нановолоконные перчатки",
    "Nanoweave Jacket": "Нановолоконная куртка",
    "Nanoweave Suit": "Нановолоконный комбинезон",
    "Nanoweave Tacsuit": "Нановолоконный тактический костюм",
    "Nanoweave Tactical Vest": "Нановолоконный тактический жилет",
    "Nanoweave Trousers": "Нановолоконные штаны",
    "Nanoweave Vacc Suit": "Нановолоконный вакуумный костюм",
    "Nanoweave Vest": "Нановолоконный жилет",
    "Powered Combat Armor": "Силовая боевая броня",
    "Protective Suit": "Защитный костюм",
    "Ranger Exoskeleton": "Экзоскелет рейнджера",
    "Reducing Respirator": "Регенеративный респиратор",
    "Reflec Helmet": "Рефлек-шлем",
    "Reflec Jacket": "Рефлек-куртка",
    "Reflec Suit": "Рефлек-комбинезон",
    "Reflex Bodysuit": "Рефлексное трико",
    "Reflex Gloves": "Рефлексные перчатки",
    "Reflex Jacket": "Рефлексная куртка",
    "Reflex Suit": "Рефлексный комбинезон",
    "Reflex Tacsuit": "Рефлексный тактический костюм",
    "Reflex Tactical Vest": "Рефлексный тактический жилет",
    "Reflex Trousers": "Рефлексные штаны",
    "Reflex Vacc Suit": "Рефлексный вакуумный костюм",
    "Reflex Vest": "Рефлексный жилет",
    "Respirator": "Респиратор",
    "Retro-Reflective Helmet": "Ретроотражающий шлем",
    "Retro-Reflective Jacket": "Ретроотражающая куртка",
    "Retro-Reflective Suit": "Ретроотражающий комбинезон",
    "Skinsuit": "Скинсьют",
    "Smart Vacc Suit": "Умный вакуумный костюм",
    "Space Armor": "Космическая броня",
    "Space Biosuit": "Космический биокостюм",
    "Space Combat Helmet": "Космический боевой шлем",
    "Space Combat Walker": "Космический боевой шагоход",
    "Stealth Exoskeleton": "Стелс-экзоскелет",
    "Visor": "Визор",
    "Visored Space Helmet": "Космический шлем с визором",
    "Warsuit": "Варсьют",
    "Zero-G Worksuit": "Рабочий костюм невесомости",
    "trauma plates": "Бронепластины",
}

RU_LOC = {
    "all": "всё тело", "body": "корпус", "limbs": "конечности",
    "torso": "торс", "groin": "пах", "arms": "руки", "legs": "ноги",
    "feet": "ступни", "hands": "кисти", "head": "голова", "skull": "череп",
    "face": "лицо", "eyes": "глаза", "neck": "шея", "vitals": "жизненно важное",
}

RU_COVERAGE = {
    "skull": "череп", "face and eyes": "лицо и глаза", "neck": "шея",
    "both arms": "обе руки", "both hands": "обе кисти", "torso": "торс",
    "groin": "пах", "both legs": "обе ноги", "both feet": "обе ступни",
}


def slug(name, tl):
    s = name.lower().replace("’", "").replace("-", " ")
    s = re.sub(r"[^a-z0-9 ]", "", s)
    return re.sub(r"\s+", "-", s.strip()) + f"-tl{tl}"


def q(s):
    return '"' + str(s).replace('"', '\\"') + '"'


def main():
    rows = load_armor()
    if not rows:
        sys.exit("броня не разобрана — проверь, что books/GURPS 4E Ultra Tech.pdf на месте")
    cover = load_coverage()

    L = ["# Броня — каталог Ultra-Tech, стр. 172-186.",
         "# СГЕНЕРИРОВАНО скриптом скрипты/derive_armor.py — руками не править.",
         "#",
         "# Шестнадцать книжных таблиц, разобранных через скрипты/book_guns.py.",
         "# Таблицы в правила/05-bronya.md собирает скрипты/render_armor.py.",
         "#",
         "# Раздельный DR («24/10») читается по блоку split_dr: у каждой таблицы",
         "# своя семантика, и для пули она важнее самого числа. Баллистическая",
         "# броня даёт против колющего ПОЛНЫЙ DR — пуля видит 24, а не 10.",
         "",
         "meta:",
         '  source: "Ultra-Tech стр. 172-186"',
         "  campaign_tl: 10",
         f"  count: {len(rows)}",
         "  note: >",
         "    ТУ9 — устаревшее и вдвое дешевле, ТУ10 — норма развитых стран,",
         "    ТУ11 — экспериментальное и вдвое дороже (см. правила/00). Записи",
         "    ТУ12 и помеченные superscience оставлены для полноты книжной",
         "    лесенки: в кампании их нет.",
         "",
         "# Что означает вторая цифра DR. Страница — место цитаты в книге.",
         "split_dr:"]
    for key, (page, full, red, note) in SPLIT.items():
        L.append(f"  {key}:")
        L.append(f"    page: {page}")
        L.append(f"    full_dr_against: {q(full)}")
        L.append(f"    reduced_dr_against: {q(red)}")
        if note:
            L.append(f"    note: >")
            L.append(f"      {note}")
    L.append("")
    L.append("# Пошив брони на заказ — Ultra-Tech стр. 175. Берётся статистика")
    L.append("# КОМБИНЕЗОНА нужного типа, складываются множители покрытия по")
    L.append("# закрытым местам, затем множители стиля и кроя. DR, вес и цена")
    L.append("# умножаются на покрытие и стиль; крой умножает только цену.")
    L.append("tailoring:")
    L.append("  source: {book: ultra-tech, page: 175}")
    L.append("  coverage:")
    for k, v in cover.items():
        L.append(f"    {k.replace(' ', '_')}: {{mult: {v}, ru: {q(RU_COVERAGE.get(k, k))}}}")
    L.append(TAILORING_PROSE.rstrip())
    L.append("")
    L.append("armor:")

    unknown = sorted({r["name"] for r in rows} - set(RU))
    if unknown:
        sys.exit("нет перевода имени: " + ", ".join(unknown))

    by = {}
    for r in rows:
        by.setdefault(r["table"], []).append(r)
    known = {k for k, _ in SECTIONS}
    missing = set(by) - known
    if missing:
        sys.exit(f"таблица разобрана, но не описана в SECTIONS: {missing}")

    for table, title in SECTIONS:
        sub = by.get(table, [])
        if not sub:
            continue
        page = ARMOR_TABLES and SPLIT[table][0]
        L.append("")
        L.append(f"  # --- {title}. Ultra-Tech стр. {page}.")
        for r in sorted(sub, key=lambda r: (r["tl"], r["addon"], r["name"])):
            # У довески свой id от базы: двух «Helmet» ТУ10 у боевых доспехов
            # иначе не различить — у штурмового DR 105, у тяжёлого DR 150.
            aid = (slug(r["addon_to"], r["tl"])[:-4] + "-" + slug(r["name"], r["tl"])
                   if r["addon"] and r["addon_to"] else slug(r["name"], r["tl"]))
            L.append(f"  - id: {aid}")
            L.append(f"    name: {q(RU[r['name']])}")
            L.append(f"    name_en: {q(r['name'])}")
            L.append(f"    table: {table}")
            L.append(f"    tl: {r['tl']}")
            if r["superscience"]:
                L.append("    superscience: true")
            if r["addon"]:
                L.append("    addon: true          # довеска, а не самостоятельная броня")
                L.append(f"    addon_to: {q(RU[r['addon_to']])}")
                L.append(f"    addon_to_en: {q(r['addon_to'])}")
            L.append("    location: [" + ", ".join(r["location"]) + "]"
                     + "   # " + ", ".join(RU_LOC.get(x, x) for x in r["location"]))
            L.append(f"    dr: {r['dr']}")
            if r["dr_reduced"] is not None:
                L.append(f"    dr_reduced: {r['dr_reduced']}")
            L.append(f"    flexible: {'true' if r['flexible'] else 'false'}")
            L.append(f"    weight: {r['weight']:g}"
                     + ("   # пренебрежимо мал" if r["weight_negligible"] else ""))
            L.append(f"    cost: {r['cost']:g}")
            if r["power"]:
                L.append(f"    power: {q(r['power'])}")
            L.append(f"    lc: {r['lc']}")
            L.append(f"    page: {r['page']}")

    OUT.write_text("\n".join(L) + "\n", encoding="utf-8")
    print(f"записей: {len(rows)}, таблиц: {len(by)} -> {OUT.relative_to(ROOT)}")
    for table, title in SECTIONS:
        if by.get(table):
            print(f"  {table:18}{len(by[table]):>3}  {title}")
    print(f"множителей покрытия: {len(cover)}")


if __name__ == "__main__":
    main()

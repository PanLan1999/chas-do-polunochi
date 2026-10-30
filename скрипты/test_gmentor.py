#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Проверяет конвейер выгрузки в GMentor: библиотеки, шаблон, скрипты.

    python скрипты/test_gmentor.py

Это проверка данных и сборки, а не логики счётчика. Логику Хрома 2.0
проверяет `каталог/gmentor/hrom-2.0-test.js`: он гоняется в консоли браузера
на живом листе и сверяется с эталонами из правила/03-kiberpsihoz.md §11.
Здесь же ловится то, что можно поймать без браузера:

- библиотеки собраны, разбираются и не растеряли предметы;
- цифра «N очк.» в библиотеке совпадает с implants.yaml, и в ней не
  осталось ни Нагрузки, ни метки «Хром 2.0» (решение 0079);
- карточка импланта приезжает сложенной, с картинкой и без заглушек;
- шаблон персонажа несёт лимиты кампании и рабочий gc-script;
- в скриптах не остался плейсхолдер вместо адреса библиотек.

Зелёный тест здесь не значит, что счётчик считает верно. Он значит,
что до Ментора доедет ровно то, что лежит в YAML.
"""
import sys, re, math, base64, html
import xml.etree.ElementTree as ET
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
LIBDIR = ROOT / "каталог" / "gmentor"
DATA = ROOT / "данные"

problems = []
checked = 0


def fail(message):
    problems.append(message)


def parse(path):
    """Библиотека — фрагмент без корня, поэтому оборачиваем."""
    raw = path.read_text(encoding="utf-8")
    body = raw.split("-->", 1)[1] if "-->" in raw else raw
    return ET.fromstring("<root>" + body + "</root>"), raw


# ------------------------------------------------------- библиотеки на месте

EXPECTED = {
    "hrom-2.0.adq": ("advantage_container", "implants"),
    "oruzhie.eqp": ("equipment", "weapons"),
    "bronya.eqp": ("equipment", "armor"),
    "granaty.eqp": ("equipment", None),
    "boepripasy.eqp": ("equipment", "ammunition"),
    "obvesy.eqp": ("equipment", None),
    # Программы: софт — предмет, а не черта (решение 0090).
    "programmy.eqp": ("equipment", "software"),
    # Компьютеры: сборки считаются из моделей и опций (решение 0091).
    "kompyutery.eqp": ("equipment", "computers"),
    # Медицина: снаряжение и препараты медика ТУ10 (решение 0103).
    "medicina.eqp": ("equipment", "items"),
    # Сводная библиотека: то же самое одним файлом, для одного листа-склада.
    "chas-do-polunochi.xml": ("advantage_container", "implants"),
}

for name in EXPECTED:
    path = LIBDIR / name
    checked += 1
    if not path.exists():
        fail(f"{name}: нет файла — собери рендерами render_gmentor_lib.py и render_gmentor_gear.py")
        continue
    try:
        root, raw = parse(path)
    except ET.ParseError as e:
        fail(f"{name}: XML не разбирается — {e}")
        continue

    if not (root.findtext("name") or "").strip():
        fail(f"{name}: нет <name> на верхнем уровне — Ментор не опознает файл как библиотеку")

    kind = EXPECTED[name][0]
    if kind == "equipment":
        items = list(root.iter("equipment"))
        nameless = [e for e in items if not (e.findtext("description") or "").strip()]
    else:
        items = [c for c in root.iter("advantage_container") if c.get("type") == "meta trait"]
        nameless = [c for c in items if not (c.findtext("name") or "").strip()]

    if not items:
        fail(f"{name}: библиотека пуста")
    if nameless:
        fail(f"{name}: предметов без названия: {len(nameless)}")


# ------------------------------------------------- количество против YAML

def count_yaml(filename, key):
    data = yaml.safe_load((DATA / filename).read_text(encoding="utf-8"))
    value = data.get(key)
    if not value:
        return 0
    # Решение 0057: рубрики в библиотеку не идут. «Ears», «Cyberhair»,
    # «Braintap» — вводные абзацы семейства (решение 0047), у них нет ни
    # очков, ни цены, и купить там нечего. Сравнивать библиотеку с полным
    # числом записей значит требовать, чтобы заголовки разделов лежали
    # на полке товаром.
    return len([x for x in value if not (isinstance(x, dict)
                                         and x.get("kind") == "rubric")])


pairs = [
    ("hrom-2.0.adq", "advantage_container", "implants.yaml", "implants"),
    ("oruzhie.eqp", "equipment", "weapons.yaml", "weapons"),
    ("bronya.eqp", "equipment", "armor.yaml", "armor"),
    ("medicina.eqp", "equipment", "medicine.yaml", "items"),
    ("chas-do-polunochi.xml", "advantage_container", "implants.yaml", "implants"),
]

for libname, kind, yamlname, key in pairs:
    path = LIBDIR / libname
    checked += 1
    if not path.exists():
        continue
    root, _ = parse(path)
    if kind == "equipment":
        got = len(list(root.iter("equipment")))
    else:
        got = len([c for c in root.iter("advantage_container") if c.get("type") == "meta trait"])
    want = count_yaml(yamlname, key)
    if got != want:
        fail(f"{libname}: предметов {got}, а в {yamlname} записей {want} — библиотека отстала от данных")


# ------------------------- сводная библиотека равна сумме отдельных файлов

# Главный риск склейки — тихая потеря раздела: файл соберётся, XML
# разберётся, а половины снаряжения в нём не будет. Поэтому считаем предметы
# в сводной и в четырёх исходных, и сверяем.

path = LIBDIR / "chas-do-polunochi.xml"
checked += 1
if not path.exists():
    fail("chas-do-polunochi.xml: нет файла — собери render_gmentor_all.py")
else:
    root, raw = parse(path)

    if root.find("advantage_list") is None:
        fail("chas-do-polunochi.xml: нет <advantage_list> — импланты потерялись")
    if root.find("equipment_list") is None:
        fail("chas-do-polunochi.xml: нет <equipment_list> — снаряжение потерялось")

    got = len(list(root.iter("equipment")))
    want = 0
    for src in ("oruzhie.eqp", "bronya.eqp", "granaty.eqp",
                "boepripasy.eqp", "obvesy.eqp", "blizhniy-boy.eqp",
                "programmy.eqp", "kompyutery.eqp", "medicina.eqp"):
        p = LIBDIR / src
        if p.exists():
            want += len(list(parse(p)[0].iter("equipment")))
    # Иммики в сводную не идут: в ней импланты, а решение 0079 убрало оттуда
    # Хром 2.0 (решение 0104). Их разделы вычитаются из medicina.eqp по
    # списку meta.ne_v_svodnuyu, а не молча.
    med = yaml.safe_load((DATA / "medicine.yaml").read_text(encoding="utf-8"))
    skip = {med["categories"][k] for k in med["meta"].get("ne_v_svodnuyu") or []}
    p = LIBDIR / "medicina.eqp"
    if skip and p.exists():
        for box in parse(p)[0].iter("equipment_container"):
            if box.findtext("description") in skip:
                want -= len(list(box.iter("equipment")))
        names = {c.findtext("description") for c in root.iter("equipment_container")}
        for title in skip & names:
            fail(f"chas-do-polunochi.xml: раздел «{title}» попал в сводную, "
                 f"а meta.ne_v_svodnuyu его оттуда исключает (решение 0104)")
    if got != want:
        fail(f"chas-do-polunochi.xml: предметов снаряжения {got}, "
             f"а в отдельных библиотеках {want} — склейка потеряла раздел")

    # Разделы верхнего уровня должны остаться различимыми, иначе всё
    # снаряжение свалится в один плоский список на 342 позиции.
    tops = [c.findtext("description") for c
            in root.find("equipment_list").findall("equipment_container")] \
        if root.find("equipment_list") is not None else []
    # Оружие с решения 0041 идёт не одним разделом, а по семейству метания:
    # «Гаусс Пушки», «Пули и Порох», «Гирганы» — сразу на верхнем уровне.
    for title in ("Гаусс Пушки", "Пули и Порох", "Броня", "Гранаты",
                  "Боеприпасы", "Обвесы", "Ближнебойное оружие", "Медицина"):
        if title not in tops:
            fail(f"chas-do-polunochi.xml: нет раздела «{title}» на верхнем уровне")


# --------------------------------- библиотеки формата «Создать библиотеку»

# Это не фрагмент, а полный документ: <template lib="yes"> с профилем,
# обложкой и списками. Заливается кнопкой «Перезаписать» на лист-склад.
# Питоновский парсер спотыкается о декларацию encoding="UTF8" — Ментор
# пишет имя кодировки без дефиса, и это не опечатка, а его формат.

LIBRARIES = {
    "biblioteka-implanty.xml": ("advantage_list", "implants.yaml", "implants"),
    # Решение 0085: снаряжение разъехалось на две библиотеки — оружие
    # с боеприпасом и модулями отдельно, броня и носимое отдельно.
    "biblioteka-oruzhie.xml": ("equipment_list", None, None),
    "biblioteka-snaryazhenie.xml": ("equipment_list", None, None),
    # Решение 0103: медицина отдельной библиотекой — её открывает медик.
    "biblioteka-medicina.xml": ("equipment_list", "medicine.yaml", "items"),
}

for name, (need, yamlname, key) in LIBRARIES.items():
    path = LIBDIR / name
    checked += 1
    if not path.exists():
        fail(f"{name}: нет файла — собери render_gmentor_library.py")
        continue

    raw = path.read_text(encoding="utf-8")
    try:
        root = ET.fromstring(
            raw.replace('encoding="UTF8"', 'encoding="UTF-8"', 1).encode("utf-8"))
    except ET.ParseError as e:
        fail(f"{name}: XML не разбирается — {e}")
        continue

    if root.tag != "template" or root.get("lib") != "yes":
        fail(f'{name}: корень <{root.tag} lib="{root.get("lib")}">, а Ментор '
             f'опознаёт библиотеку по <template lib="yes">')

    profile = root.find("profile")
    if profile is None or not (profile.findtext("name") or "").strip():
        fail(f"{name}: нет <profile><name> — библиотека будет безымянной")

    for tag in ("advantage_list", "skill_list", "spell_list", "equipment_list"):
        if root.find(tag) is None:
            fail(f"{name}: нет секции <{tag}> — Ментор ждёт все четыре")

    if need == "advantage_list":
        items = root.findall('.//advantage_container[@type="meta trait"]')
    else:
        items = list(root.find("equipment_list").iter("equipment"))
    if not items:
        fail(f"{name}: библиотека пуста")

    if yamlname:
        want = count_yaml(yamlname, key)
        if len(items) != want:
            fail(f"{name}: записей {len(items)}, а в {yamlname} {want}")

    # Заметка единого покроя: ТУ · деньги · вес · КЛ · особое.
    # Проверяем, что ни одна не пуста и что в них не течёт слово «None»
    # — оно однажды уже печаталось у обвеса вместо пустого поля.
    empty = nones = 0
    for it in items:
        note = (it.findtext("notes") or "").strip()
        if not note:
            empty += 1
        elif "None" in note:
            nones += 1
    if empty:
        fail(f"{name}: предметов без заметки: {empty}")
    if nones:
        fail(f"{name}: заметок со словом «None»: {nones}")

# Картинки у стволов — их кладут настоящим тегом <img> внутрь описания.
path = LIBDIR / "biblioteka-oruzhie.xml"
checked += 1
if path.exists():
    raw = path.read_text(encoding="utf-8")
    root = ET.fromstring(
        raw.replace('encoding="UTF8"', 'encoding="UTF-8"', 1).encode("utf-8"))
    guns = 0
    for c in root.find("equipment_list").findall("equipment_container"):
        # раздел оружия — либо старый общий «Оружие», либо семейства
        # метания по решению 0041
        if (c.findtext("description") or "") in (
                "Оружие", "Гаусс Пушки", "Пули и Порох", "Гирганы"):
            guns += len(list(c.iter("equipment")))
    with_img = len(root.findall(".//description-loc/img"))
    if guns and with_img < guns:
        fail(f"biblioteka-oruzhie.xml: картинок {with_img} на {guns} стволов "
             f"— часть осталась без арта")
    # Экранированная картинка отрисовалась бы текстом, а не изображением.
    if "&lt;img" in raw:
        fail("biblioteka-oruzhie.xml: <img> экранирован — "
             "в описании он должен быть настоящим элементом")


# ------------------------------- очки, покрой карточки и чистота от Хрома 2.0

# Библиотека имплантов — обычная библиотека GURPS (решение 0079). В ней
# книжные очки, свёрнутые карточки, картинки и ни слова о Нагрузке.

# Регулярка Ментора дословно: functions.js, raplaceAllReferenceLink().
MENTOR_REF_RE = re.compile(r"\b(B|M|P|PSI)([\d]{1,3}\b)")

IMPLANT_LIBS = ("hrom-2.0.adq", "biblioteka-implanty.xml", "chas-do-polunochi.xml")

implants_yaml = yaml.safe_load(
    (DATA / "implants.yaml").read_text(encoding="utf-8"))["implants"]
points_by_name = {}
for item in implants_yaml:
    points_by_name[item.get("name_ru") or item.get("name") or item["id"]] = item.get("points")

art_map = yaml.safe_load((DATA / "art_map.yaml").read_text(encoding="utf-8")) or {}
art_by_id = art_map.get("implants") or {}

# Два правила карты артов (решения 0044 и 0080). Нарушение видно только
# на листе — двумя одинаковыми рендерами в разных карточках, — поэтому
# ловим здесь, а не глазами.
checked += 1
for iid, path in art_by_id.items():
    if not (ROOT / path).exists():
        fail(f"art_map: у импланта {iid} путь к арту не существует: {path}")

seen_art = {}
for iid, path in art_by_id.items():
    if path in seen_art:
        fail(f"art_map: один арт на двух имплантах — {seen_art[path]} и {iid}: {path}")
    seen_art[path] = iid

MANIFEST = ROOT / "арты и картинки" / "импланты" / "cyberpunk2077" / "manifest.yaml"
checked += 1
if MANIFEST.exists():
    try:
        manifest = yaml.safe_load(MANIFEST.read_text(encoding="utf-8")) or {}
    except yaml.YAMLError as e:
        fail(f"manifest.yaml не разбирается — {e}")
        manifest = {}
    # Побайтово одинаковые файлы вики отдаёт группами: два рендера одной
    # и той же картинки в библиотеке читаются как задвоенная запись.
    used_stems = {Path(p).stem for p in art_by_id.values()}
    for group in manifest.get("identical") or []:
        hit = [g for g in group if g in used_stems]
        if len(hit) > 1:
            fail(f"art_map: из группы одинаковых картинок взято несколько: "
                 f"{', '.join(hit)}")
art_names = {
    (item.get("name_ru") or item.get("name") or item["id"])
    for item in implants_yaml if art_by_id.get(item["id"])
}

for name in IMPLANT_LIBS:
    path = LIBDIR / name
    checked += 1
    if not path.exists():
        continue
    raw = path.read_text(encoding="utf-8")
    # Профиль библиотеки — не карточка импланта: в подписи можно и нужно
    # сказать, что Хром 2.0 считает лист. Запрет касается СОДЕРЖИМОГО.
    body = re.sub(r"<profile>.*?</profile>", "", raw, flags=re.S)

    # Хром 2.0 из библиотеки убран целиком: и слово, и категории распада.
    if "Нагрузка" in body:
        fail(f"{name}: в библиотеке осталось слово «Нагрузка» — "
             f"очки должны быть книжными, Хром 2.0 считает лист")
    if "Хром 2.0" in body or "Хром 3.0" in body:
        fail(f"{name}: в библиотеке осталась метка «Хром» — "
             f"это механизм авторской подсистемы, а не свойство железа")
    for cat in ("боевой", "телесный", "сенсорный", "нейро", "социальный"):
        if f"<category>{cat}</category>" in body:
            fail(f"{name}: осталась категория распада «{cat}» — решение 0079")
            break

    # Заглушка вместо разбора выглядела как поломка библиотеки.
    if "нет разбора на черты" in body:
        fail(f"{name}: осталась заглушка «[нет разбора на черты]» — решение 0079")

    # biblioteka-implanty.xml — полный документ <template lib="yes">,
    # остальные два — фрагменты без корня.
    if name == "biblioteka-implanty.xml":
        root = ET.fromstring(
            raw.replace('encoding="UTF8"', 'encoding="UTF-8"', 1).encode("utf-8"))
    else:
        root, _ = parse(path)

    cards = [c for c in root.iter("advantage_container")
             if c.get("type") == "meta trait"]

    # Карточка приезжает СЛОЖЕННОЙ: развёрнутый имплант занимает экран,
    # а их полторы сотни. Так же лежат все 69 записей в штатной библиотеке
    # кибернетики Ментора.
    opened = [c for c in cards if c.get("open") != "no"]
    if opened:
        fail(f'{name}: развёрнутых карточек имплантов {len(opened)} — '
             f'мета-черта должна приезжать с open="no"')

    # Очки книжные и совпадают с YAML.
    mismatch, seen = [], 0
    for card in cards:
        label = (card.findtext("name") or "").strip()
        note = card.findtext("notes") or ""
        found = re.search(r"(-?\d+)\s*очк", note)
        if not found:
            continue
        seen += 1
        want = points_by_name.get(label)
        if want is not None and int(found.group(1)) != want:
            mismatch.append(f"{label}: в библиотеке {found.group(1)}, в YAML {want}")
    for line in mismatch[:3]:
        fail(f"{name}: {line}")
    if len(mismatch) > 3:
        fail(f"{name}: расхождений очков всего {len(mismatch)}")
    if seen == 0:
        fail(f"{name}: нет ни одной пометки «N очк.» — "
             f"счётчику на листе будет не за что зацепиться")

    # Картинки: сколько привязано в art_map, столько и должно доехать.
    with_img = {
        (c.findtext("name") or "").strip()
        for c in cards if c.find("description-loc/img") is not None
    }
    lost = sorted(art_names - with_img)
    if lost:
        fail(f"{name}: арт привязан, но не доехал до библиотеки: "
             f"{', '.join(lost[:5])}{'…' if len(lost) > 5 else ''}")
    if "&lt;img" in raw:
        fail(f"{name}: <img> экранирован — в описании он должен быть "
             f"настоящим элементом, иначе отрисуется текстом")

    # Ментор сам расставляет ссылки на книги ПО ВСЕМУ тексту описания
    # (functions.js, raplaceAllReferenceLink) и не знает, что часть текста —
    # это src картинки. Найденное в base64 «/M6/» он заменяет на <a href="…">,
    # кавычка закрывает src на середине, и карточка разваливается: битая
    # картинка, а хвост base64 буквами в тексте. Решение 0081.
    dirty = [u for u in re.findall(r'src="data:image/[a-z]+;base64,([^"]*)"', raw)
             if MENTOR_REF_RE.search(u)]
    if dirty:
        fail(f"{name}: картинок, чей base64 ловится книжной регуляркой "
             f"Ментора: {len(dirty)} — на карточке они развалятся")


# --------------------------------------------------------------- скрипты

for name in ("podklyuchenie.js", "hrom-2.0.js", "hrom-2.0-test.js"):
    path = LIBDIR / name
    checked += 1
    if not path.exists():
        fail(f"{name}: нет файла")
        continue
    text = path.read_text(encoding="utf-8")
    if "ВСТАВИТЬ_БАЗОВЫЙ_URL" in text:
        fail(f"{name}: остался плейсхолдер вместо адреса библиотек")

path = LIBDIR / "podklyuchenie.js"
if path.exists():
    text = path.read_text(encoding="utf-8")
    if "custom-lib" in text and 'addClass("chas-do-polunochi custom-lib")' in text:
        fail("podklyuchenie.js: класс custom-lib прячет штатные библиотеки Ментора")
    if "https://" not in text:
        fail("podklyuchenie.js: не задан адрес, откуда грузить библиотеки")


# ---------------------------------------------------------------- шаблон

path = LIBDIR / "shablon-personazha.xml"
checked += 1
if not path.exists():
    fail("shablon-personazha.xml: нет файла — собери render_gmentor_template.py")
else:
    raw = path.read_text(encoding="utf-8")

    if 'custom-char="extend-mentor"' not in raw:
        fail("шаблон: нет custom-char=\"extend-mentor\" — Custom JS не будет выполняться")

    for tag, want in (("total_points", "250"),
                      ("disadvantages_threshold", "-50"),
                      ("quirks_threshold", "-5")):
        found = re.search(rf"<{tag}>(-?\d+)</{tag}>", raw)
        if not found:
            fail(f"шаблон: нет <{tag}> — лимит кампании не выставлен")
        elif found.group(1) != want:
            fail(f"шаблон: <{tag}> = {found.group(1)}, а по CLAUDE.md должно быть {want}")

    blocks = re.findall(r"<gc-script>(.*?)</gc-script>", raw, re.DOTALL)
    if len(blocks) != 1:
        fail(f"шаблон: блоков gc-script {len(blocks)}, должен быть ровно один")
    else:
        try:
            code = base64.b64decode(blocks[0]).decode("utf-8")
        except Exception as e:
            fail(f"шаблон: gc-script не декодируется — {e}")
            code = ""
        if code:
            # Подключение библиотек из шаблона убрано намеренно: сводная
            # библиотека заливается отдельным листом-складом и цепляется
            # строкой setCustomLib на боевом листе. Адрес гиста и код склада
            # живут дольше шаблона, и вшитыми в base64 они неправимы.
            # Шаблон отвечает ровно за одно — чтобы лист считал Хром 2.0.
            if "gist.githubusercontent.com" in code or "libLoaded" in code:
                fail("шаблон: в gc-script вернулось подключение библиотек — "
                     "оно должно жить отдельно, см. render_gmentor_template.py")
            if "will_result" not in code:
                fail("шаблон: в gc-script нет счётчика Хрома 2.0")
            # Обе шкалы решения 0037: без них счётчик старый.
            for mark, what in (("CLASS_LOAD", "множителей класса хрома"),
                               ("MIND_WEIGHT", "весов категорий"),
                               ("IMMIK_BONUS", "бонуса иммика к порогу")):
                if mark not in code:
                    fail(f"шаблон: в счётчике нет {what} ({mark}) — "
                         f"вшита версия до решения 0037")
            if "Нагрузка" not in code:
                fail("шаблон: кириллица в gc-script побилась при кодировании")

    # Модификатор −100% — то, чем импланты перестают тратить очки персонажа.
    if "-100" not in raw:
        fail("шаблон: у контейнера «Импланты» нет модификатора −100%, хром будет съедать очки")


# ------------------------------------------ подписи модификаторов (0069)

# У модификатора в Менторе ОДНО имя. Второй тег <name-loc> лист печатает
# следом, и строка выходит на двух языках подряд.

for name in ("hrom-2.0.adq",
             "biblioteka-implanty.xml", "chas-do-polunochi.xml"):
    path = LIBDIR / name
    if not path.exists():
        continue
    checked += 1
    raw = path.read_text(encoding="utf-8")
    doubled = [m for m in re.findall(r"<modifier\b[^>]*>(.*?)</modifier>", raw, re.S)
               if "<name-loc>" in m]
    if doubled:
        fail(f"{name}: у {len(doubled)} модификаторов стоит <name-loc> — "
             f"лист напечатает имя дважды, на двух языках")


# ------------------------------------------------ радиогруппы (решение 0068)

# Ограничение-лесенка выгружается вместе со всей семьёй: включена наша
# ступень, остальные лежат выключенными и связаны radiogroup. Ошибиться
# тут дорого — из радиогруппы Ментор даёт включить РОВНО ОДНУ строку,
# и лишняя включённая молча вытеснит нужную.

MOD_ROW = re.compile(r'<modifier version="1" enabled="(yes|no)"([^>]*)>')


def group_of(attrs):
    got = re.search(r'(radiogroup|checkgroup)="(\d+)"', attrs)
    return f"{got.group(1)}:{got.group(2)}" if got else ""


for name in ("hrom-2.0.adq",):
    path = LIBDIR / name
    if not path.exists():
        continue
    raw = path.read_text(encoding="utf-8")
    groups_total = enabled_total = 0
    for adv in re.finditer(r"<advantage version=\"2\">(.*?)</advantage>", raw, re.S):
        body = adv.group(1)
        by_group = {}
        for row in MOD_ROW.finditer(body):
            group = group_of(row.group(2))
            if not group:
                continue
            slot = by_group.setdefault(group, [0, 0])
            slot[0] += 1
            if row.group(1) == "yes":
                slot[1] += 1
        for group, (rows, on) in by_group.items():
            groups_total += 1
            enabled_total += on
            if on > 1:
                fail(f"{name}: в группе {group} включено {on} строк — "
                     f"радиогруппа держит одну, остальные Ментор погасит")
            if group.startswith("radiogroup") and rows < 2:
                fail(f"{name}: группа {group} из одной строки — "
                     f"переключать нечего, номер лишний")
    checked += 1
    if groups_total < 100:
        fail(f"{name}: групп всего {groups_total} — лесенки не собрались")
    if not enabled_total:
        fail(f"{name}: ни в одной группе нет включённой ступени")

# Лесенка Обслуживания разворачивается из книжных таблиц B143, и её
# первая ступень обязана совпасть с нашим модификатором: 1 человек
# еженедельно = −5%. Разошлось — значит поехала либо таблица, либо
# множитель частоты.
pal = yaml.safe_load((DATA / "gmentor_palettes.yaml").read_text(encoding="utf-8"))
mods = yaml.safe_load((DATA / "traits.yaml").read_text(encoding="utf-8"))["modifiers"]
common = pal.get("common") or {}
for mod_id, mod in mods.items():
    family = mod.get("family")
    if not family:
        continue
    checked += 1
    ladder = common.get(family)
    if not ladder:
        fail(f"traits.yaml: у модификатора {mod_id} семья «{family}», "
             f"которой нет в gmentor_palettes.yaml -> common")
        continue
    # Ступени семьи обязаны быть одной группой. Строки без группы —
    # не ступени, а надстройки над ограничением (у Смягчения это
    # «+5% особый или дорогой»), и их в переключателе быть не должно.
    rungs = {m.get("group") for m in ladder if m.get("group")}
    if len(rungs) != 1:
        fail(f"палитры: ступени семьи «{family}» разбиты на группы {rungs} — "
             f"из них нельзя собрать один переключатель")

for family, ladder in common.items():
    if not family.startswith("Maintenance"):
        continue
    checked += 1
    costs = [m["cost"] for m in ladder]
    if len(costs) != 12:
        fail(f"палитры: в семье «{family}» ступеней {len(costs)}, "
             f"а таблица B143 даёт двенадцать")
    if costs != sorted(costs, reverse=True):
        fail(f"палитры: лесенка «{family}» не убывает: {costs}")


# --------------------------- где badge Ментора разойдётся с книгой (0079)

# Ментор считает стоимость черты сам и округляет по-своему; переопределить
# итог в формате GCS нечем. Basic Set стр. 9 велит округлять ВВЕРХ, и при
# этом округлении почти вся библиотека показывает ровно книжное число.
# Остаток — записи, где Ultra-Tech в своём статблоке округлил ВНИЗ.
#
# Это не провал сборки: играем по цифре в заметке, она книжная. Но список
# должен быть на виду — если он вдруг вырастет, значит поехали данные черт.

def _own_cost(adv):
    """Стоимость черты по обычной формуле GURPS, округление вверх (B9)."""
    def num(tag):
        node = adv.find(tag)
        try:
            return float(node.text)
        except (AttributeError, TypeError, ValueError):
            return 0.0
    per = num("points_per_level")
    levels = num("levels") or (1 if per else 0)
    total = num("base_points") + per * levels
    percent = points = 0.0
    multiplier = 1.0
    for mod in adv.findall("modifier"):
        if (mod.get("enabled") or "yes") == "no":
            continue
        cost = mod.find("cost")
        try:
            value = float(cost.text)
        except (AttributeError, TypeError, ValueError):
            continue
        kind = cost.get("type") or "percentage"
        if kind == "percentage":
            percent += value
        elif kind == "points":
            points += value
        else:
            multiplier *= value
    # round(..., 9) сбивает мусор двоичной дроби: 1 + (-80/100) даёт
    # 0.19999999999999996, и math.ceil от 10 x этого вернул бы 2 вместо 2.
    return math.ceil(round((total + points) * (1 + percent / 100) * multiplier, 9))


path = LIBDIR / "hrom-2.0.adq"
if path.exists():
    checked += 1
    root, _ = parse(path)
    drift = []
    for card in root.iter("advantage_container"):
        if card.get("type") != "meta trait":
            continue
        label = (card.findtext("name") or "").strip()
        want = points_by_name.get(label)
        if want is None:
            continue
        got = sum(_own_cost(a) for a in card.findall("advantage"))
        if got != want:
            drift.append((label, want, got))
    # Список закрыт решением 0079. Вырос — значит поехали данные черт.
    if len(drift) > 12:
        fail(f"hrom-2.0.adq: записей, где Ментор разойдётся с книгой, "
             f"стало {len(drift)}, а решение 0079 закрыло список на 12")
    if drift:
        print(f"[инфо] Ментор при округлении вверх (B9) разойдётся с книжной "
              f"скобкой у {len(drift)} записей из {len(points_by_name)} — "
              f"Ultra-Tech там округлил вниз, см. решение 0079:")
        for label, want, got in sorted(drift):
            print(f"    {label}: книга {want}, покажет {got} ({got - want:+d})")


# ------------------------------------------------------------------ итог

if problems:
    print(f"НАЙДЕНО ПРОБЛЕМ: {len(problems)}")
    for p in problems:
        print("  -", p)
    sys.exit(1)

print(f"gmentor: проверок {checked}, проблем нет")

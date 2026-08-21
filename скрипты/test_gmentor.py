#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Проверяет конвейер выгрузки в GMentor: библиотеки, шаблон, скрипты.

    python скрипты/test_gmentor.py

Это проверка данных и сборки, а не логики счётчика. Логику Хрома 2.0
проверяет `каталог/gmentor/hrom-2.0-test.js`: он гоняется в консоли браузера
на живом листе и сверяется с эталонами из правила/03-kiberpsihoz.md §11.
Здесь же ловится то, что можно поймать без браузера:

- библиотеки собраны, разбираются и не растеряли предметы;
- цифра «Нагрузка N» в библиотеке совпадает с implants.yaml;
- шаблон персонажа несёт лимиты кампании и рабочий gc-script;
- в скриптах не остался плейсхолдер вместо адреса библиотек.

Зелёный тест здесь не значит, что счётчик считает верно. Он значит,
что до Ментора доедет ровно то, что лежит в YAML.
"""
import sys, re, base64, html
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
    "hrom-2.0-ochki.adq": ("advantage_container", "implants"),
    "oruzhie.eqp": ("equipment", "weapons"),
    "bronya.eqp": ("equipment", "armor"),
    "granaty.eqp": ("equipment", None),
    "boepripasy.eqp": ("equipment", "ammunition"),
    "obvesy.eqp": ("equipment", None),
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
    ("hrom-2.0-ochki.adq", "advantage_container", "implants.yaml", "implants"),
    ("oruzhie.eqp", "equipment", "weapons.yaml", "weapons"),
    ("bronya.eqp", "equipment", "armor.yaml", "armor"),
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
                "boepripasy.eqp", "obvesy.eqp"):
        p = LIBDIR / src
        if p.exists():
            want += len(list(parse(p)[0].iter("equipment")))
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
                  "Боеприпасы", "Обвесы"):
        if title not in tops:
            fail(f"chas-do-polunochi.xml: нет раздела «{title}» на верхнем уровне")


# --------------------------------- библиотеки формата «Создать библиотеку»

# Это не фрагмент, а полный документ: <template lib="yes"> с профилем,
# обложкой и списками. Заливается кнопкой «Перезаписать» на лист-склад.
# Питоновский парсер спотыкается о декларацию encoding="UTF8" — Ментор
# пишет имя кодировки без дефиса, и это не опечатка, а его формат.

LIBRARIES = {
    "biblioteka-implanty.xml": ("advantage_list", "implants.yaml", "implants"),
    "biblioteka-snaryazhenie.xml": ("equipment_list", None, None),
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
path = LIBDIR / "biblioteka-snaryazhenie.xml"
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
        fail(f"biblioteka-snaryazhenie.xml: картинок {with_img} на {guns} стволов "
             f"— часть осталась без арта")
    # Экранированная картинка отрисовалась бы текстом, а не изображением.
    if "&lt;img" in raw:
        fail("biblioteka-snaryazhenie.xml: <img> экранирован — "
             "в описании он должен быть настоящим элементом")


# ------------------------------------------- «Нагрузка N» совпадает с YAML

path = LIBDIR / "hrom-2.0.adq"
checked += 1
if path.exists():
    root, _ = parse(path)
    implants = yaml.safe_load((DATA / "implants.yaml").read_text(encoding="utf-8"))["implants"]
    by_name = {}
    for item in implants:
        label = item.get("name_ru") or item.get("name") or item["id"]
        by_name[label] = item.get("points")

    mismatch = 0
    seen = 0
    for container in root.iter("advantage_container"):
        if container.get("type") != "meta trait":
            continue
        label = (container.findtext("name") or "").strip()
        notes = container.findtext("notes") or ""
        found = re.search(r"Нагрузка\s*(-?\d+)", notes)
        if not found:
            continue
        seen += 1
        want = by_name.get(label)
        if want is None:
            continue
        if int(found.group(1)) != want:
            mismatch += 1
            if mismatch <= 3:
                fail(f"hrom-2.0.adq: «{label}» — в библиотеке Нагрузка {found.group(1)}, в YAML {want}")
    if mismatch > 3:
        fail(f"hrom-2.0.adq: расхождений Нагрузки всего {mismatch}")
    if seen == 0:
        fail("hrom-2.0.adq: нет ни одной пометки «Нагрузка» — счётчику будет не за что зацепиться")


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


# ------------------------------------------------------------------ итог

if problems:
    print(f"НАЙДЕНО ПРОБЛЕМ: {len(problems)}")
    for p in problems:
        print("  -", p)
    sys.exit(1)

print(f"gmentor: проверок {checked}, проблем нет")

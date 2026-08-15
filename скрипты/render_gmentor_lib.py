#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Собирает библиотеку имплантов для GMentor (gmentor.ru) из данные/implants.yaml.

    python скрипты/render_gmentor_lib.py                  # каталог/gmentor/hrom-2.0.adq
    python скрипты/render_gmentor_lib.py --points real    # очки как обычные очки GURPS
    python скрипты/render_gmentor_lib.py --stdout

## Что это за формат

GMentor держит библиотеки в формате GCS (GURPS Character Sheet) с русскими
расширениями. Файл библиотеки — не документ целиком, а фрагмент: подряд
идущие `<name>`, `<notes>`, `<advantage_list>`. Ментор вставляет его внутрь
своего `<lib-xml>` и разбирает как HTML, поэтому корневой элемент не нужен
и объявление xml закомментировано — ровно так сделано в его собственной
`lib/Russian/Ultra-Tech/Cybernetics.php`, с которой сверялся формат.

Имплант ложится на `<advantage_container type="meta trait">`: контейнер —
это сам имплант с ценой и ТУ, а вложенные `<advantage>` — черты, которые он
даёт. Это та же модель, что у Ultra-Tech в самом Менторе.

## Очки: два режима, и по умолчанию не тот, что кажется

В кампании импланты покупаются за деньги и стоят 0 очков персонажа
(решение 0001), а их очковая стоимость — это Нагрузка киберпсихоза
(решение 0008). Ментор про Хром 2.0 не знает и сложит любые `base_points`
в общую стоимость листа, разнеся лимит 250.

Поэтому по умолчанию (`--points load`) в `base_points` пишется 0, а честная
цифра уезжает в `<notes>` как «Нагрузка N» — лист остаётся в лимите, а
счётчик Нагрузки собирает скрипт `каталог/gmentor/hrom-2.0.js`, который
вставляется в лист через штатное поле Custom JS.

`--points real` выставляет настоящие очки. Это нужно, если лист ведётся
по книжным правилам, без Хрома 2.0.

## Чего этот скрипт не делает

Не пересчитывает очки. Цифры берутся из implants.yaml как есть — он
единственный источник истины. Модификаторы черт выводятся текстом
в `<notes>`, а не активными `<modifier>`, чтобы Ментор не пересчитал
стоимость по-своему и не разошёлся с нашей.
"""
import sys, argparse, html, yaml
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(Path(__file__).resolve().parent))

# Рукопашный хром (решение 0030) считается не здесь: профиль и формулу урона
# уже строит render_melee.py, и он покрыт test_melee.py. Вторая реализация
# той же механики разошлась бы с первой на первой же правке.
#
# Импорт под подменённым sys.argv: render_melee разбирает аргументы на уровне
# модуля (`ap.parse_args()` в строке 40), и на импорте он увидел бы НАШИ
# ключи — падал бы на «unrecognized arguments: --points».
_argv = sys.argv
sys.argv = sys.argv[:1]
try:
    import render_melee as MELEE
finally:
    sys.argv = _argv
DATA = yaml.safe_load((ROOT / "данные" / "implants.yaml").read_text(encoding="utf-8"))
TRAITS_DATA = yaml.safe_load((ROOT / "данные" / "traits.yaml").read_text(encoding="utf-8"))

IMPLANTS = DATA.get("implants") or []
META = DATA.get("meta") or {}
PARTS = META.get("parts") or {}
FEES = META.get("surgery_fees") or {}
TRAITS = TRAITS_DATA.get("traits") or {}
MODIFIERS = TRAITS_DATA.get("modifiers") or {}

SURGERY_RU = {"simple": "простая", "minor": "малая",
              "major": "серьёзная", "radical": "радикальная"}

# Сокращения книг те же, что Ментор пишет в <reference>: B100, UT209.
BOOKS = {"basic-set": "B", "ultra-tech": "UT",
         "martial-arts": "MA", "bio-tech": "BT"}

ap = argparse.ArgumentParser()
ap.add_argument("--points", choices=["load", "real"], default="load",
                help="load — 0 очков и Нагрузка в заметке (по умолчанию); real — очки GURPS")
ap.add_argument("--part", default="", help="только одна часть тела")
ap.add_argument("--out", default="", help="куда писать")
ap.add_argument("--stdout", action="store_true", help="напечатать, не записывая")
a = ap.parse_args()


def esc(text):
    """Ментор разбирает библиотеку как HTML, поэтому экранируем по-HTML."""
    return html.escape(str(text), quote=False)


def money(value):
    return "${:,}".format(int(value)).replace(",", " ")


def ref(source):
    """{book: ultra-tech, page: 209} -> UT209. Нет книги — нет ссылки."""
    if not isinstance(source, dict):
        return ""
    book = BOOKS.get(source.get("book"))
    page = source.get("page")
    return f"{book}{page}" if book and page else ""


def trait_points(entry):
    """Очки черты берём из данных. Считать самим — значит спорить с YAML."""
    return entry.get("points")


def modifier_note(mod_ids):
    """Модификаторы — текстом: «Partial: одна кисть (−80%)»."""
    parts = []
    for mod_id in mod_ids or []:
        mod = MODIFIERS.get(mod_id)
        if not mod:
            parts.append(mod_id)
            continue
        name = mod.get("name", mod_id)
        if "%" in name:
            # Имя вроде «Mitigator, −70%» уже несёт процент — не дублируем.
            parts.append(name)
        elif mod.get("percent") is not None:
            parts.append(f"{name} ({mod['percent']:+d}%)")
        elif mod.get("points") is not None:
            parts.append(f"{name} ({mod['points']:+d} очк.)")
        else:
            parts.append(name)
    return "; ".join(parts)


def implant_notes(imp, load):
    """Строка под названием импланта: ТУ, деньги, КЛ, операция, Нагрузка."""
    bits = [f"ТУ{imp['tl']}"]

    if imp.get("cost") is not None:
        bits.append(money(imp["cost"]))
    elif imp.get("cost_formula"):
        bits.append(imp["cost_formula"])

    surgery = imp.get("surgery") or {}
    if surgery.get("level"):
        count = surgery.get("count") or 1
        label = SURGERY_RU.get(surgery["level"], surgery["level"])
        bits.append(f"операция {label}" + (f" ×{count}" if count > 1 else ""))

    if imp.get("install"):
        bits.append(f"установка {money(imp['install'])}")
    if imp.get("cost_total"):
        bits.append(f"итого {money(imp['cost_total'])}")
    if imp.get("lc") is not None:
        bits.append(f"КЛ{imp['lc']}")

    # Нагрузка идёт в заметку всегда: в режиме load её больше взять неоткуда,
    # а в режиме real она дублирует очки — пусть будет видно обе.
    if imp.get("points") is not None:
        bits.append(f"Нагрузка {imp['points']}")

    if imp.get("homebrew"):
        bits.append("хоумрул")
    if imp.get("military"):
        bits.append("военный")

    return " · ".join(bits)


def implant_categories(imp):
    """Категории — то, чем фильтруют библиотеку в панели Ментора."""
    cats = ["Хром 2.0", imp.get("category", ""), PARTS.get(imp.get("part"), "")]
    if imp.get("homebrew"):
        cats.append("Хоумрул")
    if imp.get("military"):
        cats.append("Военный")
    if imp.get("needs_review"):
        cats.append("Требует проверки")
    return [c for c in cats if c]


def implant_description(imp):
    """Описание: авторская проза, потом сырые статы, потом рукопашка."""
    chunks = []
    if imp.get("desc_ru"):
        chunks.append(imp["desc_ru"].strip())
    if imp.get("stats_raw"):
        chunks.append(imp["stats_raw"].strip())

    melee = imp.get("melee")
    if melee:
        line = []
        if melee.get("damage_type"):
            line.append(f"тип урона {melee['damage_type']}")
        if melee.get("reach"):
            line.append(f"досягаемость {melee['reach']}")
        if melee.get("skill"):
            line.append(f"навык: {melee['skill']}")
        if melee.get("parry"):
            line.append(f"парирование: {melee['parry']}")
        if line:
            chunks.append("Ближний бой — " + ", ".join(line) + ".")
        if melee.get("note"):
            chunks.append(melee["note"].strip())

    if imp.get("requires"):
        chunks.append("Требует: " + ", ".join(imp["requires"]) + ".")
    if imp.get("needs_review") and imp.get("review_reason"):
        chunks.append("[проверить] " + str(imp["review_reason"]).strip())

    return "\n\n".join(c for c in chunks if c)


def render_trait(entry, load):
    """Одна черта импланта -> <advantage>."""
    trait_id = entry.get("trait")
    trait = TRAITS.get(trait_id) or {}
    name = trait.get("name") or trait_id
    points = trait_points(entry)

    out = ['\t<advantage version="2">']
    out.append(f"\t\t<name>{esc(name)}</name>")

    russian = trait.get("ru") or []
    if russian:
        out.append(f"\t\t<name-loc>{esc(russian[0])}</name-loc>")

    out.append(f"\t\t<base_points>{0 if load else (points or 0)}</base_points>")

    notes = []
    if entry.get("levels"):
        notes.append(f"уровней: {entry['levels']}")
    if entry.get("variant"):
        notes.append(f"вариант: {entry['variant']}")
    mods = modifier_note(entry.get("mods"))
    if mods:
        notes.append(mods)
    if load and points is not None:
        notes.append(f"Нагрузка {points}")
    if notes:
        out.append(f"\t\t<notes>{esc(' · '.join(notes))}</notes>")

    reference = ref(trait.get("source"))
    if reference:
        out.append(f"\t\t<reference>{reference}</reference>")

    out.append("\t</advantage>")
    return "\n".join(out)


def render_melee_weapon(imp):
    """Рукопашный блок импланта -> <melee_weapon>. Пусто — если он не оружие.

    Урон записывается ФОРМУЛОЙ («thr-1, +1/кубик (2) реж.»), а не готовыми
    кубиками: он считается от силы носителя, а библиотека носителя не знает.
    Тот же приём, что у ranged в render_gmentor_gear.py — там в <damage><v>
    тоже кладётся готовая строка, просто у ствола она не зависит от ST.

    Шасси «contact» пропускается: по правила/06-rukopashnyy-hrom.md оно
    своего броска не имеет и урона не наносит — идёт вместе с касанием.
    Строка оружия для него была бы враньём.
    """
    profile = MELEE.profile(imp)
    if not profile or profile.get("chassis") == "contact":
        return []

    damage = MELEE.formula(profile)
    if not damage or damage == "—":
        return []

    out = ["\t<melee_weapon>", f"\t\t<damage><v>{esc(damage)}</v></damage>"]

    reach = profile.get("reach")
    if reach:
        out.append(f"\t\t<reach>{esc(reach)}</reach>")

    # Парирование в данных — фраза («да, +1 от массы», «нет — ногой не
    # парируют»), а не число. Кладём как есть: врать числом хуже, чем
    # показать словами то, что написано в каталоге.
    parry = profile.get("parry")
    if parry and parry != "—":
        out.append(f"\t\t<parry>{esc(parry)}</parry>")

    skill = profile.get("skill")
    if skill and skill != "—":
        bits = [str(skill)]
        if profile.get("skill_alt"):
            bits.append(str(profile["skill_alt"]))
        out.append(f"\t\t<usage>{esc(' / '.join(bits))}</usage>")

    out.append("\t</melee_weapon>")
    return out


def render_implant(imp, load):
    """Имплант -> <advantage_container type="meta trait">."""
    name = imp.get("name_ru") or imp.get("name") or imp["id"]

    out = ['<advantage_container open="no" type="meta trait">']
    out.append(f"\t<name>{esc(name)}</name>")

    # Английское имя не теряем — по нему ищут в книгах.
    if imp.get("name_ru") and imp.get("name"):
        out.append(f"\t<name-loc>{esc(imp['name'])}</name-loc>")

    out.append(f"\t<notes>{esc(implant_notes(imp, load))}</notes>")

    reference = ref(imp.get("source"))
    if reference:
        out.append(f"\t<reference>{reference}</reference>")

    cats = implant_categories(imp)
    if cats:
        out.append("\t<categories>")
        for c in cats:
            out.append(f"\t\t<category>{esc(c)}</category>")
        out.append("\t</categories>")

    description = implant_description(imp)
    if description:
        out.append(f"\t<description-loc>{esc(description)}</description-loc>")

    # Когти, клинки и кулаки уезжают в таблицу рукопашного оружия листа.
    out += render_melee_weapon(imp)

    entries = imp.get("traits") or []
    if entries:
        for entry in entries:
            out.append(render_trait(entry, load))
    else:
        # Большая часть каталога описана прозой, без разложения на черты.
        # Такому импланту всё равно нужен перетаскиваемый объект, иначе его
        # нельзя положить на лист.
        points = imp.get("points")
        out.append('\t<advantage version="2">')
        out.append(f"\t\t<name>{esc(name)}</name>")
        out.append(f"\t\t<base_points>{0 if load else (points or 0)}</base_points>")
        if load and points is not None:
            out.append(f"\t\t<notes>Нагрузка {points}</notes>")
        if reference:
            out.append(f"\t\t<reference>{reference}</reference>")
        out.append("\t</advantage>")

    out.append("</advantage_container>")
    return "\n".join(out)


def build(load):
    mode = "Нагрузка вместо очков" if load else "очки GURPS"
    out = ['<!--?xml version="1.0" encoding="UTF-8" ?-->']
    out.append("<name>Час до Полуночи: Хром 2.0</name>")
    out.append(f"<notes>Импланты кампании. Сгенерировано из данные/implants.yaml. Режим: {mode}.</notes>")
    out.append("<advantage_list>")

    shown = [i for i in IMPLANTS if not a.part or i.get("part") == a.part]

    # По частям тела — тем же порядком, что в meta.parts, чтобы библиотека
    # совпадала с оглавлением каталога.
    order = [p for p in PARTS if any(i.get("part") == p for i in shown)]
    order += sorted({i.get("part") for i in shown if i.get("part") not in PARTS})

    for part in order:
        group = [i for i in shown if i.get("part") == part]
        if not group:
            continue
        out.append('<advantage_container open="no">')
        out.append(f"\t<name>{esc(PARTS.get(part, part))}</name>")
        out.append(f"\t<notes>{len(group)} шт.</notes>")
        for imp in sorted(group, key=lambda i: (i.get("name_ru") or i.get("name") or "")):
            out.append(render_implant(imp, load))
        out.append("</advantage_container>")

    out.append("</advantage_list>")
    return "\n".join(out) + "\n"


text = build(a.points == "load")

if a.stdout:
    sys.stdout.write(text)
else:
    target = Path(a.out) if a.out else ROOT / "каталог" / "gmentor" / "hrom-2.0.adq"
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(text, encoding="utf-8")
    count = len([i for i in IMPLANTS if not a.part or i.get("part") == a.part])
    try:
        shown = target.relative_to(ROOT)
    except ValueError:
        shown = target  # --out мог увести файл за пределы проекта
    print(f"{shown}: {count} имплантов, режим {a.points}")

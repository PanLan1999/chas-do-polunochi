#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Сверяет наши имена и очки с именословом Ментора.

    python скрипты/audit_gmentor_slovar.py
    python скрипты/audit_gmentor_slovar.py --write   # + аудит/otchet-slovar-mentora.md

## Зачем

`данные/gmentor_slovar.yaml` — то, как черты и умения называет сам Ментор,
вынутое из двух его штатных библиотек. Наши выгрузки грузятся В ЭТОТ ЖЕ
интерфейс и рядом с этими же записями. Значит расхождение в имени —
не вкусовщина: на листе появятся две строки вместо одной, и игрок
не поймёт, какая считается.

Отчёт, а не привратник. В `скрипты/check_all.py` не включён: пока имена
не приведены в порядок, красное горело бы на каждом прогоне и перестало
бы значить хоть что-то. Включать — когда список станет пустым.

## Что проверяет

1. Имена черт в собранных библиотеках — знает ли их Ментор.
2. Очки черт: наш `base_points` / `points_per_level` против библиотечных.
3. Русские подписи: наш `name-loc` против менторовского `name-loc`.
4. Имена умений в `<default><name>` — по ним лист ищет, чем бросать.
5. `данные/traits.yaml` — наш справочник против того же именослова,
   отдельно помечая цены с пометкой `derived_from`: они не взяты
   из книги, а восстановлены обратным счётом из чужого итога.
"""
import re
import sys
import html
import difflib
import argparse
from pathlib import Path

try:
    import yaml
except ImportError:
    sys.exit("нужен pyyaml:  pip install pyyaml")

ROOT = Path(__file__).resolve().parent.parent
SLOVAR = ROOT / "данные" / "gmentor_slovar.yaml"
TRAITS = ROOT / "данные" / "traits.yaml"
OUT = ROOT / "аудит" / "otchet-slovar-mentora.md"
LIBS = [ROOT / "каталог" / "gmentor" / "biblioteka-implanty.xml",
        ROOT / "каталог" / "gmentor" / "biblioteka-snaryazhenie.xml"]

ap = argparse.ArgumentParser(add_help=True)
ap.add_argument("--write", action="store_true", help="писать отчёт в аудит/")
args = ap.parse_args()

if not SLOVAR.exists():
    sys.exit(f"нет словаря {SLOVAR} — собери: python скрипты/derive_gmentor_slovar.py")

slovar = yaml.safe_load(SLOVAR.read_text(encoding="utf-8"))
TRAIT_LIB = slovar["traits"]
SKILL_LIB = slovar["skills"]

# Ментор помечает подстановку собаками: «Obscure (@Sense@)». Наше имя
# несёт на её месте конкретику — «Obscure (зрение)», — поэтому ищем ещё
# и по корню.
BY_STEM = {}
for _en, _it in TRAIT_LIB.items():
    BY_STEM.setdefault(_it.get("stem", _en), _en)
SKILL_BY_STEM = {}
for _en, _it in SKILL_LIB.items():
    SKILL_BY_STEM.setdefault(_it.get("stem", _en), _en)

# Характеристики лист держит отдельным списком, а не среди черт: искать
# их в библиотеке преимуществ бессмысленно, и это не ошибка.
ATTRIBUTES = {"ST", "DX", "IQ", "HT", "HP", "FP", "Will", "Per",
              "Basic Speed", "Basic Move", "Hit Points", "Fatigue Points",
              "Perception", "SM", "Size Modifier"}


def clean(x):
    # Выгрузка экранирует по-HTML, словарь держит настоящий текст:
    # без разворота «Acute Taste &amp; Smell» из библиотеки не находит
    # «Acute Taste & Smell» в словаре.
    return html.unescape(re.sub(r"\s+", " ", x or "").strip())


def tag(block, name):
    got = re.search(r"<%s>(.*?)</%s>" % (name, name), block, re.S)
    return clean(got.group(1)) if got else ""


def suggest(name, table):
    """Ближайшее имя из библиотеки — чтобы отчёт не только ругался,
    но и показывал, чем именно наше написание отличается."""
    got = difflib.get_close_matches(name, list(table), n=1, cutoff=0.6)
    if not got:
        bare = clean(re.sub(r"\s*\(.*\)\s*$", "", name))
        got = difflib.get_close_matches(bare, list(table), n=1, cutoff=0.55)
    return got[0] if got else ""


def lookup(name, table, by_stem):
    """Точное имя, потом корень, потом имя без скобок."""
    if name in table:
        return name
    bare = clean(re.sub(r"\s*\(.*\)\s*$", "", name))
    for key in (name, bare):
        if key in by_stem:
            return by_stem[key]
        if key in table:
            return key
    return None


NESTED = re.compile(r"<(modifier|default|melee_weapon|ranged_weapon)\b.*?</\1>", re.S)

unknown_traits, point_gaps, ru_gaps, unknown_skills = {}, {}, {}, {}


def scan_libraries():
    for path in LIBS:
        if not path.exists():
            continue
        text = path.read_text(encoding="utf-8")
        for m in re.finditer(r'<advantage\b[^>]*>(.*?)</advantage>', text, re.S):
            raw = m.group(1)
            block = NESTED.sub("", raw)
            name = tag(block, "name")
            if not name or name in ATTRIBUTES:
                continue
            key = lookup(name, TRAIT_LIB, BY_STEM)
            if key is None:
                unknown_traits.setdefault(name, 0)
                unknown_traits[name] += 1
                continue
            book = TRAIT_LIB[key]
            ours_base = re.search(r"<base_points>(-?\d+)</base_points>", block)
            ours_per = re.search(r"<points_per_level>(-?\d+)</points_per_level>", block)
            ours_base = int(ours_base.group(1)) if ours_base else None
            ours_per = int(ours_per.group(1)) if ours_per else None
            their_base = book.get("base_points")
            their_per = book.get("points_per_level")
            if their_base is not None and ours_base is not None and ours_base != their_base:
                point_gaps.setdefault((key, "база", ours_base, their_base), 0)
                point_gaps[(key, "база", ours_base, their_base)] += 1
            if their_per is not None and ours_per is not None and ours_per != their_per:
                point_gaps.setdefault((key, "за уровень", ours_per, their_per), 0)
                point_gaps[(key, "за уровень", ours_per, their_per)] += 1
            if their_per is not None and ours_per is None and ours_base is not None:
                k = (key, "мы базой, Ментор уровнями", ours_base, their_per)
                point_gaps.setdefault(k, 0)
                point_gaps[k] += 1
            ours_ru = tag(block, "name-loc")
            # «Бесшумность 4» против «Бесшумность»: число в конце подписи —
            # наш уровень, а не разночтение имени.
            bare_ru = clean(re.sub(r"\s+\d+$", "", ours_ru)).lower()
            if ours_ru and book.get("ru") and bare_ru != book["ru"].lower():
                ru_gaps.setdefault((key, ours_ru, book["ru"]), 0)
                ru_gaps[(key, ours_ru, book["ru"])] += 1
        for d in re.finditer(r"<default>(.*?)</default>", text, re.S):
            body = d.group(1)
            if tag(body, "type") != "Skill":
                continue
            nm = tag(body, "name")
            if nm and lookup(nm, SKILL_LIB, SKILL_BY_STEM) is None:
                unknown_skills.setdefault(nm, 0)
                unknown_skills[nm] += 1


def scan_traits_yaml():
    doc = yaml.safe_load(TRAITS.read_text(encoding="utf-8"))
    rows = []
    for key, item in doc["traits"].items():
        name = item.get("name", "")
        if name in ATTRIBUTES:
            continue
        found = lookup(name, TRAIT_LIB, BY_STEM)
        if found is None:
            near = suggest(name, TRAIT_LIB)
            note = "Ментор такого имени не знает"
            if near:
                note += f", похоже на `{near}`"
            rows.append((key, name, note, "", ""))
            continue
        book = TRAIT_LIB[found]
        ours = item.get("flat")
        theirs = book.get("base_points")
        if isinstance(ours, int) and isinstance(theirs, int) and ours != theirs:
            rows.append((key, found, "цена", ours, theirs))
        ours_l = item.get("per_level")
        theirs_l = book.get("points_per_level")
        if isinstance(ours_l, int) and isinstance(theirs_l, int) and ours_l != theirs_l:
            rows.append((key, found, "за уровень", ours_l, theirs_l))
    return doc, rows


def main():
    scan_libraries()
    doc, rows = scan_traits_yaml()
    derived = {k for k, v in doc["traits"].items() if v.get("derived_from")}

    out = []
    w = out.append
    w("# Отчёт: наши имена против именослова Ментора\n")
    w("Собран `скрипты/audit_gmentor_slovar.py` по `данные/gmentor_slovar.yaml`.")
    w("Словарь вынут из двух штатных библиотек сайта, а не составлен нами.\n")

    w(f"## Черты, которых Ментор не знает — {len(unknown_traits)}\n")
    w("Такая черта встанет на листе отдельной строкой рядом с одноимённой")
    w("штатной. После решения 0065 разночтений здесь не осталось: всё, что")
    w("ниже, — либо наши хоумрулы, либо книжные черты, которых у Ментора")
    w("нет. Новое имя в этом списке значит новое разночтение.\n")
    for name, n in sorted(unknown_traits.items(), key=lambda x: -x[1]):
        near = suggest(name, TRAIT_LIB)
        hint = f" — похоже на `{near}`" if near else ""
        w(f"- `{name}` — вхождений {n}{hint}")

    w(f"\n## Очки разошлись — {len(point_gaps)}\n")
    for (name, kind, ours, theirs), n in sorted(point_gaps.items()):
        w(f"- `{name}`, {kind}: у нас {ours}, у Ментора {theirs} (вхождений {n})")

    w(f"\n## Русская подпись разошлась — {len(ru_gaps)}\n")
    for (name, ours, theirs), n in sorted(ru_gaps.items()):
        w(f"- `{name}`: у нас «{ours}», у Ментора «{theirs}»")

    w(f"\n## Умения, которых Ментор не знает — {len(unknown_skills)}\n")
    w("По `<default><name>` лист ищет, чем бросать. Не нашёл — атака")
    w("останется без броска.\n")
    for name, n in sorted(unknown_skills.items()):
        w(f"- `{name}` — вхождений {n}")

    w(f"\n## `данные/traits.yaml` против словаря — {len(rows)}\n")
    w("Пометка «обратный счёт» значит, что цена у нас не взята из книги,")
    w("а восстановлена из печатного итога чужого статблока (`derived_from`).\n")
    for key, name, kind, ours, theirs in sorted(rows):
        mark = " — обратный счёт" if key in derived else ""
        if kind in ("цена", "за уровень"):  # noqa: E501
            w(f"- `{name}` ({key}), {kind}: у нас {ours}, у Ментора {theirs}{mark}")
        else:
            w(f"- `{name}` ({key}): {kind}{mark}")

    text = "\n".join(out) + "\n"
    if args.write:
        OUT.write_text(text, encoding="utf-8")
        print(f"-> {OUT.relative_to(ROOT)}")
    else:
        sys.stdout.write(text)
    print(f"\nитого: имён без пары {len(unknown_traits)}, "
          f"очков врозь {len(point_gaps)}, подписей врозь {len(ru_gaps)}, "
          f"умений без пары {len(unknown_skills)}, "
          f"строк по traits.yaml {len(rows)}")


if __name__ == "__main__":
    main()

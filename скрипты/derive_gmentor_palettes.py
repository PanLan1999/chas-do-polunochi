#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Сливает палитры модификаторов из трёх источников в один файл.

    python скрипты/derive_gmentor_palettes.py
    python скрипты/derive_gmentor_palettes.py --stdout

## Зачем

Живая библиотека Ментора кладёт в черту ВЕСЬ набор её улучшений
и ограничений — выключенными, — и игрок включает нужное щелчком.
У Damage Resistance так лежит два десятка модификаторов. Мы клали только
применённые: считалось верно, но переключить в интерфейсе было нечего.

## Три источника, и ни один не покрывает всё

| Источник | Что даёт | Чего не даёт |
|---|---|---|
| штатная библиотека Ментора | 653 черты, русские подписи, ссылки | у половины черт набор пуст: общие ограничения вынесены в 79 отдельных палитр |
| общинная библиотека кибернетики (69 имплантов) | густые наборы там, где важно хрому | только черты этих 69 статблоков |
| `данные/gmentor_palettes_book.yaml` | выемка из книги руками, сверенная глазами | английские подписи, узкий список |

Поэтому сливаем, а не выбираем. Проверка это подтвердила: из 76 наших
палитр штатная библиотека богаче в 13 случаях и беднее в 34.

## Как решается, что два модификатора — один и тот же

Внутри одной черты — по **цене и числу уровней**. Подписи у источников
на разных языках («Смягчение» против «Mitigator, −70%»), сводить их
по тексту нельзя. Совпадение занимается жадно: два ограничения по −50%
у одной черты займут две разные строки, а не схлопнутся в одну.
Побеждает подпись Ментора: она русская и в интерфейсе узнаётся.

Имя черты приводится к менторовскому по `данные/gmentor_slovar.yaml`.
Наши хоумрульные имена остаются как есть — им пары нет и не должно быть.

## Что на выходе

`данные/gmentor_palettes.yaml`:

    palettes  черта -> список модификаторов (имя, тип цены, цена,
              примечание, affects, ссылка, уровни)
    common    семьи общих ограничений: Доступность, Смягчение, Стоит
              усталости и прочее — то, что вешается на любую черту.
              75 приходят от Ментора; три семьи Обслуживания
              разворачиваются из книжных таблиц B143. Рендер собирает
              из них радиогруппы у той черты, где ограничение применено
              (решение 0068).

              У модификатора внутри семьи стоит `group` — «radiogroup:1»
              или «checkgroup:11»: из радиогруппы включается ровно одна
              ступень, из чекгруппы можно несколько.

Файл читает `скрипты/render_gmentor_lib.py`. Руками не правят: правятся
источники и пересобирается.
"""
import re
import sys
import html
import argparse
from pathlib import Path

try:
    import yaml
except ImportError:
    sys.exit("нужен pyyaml:  pip install pyyaml")

ROOT = Path(__file__).resolve().parent.parent
OBR = ROOT / "справка" / "gmentor" / "obrazcy"
SRC_MENTOR = OBR / "mentor-preimushchestva.xml"
SRC_COMMUNITY = OBR / "biblioteka-cybernetics-69.xml"
SRC_BOOK = ROOT / "данные" / "gmentor_palettes_book.yaml"
SLOVAR = ROOT / "данные" / "gmentor_slovar.yaml"
OUT = ROOT / "данные" / "gmentor_palettes.yaml"

ap = argparse.ArgumentParser(add_help=True)
ap.add_argument("--stdout", action="store_true", help="печатать, а не писать файл")
args = ap.parse_args()


def clean(x):
    # Сущности разворачиваем сразу: в словаре живёт настоящий текст,
    # а экранирует его выгрузка. Иначе «Acute Taste &amp; Smell»
    # проходит экранирование дважды и выходит «&amp;amp;».
    return html.unescape(re.sub(r"\s+", " ", x or "").strip())


def tag(block, name):
    got = re.search(r"<%s>(.*?)</%s>" % (name, name), block, re.S)
    return clean(got.group(1)) if got else ""


# ---------------------------------------------------------------- имена

def load_canon():
    """Имя черты -> менторовское имя. Точное, по корню, без скобок."""
    if not SLOVAR.exists():
        return {}, {}
    doc = yaml.safe_load(SLOVAR.read_text(encoding="utf-8"))
    exact, stems = {}, {}
    for en, item in (doc.get("traits") or {}).items():
        exact[en] = en
        stems.setdefault(item.get("stem", en), en)
    return exact, stems


EXACT, STEMS = load_canon()


def canon(name):
    if name in EXACT:
        return name
    bare = clean(re.sub(r"\s*\(.*\)\s*$", "", name))
    for key in (name, bare):
        if key in STEMS:
            return STEMS[key]
        if key in EXACT:
            return key
    return name


# ------------------------------------------------------------ источники

def read_modifiers(block):
    mods = []
    for head, raw in re.findall(r"<modifier\b([^>]*)>(.*?)</modifier>", block, re.S):
        cost = re.search(r'<cost type="(\w+)">(-?\d+)</cost>', raw)
        name = re.search(r"<name>(.*?)</name>", raw, re.S)
        if not cost or not name:
            continue
        item = {"name": clean(name.group(1)),
                "cost_type": cost.group(1),
                "cost": int(cost.group(2))}
        # Группа переключателей. radiogroup — из семьи включается ровно
        # одна ступень (Доступность, Смягчение, Стоит усталости),
        # checkgroup — можно отметить несколько. Номер запоминаем
        # менторовский; рендер перенумерует внутри своей черты, потому
        # что в одной черте групп бывает несколько и они не должны
        # слипнуться.
        for kind in ("radiogroup", "checkgroup"):
            got = re.search(r'%s="(\d+)"' % kind, head)
            if got:
                item["group"] = f"{kind}:{got.group(1)}"
                break
        for key in ("notes", "affects", "reference", "levels"):
            got = re.search(r"<%s>(.*?)</%s>" % (key, key), raw, re.S)
            if got and clean(got.group(1)):
                item[key] = clean(got.group(1))
        mods.append(item)
    return mods


def from_xml(path, only_palettes=False):
    """Черта -> её набор. `only_palettes` берёт записи modifier="yes",
    то есть отдельные палитры Ментора, а не черты."""
    out = {}
    if not path.exists():
        return out
    text = path.read_text(encoding="utf-8", errors="replace")
    for m in re.finditer(r'<advantage\b([^>]*)>(.*?)</advantage>', text, re.S):
        attrs, raw = m.group(1), m.group(2)
        is_palette = 'modifier="yes"' in attrs
        if is_palette != only_palettes:
            continue
        head = re.split(r"<modifier\b", raw, 1)[0]
        name = tag(head, "name")
        if not name:
            continue
        mods = read_modifiers(raw)
        if not mods:
            continue
        key = name if only_palettes else canon(name)
        # одна и та же черта встречается у разных имплантов с разной
        # полнотой набора — берём самый полный
        if len(mods) > len(out.get(key, [])):
            out[key] = mods
    return out


def from_yaml(path):
    if not path.exists():
        return {}
    doc = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    return {canon(k): v for k, v in (doc.get("palettes") or {}).items() if v}


def maintenance_families(path):
    """Две книжные таблицы B143 -> радиогруппы по числу людей.

    Цена ступени = очки за число людей x множитель частоты. Множители
    в источнике записаны дробью (1/2, 1/5), чтобы не округлять: взяты
    только те частоты, где вся лесенка выходит целой.
    """
    if not path.exists():
        return {}
    doc = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    table = doc.get("maintenance") or {}
    people = table.get("people") or []
    if not people:
        return {}
    out = {}
    for freq, (num, den) in (table.get("frequency") or {}).items():
        rungs = []
        for rung in people:
            value = rung["points"] * num
            if value % den:
                sys.exit(f"Обслуживание, {freq}: {rung['label']} даёт дробь "
                         f"{value}/{den} — округление таблицы B143 надо "
                         f"сначала записать решением")
            rungs.append({"name": "Требует обслуживания",
                          "notes": f"{rung['label']}, {freq}",
                          "cost_type": "percentage",
                          "cost": value // den,
                          "affects": "total",
                          "reference": table.get("reference", "B143"),
                          "group": "radiogroup:1"})
        out[f"Maintenance ({freq})"] = rungs
    return out


# ---------------------------------------------------------------- слияние

def same(a, b):
    return (a.get("cost_type") == b.get("cost_type")
            and a.get("cost") == b.get("cost")
            and str(a.get("levels") or "") == str(b.get("levels") or ""))


def merge(base, extra):
    """Дописывает в base то, чему пары по цене и уровням не нашлось."""
    taken = set()
    added = 0
    for item in extra:
        hit = None
        for i, have in enumerate(base):
            if i in taken:
                continue
            if same(have, item):
                hit = i
                break
        if hit is None:
            base.append(dict(item))
            added += 1
        else:
            taken.add(hit)
    return added


def main():
    if not SRC_MENTOR.exists():
        sys.exit(f"нет источника {SRC_MENTOR} — скачай библиотеку Ментора рядом")

    mentor = from_xml(SRC_MENTOR)
    community = from_xml(SRC_COMMUNITY)
    book = from_yaml(SRC_BOOK)
    common = from_xml(SRC_MENTOR, only_palettes=True)
    # Обслуживания у Ментора отдельной палитрой нет — разворачиваем
    # из книжных таблиц B143 (решение 0068).
    common.update(maintenance_families(SRC_BOOK))

    palettes, added = {}, {"community": 0, "book": 0}
    for trait, mods in mentor.items():
        palettes[trait] = [dict(m) for m in mods]
    for label, table in (("community", community), ("book", book)):
        for trait, mods in table.items():
            if trait not in palettes:
                palettes[trait] = [dict(m) for m in mods]
                added[label] += len(mods)
            else:
                added[label] += merge(palettes[trait], mods)

    palettes = {k: v for k, v in sorted(palettes.items()) if v}
    doc = {
        "meta": {
            "sources": [
                "справка/gmentor/obrazcy/mentor-preimushchestva.xml"
                "  — штатная библиотека черт Ментора",
                "справка/gmentor/obrazcy/biblioteka-cybernetics-69.xml"
                "  — общинная библиотека кибернетики",
                "данные/gmentor_palettes_book.yaml"
                "  — выемка из книги руками",
            ],
            "note": (
                "Палитры модификаторов, СЛИТЫЕ из трёх источников.\n"
                "У каждой черты лежит весь набор её книжных улучшений\n"
                "и ограничений, выключенными; включается нужное.\n\n"
                "СГЕНЕРИРОВАНО скриптом скрипты/derive_gmentor_palettes.py.\n"
                "Руками не править — правятся источники и пересобирается.\n\n"
                "Имена черт приведены к менторовским по gmentor_slovar.yaml.\n"
                "Раздел common — семьи общих ограничений: Доступность,\n"
                "Смягчение, Обслуживание и прочее. Рендер разворачивает\n"
                "их в радиогруппы у той черты, где ограничение применено,\n"
                "по полю `family` модификатора в traits.yaml (решение 0068).\n"),
            "traits": len(palettes),
            "modifiers": sum(len(v) for v in palettes.values()),
            "from_mentor": sum(len(v) for v in mentor.values()),
            "added_by_community": added["community"],
            "added_by_book": added["book"],
            "common": len(common),
        },
        "palettes": palettes,
        "common": {k: common[k] for k in sorted(common)},
    }
    text = yaml.dump(doc, allow_unicode=True, sort_keys=False, width=100)
    if args.stdout:
        sys.stdout.write(text)
        return
    OUT.write_text(text, encoding="utf-8")
    m = doc["meta"]
    print(f"черт с палитрой: {m['traits']}, модификаторов: {m['modifiers']} "
          f"(Ментор {m['from_mentor']}, община +{m['added_by_community']}, "
          f"книга +{m['added_by_book']}), отдельных палитр: {m['common']} "
          f"-> {OUT.relative_to(ROOT)}")


if __name__ == "__main__":
    main()

#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Сборка данные/weapons.yaml из прототипов и книжных таблиц.

Каталог пороховых стволов «Часа до Полуночи» — это книжные записи,
поднятые до ETC. Так его собрал соавтор (разбор — `аудит/otchet-gipoteza-etc.md`),
и так он собирается теперь машинно.

    книжная строка (High-Tech / Ultra-Tech Weapon Tables)
      + ETC: урон и дальность x1.5, цена x2   (Ultra-Tech стр. 139)
      + объявленное отклонение в кубиках       (поле tweak)
      + имя и класс из данные/weapon_prototypes.yaml
      = статблок каталога

Форма — вес, ёмкость, ST, Bulk, Rcl, Acc, RoF — берётся из книги как есть
и не пересчитывается вовсе. Именно так и делал соавтор: 41 совпадение
из 46 буква в букву.

## Почему множитель урона применяется не ко всем

Ultra-Tech стр. 139 пишет буквально: «1.5 times the **piercing** damage
and range». У фугасной боевой части и у подводного гарпуна пробивающего
урона нет — им ETC даёт дальность и цену, но не урон. Список типов,
к которым множитель применяется, объявлен в meta.etc.damage_applies_to.

## Почему прототип вписывается в статблок

Валидатор должен уметь проверить арифметику ETC на машине, где нет
папки `books/` (в git она не коммитится). Поэтому книжные числа
прототипа попадают в `данные/weapons.yaml` вместе с результатом:
сверка идёт по ним, а не по PDF.

## Что этот скрипт НЕ трогает

Гаусс, рельсотроны и гирганы. Они у соавтора — дословные копии
Ultra-Tech, ETC к электромагнитному метанию неприменим по устройству
(книга: «They do not require chemical propellant»), и переписывать их
нечем и незачем. Их записи переносятся из прежнего weapons.yaml как есть.

    python скрипты/derive_weapons.py           # пересобрать
    python скрипты/derive_weapons.py --dry     # показать, ничего не писать
"""
import re
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "скрипты"))
if sys.stdout.encoding and sys.stdout.encoding.lower() != "utf-8":
    sys.stdout.reconfigure(encoding="utf-8")

import book_guns  # noqa: E402

PROTO = ROOT / "данные" / "weapon_prototypes.yaml"
OUT = ROOT / "данные" / "weapons.yaml"

BOOK_TITLE = {"GURPS 4E High-Tech Weapon Tables.pdf": "High-Tech Weapon Tables",
              "GURPS 4E Ultra-Tech Weapon Tables.pdf": "Ultra-Tech Weapon Tables"}

# Диаметр канала ствола по номеру калибра охотничьего ружья, мм.
GAUGE_MM = {"8": 20.8, "10": 19.7, "11": 19.1, "12": 18.5, "16": 16.8, "20": 15.6}

DMG_RE = re.compile(
    r"^(?P<dice>\d+)d\s*(?:[xх×]\s*(?P<mult>\d+))?\s*(?P<mod>[+-]\s*\d+)?"
    r"\s*(?:\((?P<div>[\d.]+)\))?\s*(?P<type>.*)$")


# ---------------------------------------------------------------- разбор

def parse_dmg(text):
    m = DMG_RE.match((text or "").strip())
    if not m:
        return None
    return {"dice": int(m.group("dice")),
            "mod": int((m.group("mod") or "0").replace(" ", "")),
            "mult": int(m.group("mult") or 1),
            "div": m.group("div"),
            "type": (m.group("type") or "").strip()}


def build_dmg(dice, mod, mult, div, dtype):
    out = f"{dice}d" + (f"{mod:+d}" if mod else "")
    if mult and mult != 1:
        out += f" x{mult}"
    if div:
        out += f" ({div})"
    return f"{out} {dtype}".strip()


def scale_dmg(text, factor, tweak=0):
    """Урон, помноженный на factor и приведённый обратно к записи NdM.

    Множитель (x2, x3) и делитель брони сохраняются: они описывают снаряд,
    а не заряд. tweak двигает результат на целые кубики — это объявленное
    отклонение соавтора, а не округление."""
    d = parse_dmg(text)
    if d is None:
        return text
    target = (d["dice"] * 3.5 + d["mod"]) * factor
    best = None
    for dice in range(1, 80):
        for mod in range(-2, 5):
            val = dice * 3.5 + mod
            if val <= 0:
                continue
            key = (round(abs(val - target), 4), abs(mod), dice)
            if best is None or key < best[0]:
                best = (key, dice, mod)
    _, dice, mod = best
    dice = max(1, dice + tweak)
    return build_dmg(dice, mod, d["mult"], d["div"], d["type"])


def round_range(v):
    """Округление дальности: до 5 ниже 100, до 10 ниже 1000, до 50 выше.

    Правило принято решением 0040 и здесь воспроизводится, а не выдумывается
    заново."""
    if v is None:
        return None
    if v < 100:
        return int(round(v / 5.0) * 5)
    if v < 1000:
        return int(round(v / 10.0) * 10)
    return int(round(v / 50.0) * 50)


def caliber_mm(cart):
    """Калибр в миллиметрах из книжного обозначения патрона."""
    if not cart:
        return None
    s = cart.strip()
    m = re.match(r"^(\d+(?:\.\d+)?)\s*(?:mm|x)", s)
    if m:
        v = round(float(m.group(1)), 2)
        return int(v) if v == int(v) else v
    m = re.match(r"^(\d+)G", s)
    if m:
        return GAUGE_MM.get(m.group(1))
    m = re.match(r"^\.(\d{2,3})", s)
    if m:
        digits = m.group(1)
        inches = float("0." + digits)
        v = round(inches * 25.4, 2)
        return int(v) if v == int(v) else v
    m = re.match(r"^(\d+)-bore", s)
    if m:
        return GAUGE_MM.get(m.group(1))
    return None


# ---------------------------------------------------------------- сборка

def resolve(book_rows, pname, cart=None):
    hits = [b for b in book_rows if b["name"] == pname]
    if not hits:
        hits = [b for b in book_rows if b["name"].startswith(pname)]
    if cart:
        hits = [b for b in hits if b["cartridge"] == cart] or hits
    if len(hits) != 1:
        raise SystemExit(f"прототип '{pname}' даёт {len(hits)} совпадений — уточни cartridge")
    return hits[0]


def whole(v):
    """Целое там, где оно целое: 540.0 в файле данных читается как опечатка."""
    if v is None:
        return None
    return int(v) if float(v) == int(v) else round(float(v), 3)


def book_lc(row, meta):
    """LC каталога: книжное значение, смягчённое на ступень.

    Правовой режим кампании мягче книжного — «законы о самообороне
    и персональном оружии либерализованы». Смягчение упирается в LC3:
    свободной продажи (LC4) огнестрел в 2121 году всё же не получает.
    Станкового и автопушку не смягчает вовсе — их запрет держится
    не законами о самообороне."""
    lc = row["lc"] if row["lc"] is not None else 2
    if row["section"] in ("MACHINE GUN", "CANNON"):
        return lc
    return min(3, lc + meta.get("lc_shift", 0))


def fmt_st(row):
    """ST так, как его печатает книга: «10», «9†», «11B†», «20M».

    Пометки B (сошки), M (станок) и † (двуручный) несут разный смысл
    и в каталоге сохраняются как есть. Разобранный `grip` для этого
    не годится: он сводит B и † в один хват и теряет различие."""
    txt = (row.get("st_text") or "").strip()
    if txt:
        return txt
    st = row["st"]
    return f"{st:g}" if st is not None else None


def make(spec, row, meta, keep):
    etc = meta["etc"]
    cls = spec["class"]
    pierce = row["dmg_type"] in etc["damage_applies_to"]

    if cls == "shotgun":
        # Решение 0009: кампания стреляет книжным снарядом 18.5mmPC,
        # а не картечью. Корпус — с сайта, патрон — из Ultra-Tech.
        sr = meta["shotgun_round"]
        light = (row["wt"] or 0) < 5
        base_dmg = sr["dmg_pistol"] if light else sr["dmg"]
        dmg = scale_dmg(base_dmg, etc["damage_multiplier"], spec.get("tweak", 0))
        rng = [round_range(x * etc["range_multiplier"]) for x in sr["range"]]
        rcl = sr["rcl_pistol"] if light else sr["rcl"]
        cartridge = "18.5mmPC"
    else:
        factor = etc["damage_multiplier"] if pierce else 1.0
        dmg = scale_dmg(row["dmg_text"], factor, spec.get("tweak", 0))
        rng = [round_range((row["half"] or 0) * etc["range_multiplier"]),
               round_range((row["max"] or 0) * etc["range_multiplier"])]
        rcl = row["rcl"]
        cartridge = row["cartridge"] or None

    acc = str(row["acc"] if row["acc"] is not None else 0)
    if row["acc_scope"]:
        acc += f"+{row['acc_scope']}"
    rof = str(row["rof"] or 1) + ("!" if row["rof_burst"] else "")
    shots = f"{row['shots']:g}" if row["shots"] else "1"
    if row["chamber"]:
        shots += f"+{row['chamber']}"
    if row["shots"] and cls != "shotgun":
        shots += "(3)"

    out = {
        "id": spec["id"],
        "name": spec["name"],
        "family": "powder",
        "class": cls,
        "tl": spec.get("tl", meta["campaign_tl"]),
        "cartridge": cartridge,
        "caliber_mm": caliber_mm(cartridge),
        "dmg": dmg,
        "acc": acc,
        "range": rng,
        "weight": [whole(row["wt"]), whole(row["awt"])],
        "rof": rof,
        "shots": shots,
        "st": fmt_st(row),
        "bulk": str(row["bulk"]) if row["bulk"] is not None else None,
        "rcl": str(rcl) if rcl is not None else None,
        "cost": int(round((row["cost"] or 0) * etc["cost_multiplier"])),
        "lc": book_lc(row, meta),
        "prototype": {
            "book": BOOK_TITLE.get(row.get("book"), row.get("book")),
            "name": row["name"],
            "cartridge": row["cartridge"] or None,
            "tl": row["tl"],
            "dmg": row["dmg_text"],
            "range": [whole(row["half"]), whole(row["max"])],
            "cost": whole(row["cost"]),
            # Отдача книжная и ETC её не двигает: Ultra-Tech стр. 139 —
            # «increasing the projectile velocity without a significant
            # increase in recoil». Держим её рядом, чтобы проверка могла
            # сказать «разошлось с прототипом», а не гадать по модели.
            "rcl": whole(row["rcl"]),
            "etc": True,
        },
    }
    if spec.get("tweak"):
        out["prototype"]["tweak"] = spec["tweak"]
    if not pierce:
        out["prototype"]["damage_unscaled"] = True
    if spec.get("smart"):
        out["smart"] = True
    for f in ("note", "role", "ammo_options"):
        if spec.get(f) is not None:
            out[f] = spec[f]
        elif keep.get(f) is not None:
            out[f] = keep[f]
    return out


HEADER = """\
# Статблоки оружия — единственный источник истины по цифрам.
#
# СОБИРАЕТСЯ СКРИПТОМ `скрипты/derive_weapons.py` из `данные/weapon_prototypes.yaml`.
# Руками пороховую часть не править: правь прототип и пересобирай.
#
# Пороховой ствол здесь — это книжная запись, поднятая до ETC:
# урон и дальность в полтора раза, цена вдвое (Ultra-Tech стр. 139).
# Книжные числа прототипа лежат рядом, в блоке `prototype`, чтобы
# арифметику можно было проверить, не открывая PDF.
#
# Гаусс, рельсотроны и гирганы собраны иначе и скриптом не трогаются:
# у соавтора это дословные копии Ultra-Tech, а ETC к электромагнитному
# метанию неприменим — там нет химического заряда, который он разгоняет.
#
# Разбор того, как каталог собран, — `аудит/otchet-gipoteza-etc.md`.
"""


# Кривая урона ускорителя: урон = a * калибр^b * вес^c (R^2 0.97 на девяти
# книжных точках). Здесь она нужна не чтобы СЧИТАТЬ урон нового ствола —
# урон берётся у книжного шасси целиком, — а чтобы проверить, что
# перекроенный корпус ещё держится книжного соотношения. Тот же допуск,
# которым мерит валидатор.
_CURVE = (yaml.safe_load((ROOT / "данные" / "curve_guns.yaml").read_text(
    encoding="utf-8")) or {}).get("curves", {}).get("gauss", {})


def curve_ok(caliber, weight, avg):
    """Держится ли урон шасси при новом весе внутри книжного допуска."""
    if not (_CURVE and caliber and weight and avg):
        return True, 1.0, 0.0
    pred = _CURVE["a"] * caliber ** _CURVE["b"] * weight ** _CURVE["c"]
    ratio = avg / pred
    tol = _CURVE["tolerance"]
    return (1 / tol) <= ratio <= tol, ratio, pred


def make_gauss(spec, row, meta):
    """Новый электромагнитный ствол: книжное шасси плюс своя форма.

    ETC здесь неприменим — разгонять нечего, химического заряда нет
    (Ultra-Tech стр. 141). Поэтому урон, дальность, делитель брони, класс
    поражения и отдача берутся у шасси КАК ЕСТЬ и не пересчитываются.
    Своим у ствола остаётся корпус: вес, ёмкость, темп, прицел, Bulk, ST,
    цена — то, чем и различаются книжные гауссовки между собой."""
    wt = spec["weight"]
    cal = caliber_mm(row["cartridge"])
    # Кривой проверяется не всё. Игольники (3 мм и мельче) стоят на полосе:
    # три книжных образца — не выборка для регрессии. Гаусс-дробовик тоже
    # мимо: 18,5 мм кидает не подкалиберный дротик, а картечину, и книжные
    # 8d pi++ без делителя из этой кривой не выводятся. Валидатор оба
    # случая пропускает так же (CLASS_MAP: gauss/shotgun -> None).
    if cal and cal > 3.0 and spec["class"] != "shotgun":
        ok, ratio, pred = curve_ok(cal, wt, (parse_dmg(row["dmg_text"]) or {}).get("dice", 0) * 3.5
                                   + (parse_dmg(row["dmg_text"]) or {}).get("mod", 0)
                                   if (parse_dmg(row["dmg_text"]) or {}).get("mult", 1) == 1
                                   else ((parse_dmg(row["dmg_text"])["dice"] * 3.5
                                          + parse_dmg(row["dmg_text"])["mod"])
                                         * parse_dmg(row["dmg_text"])["mult"]))
        if not ok:
            raise SystemExit(
                f"{spec['id']}: вес {wt} при шасси «{row['name']}» ({row['wt']}) "
                f"уводит урон за книжный допуск — кривая ускорителя даёт {pred:.1f} "
                f"против {row['dmg_text']} ({ratio:.2f}x). Возьми вес ближе к шасси "
                f"или другое шасси.")
    shots = spec.get("shots", row["shots"])
    awt = round(row["awt"] * shots / row["shots"], 2) if row["awt"] and row["shots"] else row["awt"]
    out = {
        "id": spec["id"],
        "name": spec["name"],
        "family": "gauss",
        "class": spec["class"],
        "tl": spec.get("tl", row["tl"]),
        "cartridge": row["cartridge"] or None,
        "caliber_mm": caliber_mm(row["cartridge"]),
        "dmg": row["dmg_text"],
        "acc": str(spec.get("acc", row["acc"])),
        "range": [whole(row["half"]), whole(row["max"])],
        "weight": [wt, awt],
        "rof": str(spec.get("rof", row["rof"])),
        "shots": f"{shots:g}({spec.get('reload', 3)})",
        "st": spec.get("st", row["st_text"]),
        "bulk": str(spec.get("bulk", row["bulk"])),
        "rcl": str(row["rcl"]),
        "cost": spec.get("cost", whole(row["cost"])),
        "lc": spec.get("lc", book_lc(row, meta)),
        "chassis": {
            "book": BOOK_TITLE.get(row.get("book"), row.get("book")),
            "name": row["name"],
            "cartridge": row["cartridge"] or None,
            "dmg": row["dmg_text"],
            "range": [whole(row["half"]), whole(row["max"])],
            "weight": whole(row["wt"]),
            "etc": False,
        },
    }
    if spec.get("note"):
        out["note"] = spec["note"]
    return out


def main():
    dry = "--dry" in sys.argv
    meta = yaml.safe_load(PROTO.read_text(encoding="utf-8"))
    specs = meta["weapons"]
    rows = book_guns.load(sections=None)
    if not rows:
        raise SystemExit("книжные таблицы не прочитаны — нужна папка books/")

    old = yaml.safe_load(OUT.read_text(encoding="utf-8")) if OUT.exists() else {"weapons": []}
    keep = {w["id"]: w for w in old.get("weapons", [])}
    # Переносим ТОЛЬКО то, что скрипт не собирает сам: гаусс и гирган
    # соавтора. У собранных нами гауссовок есть блок chassis — их надо
    # выбросить, иначе каждый прогон подкладывал бы к ним ещё по копии.
    other = [w for w in old.get("weapons", [])
             if w.get("family") in ("gauss", "gyroc") and not w.get("chassis")]

    # Гаусс и гирган не собираются, а переносятся. Поверх ложатся правки
    # соавтора, которые прежняя нормализация срезала обратно к книге.
    over = meta.get("gauss_overrides") or {}
    patched = 0
    for w in other:
        fix = over.get(w["id"])
        if not fix:
            continue
        w.update(fix)
        patched += 1
    unknown = set(over) - {w["id"] for w in other}
    if unknown:
        raise SystemExit(f"gauss_overrides ссылается на неизвестные id: {sorted(unknown)}")

    built = []
    for spec in specs:
        row = resolve(rows, spec["prototype"], spec.get("cartridge"))
        built.append(make(spec, row, meta["meta"], keep.get(spec["id"], {})))

    em = [b for b in rows if b.get("family") == "em"]
    gauss_new = []
    for spec in meta.get("gauss_weapons") or []:
        row = resolve(em, spec["chassis"], spec.get("cartridge"))
        gauss_new.append(make_gauss(spec, row, meta["meta"]))

    doc = {"meta": {k: v for k, v in meta["meta"].items()},
           "weapons": built + other + gauss_new}
    text = HEADER + "\n" + yaml.safe_dump(doc, allow_unicode=True, sort_keys=False,
                                          default_flow_style=False, width=100)
    if dry:
        print(text[:4000])
    else:
        OUT.write_text(text, encoding="utf-8")
    print(f"пороховых собрано: {len(built)}   гаусса собрано: {len(gauss_new)}   "
          f"перенесено: {len(other)} (правок соавтора возвращено: {patched})   "
          f"всего: {len(built) + len(other) + len(gauss_new)}")


if __name__ == "__main__":
    main()

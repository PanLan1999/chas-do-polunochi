#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Проверка каталога брони из данные/armor.yaml.

    python скрипты/validate_armor.py
    python скрипты/validate_armor.py --file /tmp/порченая.yaml

Файл сгенерирован скриптом, поэтому главная проверка здесь другая, чем
у оружия: не «похоже ли на книжную кривую», а **та ли это книга**. Каталог
сверяется со свежим разбором Ultra-Tech построчно. Сгенерированный файл
опаснее рукописного именно этим: он выглядит доверенным, и правка руками
в нём не видна никому, пока не сверишь с источником.

Что проверяется:

    S0  каталог расходится с книгой (при наличии books/)
    S0  повторяющийся id; место попадания вне словаря; dr_reduced > dr
    S0  таблица без объяснения раздельного DR в блоке split_dr
    S1  DR не растёт с ТУ внутри одного изделия
    S1  пониженный DR указан там, где книга раздельного DR не даёт
    S1  жёсткая броня помечена гибкой
    S2  довеска (пластины, визор) не имеет базовой записи своего ТУ

Проверка «пробивает ли эту броню хоть один ствол сеттинга» здесь
намеренно НЕ живёт: это анализ баланса, его место в аудит/, а не
в валидаторе. Валидатор отвечает только за то, верны ли числа.
"""
import sys, re, argparse
from pathlib import Path

try:
    import yaml
except ImportError:
    sys.exit("нужен pyyaml:  pip install pyyaml")

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "скрипты"))

ap = argparse.ArgumentParser()
# как и у оружия: нужен, чтобы натравить проверку на подпорченную копию
ap.add_argument("--file", default="", help="другой файл каталога")
args = ap.parse_args()

SRC = Path(args.file) if args.file else ROOT / "данные" / "armor.yaml"
DATA = yaml.safe_load(SRC.read_text(encoding="utf-8")) or {}
A = DATA.get("armor") or []
SPLIT = DATA.get("split_dr") or {}

LOC = {"all", "body", "limbs", "torso", "groin", "arms", "legs", "feet",
       "hands", "head", "skull", "face", "eyes", "neck", "vitals"}

# Материал отделяется от изделия, чтобы лесенка по ТУ считалась внутри
# одного изделия: рефлексный жилет ТУ9 -> нановолоконный ТУ10 -> монокризовый
# ТУ11. Длинные названия идут первыми: «Ablative Nanoplas» раньше «Ablative».
MATERIALS = ("Ablative Nanoplas", "Retro-Reflective", "Energy Cloth",
             "Nanoweave", "Monocrys", "Bioplas", "Reflex", "Reflec",
             "Ablative", "Energy")

problems = []


def bad(sev, aid, msg):
    problems.append((sev, aid, msg))


def style_of(name):
    for m in MATERIALS:
        if name.startswith(m + " "):
            return name[len(m) + 1:]
    return name


# ---------- целостность записей ----------
seen = {}
for a in A:
    aid = a.get("id") or "<без id>"
    seen.setdefault(aid, []).append(a.get("name"))
    for f in ("name", "name_en", "table", "tl", "location", "dr", "cost",
              "weight", "lc", "page"):
        if a.get(f) is None:
            bad("S0", aid, f"нет обязательного поля {f}")
    loc = a.get("location") or []
    unknown = [x for x in loc if x not in LOC]
    if unknown:
        bad("S0", aid, f"место попадания вне словаря: {unknown}")
    dr, red = a.get("dr"), a.get("dr_reduced")
    if isinstance(dr, int) and isinstance(red, int) and red > dr:
        bad("S0", aid, f"пониженный DR {red} больше полного {dr}")
    if isinstance(dr, int) and dr < 0:
        bad("S0", aid, f"отрицательный DR {dr}")
    for f in ("cost", "weight"):
        v = a.get(f)
        if isinstance(v, (int, float)) and v < 0:
            bad("S0", aid, f"отрицательное {f}: {v}")
    lc = a.get("lc")
    if lc is not None and not (isinstance(lc, int) and 0 <= lc <= 4):
        bad("S0", aid, f"LC вне 0..4: {lc}")
    tl = a.get("tl")
    if tl is not None and not (isinstance(tl, int) and 9 <= tl <= 12):
        bad("S0", aid, f"ТУ вне 9..12: {tl}")
    t = a.get("table")
    if t and t not in SPLIT:
        bad("S0", aid, f"таблица {t} не описана в split_dr — "
                       f"неизвестно, что означает вторая цифра DR")
    if red is not None and t in SPLIT:
        if SPLIT[t].get("reduced_dr_against") == "—":
            bad("S1", aid, f"указан пониженный DR {red}, а книга по таблице "
                           f"{t} раздельного DR не даёт")
    if t in ("rigid", "clamshell") and a.get("flexible"):
        bad("S1", aid, "жёсткая броня помечена гибкой")

for aid, names in seen.items():
    if len(names) > 1:
        bad("S0", aid, f"повторяющийся id, {len(names)} раза: {names}")

# ---------- лесенка DR по ТУ ----------
groups = {}
for a in A:
    if not isinstance(a.get("dr"), int) or not isinstance(a.get("tl"), int):
        continue
    key = (a.get("table"), style_of(a.get("name_en") or ""))
    groups.setdefault(key, {}).setdefault(a["tl"], []).append((a["id"], a["dr"]))

for (table, style), by_tl in sorted(groups.items()):
    tls = sorted(by_tl)
    if len(tls) < 2:
        continue
    for lo, hi in zip(tls, tls[1:]):
        lo_max = max(v for _, v in by_tl[lo])
        hi_max = max(v for _, v in by_tl[hi])
        if hi_max < lo_max:
            worst = min(by_tl[hi], key=lambda x: x[1])
            bad("S1", worst[0],
                f"{style}: DR падает с ростом ТУ — ТУ{lo} даёт {lo_max}, "
                f"ТУ{hi} даёт {hi_max}")

# ---------- довески ----------
for a in A:
    if not a.get("addon"):
        continue
    base = [b for b in A if b.get("table") == a.get("table")
            and b.get("tl") == a.get("tl") and not b.get("addon")]
    if not base:
        bad("S2", a.get("id"), "довеска без базовой записи того же ТУ")

# ---------- круговая сверка с книгой ----------
book_note = ""
try:
    from book_guns import load_armor
    rows = load_armor()
except SystemExit:
    rows = []
except ImportError:
    rows = []

if not rows:
    book_note = ("книга недоступна (нет books/ или pymupdf) — "
                 "круговая сверка с Ultra-Tech пропущена")
else:
    def key(name, tl, table, addon_to=None):
        return (table, tl, name, addon_to)

    book = {}
    for r in rows:
        book[key(r["name"], r["tl"], r["table"], r["addon_to"])] = r
    for a in A:
        k = key(a.get("name_en"), a.get("tl"), a.get("table"),
                a.get("addon_to_en"))
        r = book.get(k)
        if not r:
            bad("S0", a.get("id"),
                f"в книге нет записи «{a.get('name_en')}» ТУ{a.get('tl')} "
                f"в таблице {a.get('table')}")
            continue
        for field, mine, theirs in (
                ("DR", a.get("dr"), r["dr"]),
                ("пониженный DR", a.get("dr_reduced"), r["dr_reduced"]),
                ("цена", a.get("cost"), r["cost"]),
                ("вес", a.get("weight"), r["weight"]),
                ("LC", a.get("lc"), r["lc"]),
                ("место", tuple(a.get("location") or []), tuple(r["location"])),
                ("гибкость", bool(a.get("flexible")), r["flexible"])):
            if mine is None and theirs is None:
                continue
            same = (abs(mine - theirs) < 1e-6
                    if isinstance(mine, (int, float))
                    and isinstance(theirs, (int, float)) else mine == theirs)
            if not same:
                bad("S0", a.get("id"),
                    f"{field}: в каталоге {mine}, в книге {theirs} "
                    f"(Ultra-Tech стр. {r['page']})")
    lost = set(book) - {key(a.get("name_en"), a.get("tl"), a.get("table"),
                            a.get("addon_to_en")) for a in A}
    for k in sorted(lost, key=str):
        bad("S0", f"{k[0]}/ТУ{k[1]}", f"книжная запись «{k[2]}» потеряна "
                                      f"при переносе")

order = {"S0": 0, "S1": 1, "S2": 2, "S3": 3}
problems.sort(key=lambda p: (order.get(p[0], 9), str(p[1])))
for sev, aid, msg in problems:
    print(f"[{sev}] {aid}: {msg}")

counts = {}
for a in A:
    counts[a.get("table")] = counts.get(a.get("table"), 0) + 1
print(f"\nпроверено записей брони: {len(A)} в {len(counts)} таблицах")
if book_note:
    print(book_note)
print(f"замечаний: {len(problems)}  "
      f"(S0: {sum(1 for p in problems if p[0]=='S0')}, "
      f"S1: {sum(1 for p in problems if p[0]=='S1')}, "
      f"S2: {sum(1 for p in problems if p[0]=='S2')})")
sys.exit(1 if any(p[0] == "S0" for p in problems) else 0)

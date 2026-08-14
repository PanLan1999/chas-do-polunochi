#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Проверка книжной лесенки имплантов — данные/book_implants.yaml.

    python скрипты/validate_book_implants.py
    python скрипты/validate_book_implants.py --file /tmp/порченая.yaml

Файл сгенерирован из книги, поэтому проверка та же, что у брони: не
«похоже ли на правду», а **та ли это книга**. Плюс арифметика статблока:
сумма скобок обязана давать напечатанный итог.

    S0  расходится с книгой (при наличии books/)
    S0  повторяющийся id, отсутствующее обязательное поле, LC вне 0..4
    S1  сумма скобок не сходится с итогом и это не объявлено в book_errata
    S1  тип операции вне книжного набора simple/minor/major/radical
    S2  запись помечена needs_review, но причина не указана

Смысл строгости — тот же, что и у своего каталога: очки импланта не
тратятся при создании персонажа, а копятся в счётчике киберпсихоза
(решение 0001). Лесенка, по которой будут проверять свой хром, обязана
быть верна сама.
"""
import sys, argparse
from pathlib import Path

try:
    import yaml
except ImportError:
    sys.exit("нужен pyyaml:  pip install pyyaml")

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "скрипты"))

ap = argparse.ArgumentParser()
ap.add_argument("--file", default="", help="другой файл лесенки")
args = ap.parse_args()

SRC = Path(args.file) if args.file else ROOT / "данные" / "book_implants.yaml"
if not SRC.exists():
    print("нет данные/book_implants.yaml — собери: python скрипты/derive_book_implants.py")
    sys.exit(0)

DATA = yaml.safe_load(SRC.read_text(encoding="utf-8")) or {}
IMP = DATA.get("implants") or []
ERRATA = DATA.get("book_errata") or {}
RULES = DATA.get("rules") or {}
LEVELS = set((RULES.get("procedures") or {}).get("table", {}) or
             {"simple", "minor", "major", "radical"})

problems = []


def bad(sev, who, msg):
    problems.append((sev, who, msg))


# ---------- целостность ----------
seen = {}
for r in IMP:
    rid = r.get("id") or "<без id>"
    seen.setdefault(rid, []).append(r.get("name"))
    for f in ("name", "tl", "page", "stats_raw"):
        if r.get(f) is None:
            bad("S0", rid, f"нет обязательного поля {f}")
    tl = r.get("tl")
    if tl is not None and not (8 <= tl <= 12):
        bad("S0", rid, f"ТУ вне 8..12: {tl}")
    lc = r.get("lc")
    if lc is not None and not (isinstance(lc, int) and 0 <= lc <= 4):
        bad("S0", rid, f"LC вне 0..4: {lc}")
    cost = r.get("cost")
    if cost is not None and cost < 0:
        bad("S0", rid, f"отрицательная цена {cost}")
    for p in r.get("procedures") or []:
        if p.get("level") not in LEVELS:
            bad("S1", rid, f"тип операции «{p.get('level')}» вне книжного "
                           f"набора {sorted(LEVELS)}")
    if r.get("needs_review") and not r.get("review_reason"):
        bad("S2", rid, "помечен needs_review без указания причины")

for rid, names in seen.items():
    if len(names) > 1:
        bad("S0", rid, f"повторяющийся id, {len(names)} раза: {names}")

# ---------- арифметика статблока ----------
for r in IMP:
    parts = r.get("parts") or []
    pts = [p.get("points") for p in parts if p.get("points") is not None]
    if not pts or len(pts) != len(parts):
        continue                      # словесный статблок, считать нечего
    total = r.get("points")
    if total is None or not r.get("points_stated"):
        continue
    if sum(pts) != total:
        if r.get("name") in ERRATA:
            continue                  # расхождение книги, объявлено
        bad("S1", r.get("id"),
            f"сумма скобок {sum(pts)} не сходится с напечатанным итогом "
            f"{total} (Ultra-Tech стр. {r.get('page')}) и не объявлена "
            f"в book_errata")

# объявленная errata обязана существовать и обязана расходиться
for name in ERRATA:
    row = next((r for r in IMP if r.get("name") == name), None)
    if not row:
        bad("S1", name, "объявлен в book_errata, но такого импланта в лесенке нет")
        continue
    pts = [p.get("points") for p in (row.get("parts") or [])
           if p.get("points") is not None]
    if pts and row.get("points") is not None and sum(pts) == row["points"]:
        bad("S1", name, "объявлен в book_errata, но сумма скобок сходится — "
                        "запись устарела, её пора убрать")

# ---------- круговая сверка с книгой ----------
note = ""
try:
    from book_cyber import load_implants
    rows = load_implants()
except (SystemExit, ImportError):
    rows = []

if not rows:
    note = "книга недоступна (нет books/ или pymupdf) — круговая сверка пропущена"
else:
    book = {(r["name"], r["tl"], r["stats_raw"][:60]): r for r in rows}
    mine = {}
    for r in IMP:
        mine[(r.get("name"), r.get("tl"), (r.get("stats_raw") or "")[:60])] = r
    for k, r in mine.items():
        b = book.get(k)
        if not b:
            bad("S0", r.get("id"),
                f"в книге нет статблока «{k[0]}» ТУ{k[1]} с таким текстом")
            continue
        for field, a, c in (("очки", r.get("points"), b["points"]),
                            ("цена", r.get("cost"), b["cost"]),
                            ("LC", r.get("lc"), b["lc"]),
                            ("страница", r.get("page"), b["page"])):
            if a is None and c is None:
                continue
            if a != c:
                bad("S0", r.get("id"),
                    f"{field}: в лесенке {a}, в книге {c} "
                    f"(Ultra-Tech стр. {b['page']})")
    for k, b in book.items():
        if k not in mine:
            bad("S0", f"{k[0]}/ТУ{k[1]}", "книжный статблок потерян при переносе")

order = {"S0": 0, "S1": 1, "S2": 2}
problems.sort(key=lambda p: (order.get(p[0], 9), str(p[1])))
for sev, who, msg in problems:
    print(f"[{sev}] {who}: {msg}")

review = sum(1 for r in IMP if r.get("needs_review"))
print(f"\nпроверено книжных имплантов: {len(IMP)} "
      f"(из них помечено на чтение глазами: {review})")
print(f"объявлено расхождений книги: {len(ERRATA)}")
if note:
    print(note)
print(f"замечаний: {len(problems)}  "
      f"(S0: {sum(1 for p in problems if p[0]=='S0')}, "
      f"S1: {sum(1 for p in problems if p[0]=='S1')}, "
      f"S2: {sum(1 for p in problems if p[0]=='S2')})")
sys.exit(1 if any(p[0] == "S0" for p in problems) else 0)

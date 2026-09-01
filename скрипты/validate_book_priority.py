#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""ГЛАВНОЕ ПРАВИЛО в машинном виде: книга важнее выдумок.

CLAUDE.md, раздел «ГЛАВНОЕ ПРАВИЛО», и решение 0046. Порядок старшинства:
книга -> запись в решения/ -> всё остальное. Этот скрипт проверяет ту часть,
которую можно проверить машиной, и только её.

Что проверяется
---------------

S0. **Расхождение с книжным статблоком.** Для имплантов, у которых есть пара
    в данные/book_implants.yaml, сверяются очки, цена, класс законности
    и тип операции. Расхождение — ошибка, пока запись не помечена полем
    `homebrew_deviation: "NNNN"` с номером решения, и решение с таким
    номером не лежит в решения/. Ссылка в никуда не глушит проверку:
    иначе поле стало бы кнопкой «замолчать».

    Раздел `book_errata` в данные/book_implants.yaml ничего не глушит —
    это записка о том, где книга противоречит сама себе. Числа там
    остаются книжными.

S0. **Хоумрул без подписи.** Запись с `homebrew: true` обязана назвать
    решение в `decision:` либо честно сказать `homebrew_reason`. Хоумрул,
    о котором никто не договаривался, — это выдумка.

S0. **Ссылка в никуда.** Любое поле `source: {book, page}` должно указывать
    на книгу, индекс которой лежит в аудит/books_index/. Ссылка на книгу,
    которой у нас нет, непроверяема, а значит не считается ссылкой.

S1. **Черты не сходятся с итогом.** Если у импланта есть разбор `traits`,
    сумма посчитанных по словарю черт должна давать заявленные `points`.
    Разошлось — врёт либо разбор, либо итог.

S1. **Общие черты импланта.** UT207: кибернетические преимущества несут
    Temporary Disadvantage (Electrical, -20%), а заменяющие части —
    Mitigator (-70%), который уже включает Electrical, Maintenance
    и Unhealing для этой части. Проверяется, что Electrical и Maintenance
    стоят модификаторами, а не отдельными чертами: отдельной чертой они
    удваивают то, что уже учтено.

Запуск:  python скрипты/validate_book_priority.py
"""
import io
import re
import sys
from pathlib import Path

try:
    import yaml
except ImportError:
    sys.exit("нужен pyyaml:  pip install pyyaml")

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "данные"
INDEX = ROOT / "аудит" / "books_index"

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")


def load(name):
    return yaml.safe_load((DATA / name).read_text(encoding="utf-8"))


IMPL = load("implants.yaml")
BOOK = load("book_implants.yaml")
TR = load("traits.yaml")
TRAITS, MODS = TR["traits"], TR["modifiers"]

# Общие черты импланта по UT207. Ключ — как их зовут в словаре модификаторов;
# значение — по какому слову ловить попытку завести их отдельной чертой.
COMMON_AS_MODIFIER = {
    "electrical": "Electrical",
    "maintenance": "Maintenance",
    "unhealing": "Unhealing",
}

problems = []


CAMPAIGN_TL = (IMPL.get("meta") or {}).get("campaign_tl", 10)

_TL_LVL = {"simple": "simple", "minor": "minor", "major": "major",
           "radical": "radical"}
_TL_RE = re.compile(r"\((\w+)\s+at\s+TL\s*(\d+)", re.I)


def tl_adjusted_level(procedure_raw, base):
    """Уровень операции с учётом книжной оговорки про ТУ (решение 0056)."""
    if not procedure_raw:
        return base
    m = _TL_RE.search(procedure_raw)
    if not m:
        return base
    lv = _TL_LVL.get(m.group(1).lower())
    return lv if (lv and int(m.group(2)) <= CAMPAIGN_TL) else base


def bad(sev, who, msg):
    problems.append((sev, who, msg))


# ─────────────────────────────────────────────────────────────────────────────
# 1. Ссылки только на книги, которые у нас есть
# ─────────────────────────────────────────────────────────────────────────────
KNOWN_BOOKS = {p.stem for p in INDEX.glob("*.txt")} if INDEX.exists() else set()

if not KNOWN_BOOKS:
    print("[!] аудит/books_index/ пуст — соберите индекс: python скрипты/index_books.py")
    print("    проверка ссылок пропущена")


def check_source(who, src):
    if not src or not KNOWN_BOOKS:
        return
    book = src.get("book")
    if book and book not in KNOWN_BOOKS:
        bad("S0", who, f"ссылка на книгу «{book}», индекса которой нет — "
                       f"проверить нельзя, значит это не ссылка")


for i in IMPL["implants"]:
    check_source(i["id"], i.get("source"))
for name, t in TRAITS.items():
    check_source(f"traits/{name}", t.get("source"))
for name, m in MODS.items():
    check_source(f"modifiers/{name}", m.get("source"))


# ─────────────────────────────────────────────────────────────────────────────
# 2. Сверка с книжным статблоком
# ─────────────────────────────────────────────────────────────────────────────
import re


def norm(x):
    return re.sub(r"[^a-z0-9]", "", (x or "").lower())


BY_NAME = {}
for b in BOOK["implants"]:
    BY_NAME.setdefault(norm(b["name"]), b)

checked = 0
for i in IMPL["implants"]:
    b = BY_NAME.get(norm(i.get("name")))
    if not b:
        continue
    dev = i.get("homebrew_deviation")
    if dev:
        # Расхождение подписано решением — но решение должно быть.
        if not list((ROOT / "решения").glob(f"{dev}-*.md")):
            bad("S0", i["id"], f"homebrew_deviation ссылается на решение {dev}, "
                               f"которого нет в решения/")
        continue
    checked += 1
    who = i["id"]

    if b.get("points") is not None and i.get("points") is not None:
        if b["points"] != i["points"]:
            bad("S0", who, f"очки: книга {b['points']}, у нас {i['points']}")

    if b.get("cost") is not None and i.get("cost") is not None:
        if b["cost"] != i["cost"]:
            bad("S0", who, f"цена: книга ${b['cost']}, у нас ${i['cost']}")

    if b.get("lc") is not None and i.get("lc") is not None:
        if b["lc"] != i["lc"]:
            bad("S0", who, f"класс законности: книга {b['lc']}, у нас {i['lc']}")

    bp = (b.get("procedures") or [{}])[0]
    ip = i.get("surgery") or {}
    # Решение 0056: у книги уровень операции идёт с оговоркой про ТУ —
    # «Major procedure (minor at TL10-12)». Кампания на ТУ10, оговорка в ней
    # действует, и наш уровень СПЕЦИАЛЬНО ниже базового. Это не отступление
    # от книги, а вторая половина той же книжной строки, поэтому сверяем
    # с уровнем, скорректированным по ТУ, а не с базовым.
    want = tl_adjusted_level(b.get("procedure_raw"), bp.get("level"))
    if want and ip.get("level") and want != ip["level"]:
        extra = ("" if want == bp.get("level")
                 else f" (базовый «{bp.get('level')}», оговорка на ТУ{CAMPAIGN_TL} "
                      f"даёт «{want}»)")
        bad("S0", who, f"операция: книга «{want}», у нас «{ip['level']}»{extra}")
    if bp.get("count") and ip.get("count") and bp["count"] != ip["count"]:
        bad("S0", who, f"операций числом: книга {bp['count']}, у нас {ip['count']}")


# ─────────────────────────────────────────────────────────────────────────────
# 3. Хоумрул обязан быть подписан
# ─────────────────────────────────────────────────────────────────────────────
for i in IMPL["implants"]:
    if i.get("homebrew") and not (i.get("decision") or i.get("homebrew_reason")):
        bad("S0", i["id"], "помечен homebrew, но не назвал ни решение, "
                           "ни причину — это выдумка, а не хоумрул")


# ─────────────────────────────────────────────────────────────────────────────
# 4. Разбор на черты сходится с итогом
# ─────────────────────────────────────────────────────────────────────────────
def trait_raw(entry):
    t = TRAITS.get(entry.get("trait")) or {}
    per = t.get("per_level")
    if isinstance(per, dict):
        per = per.get(entry.get("variant")) or next(iter(per.values()))
    if per is not None and entry.get("levels"):
        return per * entry["levels"]
    return t.get("flat")


for i in IMPL["implants"]:
    entries = i.get("traits")
    if not entries or i.get("points") is None:
        continue
    total = 0
    incomplete = False
    for e in entries:
        if e.get("points") is None:
            incomplete = True
            break
        total += e["points"]
    if incomplete:
        bad("S1", i["id"], "у черты нет посчитанных очков — итог не проверить")
        continue
    if total != i["points"]:
        bad("S1", i["id"], f"сумма черт {total} != заявленных очков {i['points']}")


# ─────────────────────────────────────────────────────────────────────────────
# 5. Общие черты импланта — модификаторами, а не отдельными чертами (UT207)
# ─────────────────────────────────────────────────────────────────────────────
for i in IMPL["implants"]:
    for e in i.get("traits") or []:
        tid = (e.get("trait") or "").lower()
        for key, human in COMMON_AS_MODIFIER.items():
            if tid == key or tid.startswith(key + "_"):
                bad("S1", i["id"],
                    f"«{human}» заведён отдельной чертой. UT207: у кибернетики "
                    f"это ограничение (Temporary Disadvantage), а у заменяющих "
                    f"частей оно уже включено в Mitigator −70%. Отдельной "
                    f"чертой оно считается дважды")


# ─────────────────────────────────────────────────────────────────────────────
# Отчёт
# ─────────────────────────────────────────────────────────────────────────────
order = {"S0": 0, "S1": 1, "S2": 2}
problems.sort(key=lambda x: (order.get(x[0], 9), x[1]))
for sev, who, msg in problems:
    print(f"[{sev}] {who}: {msg}")

fail = sum(1 for s, _, _ in problems if s == "S0")
print(f"\nсверено с книгой имплантов: {checked}, замечаний: {len(problems)}, "
      f"из них блокирующих: {fail}")
sys.exit(1 if fail else 0)

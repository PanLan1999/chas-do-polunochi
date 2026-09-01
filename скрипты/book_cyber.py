#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Книжные импланты — разбор главы Ultra-Tech «Cybernetics», стр. 207-219.

    python скрипты/book_cyber.py            # сводка
    python скрипты/book_cyber.py --dump     # все статблоки

## Почему PDF, а не аудит/books_index/

Сначала разбор был написан по индексу: имплант — проза, а индекс для прозы
и собирается. Это оказалось ошибкой, и её видно на числах. У главы врезки
и подписи к иллюстрациям, и в индексе соседняя колонка затекает в статблок:

    индекс:  Extra Arm 1 (Extra-Flexible, +50%; is simple. Temporary
             Disadvantages, …; Weak, 1/4 body ST, Gill Implant (TL10) -50%) [8]
    книга:   Extra Arm 1 (Extra-Flexible, +50%; Temporary Disadvantages,
             …; Weak, 1/4 body ST, -50%) [8]

Хуже того, статблок прилипал к чужому заголовку: Polyskin со стр. 214
получал характеристики кибирволос со стр. 213. Молча принять такое нельзя —
это очки, а очки здесь считают киберпсихоз.

Поэтому читается PDF. Статблок опознаётся не по заголовку раздела, а по
паре «имя с (TLn) — ближайшее следующее Statistics:», и обрывается на
Availability. Формат в книге жёсткий:

    Bionic Hand (TL9)
    A cybernetic hand and wrist.
    Statistics: Arm ST+1 (One arm, Temporary Disadvantage, Electrical,
    -20%) [3]; DR 2 (One hand, -80%) [2]; One Hand (Mitigator, -70%) [-4].
    1 point. Availability: Major procedure. $8,000. LC4.

## Что вытаскивается

Имя, ТУ, страница, черты со скобками, итог очков, тип операции, цена, LC.
Черты возвращаются и строкой, и разобранными на составляющие:

    {"text": "DR 2", "mods": "One hand, -80%", "points": 2}

Полное сведение имени черты к ключу данные/traits.yaml здесь НЕ делается.
Это отдельная работа: словарь черт в проекте покрывает пока только то,
что понадобилось рукам. Сколько именно не покрыто — считает
скрипты/derive_book_implants.py и печатает списком.
"""
import re, sys, collections
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BOOK = ROOT / "books" / "GURPS 4E Ultra Tech.pdf"

# Глава имплантов. За её границами «Availability: minor procedure» тоже
# встречается — у наркотиков и у подкожной брони, — а это другой каталог.
FIRST_PAGE, LAST_PAGE = 208, 219

# Имя изделия всегда несёт свой ТУ в скобках — это и есть якорь.
HEAD = re.compile(r"([A-Z][A-Za-z0-9'’\-() ]{2,44}?)\s*"
                  r"\(TL(\d{1,2})(\^?)(?:-\d{1,2})?\)")
# «Statistics:» и «Operation:» — книга пользуется обоими словами вперемешку.
# Итог «N points.» есть не у всех: у Cyber Claws статблок кончается скобкой.
# Поэтому конец блока — либо итог, либо слово Availability/Operation.
STATS = re.compile(r"Statistics:\s*(.*?)(?:\.\s*(-?\d+)\s+points?\.|"
                   r"(?=\s*(?:Availability|Operation)\s*:))", re.S)
AVAIL = re.compile(r"(?:Availability|Operation):\s*([^.$]*?)\.\s*"
                   r"(?:\$([\d,]+(?:/\$?[\d,]+)?)\s*\.?\s*)?"
                   r"(?:LC\s*(\d))?", re.S)
# «Two major procedures», «Minor procedure (simple at TL10-12)»
PROC = re.compile(r"(one|two|three|four|\d+)?\s*(simple|minor|major|radical)\s*"
                  r"procedures?", re.I)
NUMWORD = {"one": 1, "two": 2, "three": 3, "four": 4}

# Статблоки, к которым не нашлось имени. Пустой список — все нашлись.
LOST = []

# Одна составляющая статблока: «DR 2 (One hand, -80%) [2]».
# Уровень иногда стоит ПОСЛЕ скобок: «Hard to Kill (…, -20%) +2 [4]».
PART = re.compile(r"^(?P<text>[^(\[]+?)\s*(?:\((?P<mods>.*)\))?\s*"
                  r"(?P<level>[-+]\d+)?\s*\[(?P<pts>[-+]?\d+)\]$")


def _clean(s):
    return re.sub(r"\s+", " ", s.replace("¥", "×").replace("’", "'")).strip()


def parse_stats(s):
    """Составляющие статблока. Пустой список — разобрать не удалось."""
    out = []
    # Точка с запятой разделяет черты, но встречается и внутри скобок:
    # «(One arm; Temporary Disadvantages, Electrical, -20%...)». Режем
    # только на верхнем уровне скобок.
    depth, cur, chunks = 0, "", []
    for ch in s:
        if ch == "(":
            depth += 1
        elif ch == ")":
            depth -= 1
        if ch == ";" and depth == 0:
            chunks.append(cur)
            cur = ""
        else:
            cur += ch
    chunks.append(cur)

    # Разделитель черт — точка с запятой, но книга сбивается: у Finger Paws
    # стоит «Bad Grip 1 [-5], Foot Manipulators (2 arms) [-6]». Закрытая
    # скобка перед запятой — граница однозначная.
    chunks = [x for c in chunks for x in re.split(r"(?<=\])\s*,\s*", c)]

    for c in chunks:
        # У статблоков без итога («Sharp Claws (Switchable, +10%) [6].»)
        # точка прилипает к скобке и ломает разбор.
        c = _clean(c).rstrip(" .")
        if not c:
            continue
        m = PART.match(c)
        if not m:
            out.append({"text": c, "mods": "", "points": None, "raw": c})
            continue
        out.append({"text": _clean(m.group("text")),
                    "mods": _clean(m.group("mods") or ""),
                    "points": int(m.group("pts")),
                    "raw": c})
    return out


def parse_procedures(s):
    """[('major', 2)] из «Two major procedures»."""
    out = []
    for m in PROC.finditer(s or ""):
        n = m.group(1)
        count = NUMWORD.get((n or "").lower(), int(n) if n and n.isdigit() else 1)
        out.append((m.group(2).lower(), count))
    return out


def _pages(first, last):
    """Текст страниц книги, склеенный в одну строку каждая."""
    if not BOOK.exists():
        return []
    try:
        import pymupdf
    except ImportError:
        sys.exit("нужен pymupdf:  python -m pip install pymupdf")
    doc = pymupdf.open(str(BOOK))
    out = [(p, _clean(doc[p].get_text())) for p in range(first, last + 1)]
    doc.close()
    return out


def load_implants(first=FIRST_PAGE, last=LAST_PAGE):
    """Статблоки имплантов из главы Ultra-Tech о кибернетике.

    Каждому «Statistics:» сопоставляется ближайшее ИМЯ СЛЕВА, а не
    заголовок раздела: врезки и подписи рвут порядок заголовков."""
    blocks, carry, orphans = [], None, []
    for page, text in _pages(first, last):
        anchors = [(m.start(), _clean(m.group(1)), int(m.group(2)),
                    bool(m.group(3))) for m in HEAD.finditer(text)]
        for ms in STATS.finditer(text):
            prev = [a for a in anchors if a[0] < ms.start()]
            # Статблок бывает оторван от имени разрывом страницы: имя
            # осталось внизу предыдущей. Тогда берём последнее известное.
            src = prev[-1] if prev else carry
            if not src:
                orphans.append((page, _clean(ms.group(1))[:60]))
                continue
            _, name, tl, superscience = src
            # Имя, взятое с предыдущей страницы, — догадка по соседству.
            # Она бывает неверной: на стр. 219 к «Neural Uplift» так
            # прилипает текст загрузки сознания. Помечаем, а не молчим.
            blocks.append((name, tl, superscience, page, ms, text,
                           not prev))
        if anchors:
            carry = anchors[-1]
    if orphans:
        LOST.clear()
        LOST.extend(orphans)

    out, seen = [], set()
    for name, tl, superscience, page, ms, text, inherited in blocks:
        stats_raw = _clean(ms.group(1))
        total = int(ms.group(2)) if ms.group(2) else None
        tail = text[ms.end():ms.end() + 260]
        ma = AVAIL.search(tail)
        proc_raw = _clean(ma.group(1)) if ma else ""
        cost_raw = (ma.group(2) if ma else None)
        lc = int(ma.group(3)) if (ma and ma.group(3)) else None
        cost = None
        if cost_raw:
            # «$900/$45,000» — вторая цифра это цена заражения или версии;
            # берём первую, вторую сохраняем строкой
            cost = float(cost_raw.split("/")[0].replace("$", "").replace(",", ""))

        # Одно имя иногда несёт два статблока подряд (вариант «на одну руку»
        # и «на обе»), поэтому в ключ входит и сам статблок: иначе второй
        # вариант молча пропадает.
        key = (name, tl, stats_raw[:60])
        if key in seen:
            continue
        seen.add(key)

        parts = parse_stats(stats_raw)
        # Индекс собран из двухколоночной вёрстки, и на нескольких страницах
        # в статблок затекает соседняя колонка: «Chip Slots 1 (4) (Temporary
        # Disadvantage, Chip Slots (TL9) Electrical, -20%) [14]». Такое
        # нельзя принимать молча — запись помечается на ручную сверку.
        bleed = bool(re.search(r"\(TL\d|\$|Availability|Operation:", stats_raw))
        numeric = [p for p in parts if p["points"] is not None]
        clean = bool(numeric) and len(numeric) == len(parts) and not bleed
        if clean and total is not None:
            clean = sum(p["points"] for p in numeric) == total
        if total is None and numeric:
            total = sum(p["points"] for p in numeric)

        out.append({
            "name": name, "tl": tl, "superscience": superscience, "page": page,
            "name_inherited": inherited,
            "stats_raw": stats_raw, "points": total,
            "points_stated": bool(ms and ms.group(2)),
            "parts": parts, "clean": clean, "bleed": bleed,
            "procedures": parse_procedures(proc_raw), "procedure_raw": proc_raw,
            "cost": cost, "cost_raw": cost_raw, "lc": lc,
            "book": "GURPS 4E Ultra Tech.pdf",
        })
    return out


def main():
    rows = load_implants()
    if not rows:
        sys.exit("статблоков не найдено — собери индекс: python скрипты/index_books.py")
    print(f"разобрано имплантов: {len(rows)}  (стр. {FIRST_PAGE}-{LAST_PAGE})")

    by_page = collections.Counter(r["page"] for r in rows)
    print("по страницам: " + ", ".join(f"{p}:{n}" for p, n in sorted(by_page.items())))

    clean = [r for r in rows if r["clean"]]
    print(f"разобрано начисто: {len(clean)} из {len(rows)}")
    print(f"  из них итог очков напечатан в книге: "
          f"{sum(1 for r in clean if r['points_stated'])}, "
          f"посчитан по скобкам: {sum(1 for r in clean if not r['points_stated'])}")

    dirty = [r for r in rows if not r["clean"]]
    print(f"требует ручной сверки: {len(dirty)}")
    for r in dirty:
        why = ("затёк соседней колонки" if r["bleed"] else
               "нечисловой статблок" if not any(p["points"] is not None
                                                for p in r["parts"])
               else "сумма скобок не сходится с итогом")
        print(f"  стр.{r['page']:>4}  {r['name'][:34]:36}{why}")

    if LOST:
        print(f"статблоков без имени (пропущены): {len(LOST)}")
        for pg, txt in LOST:
            print(f"  стр.{pg}: {txt}")

    nocost = [r["name"] for r in rows if r["cost"] is None]
    print(f"без цены: {len(nocost)}" + (f" — {', '.join(nocost[:6])}" if nocost else ""))

    traits = collections.Counter()
    for r in rows:
        for p in r["parts"]:
            if p["points"] is not None:
                traits[re.sub(r"\s*[-+]?\d+$", "", p["text"]).strip()] += 1
    print(f"\nразличных черт в главе: {len(traits)}")
    for t, n in traits.most_common(25):
        print(f"  {n:>3}  {t}")

    if "--dump" in sys.argv:
        print()
        for r in rows:
            print(f"\nТУ{r['tl']} {r['name']}  (стр. {r['page']})  "
                  f"{r['points']} оч., ${r['cost']}, LC{r['lc']}, {r['procedures']}")
            for p in r["parts"]:
                print(f"    [{p['points']}] {p['text']}"
                      + (f"  ({p['mods']})" if p["mods"] else ""))


if __name__ == "__main__":
    main()

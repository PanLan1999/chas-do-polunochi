#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Проверка медицины из данные/medicine.yaml. Решение 0103.

    python скрипты/validate_medicine.py
    python скрипты/validate_medicine.py --data путь/к/копии.yaml

Медицина собрана из книг целиком, поэтому главная проверка здесь —
**ссылка**. Мало написать «Bio-Tech стр. 152»: на этой странице индекса
`аудит/books_index/` обязано стоять английское имя записи, а цена —
на ней или на следующей (статья часто переламывается через страницу,
как автомед Ultra-Tech: заголовок на стр. 196, цена на стр. 197).
Ссылка, на которой нет ни имени, ни цены, — не ссылка.

Чего книга не даёт, то не додумывается: пустые ТУ, цена или КЛ
допустимы только с пометкой «[НЕ НАЙДЕНО] …» в поле gaps. Пустой КЛ
ещё бывает с `lc_free: true` — книга класса не дала, а по Basic Set
стр. 267 это значит «не контролируется». Число, посчитанное по правилу
книги («вдвое дешевле на ТУ10»), несёт поле `derived` с объяснением —
его цену на странице не ищут.

Описания (данные/medicine_opisaniya.yaml) проверяются тем же способом:
у каждой позиции есть текст, каждый термин в `terms` есть в словаре,
а английское имя термина стоит на его странице индекса.

Уровни:
  S0  ссылка в никуда, имени нет на странице, цены нет на странице,
      пустое поле без пометки, ТУ11 вне раздела опытных образцов,
      нет описания, термин не из словаря
  S1  вторая книга (alt, also) не подтверждается, кривой вес,
      непонятная запись питания, лишнее описание
  S2  пустой раздел, термин, на который никто не ссылается
"""
import re, sys, argparse
from pathlib import Path

try:
    import yaml
except ImportError:
    sys.exit("нужен pyyaml:  pip install pyyaml")

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ROOT = Path(__file__).resolve().parent.parent
INDEX = ROOT / "аудит" / "books_index"

ap = argparse.ArgumentParser()
ap.add_argument("--data", default=str(ROOT / "данные" / "medicine.yaml"))
ap.add_argument("--opis", default=str(ROOT / "данные" / "medicine_opisaniya.yaml"))
args = ap.parse_args()

DATA = yaml.safe_load(Path(args.data).read_text(encoding="utf-8"))
OPIS = yaml.safe_load(Path(args.opis).read_text(encoding="utf-8")) or {}
TERMINY = OPIS.get("terminy") or {}
OPISANIYA = OPIS.get("opisaniya") or {}
POWER_RE = re.compile(r"^(\d*)([A-F])/(.+)$")
META = DATA.get("meta") or {}
CATS = DATA.get("categories") or {}
ITEMS = DATA.get("items") or []
EXCLUDED = DATA.get("excluded") or []
TL = META.get("campaign_tl", 10)

PAGE_RE = re.compile(r"^=== стр\. (-?\d+)")
problems = []


def bad(sev, key, msg):
    problems.append((sev, key, msg))


# ------------------------------------------------------------ индекс книг

_books = {}


def norm(text):
    """Одинаковое написание для поиска: регистр, кавычки, тире, пробелы."""
    text = text.lower()
    for a, b in (("’", "'"), ("‘", "'"), ("“", '"'), ("”", '"'),
                 ("–", "-"), ("—", "-"), ("­", "")):
        text = text.replace(a, b)
    return re.sub(r"\s+", " ", text)


def book_pages(stem):
    """Страницы книги: номер -> весь текст страницы (чистый и сырой слой)."""
    if stem in _books:
        return _books[stem]
    path = INDEX / f"{stem}.txt"
    if not path.exists():
        _books[stem] = None
        return None
    pages, cur, buf = {}, None, []
    for line in path.read_text(encoding="utf-8").split("\n"):
        m = PAGE_RE.match(line)
        if m:
            if cur is not None:
                pages[cur] = pages.get(cur, "") + " " + " ".join(buf)
            cur, buf = int(m.group(1)), []
            continue
        buf.append(line)
    if cur is not None:
        pages[cur] = pages.get(cur, "") + " " + " ".join(buf)
    _books[stem] = {k: norm(v) for k, v in pages.items()}
    return _books[stem]


def page_text(src):
    """(текст страницы, текст следующей) или None, если ссылку не открыть."""
    pages = book_pages(src.get("book"))
    if not pages:
        return None
    page = src.get("page")
    if not isinstance(page, int) or page not in pages:
        return None
    return pages[page], pages.get(page + 1, "")


def money_patterns(cost):
    """Как книга печатает цену: $100,000; $6,500; $0.50; $5."""
    if isinstance(cost, bool) or not isinstance(cost, (int, float)):
        return []
    if float(cost).is_integer():
        variants = [f"${int(cost):,}", f"${int(cost)}"]
    else:
        variants = [f"${cost:.2f}", f"${cost:g}"]
    # $5 не должен находиться внутри $50 или $5,000
    return [re.compile(re.escape(v) + r"(?![0-9]|[,.][0-9])") for v in dict.fromkeys(variants)]


def check_ref(who, src, sev, what="источник"):
    """Ссылка {book, page} открывается: книга есть в индексе, страница есть."""
    if not isinstance(src, dict) or not src.get("book"):
        bad(sev, who, f"{what}: нет ссылки {{book, page}}")
        return None
    if book_pages(src["book"]) is None:
        bad(sev, who, f"{what}: книги «{src['book']}» нет в аудит/books_index/ — "
                      f"ссылку нельзя проверить")
        return None
    txt = page_text(src)
    if txt is None:
        bad(sev, who, f"{what}: у {src['book']} нет страницы {src.get('page')}")
    return txt


def has_gap(item, word):
    return any(word in g for g in item.get("gaps") or [])


# ------------------------------------------------------------- проверки

seen = set()
by_cat = {}
for item in ITEMS:
    key = item.get("id") or "<без id>"
    if key in seen:
        bad("S0", key, "id повторяется")
    seen.add(key)

    for field in ("name", "name_en"):
        if not item.get(field):
            bad("S0", key, f"нет поля {field}")

    entry = OPISANIYA.get(key)
    if not entry or not str(entry.get("text") or "").strip():
        bad("S0", key, "нет описания в medicine_opisaniya.yaml")
    else:
        for term in entry.get("terms") or []:
            if term not in TERMINY:
                bad("S0", key, f"термин «{term}» не описан в terminy")

    if item.get("power") and not POWER_RE.match(str(item["power"])):
        bad("S1", key, f"питание «{item['power']}» не по записи Ultra-Tech «2C/10 ч»")

    cat = item.get("category")
    if cat not in CATS:
        bad("S0", key, f"раздел «{cat}» не описан в categories")
    by_cat[cat] = by_cat.get(cat, 0) + 1

    # --- ТУ
    tl = item.get("tl")
    if tl is None:
        if not has_gap(item, "ТУ"):
            bad("S0", key, "ТУ пуст без пометки [НЕ НАЙДЕНО] в gaps")
    elif tl > TL + 1:
        bad("S0", key, f"ТУ{tl} выше ТУ кампании+1")
    elif tl == TL + 1 and cat != "tu11":
        bad("S0", key, f"ТУ{tl} — опытный образец, место ему в разделе tu11")
    if item.get("superscience") and cat != "sverhnauka":
        bad("S0", key, "сверхнаука вне раздела sverhnauka")
    if cat == "tu11" and tl != TL + 1:
        bad("S1", key, f"в разделе ТУ11 запись ТУ{tl}")

    # --- КЛ
    lc = item.get("lc")
    if lc is None:
        if not item.get("lc_free") and not has_gap(item, "КЛ"):
            bad("S0", key, "КЛ пуст без lc_free и без пометки [НЕ НАЙДЕНО] в gaps")
    elif item.get("lc_free"):
        bad("S1", key, "lc_free при заданном КЛ — одно из двух")
    elif not isinstance(lc, int) or not 0 <= lc <= 4:
        bad("S0", key, f"КЛ{lc} вне диапазона 0-4")

    # --- вес: ноль — «negligible» в книге, отрицательного не бывает
    w = item.get("weight")
    if isinstance(w, (int, float)) and not isinstance(w, bool) and w < 0:
        bad("S1", key, f"вес {w:g} — не бывает")

    for g in item.get("gaps") or []:
        if not str(g).startswith("[НЕ НАЙДЕНО]"):
            bad("S1", key, f"пометка в gaps без «[НЕ НАЙДЕНО]»: {g}")

    # --- главное: ссылка на книгу подтверждается текстом страницы
    txt = check_ref(key, item.get("source"), "S0")
    cost = item.get("cost")
    if cost is None and not has_gap(item, "цен"):
        bad("S0", key, "цена пуста без пометки [НЕ НАЙДЕНО] в gaps")
    if txt:
        here, nxt = txt
        name = norm(item.get("name_en") or "")
        if name and name not in here:
            bad("S0", key, f"«{item.get('name_en')}» нет на {item['source']['book']} "
                           f"стр. {item['source']['page']}")
        if cost is not None and not item.get("derived"):
            pats = money_patterns(cost)
            if not pats:
                bad("S0", key, f"цена {cost!r} — не число")
            elif not any(p.search(here) or p.search(nxt) for p in pats):
                bad("S0", key, f"цены ${cost} нет на {item['source']['book']} "
                               f"стр. {item['source']['page']} и следующей")

    for i, src in enumerate(item.get("also") or []):
        check_ref(key, src, "S1", f"also[{i}]")

    alt = item.get("alt")
    if alt is not None:
        if not alt.get("note"):
            bad("S1", key, "alt без note — не сказано, чем версии расходятся")
        atxt = check_ref(key, alt.get("source"), "S0", "alt")
        if atxt and alt.get("cost") is not None:
            pats = money_patterns(alt["cost"])
            if not any(p.search(atxt[0]) or p.search(atxt[1]) for p in pats):
                bad("S1", key, f"alt: цены ${alt['cost']} нет на "
                               f"{alt['source']['book']} стр. {alt['source']['page']}")

for cat, title in CATS.items():
    if not by_cat.get(cat):
        bad("S2", cat, f"раздел «{title}» пуст")

# --- описания: лишних нет, словарь терминов стоит на своих страницах
ids = {i.get("id") for i in ITEMS}
for key in OPISANIYA:
    if key not in ids:
        bad("S1", f"opisaniya/{key}", "описание без позиции в medicine.yaml")

used = {t for e in OPISANIYA.values() for t in (e or {}).get("terms") or []}
for term, t in TERMINY.items():
    key = f"terminy/{term}"
    for field in ("name", "name_en", "text"):
        if not t.get(field):
            bad("S0", key, f"нет поля {field}")
    txt = check_ref(key, t.get("source"), "S0")
    if txt and norm(t.get("name_en") or "") not in txt[0]:
        bad("S0", key, f"«{t.get('name_en')}» нет на {t['source']['book']} "
                       f"стр. {t['source']['page']}")
    if term not in used:
        bad("S2", key, "на термин не ссылается ни одно описание")

# --- батареи и КЛ, из которых генератор пишет строки «Питание» и «КЛ»
cells = META.get("cells") or {}
ctxt = check_ref("meta/cells", cells.get("source"), "S1", "батареи")
for cell, spec in cells.items():
    if cell == "source":
        continue
    if ctxt and not any(p.search(ctxt[0]) for p in money_patterns(spec.get("cost"))):
        bad("S1", f"meta/cells/{cell}", f"цены ${spec.get('cost')} нет на "
                                        f"{cells['source']['book']} стр. {cells['source']['page']}")
for item in ITEMS:
    m = POWER_RE.match(str(item.get("power") or ""))
    if m and m.group(2) not in cells:
        bad("S1", item.get("id"), f"батареи {m.group(2)} нет в meta.cells")
classes = META.get("lc_classes") or {}
check_ref("meta/lc_classes", classes.get("source"), "S1", "классы легальности")
for lc in range(5):
    if lc not in classes:
        bad("S1", "meta/lc_classes", f"нет описания КЛ{lc}")

# --- исключённое тоже должно указывать на настоящую страницу
for item in EXCLUDED:
    key = f"excluded/{item.get('name_en')}"
    if not item.get("why"):
        bad("S1", key, "не сказано, почему не взято")
    txt = check_ref(key, item.get("source"), "S1")
    if txt and norm(item.get("name_en") or "") not in txt[0]:
        bad("S1", key, f"«{item.get('name_en')}» нет на {item['source']['book']} "
                       f"стр. {item['source']['page']}")

# ----------------------------------------------------------------- отчёт

order = {"S0": 0, "S1": 1, "S2": 2, "S3": 3}
problems.sort(key=lambda p: (order.get(p[0], 9), p[1]))
for sev, key, msg in problems:
    print(f"[{sev}] {key}: {msg}")

gaps = sum(len(i.get("gaps") or []) for i in ITEMS)
alts = sum(1 for i in ITEMS if i.get("alt"))
print(f"\nпроверено записей: {len(ITEMS)} в {len(CATS)} разделах, "
      f"исключённых со ссылкой: {len(EXCLUDED)}")
print(f"расхождений книг (alt): {alts}, пометок [НЕ НАЙДЕНО]: {gaps}")
print(f"описаний: {len(OPISANIYA)}, терминов в словаре: {len(TERMINY)}")
print(f"замечаний: {len(problems)}  "
      f"(S0: {sum(1 for p in problems if p[0] == 'S0')}, "
      f"S1: {sum(1 for p in problems if p[0] == 'S1')}, "
      f"S2: {sum(1 for p in problems if p[0] == 'S2')})")
sys.exit(1 if any(p[0] == "S0" for p in problems) else 0)

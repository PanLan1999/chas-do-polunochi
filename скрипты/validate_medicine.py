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

Иммики сеттинга — хоумрул (решение 0104), и ссылка у них не на книгу,
а на файл проекта: `{file, page, quote}` или `{file, section}`. Такая
ссылка подтверждается так же буквально: цитата обязана стоять в файле,
раздел — быть заголовком. Ссылка на файл без пометки `homerule: true` —
ошибка: хоумрул, выданный за канон, хуже всего. Сверх того:
  - shiza.quote стоит в исходном документе, и в ней есть цена, КЛ
    и число, на которое иммик снижает или делит ШИЗУ;
  - hrom совпадает со строкой таблицы §6.4 правил/03-kiberpsihoz.md:
    класс, приём, КЛ, цена, Mitigator, Dependency, Addiction;
  - meta.hrom_klassy совпадает с текстом правил: §6.1 и §5.1 файла 03,
    §2.2 и §5 файла 07. Из этой таблицы генератор пишет карточку.

Уровни:
  S0  ссылка в никуда, имени нет на странице, цены нет на странице,
      пустое поле без пометки, ТУ11 вне раздела опытных образцов,
      нет описания, термин не из словаря; хоумрул без пометки, цитаты
      нет в файле, иммик или таблица классов разошлись с правилами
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
                 ("–", "-"), ("—", "-"), ("−", "-"), ("­", ""),
                 ("​", ""), ("﻿", ""), (" ", " "), (" ", " "),
                 ("**", "")):
        text = text.replace(a, b)
    return re.sub(r"\s+", " ", text).strip()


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


# ------------------------------------------- файлы проекта (хоумрулы)

_files = {}


def project_file(rel):
    """(сырой текст, нормализованный) файла проекта или None."""
    if rel not in _files:
        path = ROOT / rel
        raw = path.read_text(encoding="utf-8") if path.is_file() else None
        _files[rel] = (raw, norm(raw)) if raw is not None else None
    return _files[rel]


def check_file_ref(who, src, sev, what="источник"):
    """Ссылка {file, quote} или {file, section}: цитата стоит в файле,
    раздел — заголовок вида «### 6.4. …». Возвращает True, если открылась."""
    got = project_file(src.get("file") or "")
    if got is None:
        bad(sev, who, f"{what}: файла «{src.get('file')}» нет в проекте")
        return False
    raw, text = got
    ok = True
    if src.get("quote") and norm(src["quote"]) not in text:
        bad(sev, who, f"{what}: цитаты «{src['quote'][:50]}…» нет в {src['file']}")
        ok = False
    if src.get("section") and not re.search(
            r"^#{1,6}\s+" + re.escape(str(src["section"])) + r"\.\s", raw, re.M):
        bad(sev, who, f"{what}: в {src['file']} нет раздела §{src['section']}")
        ok = False
    if not src.get("quote") and not src.get("section"):
        bad(sev, who, f"{what}: у ссылки на файл нет ни quote, ни section")
        ok = False
    return ok


def check_src(who, src, sev, what="источник"):
    """Книга или файл проекта — по виду ссылки."""
    if isinstance(src, dict) and src.get("file"):
        check_file_ref(who, src, sev, what)
        return None
    return check_ref(who, src, sev, what)


def doc_money(cost):
    """Как исходный документ печатает цену: 250$, 1250$, 25.000$, 10 000$."""
    n = int(cost)
    forms = {str(n), f"{n:,}", f"{n:,}".replace(",", "."), f"{n:,}".replace(",", " ")}
    return [re.compile(r"(?<![0-9.,])" + re.escape(f) + r"\s*\$") for f in forms]


PER_SHORT = {"в неделю": "нед", "в месяц": "мес"}


def hrom_table():
    """Строки таблицы §6.4 «Каталог» правил/03-kiberpsihoz.md: список ячеек."""
    got = project_file("правила/03-kiberpsihoz.md")
    if got is None:
        return None
    rows, inside = [], False
    for line in got[0].split("\n"):
        if re.match(r"^#{1,6}\s+6\.4\.\s", line):
            inside = True
            continue
        if inside and re.match(r"^#{1,6}\s", line):
            break
        if inside and line.startswith("|") and not re.match(r"^\|\s*-", line):
            rows.append([c.strip() for c in line.strip().strip("|").split("|")])
    return rows[1:] if rows else []      # без шапки


def check_hrom(key, item, rows):
    """Иммик против своей строки таблицы §6.4: класс, приём, КЛ, цена и справка."""
    h = item["hrom"]
    row = next((r for r in rows if r and r[0].startswith(h.get("row", "\0"))), None)
    if row is None or len(row) < 8:
        bad("S0", key, f"hrom: строки «{h.get('row')}» нет в таблице §6.4 правил/03-kiberpsihoz.md")
        return
    roman = {1: "I", 2: "II", 3: "III", 4: "IV"}
    price = "$" + f"{int(item.get('cost') or 0):,}".replace(",", " ") + "/" \
            + PER_SHORT.get(item.get("per"), "?")
    pairs = [("класс", roman.get(h.get("klass")), row[1]),
             ("приём", h.get("priyom"), row[2]),
             ("КЛ", str(item.get("lc")), row[3]),
             ("цена", price, row[4]),
             ("Mitigator", f"{h.get('mitigator')}%", row[5].replace(" ", "")),
             ("Dependency", h.get("dependency"), row[6]),
             ("Addiction", h.get("addiction"), row[7])]
    for what, ours, theirs in pairs:
        if norm(str(ours)) != norm(theirs):
            bad("S0", key, f"hrom: {what} «{ours}», а в таблице §6.4 — «{theirs}»")


def check_shiza(key, item):
    """Цитата ШИЗЫ стоит в документе и несёт цену, КЛ и эффект записи."""
    s = item["shiza"]
    q = s.get("quote")
    if not q:
        bad("S0", key, "shiza: нет цитаты из исходного документа")
        return
    if not check_file_ref(key, {"file": "карта/pdf-tekst.txt", "quote": q}, "S0", "shiza"):
        return
    nq = norm(q)
    if item.get("cost") is not None and not any(p.search(nq) for p in doc_money(item["cost"])):
        bad("S0", key, f"shiza: цены {item['cost']}$ нет в цитате")
    if item.get("lc") is not None and not re.search(rf"кл\s*{item['lc']}\b", nq):
        bad("S0", key, f"shiza: КЛ{item['lc']} нет в цитате")
    n = s.get("delit") or s.get("snizhaet")
    if n and not re.search(rf"на\s+{n}\b", nq):
        bad("S0", key, f"shiza: «на {n}» нет в цитате")


# ------------------------------------------------------------- проверки

seen = set()
by_cat = {}
HROM_ROWS = hrom_table()
for item in ITEMS:
    key = item.get("id") or "<без id>"
    if key in seen:
        bad("S0", key, "id повторяется")
    seen.add(key)
    src = item.get("source")
    from_file = isinstance(src, dict) and bool(src.get("file"))
    homerule = bool(item.get("homerule"))

    # У хоумрула книжного имени нет: ищут его не в книге.
    for field in ("name",) if homerule else ("name", "name_en"):
        if not item.get(field):
            bad("S0", key, f"нет поля {field}")
    if from_file and not homerule:
        bad("S0", key, "ссылка на файл проекта, а не на книгу, без пометки homerule: true")
    if homerule and not from_file:
        bad("S1", key, "homerule: true при ссылке на книгу — одно из двух")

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

    # --- ТУ. «TL^» без ступени — книжное значение сверхнауки, а не пробел:
    # его проверяют по странице ниже, вместе с именем.
    tl = item.get("tl")
    if tl is None:
        if not item.get("superscience") and not has_gap(item, "ТУ"):
            bad("S0", key, "ТУ пуст без пометки [НЕ НАЙДЕНО] в gaps")
    elif tl > TL + 1:
        bad("S0", key, f"ТУ{tl} выше ТУ кампании+1")
    elif tl == TL + 1 and cat != "tu11" and not homerule:
        # XENO: сеттинг сам называет его ТУ11 и продаёт — опытным он не помечен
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

    # --- главное: ссылка подтверждается текстом страницы или файла
    cost = item.get("cost")
    if cost is None and not has_gap(item, "цен"):
        bad("S0", key, "цена пуста без пометки [НЕ НАЙДЕНО] в gaps")
    if from_file:
        check_file_ref(key, src, "S0")
        if item.get("shiza"):
            check_shiza(key, item)
        if item.get("hrom"):
            if HROM_ROWS is None:
                bad("S0", key, "hrom: нет файла правила/03-kiberpsihoz.md")
            else:
                check_hrom(key, item, HROM_ROWS)
        txt = None
    else:
        txt = check_ref(key, src, "S0")
    if txt and tl is None and item.get("superscience"):
        if norm(f"{item.get('name_en')} (tl^)") not in txt[0]:
            bad("S0", key, f"ТУ пуст, а «{item.get('name_en')} (TL^)» на странице нет")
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

    for i, also in enumerate(item.get("also") or []):
        check_src(key, also, "S1", f"also[{i}]")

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
    in_file = bool((t.get("source") or {}).get("file"))
    for field in ("name", "text") if in_file else ("name", "name_en", "text"):
        if not t.get(field):
            bad("S0", key, f"нет поля {field}")
    if in_file:
        check_file_ref(key, t["source"], "S0")
    else:
        txt = check_ref(key, t.get("source"), "S0")
        if txt and norm(t.get("name_en") or "") not in txt[0]:
            bad("S0", key, f"«{t.get('name_en')}» нет на {t['source']['book']} "
                           f"стр. {t['source']['page']}")
    if term not in used:
        bad("S2", key, "на термин не ссылается ни одно описание")

# --- классы иммиков Хрома 2.0: таблица, из которой генератор пишет карточку,
# обязана совпадать с текстом правил. Ожидаемые фразы строятся из YAML.
klassy = META.get("hrom_klassy")
if klassy:
    ks = [k for k in (1, 2, 3, 4) if k in klassy]
    if len(ks) != 4:
        bad("S0", "meta/hrom_klassy", "нужны все четыре класса, I-IV")
    else:
        R = {1: "I", 2: "II", 3: "III", 4: "IV"}
        v = {f: [klassy[k][f] for k in ks]
             for f in ("nedelnyy", "peregruz", "maska", "otorzhenie", "porog")}
        expect = [
            ("правила/03-kiberpsihoz.md", "недельный бросок, §6.1",
             ", ".join(f"{R[k]} = +{n}" for k, n in zip(ks, v["nedelnyy"]))),
            ("правила/03-kiberpsihoz.md", "Перегруз, §6.1",
             " / ".join(f"-{n}" for n in v["peregruz"]) + " по классу"),
            ("правила/03-kiberpsihoz.md", "маска, §6.1",
             f"класс I прячет {v['maska'][0]} очков, "
             + ", ".join(f"{R[k]} - {n}" for k, n in zip(ks[1:], v["maska"][1:]))),
            ("правила/07-ottorzhenie.md", "бросок отторжения, §2.2",
             "класс " + ", ".join(f"{R[k]} → {n}" for k, n in zip(ks, v["otorzhenie"]))),
            ("правила/07-ottorzhenie.md", "Телесный порог, §5",
             "класс " + ", ".join(f"{R[k]} = +{n}" for k, n in zip(ks, v["porog"]))),
        ]
        for rel, what, phrase in expect:
            got = project_file(rel)
            if got is None:
                bad("S0", "meta/hrom_klassy", f"нет файла {rel}")
            elif norm(phrase) not in got[1]:
                bad("S0", "meta/hrom_klassy", f"{what}: в {rel} нет «{phrase}» — "
                                              f"таблица разошлась с правилами")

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
homerules = sum(1 for i in ITEMS if i.get("homerule"))
print(f"\nпроверено записей: {len(ITEMS)} в {len(CATS)} разделах, "
      f"из них хоумрулов: {homerules}; исключённых со ссылкой: {len(EXCLUDED)}")
print(f"расхождений книг (alt): {alts}, пометок [НЕ НАЙДЕНО]: {gaps}")
print(f"описаний: {len(OPISANIYA)}, терминов в словаре: {len(TERMINY)}")
print(f"замечаний: {len(problems)}  "
      f"(S0: {sum(1 for p in problems if p[0] == 'S0')}, "
      f"S1: {sum(1 for p in problems if p[0] == 'S1')}, "
      f"S2: {sum(1 for p in problems if p[0] == 'S2')})")
sys.exit(1 if any(p[0] == "S0" for p in problems) else 0)

#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Разбирает PDF из books/ в текстовый индекс аудит/books_index/.

Индекс нужен, чтобы подтверждать ссылки на правила печатной страницей,
а не по памяти. Ни books/, ни аудит/books_index/ в git не коммитятся —
каждый соавтор собирает индекс у себя один раз:

    python -m pip install pymupdf
    python скрипты/index_books.py

Ищет по индексу скрипт скрипты/find_rule.py.

## Про движок

Используется PyMuPDF, а не pypdf. Это не вкусовщина, а измерение. На одной
метрике порчи (слова, разорванные пробелом; ложные срабатывания на апострофе
и на записи костей сняты) pypdf давал:

    Ultra-Tech           0.10 против 0.10   — одинаково чисто
    Basic Set            0.12 против 0.10   — одинаково чисто
    Social Engineering  51.85 против 0.00
    Gun Fu              64.41 против 0.08
    Power Ups 6 Quirks 104.79 против 0.03   — рвал каждое десятое слово

Порча зависит от вёрстки конкретного PDF: на части книг pypdf работает чисто,
на части разрушает текст. PyMuPDF чист везде и на порядок быстрее.

Девять страниц не имеют текстового слоя вовсе. Все просмотрены глазами:
обложки, титул тома Campaigns, разворотная иллюстрация и рекламные полосы.
Правил там нет, OCR не требуется.

## Про номера страниц

Печатный номер не равен номеру страницы в PDF, и разница **не постоянна
внутри книги**. Basic Set — два тома под одной обложкой:

    PDF 0-337    сдвиг -1    том Characters, печатные 1-336
    PDF 338-340  без номеров титул тома Campaigns
    PDF 341-579  сдвиг -3    том Campaigns, печатные 338-576

Единый сдвиг на всю книгу уводил бы половину ссылок на две страницы.
Поэтому номер вычисляется для каждой страницы отдельно.

Порядок такой. На странице ищутся числа, стоящие в верхнем или нижнем поле —
это колонтитул. Каждое даёт кандидата на сдвиг. Затем по окну соседних страниц
берётся преобладающий сдвиг: одиночные числа из таблиц, случайно попавшие
в поле, так отсеиваются, а настоящая смена нумерации на границе томов
отслеживается.

Метод даёт согласие 82-105% против 2-57% у прежнего разбора первой и последней
строки текста.
"""
import re, sys, collections
from pathlib import Path

try:
    import pymupdf
except ImportError:
    sys.exit("нужен pymupdf:  python -m pip install pymupdf")

try:
    import pymupdf4llm
except ImportError:
    sys.exit("нужен pymupdf4llm:  python -m pip install pymupdf4llm pymupdf-layout")

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "books"
OUT = ROOT / "аудит" / "books_index"

NUM = re.compile(r"^(\d{1,3})$")
MARGIN = 0.09        # доля высоты страницы, считающаяся полем
MAX_DRIFT = 40       # правдоподобный предел |печатная - индекс|
WINDOW = 25          # окно сглаживания сдвига, страниц в каждую сторону
ROW_TOL = 3.0        # допуск по вертикали при сборке строк таблиц, пункты

HYPH = re.compile(r"([A-Za-z]{2,})-\n([a-z]{2,})")
WORD = re.compile(r"[A-Za-z]{2,}")
COMPOUND = re.compile(r"\b([A-Za-z]{2,}-[a-z]{2,})\b")
TOKEN = re.compile(r"[A-Za-z]{6,}")

MD_COMMENT = re.compile(r"<!--.*?-->", re.S)
MD_TAG = re.compile(r"</?[a-zA-Z][^>]{0,60}>")
MD_HEAD = re.compile(r"^#+\s*", re.M)
MD_EMPH = re.compile(r"\*\*|\*|__|~~")
# одиночное подчёркивание курсива: «_GURPS_» — но не внутри слова
MD_UNDER = re.compile(r"(?<![A-Za-z0-9])_(?=\S)|(?<=\S)_(?![A-Za-z0-9])")


def clean_markdown(t):
    """Снимает разметку, которую наводит to_markdown.

    Таблицы он размечает зачёркиванием, курсив — подчёркиваниями, вставляет
    служебные комментарии и теги подчёркивания. Для поиска по правилам это
    мусор: из-за «_Recognition Grip:_» запрос по началу строки не срабатывал.
    Вертикальные черты как разделитель колонок наоборот полезны и остаются."""
    t = MD_COMMENT.sub(" ", t)
    t = t.replace("<br>", " ")
    t = MD_TAG.sub("", t)          # <u>…</u> и прочие теги
    t = MD_EMPH.sub("", t)
    t = MD_UNDER.sub("", t)
    t = MD_HEAD.sub("", t)
    t = re.sub(r"[ \t]+", " ", t)
    return t


def restore_compounds(text, plain, compound, cache):
    """Возвращает дефис словам, которые to_markdown склеил зря.

    Он сшивает перенос безусловно и превращает авторское «high-energy»
    в «highenergy». Обратная операция по словарю корпуса: если склейки нет
    среди настоящих слов, а форма с дефисом в книгах встречается — чиним."""
    def repl(m):
        w = m.group(0)
        low = w.lower()
        if low in cache:
            fix = cache[low]
            return w[:len(fix.split("-")[0])] + "-" + w[len(fix.split("-")[0]):] if fix else w
        if plain.get(low, 0) >= 2:
            cache[low] = None
            return w
        best = None
        for i in range(3, len(w) - 2):
            cand = f"{low[:i]}-{low[i:]}"
            if compound.get(cand, 0) >= 2:
                best = cand
                break
        cache[low] = best
        if best:
            i = best.index("-")
            return w[:i] + "-" + w[i:]
        return w
    return TOKEN.sub(repl, text)


def build_vocab(all_texts):
    """Словарь из самих книг: цельные слова и дефисные составные.

    Нужен, чтобы решать судьбу переносов по данным, а не наугад."""
    plain, compound = collections.Counter(), collections.Counter()
    for t in all_texts:
        # составные берём только внутри строки: там дефис авторский
        for line in t.split("\n"):
            for m in COMPOUND.finditer(line):
                compound[m.group(1).lower()] += 1
        # цельные слова — из текста с уже убранными переносами строк
        for w in WORD.findall(t.replace("-\n", "")):
            plain[w.lower()] += 1
    return plain, compound


HYPH_SPACE = re.compile(r"([A-Za-z]{2,})-[ \t]+([a-z]{2,})")


def dehyphenate(text, plain, compound):
    """Сшивает слова, разорванные переносом.

    Осторожно: «legal-sized» на конце строки — авторский дефис, а не перенос.
    Решает словарь корпуса: если склейка встречается в книгах цельным словом —
    сшиваем, если форма с дефисом встречается внутри строки — оставляем дефис."""
    def repl(m):
        a, b = m.group(1), m.group(2)
        joined, hyphened = (a + b).lower(), (a + "-" + b).lower()
        if plain.get(joined, 0) >= 2:
            return a + b
        if compound.get(hyphened, 0) >= 2:
            return a + "-" + b
        return a + b          # перенос строки встречается чаще авторского дефиса
    return HYPH.sub(repl, text)


def dehyphenate_space(text, plain, compound):
    """Сшивает разрывы через пробел: «transpon- der».

    Возникают там, где тег разметки разрезал слово и перенос строки пропал.
    Правило строже, чем для переноса: склеиваем только если слитная форма
    действительно есть в книгах. Иначе «pre- and post-» превратилось бы
    в «preand»."""
    def repl(m):
        a, b = m.group(1), m.group(2)
        if plain.get((a + b).lower(), 0) >= 2:
            return a + b
        return m.group(0)
    return HYPH_SPACE.sub(repl, text)


def table_rows(page):
    """Строки, собранные по вертикальной координате.

    Режим "text" отдаёт таблицу по колонкам: сначала все имена стволов,
    потом весь урон. Для прозы это правильно, для таблицы — нет. Здесь
    строка собирается из кусков с одинаковой высотой, слева направо."""
    items = []
    for block in page.get_text("dict").get("blocks", []):
        for line in block.get("lines", []):
            txt = "".join(s["text"] for s in line.get("spans", []))
            if txt.strip():
                x0, y0, _x1, y1 = line["bbox"]
                items.append(((y0 + y1) / 2, x0, txt.strip()))
    items.sort(key=lambda t: (t[0], t[1]))

    rows, cur, cur_y = [], [], None
    for y, x, txt in items:
        if cur_y is None or abs(y - cur_y) <= ROW_TOL:
            cur.append((x, txt))
            cur_y = y if cur_y is None else (cur_y + y) / 2
        else:
            rows.append(sorted(cur)); cur, cur_y = [(x, txt)], y
    if cur:
        rows.append(sorted(cur))
    return [" ".join(t for _, t in r) for r in rows]


def folio_candidates(page):
    """Числа, стоящие в верхнем или нижнем поле страницы."""
    h = page.rect.height
    top, bot = h * MARGIN, h * (1 - MARGIN)
    out = []
    for block in page.get_text("dict").get("blocks", []):
        for line in block.get("lines", []):
            y = line["bbox"][1]
            if not (y < top or y > bot):
                continue
            for span in line.get("spans", []):
                for tok in re.split(r"[\s ]+", span["text"].strip()):
                    m = NUM.match(tok)
                    if m:
                        out.append(int(m.group(1)))
    return out


def assign_folios(cands):
    """Печатный номер для каждой страницы: локально преобладающий сдвиг.

    Возвращает (список номеров, список «подтверждена ли страница напрямую»)."""
    n = len(cands)
    per_page = [{c - i for c in cands[i] if abs(c - i) <= MAX_DRIFT}
                for i in range(n)]

    folios, confirmed = [], []
    for i in range(n):
        lo, hi = max(0, i - WINDOW), min(n, i + WINDOW + 1)
        votes = collections.Counter()
        for j in range(lo, hi):
            for o in per_page[j]:
                # ближние страницы весомее
                votes[o] += WINDOW + 1 - abs(i - j)
        if votes:
            off = votes.most_common(1)[0][0]
        else:
            off = 0
        folios.append(i + off)
        confirmed.append(off in per_page[i])
    return folios, confirmed


def segments(folios):
    """Диапазоны постоянного сдвига — для отчёта."""
    segs, start, cur = [], 0, folios[0] - 0
    for i, f in enumerate(folios):
        o = f - i
        if o != cur:
            segs.append((start, i - 1, cur))
            start, cur = i, o
    segs.append((start, len(folios) - 1, cur))
    return segs


def slug(name):
    s = name.replace("GURPS 4E ", "").replace(".pdf", "")
    return re.sub(r"[^A-Za-z0-9]+", "-", s).strip("-").lower()


def main():
    if not SRC.is_dir():
        sys.exit(f"нет папки {SRC} — положи туда PDF книг")
    pdfs = sorted(SRC.glob("*.pdf"))
    if not pdfs:
        sys.exit(f"в {SRC} нет PDF")

    OUT.mkdir(parents=True, exist_ok=True)
    report, total, blank_total = [], 0, 0

    # ПРОХОД 1: извлечь всё. Словарь для переносов строится по всему корпусу,
    # поэтому писать файлы можно только после того, как прочитаны все книги.
    print("проход 1: извлечение…")
    books = []
    for pdf in pdfs:
        try:
            doc = pymupdf.open(str(pdf))
        except Exception as e:
            report.append([pdf.name, "ОШИБКА", str(e)[:40], "", ""])
            continue

        raws, cands, extras = [], [], []
        for page in doc:
            try:
                # сырой текст нужен для словаря: в нём авторские дефисы
                # внутри строки сохранены как есть
                raws.append(page.get_text("text") or "")
                cands.append(folio_candidates(page))
                extras.append(table_rows(page))
            except Exception:
                raws.append(""); cands.append([]); extras.append([])

        # проза с правильным порядком чтения: to_markdown собирает текст
        # через границы колонок, поэтому перенос на стыке колонок не рвёт
        # слово пополам. Платим скоростью — примерно 0.35 с на страницу.
        try:
            chunks = pymupdf4llm.to_markdown(doc, page_chunks=True,
                                             show_progress=False)
            proses = [c["text"] for c in chunks]
            if len(proses) != len(raws):
                proses = raws
        except Exception:
            proses = raws
        doc.close()
        books.append((pdf, raws, proses, cands, extras))
        print(f"  {pdf.name}")

    # словарь корпуса строится по сырому тексту: там авторские дефисы целы
    print("проход 2: словарь корпуса…")
    plain, compound = build_vocab([t for _, rs, _, _, _ in books for t in rs])
    print(f"  цельных слов: {len(plain)}, дефисных составных: {len(compound)}")

    print("проход 3: чистка, восстановление дефисов, запись…")
    cache = {}
    breaks_before = breaks_after = restored = 0
    for pdf, raws, proses, cands, extras in books:
        breaks_before += sum(len(HYPH.findall(t)) for t in raws)

        texts = []
        for t in proses:
            t = clean_markdown(t)
            t = dehyphenate(t, plain, compound)   # страховка, если markdown не дался
            t = dehyphenate_space(t, plain, compound)
            before_len = len(t)
            t = restore_compounds(t, plain, compound, cache)
            restored += (len(t) - before_len)
            texts.append(t)
        breaks_after += sum(len(HYPH.findall(t)) + len(HYPH_SPACE.findall(t))
                            for t in texts)

        # таблицы: только строки, которых нет в прозе
        cleaned_extras = []
        for i, rows in enumerate(extras):
            have = {l.strip() for l in texts[i].split("\n") if l.strip()}
            cleaned_extras.append([r for r in rows if r.strip() and r not in have])
        extras = cleaned_extras

        folios, confirmed = assign_folios(cands)
        segs = segments(folios)
        blank = sum(1 for t in texts if not t.strip())
        conf_rate = sum(confirmed) / len(folios) if folios else 0

        with (OUT / f"{slug(pdf.name)}.txt").open("w", encoding="utf-8") as fh:
            fh.write(f"# {pdf.name}\n")
            fh.write(f"# страниц: {len(texts)}, без текстового слоя: {blank}\n")
            fh.write(f"# номер страницы подтверждён колонтитулом: {conf_rate:.0%}\n")
            fh.write("# диапазоны сдвига (индекс PDF -> печатная страница):\n")
            for a, b, o in segs:
                fh.write(f"#   PDF {a}-{b}: {o:+d}\n")
            if conf_rate < 0.6:
                fh.write("# ВНИМАНИЕ: колонтитулы распознаны плохо, "
                         "ссылки сверять глазами по PDF.\n")
            fh.write("\n")
            for i, t in enumerate(texts):
                mark = "" if confirmed[i] else "  (номер восстановлен)"
                fh.write(f"\n=== стр. {folios[i]} ==={mark}\n")
                fh.write(t.strip() + "\n")
                if extras[i]:
                    fh.write("--- строки таблиц ---\n")
                    for r in extras[i]:
                        fh.write(r + "\n")

        total += len(texts); blank_total += blank
        report.append([pdf.name, f"{conf_rate:.0%}", f"{len(segs)}",
                       f"{len(texts)} стр.", f"{blank}"])

    w = max(len(r[0]) for r in report)
    print(f"{'книга'.ljust(w)}  колонт.  сегм.       объём  без текста")
    weak = 0
    for name, conf, nseg, n, blank in report:
        mark = ""
        if conf == "ОШИБКА" or (conf.endswith("%") and int(conf[:-1]) < 60):
            mark = "  ←"; weak += 1
        print(f"{name.ljust(w)}  {conf:>7}  {nseg:>5}  {n:>10}  {blank:>10}{mark}")
    print(f"\nкниг: {len(report)}, страниц: {total}, без текстового слоя: {blank_total}")
    print(f"разрывов переноса: было {breaks_before}, осталось {breaks_after}")
    print(f"дефисов возвращено словам, склеенным зря: {restored}")
    print(f"→ {OUT}")
    if weak:
        print(f"плохо распознаны колонтитулы: {weak} — сверять глазами")


if __name__ == "__main__":
    main()

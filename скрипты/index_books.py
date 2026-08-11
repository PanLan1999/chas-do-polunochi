#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Разбирает PDF из books/ в текстовый индекс аудит/books_index/.

Индекс нужен, чтобы подтверждать ссылки на правила печатной страницей,
а не по памяти. Ни books/, ни аудит/books_index/ в git не коммитятся —
каждый соавтор собирает индекс у себя один раз:

    python скрипты/index_books.py

## Про номера страниц

Печатный номер не равен номеру страницы в PDF: в начале книги идут обложка,
выходные данные и оглавление. Сдвиг определяется в два шага.

1. Предположение по колонтитулу: «148 WEAPONRY», «CONTENTS 3».
2. Проверка перебором по авторскому указателю в конце книги. Записи вида
   «Recognition grips, 150.» дают пары термин-страница. Для каждого
   кандидата-сдвига считается, на скольких страницах термин действительно
   находится. Побеждает сдвиг с лучшим попаданием.

Второй шаг надёжнее первого, потому что сравнивает гипотезы между собой.
Сравнение идёт без пробелов: извлечение из PDF рвёт межбуквенные интервалы,
и «Blind Fighting» превращается в «Blind F ighting».

Стопроцентного попадания не бывает и не должно: указатель ссылается и на
страницы, где термин обсуждается, но дословно не написан. Значимо не само
число, а превосходство лучшего сдвига над соседними.

У журналов Pyramid авторского указателя нет — их сдвиг остаётся
неподтверждённым, о чём написано в шапке файла и в отчёте.

Ищет по индексу скрипт скрипты/find_rule.py.
"""
import re, sys, collections
from pathlib import Path

try:
    from pypdf import PdfReader
except ImportError:
    sys.exit("нужен pypdf:  python -m pip install pypdf")

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "books"
OUT = ROOT / "аудит" / "books_index"

HEAD_NUM = re.compile(r"^(\d{1,3})(?=[A-Za-z\s])")   # «148 WEAPONRY»
TAIL_NUM = re.compile(r"[A-Za-z.\s](\d{1,3})$")      # «CONTENTS 3»
ENTRY = re.compile(r"^([A-Za-z][A-Za-z' \-]{3,40}?),\s*(\d{1,3})\.?$")
NOSP = re.compile(r"\s+")

SEARCH_RANGE = range(-16, 17)   # в каких пределах искать сдвиг
MIN_ENTRIES = 15                # меньше — считаем, что сверять нечем


def guess_by_colophon(pages):
    """Грубая оценка сдвига по колонтитулам."""
    votes = collections.Counter()
    for i, text in enumerate(pages):
        lines = [l.strip() for l in text.split("\n") if l.strip()]
        if not lines:
            continue
        for line in (lines[0], lines[-1]):
            for rx in (HEAD_NUM, TAIL_NUM):
                m = rx.search(line)
                if m:
                    printed = int(m.group(1))
                    if abs(printed - i) <= 30:
                        votes[printed - i] += 1
                    break
    return (votes.most_common(1)[0] if votes else (0, 0))


def collect_entries(pages):
    """Пары (термин, печатная страница) из авторского указателя.

    Раздел указателя ищется по плотности записей с конца книги, а не
    фиксированным хвостом: у тонких книг фиксированный хвост — это вся книга,
    и за указатель принимается обычный текст."""
    per_page = []
    for text in pages:
        rows = [ENTRY.match(l.strip()) for l in text.split("\n")]
        per_page.append([(NOSP.sub("", m.group(1)).lower(), int(m.group(2)))
                         for m in rows if m])

    out, index_pages, started = [], set(), False
    for i in range(len(per_page) - 1, -1, -1):
        hits = per_page[i]
        if len(hits) >= 8:              # страница указателя плотная
            out.extend(hits); index_pages.add(i); started = True
        elif started and len(hits) >= 4:  # первая страница раздела бывает реже
            out.extend(hits); index_pages.add(i)
        elif started:
            break
    return out, index_pages


def calibrate(pages, entries, index_pages):
    """Сдвиг, при котором термины указателя чаще всего попадают на свою страницу.

    Страницы самого указателя из целей исключены: там напечатан каждый термин,
    и сдвиг, сваливающий все ссылки на указатель, давал бы стопроцентное
    совпадение на пустом месте.

    Требуется, чтобы проверяемых ссылок осталось не меньше половины —
    иначе сдвиг просто выкидывает большинство за границы книги.

    Возвращает (сдвиг, доля попаданий, отрыв от второго места)."""
    flat = [NOSP.sub("", p).lower() for p in pages]
    scores = {}
    for d in SEARCH_RANGE:
        ok = tot = 0
        for term, printed in entries:
            idx = printed - d                # печатная -> индекс в PDF
            if 0 <= idx < len(flat) and idx not in index_pages:
                tot += 1
                if term in flat[idx]:
                    ok += 1
        if tot >= 10 and tot >= len(entries) * 0.5:
            scores[d] = ok / tot
    if not scores:
        return None, 0.0, 0.0
    ranked = sorted(scores.items(), key=lambda kv: -kv[1])
    best, rate = ranked[0]
    gap = rate - (ranked[1][1] if len(ranked) > 1 else 0.0)
    return best, rate, gap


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
    report, total = [], 0

    for pdf in pdfs:
        try:
            reader = PdfReader(str(pdf))
            pages = []
            for page in reader.pages:
                try:
                    pages.append(page.extract_text() or "")
                except Exception:
                    pages.append("")
        except Exception as e:
            report.append([pdf.name, "—", "ОШИБКА", str(e)[:40]])
            continue

        colo, _ = guess_by_colophon(pages)
        entries, index_pages = collect_entries(pages)

        if len(entries) >= MIN_ENTRIES:
            best, rate, gap = calibrate(pages, entries, index_pages)
            if best is None:
                offset, status = colo, "не сверено"
            elif gap >= 0.05:
                offset, status = best, f"сверено {rate:.0%}"
            else:
                offset, status = best, f"слабо {rate:.0%}"
        else:
            offset, status = colo, "нет указателя"

        with (OUT / f"{slug(pdf.name)}.txt").open("w", encoding="utf-8") as fh:
            fh.write(f"# {pdf.name}\n")
            fh.write(f"# страниц: {len(pages)}, сдвиг: {offset:+d}, статус: {status}\n")
            if status in ("нет указателя", "не сверено") or status.startswith("слабо"):
                fh.write("# ВНИМАНИЕ: нумерация не подтверждена авторским указателем.\n"
                         "# Ссылку на страницу из этой книги перепроверять глазами по PDF.\n")
            fh.write("\n")
            for i, text in enumerate(pages):
                fh.write(f"\n=== стр. {i + offset} ===\n")
                fh.write(text.strip() + "\n")

        total += len(pages)
        report.append([pdf.name, f"{offset:+d}", status, f"{len(pages)} стр."])

    w = max(len(r[0]) for r in report)
    print(f"{'книга'.ljust(w)}  сдвиг  статус          объём")
    weak = 0
    for name, off, status, n in report:
        mark = ""
        if status.startswith(("слабо", "нет", "не сверено", "ОШИБКА")):
            mark = "  ←"
            weak += 1
        print(f"{name.ljust(w)}  {off:>5}  {status:<14}  {n:>9}{mark}")
    print(f"\nкниг: {len(report)}, страниц: {total} → {OUT}")
    if weak:
        print(f"не подтверждено авторским указателем: {weak} — "
              f"ссылки оттуда сверять глазами по PDF")


if __name__ == "__main__":
    main()

#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Режет индекс книг на смысловые куски для поиска по правилам.

    python скрипты/build_chunks.py     → аудит/chunks.jsonl

Кусок — это раздел правила: заголовок плюс идущий за ним текст. Резать
по страницам нельзя: правило сплошь и рядом переходит через разворот,
и половина ответа осталась бы за границей.

Заголовки размечены индексатором меткой «## »: он определяет их по кеглю,
читая размер шрифта прямо из PDF. Прежде здесь стояла догадка по форме
строки — короткая, с заглавной, без точки — и она путала заголовок
со строкой обычного текста, потому что после извлечения они неотличимы.

Каждый кусок несёт книгу, печатные страницы и физические страницы PDF — чтобы ответ можно было
проверить в PDF, а не принимать на веру.
"""
import re, json, sys
from tempfile import NamedTemporaryFile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
IDX = ROOT / "аудит" / "books_index"
OUT = ROOT / "аудит" / "chunks.jsonl"

PAGE = re.compile(r"^=== стр\. (-?\d+) ===(?:  \(номер восстановлен\))?[ \t]*\r?$", re.M)
TBL_MARK = "--- строки таблиц ---"

MAX_CHARS = 1400        # верхний предел куска
OVERLAP_TAIL = 220      # хвост предыдущего куска для связности


# Служебные строки, похожие на заголовок по форме, но им не являющиеся.
# В Martial Arts приём свёрстан так:
#     Neck Lock          <- настоящий заголовок
#     Hard               <- сложность, отдельной строкой
#     Defaults: Judo-3…
# Без этого списка кусок начинался бы со слова «Hard», а название приёма —
# самое ценное для поиска — оставалось бы в предыдущем куске.
NOT_HEADING = {
    "easy", "average", "hard", "very hard", "trained by a master",
    "defaults", "prerequisite", "prerequisites", "note", "notes",
    "example", "examples", "special", "optional rule", "new",
}

# Строка сложности навыка: «HT/Hard», «DX/Very Hard». Стоит сразу под именем
# навыка и по форме неотличима от заголовка. Пока она считалась заголовком,
# 262 куска носили имя «DX/Hard» вместо названия навыка — а имя навыка это
# ровно то, по чему навык ищут.
DIFFICULTY = re.compile(
    r"^(ST|DX|IQ|HT|Will|Per|FP|HP)/(Easy|Average|Hard|Very\s+Hard)$", re.I)


def is_heading(line):
    """Короткая строка-заголовок раздела."""
    s = line.strip()
    if not (3 <= len(s) <= 70):
        return False
    if s.lower().rstrip(":") in NOT_HEADING:
        return False
    if DIFFICULTY.match(s):
        return False
    if s.endswith((".", ",", ";", ":")):
        return False
    if not s[0].isupper():
        return False
    # в заголовке не бывает длинных служебных хвостов таблиц
    if s.count("|") or s.count("  ") > 2:
        return False
    words = s.split()
    if len(words) > 9:
        return False
    # хотя бы половина слов с заглавной — типичный титульный регистр
    caps = sum(1 for w in words if w[:1].isupper())
    return caps >= max(1, len(words) // 2)


def split_pages(text):
    """[(печатная страница, тело)] из файла индекса."""
    parts = PAGE.split(text)
    out = []
    for i in range(1, len(parts) - 1, 2):
        out.append((int(parts[i]), parts[i + 1]))
    return out


def blocks_of(body):
    """Абзацы и заголовки страницы, таблицы отдельной пометкой."""
    prose, table = (body.split(TBL_MARK, 1) + [""])[:2]
    res = []
    for raw in prose.split("\n"):
        s = raw.strip()
        if not s:
            continue
        if s.startswith("## "):
            h = s[3:].strip()
            # метку ставит индексатор по кеглю; форму всё же проверяем,
            # чтобы строка сложности навыка не стала заголовком
            res.append(("head" if is_heading(h) else "text", h))
        elif s.isupper() and len(re.findall(r"[A-Z]", s)) >= 5 and is_heading(s):
            # Some table spreads use plain text for the title, e.g. B560.
            res.append(("head", s))
        else:
            res.append(("text", s))
    for line in table.split("\n"):
        s = line.strip()
        if len(s) > 15:
            res.append(("table", s))
    return res


def book_chunks(book, pages):
    """Keep the physical location of every source line, including overlaps."""
    lines = []
    size = 0
    heading = ""
    serial = 0

    def record(source, title):
        nonlocal serial
        serial += 1
        return {
            "id": f"{book}:{serial}", "book": book, "heading": title,
            "page": source[0][0], "page_end": source[-1][0],
            "pdf_page": source[0][1], "pdf_end": source[-1][1],
            "text": "\n".join(line for _, _, line in source),
        }

    for physical, (page, body) in enumerate(pages, 1):
        table, table_size = [], 0
        for kind, line in blocks_of(body):
            if kind == "table":
                if table_size + len(line) > MAX_CHARS and table:
                    yield record(table, "таблица")
                    table, table_size = [], 0
                table.append((page, physical, line))
                table_size += len(line)
                continue
            if kind == "head":
                if lines:
                    yield record(lines, heading)
                lines, size, heading = [], 0, line
                continue
            # Some columns are extracted as a single long paragraph.
            while line:
                cut = len(line)
                if cut > MAX_CHARS:
                    cut = line.rfind(" ", 0, MAX_CHARS)
                    if cut < 1:
                        cut = MAX_CHARS
                part, line = line[:cut], line[cut:].lstrip()
                if lines and size + len(part) > MAX_CHARS:
                    yield record(lines, heading)
                    previous = lines[-1]
                    tail = previous[2][-OVERLAP_TAIL:].split(" ", 1)[-1]
                    lines = [(previous[0], previous[1], tail)] if len(part) + len(tail) < MAX_CHARS else []
                    size = sum(len(item[2]) for item in lines)
                lines.append((page, physical, part))
                size += len(part) + 1
        if table:
            yield record(table, "таблица")
    if lines:
        yield record(lines, heading)


def main():
    files = sorted(IDX.glob("*.txt"))
    if not files:
        sys.exit("Нет текстового индекса. Выполните python скрипты/index_books.py")
    count = 0
    with NamedTemporaryFile(mode="w", encoding="utf-8", dir=OUT.parent,
                            delete=False) as stream:
        temp = Path(stream.name)
        try:
            for path in files:
                pages = split_pages(path.read_text(encoding="utf-8"))
                if not pages:
                    raise ValueError(f"Нет страниц в {path.name}")
                for row in book_chunks(path.stem, pages):
                    stream.write(json.dumps(row, ensure_ascii=False) + "\n")
                    count += 1
            stream.close()
            temp.replace(OUT)
        finally:
            stream.close()
            temp.unlink(missing_ok=True)
    print(f"{len(files)} книг, {count} фрагментов.")


if __name__ == "__main__":
    main()

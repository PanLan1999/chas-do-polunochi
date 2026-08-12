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

Каждый кусок несёт книгу и печатную страницу — чтобы ответ можно было
проверить в PDF, а не принимать на веру.
"""
import re, json, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
IDX = ROOT / "аудит" / "books_index"
OUT = ROOT / "аудит" / "chunks.jsonl"

PAGE = re.compile(r"^=== стр\. (-?\d+) ===", re.M)
TBL_MARK = "--- строки таблиц ---"

MAX_CHARS = 1400        # верхний предел куска
MIN_CHARS = 120         # ниже этого кусок бесполезен для поиска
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
        else:
            res.append(("text", s))
    for line in table.split("\n"):
        s = line.strip()
        if len(s) > 15:
            res.append(("table", s))
    return res


def main():
    if not IDX.is_dir():
        sys.exit(f"нет индекса {IDX} — собери: python скрипты/index_books.py")

    files = sorted(IDX.glob("*.txt"))
    if not files:
        sys.exit("индекс пуст")

    n_chunks = 0
    with OUT.open("w", encoding="utf-8") as fh:
        for f in files:
            book = f.stem
            text = f.read_text(encoding="utf-8")
            pages = split_pages(text)

            cur = {"head": "", "buf": [], "page": None, "len": 0}
            tables = []

            def flush():
                nonlocal n_chunks, cur
                body = "\n".join(cur["buf"]).strip()
                if len(body) >= MIN_CHARS and cur["page"] is not None:
                    rec = {
                        "id": f"{book}:{cur['page']}:{n_chunks}",
                        "book": book,
                        "page": cur["page"],
                        "heading": cur["head"],
                        "text": body,
                    }
                    fh.write(json.dumps(rec, ensure_ascii=False) + "\n")
                    n_chunks += 1
                cur = {"head": cur["head"], "buf": [], "page": None, "len": 0}

            for page, body in pages:
                for kind, s in blocks_of(body):
                    if kind == "table":
                        tables.append((page, s))
                        continue
                    if kind == "head":
                        flush()
                        cur["head"] = s
                        cur["page"] = page
                        cur["buf"] = [s]
                        cur["len"] = len(s)
                        continue
                    if cur["page"] is None:
                        cur["page"] = page
                    if cur["len"] + len(s) > MAX_CHARS and cur["len"] > MIN_CHARS:
                        tail = "\n".join(cur["buf"])[-OVERLAP_TAIL:]
                        flush()
                        cur["page"] = page
                        cur["buf"] = ([cur["head"]] if cur["head"] else []) + [tail]
                        cur["len"] = len(tail)
                    cur["buf"].append(s)
                    cur["len"] += len(s)
            flush()

            # строки таблиц идут отдельными кусками: у них своя ценность —
            # это статблоки, и рвать их прозаическими правилами нельзя
            group, gpage = [], None
            for page, s in tables:
                if gpage is None:
                    gpage = page
                if page != gpage or sum(len(x) for x in group) > MAX_CHARS:
                    if group:
                        fh.write(json.dumps({
                            "id": f"{book}:{gpage}:t{n_chunks}",
                            "book": book, "page": gpage,
                            "heading": "таблица",
                            "text": "\n".join(group),
                        }, ensure_ascii=False) + "\n")
                        n_chunks += 1
                    group, gpage = [], page
                group.append(s)
            if group:
                fh.write(json.dumps({
                    "id": f"{book}:{gpage}:t{n_chunks}",
                    "book": book, "page": gpage,
                    "heading": "таблица",
                    "text": "\n".join(group),
                }, ensure_ascii=False) + "\n")
                n_chunks += 1

    size = OUT.stat().st_size / 1024 / 1024
    print(f"кусков: {n_chunks}   → {OUT}  ({size:.1f} МБ)")


if __name__ == "__main__":
    main()

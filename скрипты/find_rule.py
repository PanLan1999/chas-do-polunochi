#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Поиск по индексу книг с указанием печатной страницы.

Нужен, чтобы подтверждать ссылки на правила, а не приводить страницу по памяти.

    python скрипты/find_rule.py "smartgun"
    python скрипты/find_rule.py "recognition grip" --book ultra
    python скрипты/find_rule.py "Guns \\(Pistol\\)" --context 2

Индекс собирается скриптом скрипты/index_books.py.
Не нашёл — значит ссылку помечаем [НЕ НАЙДЕНО], а не выдумываем номер.
"""
import re, sys, argparse
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
IDX = ROOT / "аудит" / "books_index"

ap = argparse.ArgumentParser(add_help=True)
ap.add_argument("pattern", help="регулярное выражение или текст")
ap.add_argument("--book", default="", help="фильтр по имени книги, подстрока")
ap.add_argument("--context", type=int, default=0, help="строк контекста вокруг совпадения")
ap.add_argument("--limit", type=int, default=40, help="максимум совпадений")
ap.add_argument("--fixed", action="store_true", help="искать как обычный текст, не регулярку")
a = ap.parse_args()

if not IDX.is_dir():
    sys.exit(f"нет индекса {IDX} — собери его: python скрипты/index_books.py")

pat = re.escape(a.pattern) if a.fixed else a.pattern
try:
    rx = re.compile(pat, re.I)
except re.error as e:
    sys.exit(f"кривое регулярное выражение: {e}")

# маркер может нести пометку «(номер восстановлен)» — якорь на конец строки нельзя
PAGE = re.compile(r"^=== стр\. (-?\d+) ===")
found = 0

for f in sorted(IDX.glob("*.txt")):
    if a.book.lower() not in f.stem.lower():
        continue
    page = None
    lines = f.read_text(encoding="utf-8").split("\n")
    for i, line in enumerate(lines):
        m = PAGE.match(line)
        if m:
            page = int(m.group(1))
            continue
        if rx.search(line):
            found += 1
            if found > a.limit:
                print(f"\n… обрезано на {a.limit}, уточни запрос или подними --limit")
                sys.exit(0)
            print(f"\n{f.stem}  стр. {page}")
            lo = max(0, i - a.context)
            hi = min(len(lines), i + a.context + 1)
            for j in range(lo, hi):
                if PAGE.match(lines[j]):
                    continue
                mark = ">" if j == i else " "
                print(f"  {mark} {lines[j].strip()[:150]}")

print(f"\nсовпадений: {found}")
if not found:
    print("[НЕ НАЙДЕНО] — ссылку на страницу не выдумывать")

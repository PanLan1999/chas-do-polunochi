#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Собирает весь сеттинг в один файл для чтения и печати.

Это ЧИТАЛЬНАЯ СБОРКА, а не рабочий файл. Править её бессмысленно —
она перезаписывается при каждом запуске. Правки идут в исходные файлы.

  python3 скрипты/build_book.py                 → build/kniga.md
  python3 скрипты/build_book.py --only лор      → только лор
  pandoc build/kniga.md -o build/kniga.pdf      → PDF, если нужен
"""
import sys, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ORDER = ["лор", "правила", "каталог", "нетран"]
only = None
if "--only" in sys.argv:
    only = sys.argv[sys.argv.index("--only") + 1].split(",")

parts = [f"# Час до Полуночи\n\n*Читальная сборка от "
         f"{datetime.date.today():%d.%m.%Y}. Не редактировать: файл собирается "
         f"скриптом из исходников. Правки вносить в исходные файлы.*\n"]

for folder in ORDER:
    if only and folder not in only:
        continue
    d = ROOT / folder
    if not d.is_dir():
        continue
    parts.append(f"\n\n---\n\n# Часть: {folder}\n")
    for f in sorted(d.rglob("*.md")):
        if f.name.startswith("_"):
            continue
        parts.append(f"\n\n<!-- источник: {f.relative_to(ROOT)} -->\n\n")
        parts.append(f.read_text(encoding="utf-8").strip())

out = ROOT / "build" / "kniga.md"
out.parent.mkdir(exist_ok=True)
text = "\n".join(parts)
out.write_text(text, encoding="utf-8")
print(f"собрано: {out}  ({len(text):,} знаков)".replace(",", " "))

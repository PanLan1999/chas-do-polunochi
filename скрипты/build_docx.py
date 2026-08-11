#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Собирает сеттинг в DOCX для соавтора, который не читает markdown.

    python скрипты/build_docx.py                 → build/kniga.docx
    python скрипты/build_docx.py --only лор      → только лор
    python скрипты/build_docx.py --only лор,правила

Это ЧИТАЛЬНАЯ СБОРКА. Править .docx бессмысленно: он перезаписывается
при каждом запуске, а правки надо вносить в исходные .md.

Нужен pandoc: winget install JohnMacFarlane.Pandoc
"""
import sys, subprocess, shutil, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BUILD = ROOT / "build"

only_arg = []
if "--only" in sys.argv:
    only_arg = ["--only", sys.argv[sys.argv.index("--only") + 1]]

if not shutil.which("pandoc"):
    sys.exit("нет pandoc. Поставить:  winget install JohnMacFarlane.Pandoc\n"
             "После установки открыть терминал заново — PATH обновляется "
             "только в новых процессах.")

# 1. собрать markdown тем же скриптом, что и обычно
r = subprocess.run([sys.executable, str(ROOT / "скрипты" / "build_book.py")] + only_arg,
                   capture_output=True, text=True, encoding="utf-8")
print(r.stdout.strip() or r.stderr.strip())
if r.returncode:
    sys.exit("build_book.py упал, DOCX не собран")

src = BUILD / "kniga.md"
if not src.exists():
    sys.exit(f"нет {src}")


def widen_tables(text):
    """Выравнивает ширину таблиц под самую широкую строку.

    В исходниках таблицы оформлены так:

        | **Пистолеты** |          <- заголовок в одну колонку
        | --- |                    <- разделитель в одну колонку
        | TL | Weapon | Dmg | ...  <- а данные в четырнадцать

    GFM обрезает строки до числа колонок заголовка, и от статблока остаётся
    одно слово. Поэтому заголовок и разделитель добиваются пустыми ячейками
    до ширины самой длинной строки блока. Источники при этом не трогаются:
    в markdown они читаются нормально, ломается только конвертация."""
    lines = text.split("\n")
    out, i = [], 0
    fixed = 0
    while i < len(lines):
        if not lines[i].lstrip().startswith("|"):
            out.append(lines[i]); i += 1
            continue
        j = i
        while j < len(lines) and lines[j].lstrip().startswith("|"):
            j += 1
        block = lines[i:j]
        widths = [len([c for c in ln.strip().strip("|").split("|")]) for ln in block]
        w = max(widths)
        if min(widths) < w:
            fixed += 1
            new = []
            for k, ln in enumerate(block):
                cells = [c for c in ln.strip().strip("|").split("|")]
                if len(cells) < w:
                    pad = " --- " if set(ln.replace("|", "").strip()) <= set("-: ") else " "
                    cells += [pad] * (w - len(cells))
                new.append("|" + "|".join(cells) + "|")
            block = new
        out.extend(block); i = j
    if fixed:
        print(f"выровнено таблиц: {fixed}")
    return "\n".join(out)


src_fixed = BUILD / "kniga.pandoc.md"
src_fixed.write_text(widen_tables(src.read_text(encoding="utf-8")), encoding="utf-8")
src = src_fixed

suffix = "-" + only_arg[1].replace(",", "-") if only_arg else ""
out = BUILD / f"kniga{suffix}.docx"

# 2. markdown -> docx
#    gfm нужен ради таблиц с вертикальными чертами: в них живут статблоки.
#    Сноски и «умные» кавычки включены отдельно, gfm их сам не даёт.
#    tex_math_dollars ОБЯЗАТЕЛЬНО выключить: в тексте всюду цены вида $540,
#    и pandoc принимает пару долларов за формулу, съедая текст между ними.
cmd = [
    "pandoc", str(src),
    "-f", "gfm+footnotes+smart-tex_math_dollars",
    "-t", "docx",
    "-o", str(out),
    "--toc", "--toc-depth=2",
    "--metadata", "title=Час до полуночи",
    "--metadata", "subtitle=Сеттинг для GURPS 4e",
    "--metadata", f"date={datetime.date.today():%d.%m.%Y}",
    "--metadata", "lang=ru-RU",
    "--resource-path", str(ROOT),
]
ref = ROOT / "скрипты" / "reference.docx"
if ref.exists():                 # необязательный шаблон оформления
    cmd += ["--reference-doc", str(ref)]

r = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8")
if r.returncode:
    print(r.stderr.strip()[:2000])
    sys.exit("pandoc не справился")
if r.stderr.strip():
    print("предупреждения pandoc:")
    print(r.stderr.strip()[:1000])

size = out.stat().st_size / 1024
print(f"собрано: {out}  ({size:,.0f} КБ)".replace(",", " "))
print("Файл читальный: правки вносить в исходные .md, а не в него.")

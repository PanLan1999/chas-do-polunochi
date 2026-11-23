# -*- coding: utf-8 -*-
"""Генератор руководства по погоням в формате .docx.

Источник — `правила/08-pogoni.md` (решение 0099). Скрипт ничего не
сочиняет: он переводит markdown в ту же журнальную вёрстку, что и
`render_netran_guide.py`, — две колонки, врезки, широкие таблицы на всю
полосу. Весь разбор markdown берётся оттуда, здесь только пути и шапка.

Правки текста вносятся в .md и только в него. Файл .docx перезаписывается
при каждом запуске, править его бессмысленно.

Запуск:  python скрипты/render_pogoni_guide.py
Выход:   издания/Погони-руководство.docx
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from docx.enum.text import WD_ALIGN_PARAGRAPH  # noqa: E402

import render_netran_guide as R  # noqa: E402
from pyramid_layout import GREY, doc, finish, para  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "правила" / "08-pogoni.md"
OUT = ROOT / "издания" / "Погони-руководство.docx"

R.KICKER = "ПРАВИЛА  ·  GURPS 4e  ·  ACTION 2 / ACTION 6 / ACTION 9 / PYRAMID 3-23, 3-53, 3-112"
R.BACK_TO_COLS = True
R.MIN_COL = 6
FOOTER = "ЧАС ДО ПОЛУНОЧИ  ·  ПОГОНИ  ·  "


def main():
    if not SRC.exists():
        sys.exit(f"нет {SRC}")
    R.render(SRC.read_text(encoding="utf-8"))
    para(
        "Источник этого документа — правила/08-pogoni.md. "
        "Каждое правило сверено с печатной страницей через аудит/books_index/; "
        "правки — только в .md и через решения/.",
        size=8.5, color=GREY, italic=True, align=WD_ALIGN_PARAGRAPH.CENTER,
    )
    R.paint_not_found(doc)
    finish(OUT, footer_text=FOOTER)
    print(f"OK: {OUT}  ({OUT.stat().st_size / 1024:,.0f} КБ)".replace(",", " "))


if __name__ == "__main__":
    main()

# -*- coding: utf-8 -*-
"""Генератор редакторского отчёта по книге в формате .docx.

Источник — `аудит/otchet-redaktura-knigi.md`. Скрипт ничего не сочиняет:
он переводит markdown отчёта в ту же журнальную вёрстку, что и
`render_netran_guide.py`, — две колонки, врезки, широкие таблицы на всю
полосу. Весь разбор markdown берётся оттуда, здесь только пути и шапка.

Правки текста вносятся в .md и только в него. Файл .docx перезаписывается
при каждом запуске, править его бессмысленно.

Запуск:  python скрипты/render_redaktura.py
Выход:   издания/Редактура-книги.docx
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from docx.enum.text import WD_ALIGN_PARAGRAPH  # noqa: E402

import render_netran_guide as R  # noqa: E402
from pyramid_layout import GREY, doc, finish, para  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "аудит" / "otchet-redaktura-knigi.md"
OUT = ROOT / "издания" / "Редактура-книги.docx"

R.KICKER = "РЕДАКТУРА  ·  ЧАС ДО ПОЛУНОЧИ  ·  РЕДАКЦИЯ PDF ОТ 17 СЕНТЯБРЯ"
R.BACK_TO_COLS = True
R.MIN_COL = 6
FOOTER = "ЧАС ДО ПОЛУНОЧИ  ·  РЕДАКТУРА  ·  "


def main():
    if not SRC.exists():
        sys.exit(f"нет {SRC}")
    R.render(SRC.read_text(encoding="utf-8"))
    para(
        "Источник этого документа — аудит/otchet-redaktura-knigi.md. "
        "Структура GURPS Cyberpunk 3e приведена по памяти как редакторский "
        "ориентир: книги нет в books/, правилами она не является.",
        size=8.5, color=GREY, italic=True, align=WD_ALIGN_PARAGRAPH.CENTER,
    )
    R.paint_not_found(doc)
    finish(OUT, footer_text=FOOTER)
    print(f"OK: {OUT}  ({OUT.stat().st_size / 1024:,.0f} КБ)".replace(",", " "))


if __name__ == "__main__":
    main()

# -*- coding: utf-8 -*-
"""Генератор черновика «Поцелуй» в формате .docx — семь имплантов на выбор.

Источник — `каталог/хром/_draft-poceluy.md`. Скрипт ничего не сочиняет:
он отрезает от черновика хвост для технического автора (всё, что ниже
заголовка `# Для технического автора`) и отдаёт остальное в журнальную
вёрстку из `render_netran_guide.py`.

Правки текста вносятся в .md и только туда. Файл .docx перезаписывается
при каждом запуске, править его бессмысленно.

Запуск:  python скрипты/render_poceluy.py
Выход:   издания/Поцелуй-варианты.docx
"""

import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from docx.enum.text import WD_ALIGN_PARAGRAPH  # noqa: E402

import render_netran_guide as R  # noqa: E402
from pyramid_layout import GREY, doc, finish, keep_with_next, para  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "каталог" / "хром" / "_draft-poceluy.md"
OUT = ROOT / "издания" / "Поцелуй-варианты.docx"

# только заголовок в начале строки: та же фраза стоит в шапке-комментарии
STOP = re.compile(r"^# Для технического автора\s*$", re.M)

R.KICKER = "КАТАЛОГ ХРОМА  ·  ЧЕРНОВИК НА ВЫБОР  ·  ЛОС-АНДЖЕЛЕС, 2121"
R.BACK_TO_COLS = True
# при 6 колонка «Очки» в сводке рвётся по слогам
R.MIN_COL = 8
FOOTER = "ЧАС ДО ПОЛУНОЧИ  ·  ПОЦЕЛУЙ  ·  "


def extract(text):
    """Всё до раздела для технического автора."""
    m = STOP.search(text)
    if not m:
        sys.exit(f"нет раздела «# Для технического автора» в {SRC}")
    return text[:m.start()].rstrip()


def typeset(text):
    """Типографика для бумаги; сам .md не трогается.

    Пробел внутри числа («$60 100») — неразрывный, иначе сумма рвётся
    по строкам. Дефис перед числом в книжных цитатах («-40%») — знак
    минуса: после дефиса Word переносит строку, после минуса — нет."""
    text = re.sub(r"(?<=\d) (?=\d{3}\b)", " ", text)
    return re.sub(r"(?<=[\s(])-(?=\d)", "−", text)


def keep_short_tables():
    """Короткая таблица — одним куском, не разрываясь между колонками.

    cantSplit из pyramid_layout держит вместе только строку, а не таблицу:
    шансы устоять разъезжались на две колонки. Врезки — таблицы в одну
    строку — сюда не попадают."""
    for tbl in doc.tables:
        if 1 < len(tbl.rows) <= 9:
            for row in tbl.rows[:-1]:
                for cell in row.cells:
                    for par in cell.paragraphs:
                        keep_with_next(par)


def main():
    if not SRC.exists():
        sys.exit(f"нет {SRC}")
    R.render(typeset(extract(SRC.read_text(encoding="utf-8"))))
    keep_short_tables()
    para(
        "Источник этого документа — каталог/хром/_draft-poceluy.md. "
        "Проза и лор сгенерированы и не прошли ручную правку голоса; "
        "цифры сверены с книгами через аудит/books_index/. "
        "Правки вносятся в .md и только в него.",
        size=8.5, color=GREY, italic=True, align=WD_ALIGN_PARAGRAPH.CENTER,
    )
    R.paint_not_found(doc)
    finish(OUT, footer_text=FOOTER)
    print(f"OK: {OUT}  ({OUT.stat().st_size / 1024:,.0f} КБ)".replace(",", " "))


if __name__ == "__main__":
    main()

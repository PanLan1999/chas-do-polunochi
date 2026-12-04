# -*- coding: utf-8 -*-
"""Генератор квенты Мосола в формате .docx.

Источник — `персонажи/mosol-kventa.md`. Скрипт ничего не сочиняет и текст
не редактирует: снимает служебную шапку, собирает обложку из заголовка
и курсивной врезки «Записано с его слов…», а монолог отдаёт в журнальную
вёрстку из `render_netran_guide.py`, как это делает `render_chvk_kitay.py`.

Общий разбор там не годится целиком по двум причинам: он не знает
YAML-шапки и печатает её строки абзацами, а обложку строит из одной
строки после заголовка и пропускает всё до первого «###». Поэтому
обложка собирается здесь, а разбору уходит только монолог.

Правки текста вносятся в `персонажи/mosol-kventa.md` и только туда. Файл
.docx перезаписывается при каждом запуске, править его бессмысленно.

Запуск:  python скрипты/render_mosol_kventa.py
Выход:   издания/Мосол-квента.docx
"""

import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from docx.enum.text import WD_ALIGN_PARAGRAPH  # noqa: E402

import render_netran_guide as R  # noqa: E402
from pyramid_layout import (  # noqa: E402
    GREY, HEX_ACCENT, cols, doc, finish, par_border, para,
)

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "персонажи" / "mosol-kventa.md"
OUT = ROOT / "издания" / "Мосол-квента.docx"

R.KICKER = "КВЕНТА  ·  GURPS 4e  ·  КАЛИФОРНИЯ, 2121"
R.BACK_TO_COLS = True
FOOTER = "ЧАС ДО ПОЛУНОЧИ  ·  МОСОЛ  ·  "
SUBTITLE = "Дэйл Кроу  ·  черновик, требует ручной правки голоса"

FRONT = re.compile(r"\A---\n.*?\n---\n", re.S)
TITLE = re.compile(r"^# (.+)$", re.M)
LEAD = re.compile(r"\A\s*\*([^*]+)\*\s*\n")


def split_source(text):
    """Разобрать файл на заголовок, врезку, монолог и концовку."""
    text = FRONT.sub("", R.COMMENT.sub("", text).lstrip())

    title = TITLE.search(text)
    if not title:
        sys.exit(f"нет заголовка «# …» в {SRC}")
    rest = text[title.end():]

    lead = LEAD.match(rest)
    if not lead:
        sys.exit(f"нет курсивной врезки после заголовка в {SRC}")
    body = rest[lead.end():]

    # Концовка отделена последней чертой «---»: её верстаем отдельно,
    # общий разбор черты просто выбрасывает.
    main, _, coda = body.rpartition("\n---\n")
    if not main.strip():
        main, coda = body, ""

    return (
        title.group(1).strip(),
        " ".join(line.strip() for line in lead.group(1).splitlines()),
        main,
        coda,
    )


def paragraphs(text):
    """Абзацы markdown: строки, склеенные до пустой строки."""
    return [" ".join(s.strip() for s in chunk.splitlines())
            for chunk in re.split(r"\n\s*\n", text) if chunk.strip()]


def main():
    if not SRC.exists():
        sys.exit(f"нет {SRC}")
    # Неразрывный пробел перед тире: по правилам набора тире не начинает
    # строку, а в узкой колонке Word переносит его туда то и дело.
    text = re.sub(r" —(?=\s)", " —", SRC.read_text(encoding="utf-8"))
    title, lead, body, coda = split_source(text)

    R.cover(title, SUBTITLE, lead)
    R.render(body)

    # Пропуски из одиночных точек — паузы рассказчика. В выключке
    # по ширине точка у левого края читается как опечатка, ставим по центру.
    for par in doc.paragraphs:
        if par.text.strip() == ".":
            par.alignment = WD_ALIGN_PARAGRAPH.CENTER

    # Концовка крупнее и без выключки по ширине: в узкой колонке
    # 10,5 пункта по ширине растягивают пробелы на полслова.
    for n, text in enumerate(paragraphs(coda)):
        par = para(R.clean(text), size=10.5, before=10 if n == 0 else 0,
                   after=4, align=WD_ALIGN_PARAGRAPH.LEFT)
        if n == 0:
            par_border(par, "top", size=8, color=HEX_ACCENT, space=8)

    # Разрыв раздела в конце заставляет Word выровнять колонки последней
    # страницы, иначе правая колонка остаётся пустой.
    cols(1)
    para(
        "Источник этого документа — персонажи/mosol-kventa.md. "
        "Текст сгенерирован и не прошёл ручную правку голоса; "
        "правки вносятся в .md и только в него.",
        size=8.5, color=GREY, italic=True, before=10,
        align=WD_ALIGN_PARAGRAPH.CENTER,
    )
    finish(OUT, footer_text=FOOTER)
    print(f"OK: {OUT}  ({OUT.stat().st_size / 1024:,.0f} КБ)".replace(",", " "))


if __name__ == "__main__":
    main()

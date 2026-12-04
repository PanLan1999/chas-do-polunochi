# -*- coding: utf-8 -*-
"""Генератор статьи о китайских ЧВК в формате .docx.

Источник — `лор/07-chvk.md`, из него вырезаются два блока: XDEFENCE и
DAO-TECH. Скрипт ничего не сочиняет и текст не редактирует: он берёт
кусок лора между заголовком `## XDEFENCE` и следующей записью каталога,
приклеивает обложку и отдаёт в журнальную вёрстку из
`render_netran_guide.py`.

Правки текста вносятся в `лор/07-chvk.md` и только туда. Файл .docx
перезаписывается при каждом запуске, править его бессмысленно.

Запуск:  python скрипты/render_chvk_kitay.py
Выход:   издания/ЧВК-Китай.docx
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from docx.enum.text import WD_ALIGN_PARAGRAPH  # noqa: E402

import render_netran_guide as R  # noqa: E402
from pyramid_layout import GREY, doc, finish, para  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "лор" / "07-chvk.md"
OUT = ROOT / "издания" / "ЧВК-Китай.docx"

START = "## XDEFENCE"
STOP = "**ZAPMAN GROUP"

R.KICKER = "ЛОР  ·  ЧАСТНЫЕ ВОЕННЫЕ КОМПАНИИ  ·  КИТАЙ, 2121"
R.BACK_TO_COLS = True
R.MIN_COL = 6
FOOTER = "ЧАС ДО ПОЛУНОЧИ  ·  ЧВК КИТАЯ  ·  "

COVER = """# Две китайские армии

Обе носят китайские имена и обе продают силу. На этом сходство
заканчивается: одна выросла из заводского отдела испытаний, вторая —
из распроданного министерства обороны. В Окснарде их терминалы стоят
вплотную, и за двадцать лет соседства у них не было ни одного
совместного контракта.

### XDEFENCE и DAO-TECH — черновик, требует ручной правки голоса

"""


def extract(text):
    """Вырезать из каталога ЧВК два китайских блока."""
    if START not in text:
        sys.exit(f"нет блока {START!r} в {SRC}")
    body = text.split(START, 1)[1]
    body = body.split(STOP, 1)[0] if STOP in body else body
    return START + body.rstrip()


def main():
    if not SRC.exists():
        sys.exit(f"нет {SRC}")
    R.render(COVER + extract(SRC.read_text(encoding="utf-8")))
    para(
        "Источник этого документа — лор/07-chvk.md. "
        "Текст сгенерирован и не прошёл ручную правку голоса; "
        "правки вносятся в .md и только в него.",
        size=8.5, color=GREY, italic=True, align=WD_ALIGN_PARAGRAPH.CENTER,
    )
    R.paint_not_found(doc)
    finish(OUT, footer_text=FOOTER)
    print(f"OK: {OUT}  ({OUT.stat().st_size / 1024:,.0f} КБ)".replace(",", " "))


if __name__ == "__main__":
    main()

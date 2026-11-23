# -*- coding: utf-8 -*-
"""Вёрстка «под статью из Pyramid» для .docx: две колонки, врезки, таблицы.

Модуль держит один документ (`doc`) и набор функций, которые в него пишут:

    cols(n)                     переключить 1 / 2 колонки
    h1/h2/h3(text[, sub])       заголовки
    para(text, ...)             абзац; поддерживает **жирный**, *курсив*, `моно`
    bullet(text)                маркированный пункт
    numbered(n, text)           нумерованный пункт
    table(headers, rows, ...)   таблица с шапкой и зеброй
    box(title, lines, kind=)    врезка: note / warn / example
    formula(lines)              моноширинный блок с формулой
    pull_quote(text)            выносная цитата
    finish(path)                дописать колонтитулы и сохранить

Строки во врезке — либо обычный текст, либо кортеж ("h", заголовок)
или ("b", пункт списка).

Выделено из скрипты/render_hrom_guide.py при переносе руководства на «Хром 2.0»
(решение 0045), чтобы генератор не тащил вёрстку в себе. Первый потребитель —
скрипты/render_hrom3_guide.py.
"""

import re
from pathlib import Path

from docx import Document
from docx.enum.section import WD_SECTION
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Mm, Pt, RGBColor

# ─────────────────────────────────────────────────────────────────────────────
# Палитра и шрифты
# ─────────────────────────────────────────────────────────────────────────────

ACCENT = RGBColor(0xA3, 0x16, 0x21)      # тёмно-красный, заголовки
INK = RGBColor(0x1A, 0x1A, 0x1A)         # основной текст
GREY = RGBColor(0x5A, 0x5A, 0x5A)        # подписи
WHITE = RGBColor(0xFF, 0xFF, 0xFF)

HEX_HEADROW = "2B2B2B"                   # шапка таблицы
HEX_BOX = "F1EDE6"                       # врезка
HEX_FORMULA = "E8E4DC"                   # блок формулы
HEX_ALT = "F7F5F1"                       # чередование строк
HEX_ACCENT = "A31621"

BODY = "Georgia"
HEAD = "Trebuchet MS"
MONO = "Consolas"

PAGE_W = 210.0
MARGIN = 14.0
GUTTER = 7.0
W_FULL = PAGE_W - 2 * MARGIN                       # 182 мм
W_COL = (W_FULL - GUTTER) / 2                      # 87.5 мм

doc = Document()
CUR = {"cols": 1}

# ─────────────────────────────────────────────────────────────────────────────
# Низкоуровневые помощники
# ─────────────────────────────────────────────────────────────────────────────


def _shade(el, hexcolor):
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear")
    shd.set(qn("w:color"), "auto")
    shd.set(qn("w:fill"), hexcolor)
    el.append(shd)


def shade_cell(cell, hexcolor):
    _shade(cell._tc.get_or_add_tcPr(), hexcolor)


def shade_par(par, hexcolor):
    _shade(par._p.get_or_add_pPr(), hexcolor)


def cell_borders(cell, **kwargs):
    """kwargs: top/bottom/left/right = (size_eighths_pt, hexcolor) или None."""
    tcPr = cell._tc.get_or_add_tcPr()
    borders = OxmlElement("w:tcBorders")
    for edge in ("top", "left", "bottom", "right"):
        spec = kwargs.get(edge, "keep")
        if spec == "keep":
            continue
        el = OxmlElement(f"w:{edge}")
        if spec is None:
            el.set(qn("w:val"), "nil")
        else:
            size, color = spec
            el.set(qn("w:val"), "single")
            el.set(qn("w:sz"), str(size))
            el.set(qn("w:color"), color)
        borders.append(el)
    tcPr.append(borders)


def par_border(par, edge="top", size=12, color=HEX_ACCENT, space=2):
    pPr = par._p.get_or_add_pPr()
    pbdr = pPr.find(qn("w:pBdr"))
    if pbdr is None:
        pbdr = OxmlElement("w:pBdr")
        pPr.append(pbdr)
    el = OxmlElement(f"w:{edge}")
    el.set(qn("w:val"), "single")
    el.set(qn("w:sz"), str(size))
    el.set(qn("w:space"), str(space))
    el.set(qn("w:color"), color)
    pbdr.append(el)


def keep_with_next(par):
    pPr = par._p.get_or_add_pPr()
    el = OxmlElement("w:keepNext")
    pPr.append(el)


def set_cell_margins(table, top=30, bottom=30, left=70, right=70):
    tblPr = table._tbl.tblPr
    mar = OxmlElement("w:tblCellMar")
    for name, val in (("top", top), ("left", left), ("bottom", bottom), ("right", right)):
        el = OxmlElement(f"w:{name}")
        el.set(qn("w:w"), str(val))
        el.set(qn("w:type"), "dxa")
        mar.append(el)
    tblPr.append(mar)


def no_split(table):
    """Запретить разрыв строк таблицы между колонками и страницами."""
    for row in table.rows:
        trPr = row._tr.get_or_add_trPr()
        el = OxmlElement("w:cantSplit")
        trPr.append(el)


def repeat_header(table):
    """Повторять шапку при переносе таблицы на новую полосу."""
    trPr = table.rows[0]._tr.get_or_add_trPr()
    el = OxmlElement("w:tblHeader")
    trPr.append(el)


def set_columns(section, num):
    sectPr = section._sectPr
    cols = sectPr.find(qn("w:cols"))
    if cols is None:
        cols = OxmlElement("w:cols")
        sectPr.append(cols)
    cols.set(qn("w:num"), str(num))
    cols.set(qn("w:space"), str(int(GUTTER * 56.7)))
    cols.set(qn("w:equalWidth"), "1")


def cols(n):
    """Переключить число колонок текущего потока."""
    if CUR["cols"] == n:
        return
    section = doc.add_section(WD_SECTION.CONTINUOUS)
    set_columns(section, n)
    CUR["cols"] = n


def avail_width():
    return W_FULL if CUR["cols"] == 1 else W_COL


# ─────────────────────────────────────────────────────────────────────────────
# Инлайн-разметка: **жирный**, *курсив*, `моно`
# ─────────────────────────────────────────────────────────────────────────────

TOKEN = re.compile(r"(\*\*.+?\*\*|\*[^*]+?\*|`[^`]+?`)")


def add_runs(par, text, font=BODY, size=9.5, color=INK, bold=False, italic=False):
    for part in TOKEN.split(text):
        if not part:
            continue
        if part.startswith("**") and part.endswith("**"):
            run = par.add_run(part[2:-2])
            run.bold = True
            run.italic = italic
        elif part.startswith("`") and part.endswith("`"):
            run = par.add_run(part[1:-1])
            run.font.name = MONO
            run.font.size = Pt(size - 1)
            run.bold = bold
            run.font.color.rgb = color
            continue
        elif part.startswith("*") and part.endswith("*"):
            run = par.add_run(part[1:-1])
            run.italic = True
            run.bold = bold
        else:
            run = par.add_run(part)
            run.bold = bold
            run.italic = italic
        run.font.name = font
        run.font.size = Pt(size)
        run.font.color.rgb = color


def para(
    text="",
    size=9.5,
    font=BODY,
    color=INK,
    bold=False,
    italic=False,
    before=0,
    after=3,
    align=WD_ALIGN_PARAGRAPH.JUSTIFY,
    indent=0,
    line=1.05,
    container=None,
):
    holder = container if container is not None else doc
    par = holder.add_paragraph()
    par.paragraph_format.space_before = Pt(before)
    par.paragraph_format.space_after = Pt(after)
    par.paragraph_format.line_spacing = line
    par.alignment = align
    if indent:
        par.paragraph_format.left_indent = Mm(indent)
    if text:
        add_runs(par, text, font=font, size=size, color=color, bold=bold, italic=italic)
    return par


def h1(text, sub=None):
    cols(1)
    par = para(
        text.upper(),
        size=17,
        font=HEAD,
        color=ACCENT,
        bold=True,
        before=12,
        after=1,
        align=WD_ALIGN_PARAGRAPH.LEFT,
    )
    par_border(par, "top", size=18, color=HEX_ACCENT, space=4)
    keep_with_next(par)
    if sub:
        p2 = para(
            sub,
            size=9.5,
            font=HEAD,
            color=GREY,
            italic=True,
            after=6,
            align=WD_ALIGN_PARAGRAPH.LEFT,
        )
        keep_with_next(p2)
    cols(2)


def h2(text):
    par = para(
        text,
        size=11.5,
        font=HEAD,
        color=ACCENT,
        bold=True,
        before=8,
        after=2,
        align=WD_ALIGN_PARAGRAPH.LEFT,
    )
    keep_with_next(par)
    return par


def h3(text):
    par = para(
        text,
        size=9.5,
        font=HEAD,
        color=INK,
        bold=True,
        before=6,
        after=1,
        align=WD_ALIGN_PARAGRAPH.LEFT,
    )
    keep_with_next(par)
    return par


def bullet(text, size=9.5, container=None, indent=4.5):
    par = para(
        "",
        size=size,
        after=1.5,
        align=WD_ALIGN_PARAGRAPH.LEFT,
        indent=indent,
        container=container,
    )
    par.paragraph_format.first_line_indent = Mm(-3.2)
    run = par.add_run("■  ")
    run.font.name = HEAD
    run.font.size = Pt(size - 2.5)
    run.font.color.rgb = ACCENT
    add_runs(par, text, size=size)
    return par


def numbered(n, text, size=9.5):
    par = para("", size=size, after=1.5, align=WD_ALIGN_PARAGRAPH.LEFT, indent=5)
    par.paragraph_format.first_line_indent = Mm(-5)
    run = par.add_run(f"{n}. ")
    run.font.name = HEAD
    run.font.size = Pt(size)
    run.bold = True
    run.font.color.rgb = ACCENT
    add_runs(par, text, size=size)
    return par


# ─────────────────────────────────────────────────────────────────────────────
# Таблицы
# ─────────────────────────────────────────────────────────────────────────────


def table(headers, rows, widths=None, size=8.0, caption=None, zebra=True):
    """widths — список долей (сумма произвольная) либо None."""
    total = avail_width()
    ncol = len(headers)
    if widths is None:
        widths = [1] * ncol
    ssum = float(sum(widths))
    mm = [total * w / ssum for w in widths]

    tbl = doc.add_table(rows=1, cols=ncol)
    tbl.style = "Table Grid"
    tbl.alignment = WD_TABLE_ALIGNMENT.LEFT
    tbl.autofit = False
    set_cell_margins(tbl)

    hdr = tbl.rows[0]
    hdr.cells[0].paragraphs[0]  # noqa
    for i, text in enumerate(headers):
        cell = hdr.cells[i]
        shade_cell(cell, HEX_HEADROW)
        par = cell.paragraphs[0]
        par.paragraph_format.space_before = Pt(1)
        par.paragraph_format.space_after = Pt(1)
        par.alignment = WD_ALIGN_PARAGRAPH.LEFT
        add_runs(par, text, font=HEAD, size=size, color=WHITE, bold=True)

    for r, row in enumerate(rows):
        cells = tbl.add_row().cells
        for i, text in enumerate(row):
            cell = cells[i]
            if zebra and r % 2 == 1:
                shade_cell(cell, HEX_ALT)
            par = cell.paragraphs[0]
            par.paragraph_format.space_before = Pt(0.8)
            par.paragraph_format.space_after = Pt(0.8)
            par.paragraph_format.line_spacing = 1.0
            par.alignment = WD_ALIGN_PARAGRAPH.LEFT
            add_runs(par, str(text), size=size)

    for row in tbl.rows:
        for i, cell in enumerate(row.cells):
            cell.width = Mm(mm[i])

    repeat_header(tbl)
    if len(rows) <= 8:
        # короткие таблицы не должны разрываться между колонками
        no_split(tbl)

    if caption:
        cap = para(
            caption,
            size=7.5,
            font=HEAD,
            color=GREY,
            italic=True,
            before=1.5,
            after=6,
            align=WD_ALIGN_PARAGRAPH.LEFT,
        )
        return tbl, cap
    para("", size=4, after=4)
    return tbl


# ─────────────────────────────────────────────────────────────────────────────
# Врезки и блоки
# ─────────────────────────────────────────────────────────────────────────────


def box(title, lines, kind="note", title_size=9):
    """kind: note (серая), warn (красная полоса), example (пример на полях).

    title_size поднимают, когда заголовок врезки должен кричать: так набрана
    пометка «НЕ НАЙДЕНО» в руководстве по нетрану."""
    tbl = doc.add_table(rows=1, cols=1)
    tbl.alignment = WD_TABLE_ALIGNMENT.LEFT
    tbl.autofit = False
    set_cell_margins(tbl, top=90, bottom=90, left=120, right=120)
    cell = tbl.rows[0].cells[0]
    cell.width = Mm(avail_width())
    shade_cell(cell, HEX_BOX)
    cell_borders(
        cell,
        left=(24, HEX_ACCENT) if kind != "note" else (24, "8C8C8C"),
        top=(4, "C9C2B6"),
        bottom=(4, "C9C2B6"),
        right=(4, "C9C2B6"),
    )

    first = cell.paragraphs[0]
    first.paragraph_format.space_after = Pt(3)
    first.alignment = WD_ALIGN_PARAGRAPH.LEFT
    add_runs(first, title.upper(), font=HEAD, size=title_size, color=ACCENT, bold=True)

    for item in lines:
        if isinstance(item, tuple):
            mode, text = item
        else:
            mode, text = "p", item
        if mode == "b":
            bullet(text, size=8.5, container=cell, indent=4)
        elif mode == "h":
            par = cell.add_paragraph()
            par.paragraph_format.space_before = Pt(4)
            par.paragraph_format.space_after = Pt(1)
            add_runs(par, text, font=HEAD, size=8.5, color=INK, bold=True)
        else:
            par = cell.add_paragraph()
            par.paragraph_format.space_after = Pt(3)
            par.paragraph_format.line_spacing = 1.02
            par.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
            add_runs(par, text, size=8.5)
    cell.paragraphs[-1].paragraph_format.space_after = Pt(0)
    no_split(tbl)
    para("", size=5, after=6)
    return tbl


def formula(lines, size=None):
    if size is None:
        # в узкой колонке моноширинный блок должен вмещать ~58 знаков
        size = 8.5 if CUR["cols"] == 1 else 7.8
    tbl = doc.add_table(rows=1, cols=1)
    tbl.alignment = WD_TABLE_ALIGNMENT.LEFT
    tbl.autofit = False
    set_cell_margins(tbl, top=70, bottom=70, left=100, right=80)
    cell = tbl.rows[0].cells[0]
    cell.width = Mm(avail_width())
    shade_cell(cell, HEX_FORMULA)
    cell_borders(cell, left=(18, "6B6B6B"), top=None, bottom=None, right=None)
    for i, line in enumerate(lines):
        par = cell.paragraphs[0] if i == 0 else cell.add_paragraph()
        par.paragraph_format.space_after = Pt(1)
        par.paragraph_format.space_before = Pt(0)
        par.paragraph_format.line_spacing = 1.0
        par.alignment = WD_ALIGN_PARAGRAPH.LEFT
        run = par.add_run(line)
        run.font.name = MONO
        run.font.size = Pt(size)
        run.font.color.rgb = INK
    no_split(tbl)
    para("", size=5, after=6)
    return tbl


def pull_quote(text):
    par = para(
        text,
        size=12,
        font=HEAD,
        color=ACCENT,
        bold=True,
        before=6,
        after=6,
        align=WD_ALIGN_PARAGRAPH.LEFT,
        line=1.0,
    )
    par_border(par, "top", size=8, color=HEX_ACCENT, space=3)
    par_border(par, "bottom", size=8, color=HEX_ACCENT, space=3)
    return par


# ─────────────────────────────────────────────────────────────────────────────
# Страница и колонтитул
# ─────────────────────────────────────────────────────────────────────────────

s0 = doc.sections[0]
s0.page_width = Mm(PAGE_W)
s0.page_height = Mm(297)
s0.left_margin = Mm(MARGIN)
s0.right_margin = Mm(MARGIN)
s0.top_margin = Mm(13)
s0.bottom_margin = Mm(13)
s0.footer_distance = Mm(8)
set_columns(s0, 1)

style = doc.styles["Normal"]
style.font.name = BODY
style.font.size = Pt(9.5)
style.paragraph_format.space_after = Pt(3)


FOOTER = {"text": "ЧАС ДО ПОЛУНОЧИ  ·  "}


def build_footer(section):
    footer = section.footer
    par = footer.paragraphs[0]
    par.alignment = WD_ALIGN_PARAGRAPH.CENTER
    par.paragraph_format.space_before = Pt(0)
    par_border(par, "top", size=6, color="C9C2B6", space=4)
    run = par.add_run(FOOTER["text"])
    run.font.name = HEAD
    run.font.size = Pt(7.5)
    run.font.color.rgb = GREY

    fld_begin = OxmlElement("w:fldChar")
    fld_begin.set(qn("w:fldCharType"), "begin")
    instr = OxmlElement("w:instrText")
    instr.set(qn("xml:space"), "preserve")
    instr.text = " PAGE "
    fld_end = OxmlElement("w:fldChar")
    fld_end.set(qn("w:fldCharType"), "end")
    page_run = par.add_run()
    page_run.font.name = HEAD
    page_run.font.size = Pt(7.5)
    page_run.font.color.rgb = GREY
    page_run._r.append(fld_begin)
    page_run._r.append(instr)
    page_run._r.append(fld_end)




def finish(path, footer_text=None):
    """Связать колонтитулы всех секций и сохранить документ."""
    if footer_text:
        FOOTER["text"] = footer_text
    build_footer(doc.sections[0])
    for section in doc.sections[1:]:
        section.footer.is_linked_to_previous = True
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    doc.save(path)
    return path

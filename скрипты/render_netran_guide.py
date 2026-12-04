# -*- coding: utf-8 -*-
"""Генератор руководства по нетрану в формате .docx.

Источник — `нетран/konsolnye-kovboi.md`, единственный файл раздела
(решение 0093). Скрипт ничего не сочиняет: он переводит markdown статьи
в журнальную вёрстку из `скрипты/pyramid_layout.py` — две колонки,
врезки, широкие таблицы на всю полосу.

Правки текста вносятся в .md и только в него. Файл .docx перезаписывается
при каждом запуске, править его бессмысленно.

Запуск:  python скрипты/render_netran_guide.py
Выход:   издания/Нетран-руководство.docx
"""

import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from docx.enum.text import WD_ALIGN_PARAGRAPH  # noqa: E402

from pyramid_layout import (  # noqa: E402
    ACCENT, GREY, HEAD, HEX_ACCENT, INK,
    box, bullet, cols, doc, finish, formula, h1, h2, h3, numbered,
    par_border, para, table,
)

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "нетран" / "konsolnye-kovboi.md"
OUT = ROOT / "издания" / "Нетран-руководство.docx"

L = WD_ALIGN_PARAGRAPH.LEFT

KICKER = "ПРАВИЛА КАМПАНИИ  ·  GURPS 4e  ·  КАЛИФОРНИЯ, 2121"
FOOTER = "ЧАС ДО ПОЛУНОЧИ  ·  НЕТРАН  ·  "

# ширина колонки в знаках: по ней решается, лезет таблица в две колонки
# или её надо разворачивать на всю полосу
NARROW_COLS = 3
NARROW_CHARS = 46

# Возврат в две колонки сразу после широкой таблицы, а не при следующем
# «#»-заголовке. Для Нетрана выключено — его вёрстка уже утверждена;
# руководство по погоням включает флаг у себя.
BACK_TO_COLS = False
# Нижняя граница веса колонки таблицы в знаках: узкие числовые столбцы
# («6d−1») при 4 рвутся на две строки в широких таблицах.
MIN_COL = 4

LINK = re.compile(r"\[([^\]]+)\]\([^)]+\)")
SEP_CELL = re.compile(r"^:?-{2,}:?$")
COMMENT = re.compile(r"<!--.*?-->", re.S)


# ─────────────────────────────────────────────────────────────────────────────
# Разбор markdown
# ─────────────────────────────────────────────────────────────────────────────


def clean(text):
    """Убрать ссылки — в бумаге они всё равно не кликаются."""
    return LINK.sub(r"\1", text).strip()


def is_table(line):
    return line.lstrip().startswith("|")


def is_rule(line):
    s = line.strip()
    return len(s) >= 3 and set(s) == {"-"}


def is_bullet(line):
    return re.match(r"^\s*[-*]\s+\S", line) is not None


def is_numbered(line):
    return re.match(r"^\s*\d+\.\s+\S", line) is not None


def starts_block(line):
    return (not line.strip() or line.startswith(("#", ">", "```"))
            or is_table(line) or is_rule(line)
            or is_bullet(line) or is_numbered(line))


def take_paragraph(lines, i):
    """Абзац — до пустой строки или до начала другого блока."""
    buf = []
    while i < len(lines) and lines[i].strip() and not starts_block(lines[i]):
        buf.append(lines[i].strip())
        i += 1
    return " ".join(buf), i


def take_item(lines, i, pattern):
    """Пункт списка вместе с его продолжением на следующих строках."""
    text = re.sub(pattern, "", lines[i], count=1).strip()
    i += 1
    while i < len(lines) and lines[i].strip() and not starts_block(lines[i]):
        text += " " + lines[i].strip()
        i += 1
    return text, i


def take_table(lines, i):
    rows = []
    while i < len(lines) and is_table(lines[i]):
        cells = [c.strip() for c in lines[i].strip().strip("|").split("|")]
        filled = [c for c in cells if c]
        separator = filled and all(SEP_CELL.match(c) for c in filled)
        if not separator:
            rows.append(cells)
        i += 1
    width = max(len(r) for r in rows)
    rows = [r + [""] * (width - len(r)) for r in rows]
    return rows, i


def take_quote(lines, i):
    buf = []
    while i < len(lines) and lines[i].startswith(">"):
        buf.append(re.sub(r"^>\s?", "", lines[i]))
        i += 1
    return buf, i


def take_fence(lines, i):
    i += 1
    buf = []
    while i < len(lines) and not lines[i].startswith("```"):
        buf.append(lines[i].rstrip())
        i += 1
    return buf, i + 1


# ─────────────────────────────────────────────────────────────────────────────
# Вывод
# ─────────────────────────────────────────────────────────────────────────────


def col_weights(rows):
    """Доли ширины по самой длинной ячейке колонки."""
    n = len(rows[0])
    out = []
    for c in range(n):
        longest = max(len(re.sub(r"[*`]", "", r[c])) for r in rows)
        out.append(min(max(longest, MIN_COL), 38))
    return out


def emit_table(rows, wide_state):
    head = [clean(c) for c in rows[0]]
    body = [[clean(c) for c in r] for r in rows[1:]]
    if not body:
        return wide_state

    # таблица содержания: шапки нет, есть две колонки «раздел — о чём»
    if not any(head):
        box("Содержание", [f"**{r[0].strip('*')}** — {r[1]}"
                           for r in body if any(r)])
        return wide_state

    widest = max(sum(len(c) for c in r) for r in [head] + body)
    wide = len(head) > NARROW_COLS or widest > NARROW_CHARS * 1.6
    if wide != wide_state:
        cols(1 if wide else 2)
        wide_state = wide
    table(head, body, widths=col_weights([head] + body))
    return wide_state


def emit_quote(buf):
    """Врезка. Внутри бывает моноширинный блок — он идёт отдельным телом."""
    title = ""
    if buf and buf[0].startswith("###"):
        title = buf[0].lstrip("#").strip()
        buf = buf[1:]

    if any(b.startswith("```") for b in buf):
        code = []
        inside = False
        prose = []
        for line in buf:
            if line.startswith("```"):
                inside = not inside
                continue
            (code if inside else prose).append(line.rstrip())
        if title:
            h3(title)
        for line in prose:
            if line.strip():
                para(clean(line))
        while code and not code[0].strip():
            code.pop(0)
        while code and not code[-1].strip():
            code.pop()
        formula(code)
        return

    if not title:
        # цитата без заголовка — не врезка, а вынос на полях
        i = 0
        while i < len(buf):
            if not buf[i].strip():
                i += 1
                continue
            if is_table(buf[i]) or is_rule(buf[i]):
                i += 1
                continue
            text, i = take_paragraph(buf, i)
            text = clean(text)
            italic = text.startswith("*") and text.endswith("*")
            par = para(text.strip("*"), size=9, italic=italic,
                       indent=3, after=4)
            par_border(par, "left", size=14, color=HEX_ACCENT, space=4)
        para("", size=3, after=3)
        return

    lines = []
    i = 0
    while i < len(buf):
        line = buf[i]
        if not line.strip():
            i += 1
            continue
        if line.startswith("###"):
            lines.append(("h", clean(line.lstrip("#").strip())))
            i += 1
        elif is_bullet(line):
            text, i = take_item(buf, i, r"^\s*[-*]\s+")
            lines.append(("b", clean(text)))
        elif is_numbered(line):
            text, i = take_item(buf, i, r"^\s*\d+\.\s+")
            lines.append(("b", clean(text)))
        elif is_table(line) or is_rule(line):
            # таблицу внутри врезки box() не умеет; иначе take_paragraph
            # вернёт пустую строку, не сдвинув i, и цикл зависнет
            rows, i = take_table(buf, i) if is_table(line) else ([], i + 1)
            for r in rows:
                lines.append(("b", clean("  ·  ".join(c for c in r if c))))
        else:
            text, i = take_paragraph(buf, i)
            lines.append(clean(text))
    if title.upper().startswith("НЕ НАЙДЕНО"):
        # пометки о молчании книги должны быть видны с другого конца стола
        box(title, lines, kind="warn", title_size=15)
    else:
        box(title or "Врезка", lines)


def cover(title, subtitle, lead):
    para(KICKER, size=8.5, font=HEAD, color=GREY, bold=True, after=1, align=L)
    par = para(title, size=34, font=HEAD, color=ACCENT, bold=True,
               after=0, align=L, line=0.9)
    par_border(par, "bottom", size=24, color=HEX_ACCENT, space=4)
    if subtitle:
        para(subtitle, size=13, font=HEAD, color=INK, italic=True,
             before=4, after=6, align=L)
    if lead:
        para(lead, size=11, italic=True, after=8)


# ─────────────────────────────────────────────────────────────────────────────
# Главный проход
# ─────────────────────────────────────────────────────────────────────────────


def render(text):
    lines = COMMENT.sub("", text).split("\n")
    wide_state = True        # pyramid_layout стартует в одну колонку
    first_h1 = True
    i = 0
    while i < len(lines):
        line = lines[i]
        if not line.strip() or is_rule(line):
            i += 1
            continue

        if line.startswith("# "):
            title = clean(line[2:])
            if first_h1:
                first_h1 = False
                sub, lead = "", ""
                j = i + 1
                while j < len(lines) and not lines[j].startswith("#"):
                    s = lines[j].strip()
                    if s.startswith("###"):
                        break
                    if s and not sub and not lead:
                        lead = clean(s.strip("*"))
                    j += 1
                if j < len(lines) and lines[j].startswith("### "):
                    sub = clean(lines[j][4:])
                    j += 1
                    while j < len(lines) and not lines[j].strip():
                        j += 1
                    if j < len(lines) and lines[j].strip().startswith("*"):
                        lead = clean(lines[j].strip().strip("*"))
                        j += 1
                cover(title, sub, lead)
                cols(2)
                wide_state = False
                i = j
                continue
            h1(title)
            wide_state = False
            i += 1
            continue

        if BACK_TO_COLS and wide_state and not (
                is_table(line) or line.startswith("```")):
            cols(2)
            wide_state = False

        if line.startswith("## "):
            h2(clean(line[3:]))
            i += 1
            continue

        if line.startswith("### "):
            h3(clean(line[4:]))
            i += 1
            continue

        if line.startswith(">"):
            buf, i = take_quote(lines, i)
            emit_quote(buf)
            continue

        if line.startswith("```"):
            code, i = take_fence(lines, i)
            if not wide_state:
                cols(1)
                wide_state = True
            formula(code)
            continue

        if is_table(line):
            rows, i = take_table(lines, i)
            wide_state = emit_table(rows, wide_state)
            continue

        if is_bullet(line):
            while i < len(lines) and is_bullet(lines[i]):
                text, i = take_item(lines, i, r"^\s*[-*]\s+")
                bullet(clean(text))
            para("", size=3, after=3)
            continue

        if is_numbered(line):
            n = 0
            while i < len(lines) and is_numbered(lines[i]):
                n += 1
                text, i = take_item(lines, i, r"^\s*\d+\.\s+")
                numbered(n, clean(text))
            para("", size=3, after=3)
            continue

        text, i = take_paragraph(lines, i)
        text = clean(text)
        if text.startswith("*") and text.endswith("*") and text.count("*") == 2:
            para(text.strip("*"), italic=True, color=GREY)
        else:
            para(text)


def paint_not_found(document):
    """Пометки [НЕ НАЙДЕНО] красным по всему документу.

    Правило проекта: не найдено — значит вопрос к соавторам, а не мелкая
    сноска. В .docx это должно быть видно, не вчитываясь."""

    def walk(container):
        for par in container.paragraphs:
            for run in par.runs:
                if "НЕ НАЙДЕНО" in run.text:
                    run.bold = True
                    run.font.color.rgb = ACCENT
        for tbl in container.tables:
            for row in tbl.rows:
                for cell in row.cells:
                    walk(cell)

    walk(document)


def main():
    if not SRC.exists():
        sys.exit(f"нет {SRC}")
    render(SRC.read_text(encoding="utf-8"))
    para(
        "Источник этого документа — нетран/konsolnye-kovboi.md. "
        "Цифры живут в данные/software.yaml и данные/computers.yaml, "
        "правки правил — только через решения/.",
        size=8.5, color=GREY, italic=True, align=WD_ALIGN_PARAGRAPH.CENTER,
    )
    paint_not_found(doc)
    finish(OUT, footer_text=FOOTER)
    print(f"OK: {OUT}  ({OUT.stat().st_size / 1024:,.0f} КБ)".replace(",", " "))


if __name__ == "__main__":
    main()

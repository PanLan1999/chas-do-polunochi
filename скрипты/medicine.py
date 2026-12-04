#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Общее для медицины: данные, описания и полная карточка позиции.
Решения 0103 (медицина) и 0104 (препараты и иммики).

Цифры лежат в данные/medicine.yaml, текст — в данные/medicine_opisaniya.yaml.
Карточку из них собирают два рендера: каталог (render_medicine.py)
и библиотека Ментора (render_gmentor_medicine.py). Чтобы карточки не
разошлись между собой, состав карточки решается здесь, в card(), а рендеры
только раскладывают её по своей разметке.

Карточка самодостаточна: кроме перевода статьи книги в ней строка
«Питание» (что значит «2C/10 ч» и сколько стоят батареи, Ultra-Tech
стр. 17-19), строка КЛ (Basic Set стр. 267) и термины Basic Set, на
которые статья ссылается.

Иммики сеттинга — хоумрул, а не книга. Их источник — файл проекта
(`{file, page, quote}` или `{file, section}`), а в карточке два блока:
«Система ШИЗЫ» по исходному документу и «Хром 2.0» по правилам. Числа
класса Хрома 2.0 генератор берёт из meta.hrom_klassy, а не из текста:
валидатор сверяет эту таблицу с правилами.
"""
import re
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "данные"

BOOK_RU = {"ultra-tech": "Ultra-Tech", "bio-tech": "Bio-Tech",
           "basic-set": "Basic Set", "action-2-exploits": "Action 2",
           "horror": "Horror", "pyramid-bio-tech": "Pyramid: Bio-Tech"}
BOOK_CODE = {"ultra-tech": "UT", "bio-tech": "BT", "basic-set": "B",
             "action-2-exploits": "A2", "horror": "H", "pyramid-bio-tech": "PyBT"}
# Файлы проекта, на которые ссылаются хоумрулы: как их называть в карточке.
FILE_RU = {"карта/pdf-tekst.txt": ("исходный документ «Час до Полуночи»", "ЧдП"),
           "правила/03-kiberpsihoz.md": ("правила/03-kiberpsihoz.md", "03"),
           "правила/07-ottorzhenie.md": ("правила/07-ottorzhenie.md", "07")}

POWER_RE = re.compile(r"^(\d*)([A-F])/(.+)$")
NUM_RU = {1: "одна", 2: "две", 3: "три", 4: "четыре", 5: "пять", 20: "двадцать"}
ROMAN = {1: "I", 2: "II", 3: "III", 4: "IV"}


def load(data_path=None, opis_path=None):
    """(данные, описания). Пути — для подложных копий в test_medicine.py."""
    data = yaml.safe_load(Path(data_path or DATA / "medicine.yaml").read_text(encoding="utf-8"))
    opis = yaml.safe_load(Path(opis_path or DATA / "medicine_opisaniya.yaml").read_text(encoding="utf-8"))
    return data, opis


def ref_ru(src):
    if src.get("file"):
        name = FILE_RU.get(src["file"], (src["file"], ""))[0]
        if src.get("section"):
            return f"{name} §{src['section']}"
        return f"{name}, стр. {src['page']}" if src.get("page") else name
    return f"{BOOK_RU.get(src['book'], src['book'])} стр. {src['page']}"


def ref_code(src):
    """Короткая ссылка для поля reference листа: UT205, ЧдП91, 03§6.4."""
    if src.get("file"):
        code = FILE_RU.get(src["file"], ("", src["file"]))[1]
        return f"{code}§{src['section']}" if src.get("section") else f"{code}{src.get('page', '')}"
    return f"{BOOK_CODE.get(src['book'], src['book'])}{src['page']}"


def refs_line(item):
    line = ref_ru(item["source"])
    if item.get("also"):
        line += "; также " + ", ".join(ref_ru(s) for s in item["also"])
    return line


def money(value, comma=True):
    """$1 200; $0,50 (или $0.50 для листа Ментора)."""
    if float(value).is_integer():
        return "$" + f"{int(value):,}".replace(",", " ")
    text = f"${value:.2f}"
    return text.replace(".", ",") if comma else text


def weight_ru(value):
    return f"{value:g}".replace(".", ",")


def paragraphs(text):
    return [p.strip() for p in str(text or "").split("\n") if p.strip()]


def _cells_word(n):
    if n % 10 == 1 and n % 100 != 11:
        return "батарея"
    if n % 10 in (2, 3, 4) and n % 100 not in (12, 13, 14):
        return "батареи"
    return "батарей"


def power_line(power, cells):
    """«2C/10 ч» → что это значит, по Ultra-Tech стр. 17-19."""
    m = POWER_RE.match(str(power or ""))
    if not m:
        return None
    n = int(m.group(1) or 1)
    cell = m.group(2)
    spec = cells.get(cell) or {}
    each = (f"{money(spec['cost'])} и {weight_ru(spec['weight'])} фн "
            f"{'каждая' if n > 1 else ''}").strip() if spec else ""
    size = f", размером {spec['size']}" if spec.get("size") else ""
    who = "их" if n > 1 else "её"
    count = NUM_RU.get(n, str(n))
    return (f"{power}: {count} {_cells_word(n)} {cell}"
            + (f" ({each}{size})" if each else "")
            + f" — {who} хватает на {m.group(3)} непрерывной работы. "
            f"Батареи в цену прибора не входят, в вес входят; "
            f"перезаряжаются, смена A-C — 3 секунды, D-E — 5 секунд "
            f"(Ultra-Tech стр. 17-19).")


def lc_line(item, meta):
    lc = item.get("lc")
    classes = meta.get("lc_classes") or {}
    if lc is None:
        if item.get("lc_free"):
            return ("КЛ в книге не указан, а значит, предмет не контролируется: "
                    "по Basic Set стр. 267 класс ставят только тому, что вероятно "
                    "контролируют, Ultra-Tech стр. 17 — то же.")
        return None
    text = classes.get(lc)
    return f"КЛ{lc} — {text} (Basic Set стр. 267)." if text else f"КЛ{lc}."


def shiza_line(item):
    """Что иммик делает по системе ШИЗЫ — из полей shiza, без пересказа."""
    s = item.get("shiza")
    if not s:
        return None
    if s.get("delit"):
        effect = f"Делит ШИЗУ на {s['delit']}, с округлением вверх."
    elif s.get("snizhaet"):
        effect = f"Снижает ШИЗУ на {s['snizhaet']} очков."
    else:
        effect = "ШИЗУ не снижает: безрецептурные иммики нужны только для того, чтобы бионика работала."
    dep = (f" Зависимость по документу: {s['zavisimost']}." if s.get("zavisimost")
           else " Зависимость для этого препарата документ не называет.")
    return effect + dep


def signed(n):
    """−4, +10: типографский минус, как во всём тексте."""
    return f"−{-n}" if n < 0 else f"+{n}"


def hrom_line(item, meta):
    """Что иммик делает по Хрому 2.0. Числа — из meta.hrom_klassy по классу."""
    h = item.get("hrom")
    if not h:
        return None
    k = h["klass"]
    t = (meta.get("hrom_klassy") or {}).get(k) or {}
    doza = {"неделя": "неделю"}.get(h["priyom"], h["priyom"])
    epizod = (f"эпизод отторжения гасит недельный бросок HT+{k}"
              + ("; класс IV гасит его сам за 1d дней" if k == 4 else ""))
    return (f"Класс {ROMAN[k]}, доза — на {doza}. "
            f"Тело: {signed(t['otorzhenie'])} к броску отторжения и {signed(t['porog'])} "
            f"к Телесному порогу, пока курс идёт; {epizod}. "
            f"Рассудок: {signed(t['nedelnyy'])} к недельному броску, при приёме снимает "
            f"{t['peregruz']} Перегруза и маскирует {t['maska']} очков кристаллизованных "
            f"черт дуги. Для справки, очков в этой системе не стоят: Mitigator "
            f"{signed(h['mitigator'])} %, Dependency {h['dependency']}, "
            f"Addiction {h['addiction']}.")


def card(item, data, opis):
    """Полная карточка позиции: словарь частей, которые рендеры раскладывают сами."""
    meta = data.get("meta") or {}
    entry = (opis.get("opisaniya") or {}).get(item["id"]) or {}
    terminy = opis.get("terminy") or {}
    alt = item.get("alt")
    status = meta.get("homerule_status") or {}
    shiza = shiza_line(item)
    hrom = hrom_line(item, meta)
    return {
        "name_en": item.get("name_en"),
        "homerule": bool(item.get("homerule")),
        "shiza": ((" ".join(str(status.get("shiza", "")).split()), shiza,
                   paragraphs(entry.get("shiza"))) if shiza else None),
        "hrom": ((" ".join(str(status.get("hrom", "")).split()), hrom,
                  paragraphs(entry.get("hrom"))) if hrom else None),
        "refs": refs_line(item),
        "paras": paragraphs(entry.get("text")),
        "form": (item["form"][:1].upper() + item["form"][1:]) if item.get("form") else None,
        "derived": " ".join(str(item.get("derived") or "").split()) or None,
        "alt": (ref_ru(alt["source"]), " ".join(alt["note"].split())) if alt else None,
        "gaps": [g.replace("[НЕ НАЙДЕНО] ", "") for g in item.get("gaps") or []],
        "power": power_line(item.get("power"), meta.get("cells") or {}) if item.get("power") else None,
        "lc": lc_line(item, meta),
        "terms": [(key, terminy[key]["name"], ref_ru(terminy[key]["source"]),
                   " ".join(str(terminy[key]["text"]).split()))
                  for key in entry.get("terms") or [] if key in terminy],
    }


def tl_text(item):
    """ТУ для таблиц: 10, 10^, ^ — когда книга пишет TL^ без ступени."""
    if item.get("tl") is None:
        return "^" if item.get("superscience") else "—"
    return f"{item['tl']}" + ("^" if item.get("superscience") else "")


def slug(text):
    """Якорь заголовка markdown, как его строят GitHub и VS Code."""
    s = re.sub(r"[^\w\s-]", "", text.lower(), flags=re.U)
    return re.sub(r"\s+", "-", s.strip())

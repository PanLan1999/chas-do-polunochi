#!/usr/bin/env python3
# -*- coding: utf-8 -*-
r"""Картинки для библиотек Ментора: сжать, вложить в описание, собрать обложку.

Своего поля под картинку у предмета в Менторе нет — движок знает
`portrait` только у `profile`. Поэтому картинка кладётся прямо
в `<description-loc>` тегом `<img>`: описание выводится через

    $("infopopup content").html(resultText);

и настоящий элемент отрисуется, а экранированный `&lt;img&gt;` вернётся
строкой и напечатается текстом.

Модуль общий для двух сборщиков — `render_gmentor_lib.py` (импланты)
и `render_gmentor_library.py` (снаряжение). Вторая реализация того же
сжатия разошлась бы с первой на первой же правке ширины.

## Почему картинка пережимается, пока не перестанет ловить регулярку

Ментор сам расставляет ссылки на книги в описании: `functions.js`,
`raplaceAllReferenceLink()` гоняет по ТЕКСТУ ЦЕЛИКОМ

    text.replace(/\b(B|M|P|PSI)([\d]{1,3}\b)/g, makeReferenceLink)

и превращает найденное в `<ref><a href="…">…</a></ref>`. Регулярка не знает,
что часть текста — это `src` картинки, а в base64 попадаются куски вида
`/M6/`, `+P39+`, `=B12=`. Вставленная ссылка несёт кавычку, кавычка закрывает
`src` на середине, и на карточке видно битую картинку, а хвост base64 едет
в текст словами. Ровно это ГМ и увидел у «Коммуникатора» и TETRACORTEX.

Совпадение редкое — нужен `[+/=]`, потом B, M или P, потом одна-три цифры
и снова `[+/=]`, — но на 177 картинках библиотеки набежало пятнадцать.
Поэтому картинка пережимается с чуть другим качеством, пока её base64
не перестанет ловиться регуляркой Ментора. Обычно хватает одной попытки:
чистых с первого раза примерно семь из восьми.

Проверяет это `test_gmentor.py` — той же регуляркой, что стоит у Ментора.
"""
import io, re, base64
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

# Ширина и качество подобраны на оружии: исходники по 500 КБ на 86 стволов
# дали бы библиотеку на 60 МБ, а 400 px при качестве 72 — около 30 КБ.
WIDTH = 400
QUALITY = 72

# Регулярка Ментора, дословно: functions.js, raplaceAllReferenceLink().
MENTOR_REF_RE = re.compile(r"\b(B|M|P|PSI)([\d]{1,3}\b)")

# Насколько отступать от заданного качества в поисках чистой кодировки.
# Порядок — 0, -1, +1, -2, +2 …: сначала пробуем то, что просили.
_QUALITY_STEPS = [0] + [d for pair in zip(range(-1, -13, -1), range(1, 13))
                        for d in pair]

# Подложка под прозрачные арты. JPEG альфы не знает, а под ней у наших
# картинок лежит ноль (так их пишут fetch_*_art.py), поэтому подкладываем
# тот же тёмный тон, на котором стоят студийные кадры оружия: набор
# выглядит однородным, и импланты остаются такими же, как были.
BACKDROP = (18, 18, 22)

_cache = {}


def flatten(im, backdrop=BACKDROP):
    """RGB из чего угодно, с ЯВНЫМ сведением альфы.

    Прежде здесь стоял `convert("RGB")`, а он у прозрачного пикселя просто
    выбрасывает альфу и оставляет то, что лежало под ней. У артов с вики
    под альфой белое, и ствол оказывался в белом прямоугольнике; там, где
    RGB под альфой был мусорным, по контуру шла грязь. Сводим сами."""
    from PIL import Image

    if im.mode in ("RGBA", "LA") or (im.mode == "P" and "transparency" in im.info):
        im = im.convert("RGBA")
        bg = Image.new("RGBA", im.size, backdrop + (255,))
        im = Image.alpha_composite(bg, im)
    return im.convert("RGB")


def data_uri(path, width=WIDTH, quality=QUALITY):
    """Сжатый арт как data:URI. None — если картинки нет или нет Pillow."""
    key = (str(path), width, quality)
    if key in _cache:
        return _cache[key]
    full = ROOT / path if not Path(path).is_absolute() else Path(path)
    if not full.exists():
        _cache[key] = None
        return None
    try:
        from PIL import Image
    except ImportError:
        _cache[key] = None
        return None
    im = flatten(Image.open(full))
    if im.width > width:
        im = im.resize((width, max(1, round(im.height * width / im.width))),
                       Image.LANCZOS)

    # Пережимаем, пока base64 не перестанет ловиться регуляркой Ментора,
    # — см. шапку модуля. Качество гуляет на пару единиц, глазом такое
    # не видно, а картинка перестаёт разваливать карточку.
    data = None
    for step in _QUALITY_STEPS:
        q = max(1, min(95, quality + step))
        buf = io.BytesIO()
        im.save(buf, "JPEG", quality=q, optimize=True)
        candidate = base64.b64encode(buf.getvalue()).decode("ascii")
        if not MENTOR_REF_RE.search(candidate):
            data = candidate
            break
    if data is None:
        # Двадцать пять попыток не дали чистой кодировки — картинки лучше
        # не будет вовсе, чем будет разваленная карточка.
        _cache[key] = None
        return None

    uri = "data:image/jpeg;base64," + data
    _cache[key] = uri
    return uri


def img_tag(path, width=WIDTH, quality=QUALITY):
    """<img> для вставки в описание. Пустая строка — если арта нет."""
    if not path:
        return ""
    uri = data_uri(path, width, quality)
    if not uri:
        return ""
    return (f'<img src="{uri}" alt="" '
            f'style="max-width:100%; border-radius:6px; margin-bottom:6px;"/>')


def cover_png(paths, cols=2, cell=(420, 300)):
    """Обложка библиотеки: коллаж из артов, base64 PNG."""
    try:
        from PIL import Image
    except ImportError:
        return None
    paths = [p for p in paths if p and (ROOT / p).exists()]
    if not paths:
        return None
    rows = (len(paths) + cols - 1) // cols
    sheet = Image.new("RGB", (cell[0] * cols, cell[1] * rows), (18, 18, 22))
    for i, p in enumerate(paths):
        im = flatten(Image.open(ROOT / p), (18, 18, 22))
        im.thumbnail(cell, Image.LANCZOS)
        x = (i % cols) * cell[0] + (cell[0] - im.width) // 2
        y = (i // cols) * cell[1] + (cell[1] - im.height) // 2
        sheet.paste(im, (x, y))
    buf = io.BytesIO()
    sheet.save(buf, "PNG", optimize=True)
    return base64.b64encode(buf.getvalue()).decode("ascii")

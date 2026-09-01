# -*- coding: utf-8 -*-
"""Качает иконки киберимплантов Cyberpunk 2077 с cyberpunk.fandom.com/ru.

Зачем отдельный скрипт, а не «скачал руками». Прошлая партия артов
(оружие, решение 0044) бралась по ссылке вида

    .../Name.png/revision/latest/scale-to-width-down/90?cb=...

Это НЕ оригинал. Fandom на таком ресайзе отдаёт картинку с уже
сведённой альфой, и светлый фон вплавляется в спрайт: у Tsunami Nue
верх затвора и низ рукояти вышли белыми блоками, которые в листе
читаются как брак выреза. Оригинал живёт по адресу без хвоста:

    .../Name.png/revision/latest?cb=...&path-prefix=ru

и у него альфа настоящая — вырезать ничего не нужно, достаточно
подрезать по альфе и положить на общее полотно.

Порядок:
  1. качаем оригинал, RGBA;
  2. чистим кайму: полупрозрачные пиксели у Fandom идут с
     непремультиплицированным светлым RGB, из-за чего по контуру
     остаётся белый ореол — гасим его, а совсем слабую альфу режем;
  3. подрезаем по bbox альфы;
  4. вписываем в квадрат CANVAS с полем MARGIN, не растягивая
     сильнее LIMIT_UPSCALE — иначе иконка 150px мылится;
  5. сохраняем PNG с альфой и пишем manifest.yaml.

Запуск:  python скрипты/fetch_implant_art.py [--force]
"""
import io
import json
import re
import subprocess
import sys
import time
import urllib.request
import yaml
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "аудит" / "cp2077_implants.json"
WIKI = ("https://cyberpunk.fandom.com/ru/wiki/"
        "%D0%9A%D0%B8%D0%B1%D0%B5%D1%80%D0%B8%D0%BC%D0%BF%D0%BB%D0%B0%D0%BD"
        "%D1%82%D1%8B_(Cyberpunk_2077)")
DST = ROOT / "арты и картинки" / "импланты" / "cyberpunk2077"

CANVAS = 256          # сторона полотна
MARGIN = 0.08         # поле от края, долей стороны
LIMIT_UPSCALE = 1.6   # выше этого не растягиваем
ALPHA_CUT = 12        # альфа слабее — в ноль, это кайма
# Fandom отдаёт 403 на «голый» User-Agent: странице нужен полный набор
# заголовков браузера, картинкам с static.wikia хватило бы и одного.
UA = {
    "User-Agent": ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                   "AppleWebKit/537.36 (KHTML, like Gecko) "
                   "Chrome/124.0 Safari/537.36"),
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "ru,en;q=0.8",
}

# латиницей, чтобы имена файлов не зависели от локали ФС
SLUG_RU = {
    "Лобная доля": "lobnaya-dolya", "Операционная система": "os",
    "Ладони": "ladoni", "Кровеносная система": "krovenosnaya",
    "Скелет": "skelet", "Лицо": "lico", "Нервная система": "nervnaya",
    "Кожа": "kozha", "Руки": "ruki", "Ноги": "nogi",
}
TR = {
    "а": "a", "б": "b", "в": "v", "г": "g", "д": "d", "е": "e", "ё": "yo",
    "ж": "zh", "з": "z", "и": "i", "й": "y", "к": "k", "л": "l", "м": "m",
    "н": "n", "о": "o", "п": "p", "р": "r", "с": "s", "т": "t", "у": "u",
    "ф": "f", "х": "h", "ц": "c", "ч": "ch", "ш": "sh", "щ": "sch",
    "ъ": "", "ы": "y", "ь": "", "э": "e", "ю": "yu", "я": "ya",
}


def slug(s):
    s = s.lower().replace("«", "").replace("»", "")
    out = "".join(TR.get(ch, ch) for ch in s)
    out = re.sub(r"[^a-z0-9]+", "-", out)
    return out.strip("-")


def original_url(url):
    """Ссылка на оригинал: срезаем ресайз, но оставляем query."""
    base, _, query = url.partition("?")
    base = re.sub(r"/revision/latest.*$", "/revision/latest", base)
    return base + ("?" + query if query else "")


def clean_fringe(im):
    """Гасит белый ореол по контуру и режет совсем слабую альфу.

    Fandom отдаёт иконки с непремультиплицированным RGB: там, где
    альфа мала, цвет остаётся почти белым. На тёмном листе такой
    пиксель светится каймой. Красим слабоальфовые пиксели в цвет
    ближайшего плотного соседа — проще всего усреднением по плотной
    части картинки не выйдет (сотрёт контраст), поэтому просто
    обнуляем всё, что ниже порога.
    """
    px = im.load()
    w, h = im.size
    for y in range(h):
        for x in range(w):
            r, g, b, a = px[x, y]
            if a < ALPHA_CUT:
                px[x, y] = (0, 0, 0, 0)
    return im


def fit(im):
    """Подрезает по альфе и вписывает в квадратное полотно."""
    bbox = im.split()[3].getbbox()
    if bbox:
        im = im.crop(bbox)
    box = int(CANVAS * (1 - 2 * MARGIN))
    k = min(box / im.width, box / im.height, LIMIT_UPSCALE)
    size = (max(1, round(im.width * k)), max(1, round(im.height * k)))
    im = im.resize(size, Image.LANCZOS)
    out = Image.new("RGBA", (CANVAS, CANVAS), (0, 0, 0, 0))
    out.paste(im, ((CANVAS - size[0]) // 2, (CANVAS - size[1]) // 2), im)
    return out


def get_page(url):
    """Тянет HTML страницы. urllib Fandom режет по 403 даже с полным
    набором заголовков браузера, а curl проходит — им и берём.
    На картинки со static.wikia это не распространяется: там urllib
    работает, и лишний процесс на каждую из 121 иконки не нужен."""
    out = subprocess.run(
        ["curl", "-sSL", "--compressed", "-A", UA["User-Agent"], url],
        capture_output=True, timeout=120)
    if out.returncode != 0 or not out.stdout:
        raise RuntimeError(f"curl не отдал страницу: {out.stderr[:400]!r}")
    return out.stdout.decode("utf-8", "replace")


def parse_wiki():
    """Разбирает страницу «Киберимпланты (Cyberpunk 2077)» в JSON.

    Берём только раздел «Список киберимплантов»: выше него история
    поколений хрома, ниже — примечания, ни то ни другое нам не нужно.
    Внутри раздела каждая подглава — слот импланта, каждая строка
    таблицы — модель: название, описание из игры и ссылка на иконку.
    """
    import html as htmllib

    page = get_page(WIKI)
    start = page.find('id="Список_киберимплантов"')
    seg = page[start:page.find('id="Примечания"')]
    chunks = re.split(r'<span class="mw-headline" id="([^"]+)">(.*?)</span>', seg)

    def text(s):
        return re.sub(r"\s+", " ", htmllib.unescape(re.sub(r"<[^>]+>", "", s))).strip()

    out = {}
    tail = chunks[1:]
    for i in range(0, len(tail) - 2, 3):
        title, body = text(tail[i + 1]), tail[i + 2]
        rows = []
        for row in re.findall(r"<tr>(.*?)</tr>", body, flags=re.S):
            cells = re.findall(r"<t[dh][^>]*>(.*?)</t[dh]>", row, flags=re.S)
            if not cells:
                continue
            vals = [text(c) for c in cells]
            name = next((v for v in vals if v), None)
            if not name or name == "Название":
                continue
            img = re.findall(r'(?:data-src|src)="(https://static\.wikia[^"]+)"', row)
            rows.append({"name": name, "desc": vals[-1],
                         "img": htmllib.unescape(img[0]) if img else None})
        if rows:
            out[title] = rows
    SRC.parent.mkdir(parents=True, exist_ok=True)
    SRC.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"разобрано со страницы: {len(out)} слотов, "
          f"{sum(len(v) for v in out.values())} моделей")
    return out


def main():
    force = "--force" in sys.argv
    if SRC.exists() and "--reparse" not in sys.argv:
        data = json.loads(SRC.read_text(encoding="utf-8"))
    else:
        data = parse_wiki()
    manifest, done, skipped = {}, 0, 0

    for cat, items in data.items():
        folder = DST / SLUG_RU.get(cat, slug(cat))
        folder.mkdir(parents=True, exist_ok=True)
        for item in items:
            if not item.get("img"):
                continue
            path = folder / (slug(item["name"]) + ".png")
            rel = str(path.relative_to(ROOT)).replace("\\", "/")
            manifest[rel] = {"category": cat, "game_name": item["name"]}
            if path.exists() and not force:
                skipped += 1
                continue
            url = original_url(item["img"])
            req = urllib.request.Request(url, headers=UA)
            raw = urllib.request.urlopen(req, timeout=60).read()
            im = Image.open(io.BytesIO(raw)).convert("RGBA")
            fit(clean_fringe(im)).save(path)
            done += 1
            print(f"  + {rel}")
            time.sleep(0.25)

    # Вики вешает одну картинку на несколько строк таблицы: все варианты
    # клинков богомола делят один рендер, «Фаталист» и «Часовой» тоже.
    # Дубли не удаляем — файл назван по своей строке, и это честно, — но
    # записываем в манифест, чтобы привязка артов их видела: по решению
    # 0044 повторный арт в библиотеке читается как ошибка данных.
    import hashlib
    from collections import defaultdict
    same = defaultdict(list)
    for rel in manifest:
        same[hashlib.md5((ROOT / rel).read_bytes()).hexdigest()].append(rel)
    dups = sorted(v for v in same.values() if len(v) > 1)

    lines = [
        "# Иконки киберимплантов Cyberpunk 2077 с cyberpunk.fandom.com/ru.",
        "# Права на изображения принадлежат CD PROJEKT RED; здесь они лежат",
        "# как иллюстрации для домашней настольной кампании.",
        "#",
        "# Собрано скриптом скрипты/fetch_implant_art.py — руками не править.",
        "",
        "art:",
    ]
    # Значения пишем через yaml.dump: имена вроде «Татуировка: Дизайн
    # Джонни» несут двоеточие, и голой строкой манифест переставал
    # разбираться — «mapping values are not allowed here».
    def scalar(value):
        return yaml.safe_dump(value, allow_unicode=True,
                              default_flow_style=True).strip().rstrip("
...").strip()

    for rel in sorted(manifest):
        v = manifest[rel]
        lines.append(f"  {scalar(rel)}:")
        lines.append(f"    category: {scalar(v['category'])}")
        lines.append(f"    game_name: {scalar(v['game_name'])}")

    lines += ["",
              "# Группы файлов с побайтово одинаковой картинкой: так их отдаёт",
              "# сама вики. Привязывать к каталогу больше одного файла из группы",
              "# нельзя — в библиотеке это выглядит как задвоенная запись",
              "# (решение 0044).",
              "identical:"]
    for group in dups:
        lines.append("  - [" + ", ".join(g.rsplit("/", 1)[-1][:-4]
                                         for g in group) + "]")

    (DST / "manifest.yaml").write_text("\n".join(lines) + "\n", encoding="utf-8")

    print(f"\nскачано: {done}, пропущено (уже есть): {skipped}, "
          f"всего в манифесте: {len(manifest)}, "
          f"уникальных картинок: {len(same)}, групп дублей: {len(dups)}")


if __name__ == "__main__":
    main()

#!/usr/bin/env python3
# -*- coding: utf-8 -*-
r"""Перекачивает арты оружия Cyberpunk 2077 с cyberpunk.fandom.com.

## Зачем перекачивать

Партия артов оружия (решение 0044) бралась по ссылкам вида

    .../Name.png/revision/latest/scale-to-width-down/400?cb=...

Это не оригинал. На таком ресайзе Fandom отдаёт картинку с уже
СВЕДЁННОЙ альфой: прозрачный фон вплавляется в спрайт светлыми
блоками. На «Tsunami Nue» так побелели верх затвора и низ рукояти,
на «Malorian Overture» — угол рамки. В библиотеке это читается не как
фон, а как брак выреза: кусок ствола будто отрезан.

Та же беда уже ловилась на имплантах, и лечится она там же —
`скрипты/fetch_implant_art.py`. Здесь тот же приём, но для оружия.

## Что делает

  1. берёт список из manifest.yaml рядом с картинками (имя в игре
     и класс) — он же остаётся ключом к `данные/art_map.yaml`;
  2. ищет файл через API Fandom и берёт ссылку БЕЗ хвоста ресайза —
     у оригинала альфа настоящая;
  3. гасит полупрозрачную кайму (Fandom отдаёт непремультиплицированный
     светлый RGB, из-за чего по контуру светится белый ореол);
  4. подрезает по альфе — прежние файлы держали ствол в поле 400x200
     с мёртвыми полями по 40 px с боков, а снайперку — с полосами
     в 70 px сверху и снизу;
  5. сохраняет PNG с альфой шириной до MAX_W, не растягивая оригинал.

Имена файлов и пути НЕ меняются: `данные/art_map.yaml` остаётся верной.

Запуск:
    python скрипты/fetch_weapon_art.py --check   # только проверить поиск
    python скрипты/fetch_weapon_art.py           # качать недостающее
    python скрипты/fetch_weapon_art.py --force   # перекачать всё
    python скрипты/fetch_weapon_art.py --discover  # добрать модели с вики
"""
import json
import re
import sys
import time
import urllib.parse
import urllib.request
from pathlib import Path

import numpy as np
import yaml
from PIL import Image, ImageChops, ImageFilter

ROOT = Path(__file__).resolve().parent.parent
DST = ROOT / "арты и картинки" / "пушки" / "cyberpunk2077"
MANIFEST = DST / "manifest.yaml"
API = "https://cyberpunk.fandom.com/api.php"

MAX_W = 720          # шире не держим: в библиотеке картинка всё равно 400,
                     # а исходники по 900 px давали 17 МБ в репозитории
MARGIN = 0.03        # поле от края, долей стороны
ALPHA_CUT = 12       # альфа слабее — в ноль, это кайма
FRINGE_CUT = 200     # альфа ниже — гасим до нуля, если пиксель почти белый

UA = {"User-Agent": ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                     "AppleWebKit/537.36 (KHTML, like Gecko) "
                     "Chrome/124.0 Safari/537.36")}


def api(**params):
    params.setdefault("format", "json")
    url = API + "?" + urllib.parse.urlencode(params)
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.loads(r.read())


def original_url(url):
    """Ссылка на оригинал: срезаем хвост ресайза, query оставляем."""
    base, _, query = url.partition("?")
    base = re.sub(r"/revision/latest.*$", "/revision/latest", base)
    return base + ("?" + query if query else "")


# Служебная графика вики и всё, что не рендер ствола: значки
# характеристик, логотипы, иконки перков, коллекционные карточки,
# скриншоты квестов и карты.
JUNK = re.compile(
    r"^File:(Icon |Logo |Pent-arrow|Sa ep\d)"
    r"|Icon\.png$|\(perk\)|Collectible|Achievement|Trophy|Map \d", re.I)


def by_title(game_name):
    """Карточка базы по точному имени файла.

    У вики устойчивое соглашение: «<Имя> Database CP2077.png» (у части
    оружия из дополнения — суффикс PL). Прямое обращение надёжнее поиска:
    поиск иногда отдаёт другое ранжирование и подсовывает то коллекционный
    кадр, то иконку перка."""
    titles = [f"File:{game_name} Database CP2077.png",
              f"File:{game_name} Database CP2077PL.png"]
    try:
        d = api(action="query", titles="|".join(titles), prop="imageinfo",
                iiprop="url")
    except Exception as e:                          # noqa: BLE001
        print(f"    прямой запрос не удался: {type(e).__name__}: {e}")
        return None, None
    for v in (d.get("query", {}).get("pages") or {}).values():
        url = (v.get("imageinfo") or [{}])[0].get("url")
        if url:
            return original_url(url), re.sub(r"^File:", "", v.get("title", ""))
    return None, None


def find_file(game_name):
    """Ссылка на оригинал картинки оружия по его имени в игре."""
    hit = by_title(game_name)
    if hit[0]:
        return hit
    want = game_name.lower()
    for query in (f'"{game_name}" Database CP2077', game_name):
        try:
            d = api(action="query", generator="search", gsrsearch=query,
                    gsrnamespace=6, gsrlimit=12, prop="imageinfo",
                    iiprop="url")
        except Exception as e:                      # noqa: BLE001
            print(f"    поиск не удался: {type(e).__name__}: {e}")
            continue
        pages = list((d.get("query", {}).get("pages") or {}).values())
        pages.sort(key=lambda p: p.get("index", 99))
        best = None
        for p in pages:
            title = re.sub(r"^File:", "", p.get("title", ""))
            info = (p.get("imageinfo") or [{}])[0].get("url")
            if not info or not title.lower().endswith(".png"):
                continue
            if JUNK.search("File:" + title):
                continue
            stem = title.lower().rsplit(".", 1)[0]
            if stem.startswith(want):
                if "database" in stem:
                    return original_url(info), title
                best = best or (original_url(info), title)
        if best:
            return best
    return from_article(game_name)


def from_article(game_name):
    """Запасной путь: картинка со страницы самого оружия.

    Именные («иконические») стволы вроде Buzzsaw или O'Five лежат на вики
    под именем БАЗОВОГО оружия — «Pulsar Buzzsaw.png», «Grad Buck.png», —
    и поиском по своему имени не находятся. Зато на их собственной
    странице ровно один настоящий рендер, если отсеять служебную графику."""
    try:
        d = api(action="query", titles=game_name, prop="images", imlimit=60)
    except Exception as e:                          # noqa: BLE001
        print(f"    страница не открылась: {type(e).__name__}: {e}")
        return None, None
    pages = list((d.get("query", {}).get("pages") or {}).values())
    names = [i["title"] for p in pages for i in (p.get("images") or [])
             if not JUNK.search(i["title"])]
    if not names:
        return None, None
    # Из оставшегося берём САМУЮ БОЛЬШУЮ картинку. Иконка перка
    # «Breakthrough (perk).png» весит 118 px и по алфавиту идёт раньше
    # настоящего рендера «Nekomata Breakthrough.png» — сортировка по имени
    # тут и промахнулась.
    try:
        d = api(action="query", titles="|".join(names[:40]),
                prop="imageinfo", iiprop="url|size")
    except Exception:                               # noqa: BLE001
        return None, None
    best = None
    for v in (d.get("query", {}).get("pages") or {}).values():
        info = (v.get("imageinfo") or [{}])[0]
        url, w, h = info.get("url"), info.get("width") or 0, info.get("height") or 0
        if not url:
            continue
        if best is None or w * h > best[0]:
            best = (w * h, original_url(url), re.sub(r"^File:", "", v.get("title", "")))
    return (best[1], best[2]) if best else (None, None)


def clean_fringe(im):
    """Гасит светлый ореол по контуру и режет совсем слабую альфу.

    Fandom хранит RGB непремультиплицированным: там, где альфа мала,
    цвет остаётся почти белым, и на тёмном листе контур светится.
    Совсем прозрачное обнуляем целиком, полупрозрачное и почти белое —
    тоже: это не край ствола, а остаток подложки."""
    px = im.load()
    w, h = im.size
    for y in range(h):
        for x in range(w):
            r, g, b, a = px[x, y]
            if a < ALPHA_CUT:
                px[x, y] = (0, 0, 0, 0)
            elif a < FRINGE_CUT and min(r, g, b) > 235:
                px[x, y] = (0, 0, 0, 0)
    return im


def gun_bbox(im, thr=18, blur=60, inset=0.02):
    """Где на карточке базы сам ствол.

    «<Имя> Database CP2077.png» — это не вырез, а студийный кадр 1860x609
    на тёмном фоне с подсветкой. Вырезать ствол по цвету нельзя: ровно
    на этом прошлая партия и сломалась, оставив белые блоки. Зато фон
    низкочастотный, а ствол — нет: сравниваем картинку с сильно размытой
    собой и берём то, что от неё заметно отличается. Кайму в два процента
    гасим — там виньетка, она тоже «отличается»."""
    g = im.convert("L")
    bg = g.filter(ImageFilter.GaussianBlur(blur))
    d = np.asarray(ImageChops.difference(g, bg), dtype=np.int16)
    h, w = d.shape
    iy, ix = int(h * inset), int(w * inset)
    d[:iy, :] = 0
    d[h - iy:, :] = 0
    d[:, :ix] = 0
    d[:, w - ix:] = 0
    m = d > thr
    cols = np.where(m.sum(0) > max(3, h * 0.004))[0]
    rows = np.where(m.sum(1) > max(3, w * 0.004))[0]
    if not len(cols) or not len(rows):
        return None
    return int(cols[0]), int(rows[0]), int(cols[-1]) + 1, int(rows[-1]) + 1


def backdrop(size):
    """Подложка под вырезы — под стать студийному кадру карточки.

    Одиннадцать «именных» стволов (Buzzsaw, O'Five, Borzaya и прочие)
    лежат на вики вырезами 400x200, а не карточками. Класть их в библиотеку
    прозрачными рядом с карточными — значит собрать разношёрстный набор,
    поэтому подкладываем такой же тёмный полусвет."""
    w, h = size
    yy, xx = np.mgrid[0:h, 0:w]
    cx, cy = w * 0.5, h * 0.38
    r = np.sqrt(((xx - cx) / (w * 0.75)) ** 2 + ((yy - cy) / (h * 0.9)) ** 2)
    t = np.clip(1.0 - r, 0.0, 1.0) ** 1.6
    base = np.stack([18 + 40 * t, 18 + 40 * t, 24 + 44 * t], axis=-1)
    return Image.fromarray(base.astype(np.uint8), "RGB")


def fit(im):
    """Кадрирует ствол и отдаёт непрозрачный кадр постоянного вида.

    Прежние файлы держали ствол в жёстких 400x200 независимо от того, что
    на них: у снайперской винтовки оставалось по 70 px пустоты сверху
    и снизу, и в карточке ствол выглядел вдвое мельче, чем мог бы."""
    alpha = im.split()[3]
    transparent = np.asarray(alpha).mean() < 250      # вырез, а не карточка

    if transparent:
        bbox = alpha.getbbox()
        if bbox:
            im = im.crop(bbox)
        pad = max(6, round(min(im.width, im.height) * 0.10))
        canvas = backdrop((im.width + 2 * pad, im.height + 2 * pad)).convert("RGBA")
        canvas.paste(im, (pad, pad), im)
        im = canvas
    else:
        bb = gun_bbox(im.convert("RGB"))
        if bb:
            pad = round(min(bb[2] - bb[0], bb[3] - bb[1]) * MARGIN)
            bb = (max(0, bb[0] - pad), max(0, bb[1] - pad),
                  min(im.width, bb[2] + pad), min(im.height, bb[3] + pad))
            im = im.crop(bb)

    if im.width > MAX_W:
        k = MAX_W / im.width
        im = im.resize((MAX_W, max(1, round(im.height * k))), Image.LANCZOS)
    return im.convert("RGB")


# Разделы вики -> класс арта в нашей раскладке. Классы совпадают с папками
# в «арты и картинки/пушки/cyberpunk2077».
CATEGORIES = {
    "Category:Cyberpunk 2077 Pistols": "pistol",
    "Category:Cyberpunk 2077 SMGs": "smg",
    "Category:Cyberpunk 2077 Assault Rifles": "rifle",
    "Category:Cyberpunk 2077 Precision Rifles": "rifle",
    "Category:Cyberpunk 2077 Sniper Rifles": "sniper",
    "Category:Cyberpunk 2077 Shotguns": "shotgun",
    "Category:Cyberpunk 2077 Light Machine Guns": "lmg",
    "Category:Cyberpunk 2077 Heavy Machine Guns": "heavy",
}


def slug(name):
    out = name.lower().replace("'", "").replace("’", "")
    out = re.sub(r"[^a-z0-9À-ɏ]+", "-", out)
    return out.strip("-")


def discover(art):
    """Дописывает в manifest оружие вики, которого у нас ещё нет.

    Каталог вырос до 126 стволов, а артов было 55 на 86 — сорока новым
    картинки взять неоткуда. Разделы вики знают заметно больше моделей,
    чем лежало в прошлой партии, и берутся они тем же путём."""
    known = {m.get("game_name") for m in art.values()}
    added = 0
    for cat, cls in CATEGORIES.items():
        try:
            d = api(action="query", list="categorymembers", cmtitle=cat,
                    cmlimit=200, cmnamespace=0)
        except Exception as e:                      # noqa: BLE001
            print(f"  раздел {cat} не открылся: {type(e).__name__}: {e}")
            continue
        for m in d.get("query", {}).get("categorymembers", []):
            name = m["title"]
            if name in known or name.startswith("Cyberpunk 2077"):
                continue
            rel = (f"арты и картинки/пушки/cyberpunk2077/{cls}/{slug(name)}.png")
            if rel in art:
                continue
            art[rel] = {"class": cls, "game_name": name}
            known.add(name)
            added += 1
    print(f"разделы вики добавили новых моделей: {added}")
    return added


def main():
    force = "--force" in sys.argv
    check = "--check" in sys.argv
    man = yaml.safe_load(MANIFEST.read_text(encoding="utf-8"))
    art = man.get("art", {})
    if "--discover" in sys.argv:
        discover(art)

    done = miss = skip = 0
    for rel, meta in sorted(art.items()):
        path = ROOT / rel
        name = meta.get("game_name")
        if not name:
            continue
        if path.exists() and not force and not check:
            skip += 1
            continue
        url, title = find_file(name)
        if not url:
            miss += 1
            print(f"  [НЕ НАЙДЕНО] {name}")
            continue
        if check:
            print(f"  [ок] {name:38} -> {title}")
            meta["wiki_file"] = title
            done += 1
            continue
        try:
            req = urllib.request.Request(url, headers=UA)
            with urllib.request.urlopen(req, timeout=60) as r:
                raw = r.read()
            im = Image.open(__import__("io").BytesIO(raw)).convert("RGBA")
        except Exception as e:                      # noqa: BLE001
            miss += 1
            print(f"  [СБОЙ] {name}: {type(e).__name__}: {e}")
            continue
        before = im.size
        im = fit(clean_fringe(im))
        path.parent.mkdir(parents=True, exist_ok=True)
        im.save(path, "PNG", optimize=True)
        meta["wiki_file"] = title
        done += 1
        print(f"  {name:38} {before[0]}x{before[1]} -> {im.width}x{im.height}")
        time.sleep(0.3)

    if not check:
        man["art"] = art
        MANIFEST.write_text(
            yaml.safe_dump(man, allow_unicode=True, sort_keys=True, width=100),
            encoding="utf-8")
    print(f"\nобработано: {done}, пропущено (уже есть): {skip}, не найдено: {miss}")


if __name__ == "__main__":
    main()

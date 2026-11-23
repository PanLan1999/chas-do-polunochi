# -*- coding: utf-8 -*-
"""Печать боевой шпаргалки в PDF.

Источник — `правила/шпаргалка/boy.html`: четыре листа A4 альбомом, текст
сверен с Basic Set, Martial Arts и Ultra-Tech по `аудит/books_index/`.
Файл написан как страница-артефакт, то есть без <!doctype>, <html> и
<body>. Скрипт оборачивает его в полный документ, кладёт в build/ рядом
с картинками и печатает системным Edge через Playwright.

Правки вносятся в boy.html и только в него. PDF перезаписываются при
каждом запуске, править их бессмысленно.

Запуск:  python скрипты/render_shpargalka.py [--png ПАПКА]
Выход:   издания/Шпаргалка-боя.pdf (тёмная, для экрана и цветной печати)
         издания/Шпаргалка-боя (печать).pdf (светлая, для экономной печати)
         --png — ещё и каждая страница картинкой, для проверки вёрстки
"""

import argparse
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "правила" / "шпаргалка" / "boy.html"
BUILD = ROOT / "build" / "shpargalka"
OUT = {
    "dark": ROOT / "издания" / "Шпаргалка-боя.pdf",
    "light": ROOT / "издания" / "Шпаргалка-боя (печать).pdf",
}


def wrap(fragment: str) -> str:
    """Всё до <main> — в <head>, остальное — в <body>."""
    cut = fragment.index("<main")
    return ("<!doctype html>\n<html lang=\"ru\">\n<head>\n<meta charset=\"utf-8\">\n"
            "<meta name=\"viewport\" content=\"width=device-width, initial-scale=1, viewport-fit=cover\">\n"
            + fragment[:cut] + "</head>\n<body>\n" + fragment[cut:] + "\n</body>\n</html>\n")


def build_html() -> Path:
    if BUILD.exists():
        shutil.rmtree(BUILD)
    shutil.copytree(SRC.parent / "img", BUILD / "img")
    page = BUILD / "boy.html"
    page.write_text(wrap(SRC.read_text(encoding="utf-8")), encoding="utf-8")
    return page


FIT_JS = """() => {
  const mm = 96 / 25.4, out = [];
  for (const s of document.querySelectorAll('.sheet')) {
    const foot = s.querySelector('.foot').getBoundingClientRect().top;
    const right = s.getBoundingClientRect().right;
    for (const box of s.querySelectorAll('.col, .cover, .mvs > table, .cols > .wide')) {
      const kids = box.matches('table') ? [box] : [...box.children];
      const bottom = Math.max(...kids.map(k => k.getBoundingClientRect().bottom));
      const wide = Math.max(...kids.map(k => k.getBoundingClientRect().right));
      const name = (box.querySelector('h3 span, caption, h1')?.textContent || box.className).trim().slice(0, 34);
      out.push({sheet: s.id, box: name, slack: +((foot - bottom) / mm).toFixed(1), past_right: +((wide - right) / mm).toFixed(1)});
    }
  }
  return out;
}"""


def check_fit(tab) -> bool:
    """Печатная вёрстка: сколько миллиметров до подвала у каждой колонки."""
    tab.emulate_media(media="print")      # дальше и PDF печатается в этом режиме
    rows = tab.evaluate(FIT_JS)
    ok = True
    for r in rows:
        bad = r["slack"] < 0 or r["past_right"] > 0
        ok &= not bad
        print(f"  {'ВЫЛЕЗЛО' if bad else 'ок':7} {r['sheet']:9} {r['box']:34} запас {r['slack']:5} мм")
    return ok


def print_pdf(page: Path, png_dir: Path | None) -> None:
    from playwright.sync_api import sync_playwright

    with sync_playwright() as p:
        browser = p.chromium.launch(channel="msedge")
        tab = browser.new_page(viewport={"width": 1240, "height": 900})
        tab.goto(page.as_uri(), wait_until="networkidle")
        tab.evaluate("document.fonts.ready")
        missing = tab.evaluate("""async () => {
            const faces = ['700 12px "Unbounded"', '800 12px "Unbounded"', '400 12px "PT Sans Narrow"',
                           '700 12px "PT Sans Narrow"', '600 12px "JetBrains Mono"', '800 12px "JetBrains Mono"'];
            const bad = [];
            for (const f of faces) if (!(await document.fonts.load(f, 'Ёж')).length) bad.push(f);
            return bad;
        }""")
        if missing:
            sys.exit(f"шрифты не загрузились: {', '.join(missing)} — нужен доступ к fonts.googleapis.com")
        print("посадка на лист:")
        if not check_fit(tab):
            print("ВНИМАНИЕ: текст вылез за подвал или за край — в PDF он будет обрезан")
        for theme, out in OUT.items():
            out.parent.mkdir(parents=True, exist_ok=True)
            tab.evaluate("t => document.documentElement.setAttribute('data-theme', t)", theme)
            tab.pdf(path=str(out), prefer_css_page_size=True, print_background=True)
            print(f"собрано: {out.relative_to(ROOT)}")
            if png_dir:
                import pymupdf
                png_dir.mkdir(parents=True, exist_ok=True)
                with pymupdf.open(out) as pdf:
                    if pdf.page_count != 4:
                        print(f"  ВНИМАНИЕ: страниц {pdf.page_count}, а листов 4 — что-то вылезло за лист")
                    for i, pg in enumerate(pdf, 1):
                        pg.get_pixmap(dpi=110).save(png_dir / f"{theme}-{i}.png")
        browser.close()


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--png", type=Path, help="папка для картинок страниц")
    a = ap.parse_args()
    print_pdf(build_html(), a.png)


if __name__ == "__main__":
    main()

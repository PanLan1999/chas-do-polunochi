# -*- coding: utf-8 -*-
"""Тесты мобильного вида, запуска из файла и печатных PDF."""
import os, pathlib
from tharness import *

FILE_URL = pathlib.Path(os.path.join(ROOT, FILE)).as_uri()


@test('телефон: ничего не вылезает за экран', 'мобильный')
def t_mobile(b):
    ctx = b.new_context(viewport={'width': 390, 'height': 844},
                        device_scale_factor=2, is_mobile=True, has_touch=True)
    ctx2, page, errs = open_map(b, ctx=ctx)
    over = page.evaluate("document.documentElement.scrollWidth-window.innerWidth")
    ok(over <= 1, 'страница шире экрана на %d px' % over)
    chip(page, 'party').click()
    page.wait_for_timeout(200)
    pw = page.locator('#party').bounding_box()
    ok(pw['x'] >= -1 and pw['x'] + pw['width'] <= 391,
       'панель персонажей вылезает за экран (%.0f..%.0f)' % (pw['x'], pw['x'] + pw['width']))
    chip(page, 'ruler').click()
    page.wait_for_timeout(250)
    rb = page.locator('#ruler').bounding_box()
    ok(rb['x'] + rb['width'] <= 391, 'панель линейки вылезает за экран')
    ok(rb['y'] >= pw['y'] + pw['height'] - 1, 'на телефоне панели наложились')
    tabs = page.evaluate("[...document.querySelectorAll('#tabs button')]"
                         ".map(b=>b.getBoundingClientRect().top)")
    ok(max(tabs) - min(tabs) < 2, 'вкладки на телефоне в две строки')
    tog = page.locator('#mobToggle')
    if tog.count():
        tog.click(); page.wait_for_timeout(300)
        ok(page.locator('#rail').bounding_box()['x'] > -200, 'боковая панель не выехала')
    page.screenshot(path=os.path.join(SHOTS, '05-telefon.png'))
    ok(not errs, '; '.join(errs[:3]))
    ctx2.close()
    return 'ширина 390 px: переполнения нет, панели в столбик'


@test('карта работает открытая из файла, а не с сервера', 'запуск')
def t_file_url(b):
    """Игроки открывают присланный файл двойным кликом — так и проверяем."""
    ctx, page, errs = open_map(b, url=FILE_URL)
    ok(page.locator('#boot').evaluate("e=>e.classList.contains('gone')"),
       'из файла карта не загрузилась')
    ok(not page.locator('.boot-err').is_visible(), 'показана панель ошибки')
    enc = page.evaluate("document.characterSet")
    ok(enc.lower() == 'utf-8', 'кодировка страницы %s — вернётся крякозябра' % enc)
    txt = page.inner_text('#brand') + page.inner_text('#tabs')
    ok('ЛОС-АНДЖЕЛЕС' in txt.upper(), 'кириллица в шапке потерялась: ' + txt[:60])
    junk = [ch for ch in 'ÐÑÂ×Ã' if ch in txt]
    ok(not junk, 'в тексте крякозябры (%s): %s' % (''.join(junk), txt[:60]))
    chip(page, 'party').click()
    page.wait_for_timeout(200)
    bx = stage_box(page)
    page.click('#party [data-a="add"]')
    page.wait_for_timeout(100)
    click_map(page, bx['x'] + bx['width'] * .5, bx['y'] + bx['height'] * .5)
    ok(page.evaluate("PARTY.length") == 1, 'из файла метка не ставится')
    ok(not errs, '; '.join(errs[:3]))
    ctx.close()
    return 'кодировка %s, метки ставятся' % enc


@test('масштабная линейка и координаты обновляются', 'карта')
def t_scale(b):
    ctx, page, errs = open_map(b)
    s0 = page.inner_text('#scalebar')
    ok(s0.strip(), 'масштабная линейка пустая')
    page.evaluate("zoomToW(1845,850,6)")
    page.wait_for_timeout(600)
    s1 = page.inner_text('#scalebar')
    ok(s1.strip() and s1 != s0, 'масштаб не пересчитался при зуме (%s → %s)' % (s0, s1))
    bx = stage_box(page)
    page.mouse.move(bx['x'] + bx['width'] * .5, bx['y'] + bx['height'] * .5)
    page.wait_for_timeout(150)
    c = page.inner_text('#coord')
    ok(any(ch.isdigit() for ch in c), 'координаты не показываются: ' + repr(c))
    ok(not errs, '; '.join(errs[:3]))
    ctx.close()
    return 'масштаб %s → %s, координаты %s' % (s0.strip(), s1.strip(), c.strip())


@test('печатные PDF на месте и не пустые', 'печать')
def t_pdf(b):
    try:
        import fitz
    except ImportError:
        return '[пропущено] PyMuPDF не установлен'
    out = []
    for nm in os.listdir(ROOT):
        if not nm.lower().endswith('.pdf'):
            continue
        d = fitz.open(os.path.join(ROOT, nm))
        txt = sum(len(p.get_text().strip()) for p in d)
        draw = sum(len(x['items']) for p in d for x in p.get_drawings())
        ok(d.page_count >= 1, '%s без страниц' % nm)
        ok(draw > 5000, '%s почти без графики (%d примитивов)' % (nm, draw))
        ok(txt > 200, '%s без подписей' % nm)
        ok(all(p.rect.width > p.rect.height for p in d), '%s не альбомный' % nm)
        out.append('%s: %d стр. %.0f×%.0f мм, %d примитивов, %d знаков'
                   % (nm, d.page_count, d[0].rect.width / 72 * 25.4,
                      d[0].rect.height / 72 * 25.4, draw, txt))
        d.close()
    ok(out, 'печатных PDF в папке нет')
    return '; '.join(out)

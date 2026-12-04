# -*- coding: utf-8 -*-
"""Тесты: загрузка, слои, список, досье, зум и панорама."""
from tharness import *

@test('страница грузится без ошибок', 'загрузка')
def t_boot(b):
    ctx, page, errs = open_map(b, intro=False)
    ok(page.locator('#boot').evaluate("e=>e.classList.contains('gone')"), 'экран загрузки не убран')
    ok(not page.locator('.boot-err').is_visible(), 'показана панель ошибки загрузки')
    px = page.evaluate("""()=>{const c=document.getElementById('base');
      const g=c.getContext('2d');const d=g.getImageData(0,0,c.width,c.height).data;
      const s=new Set(); for(let i=0;i<d.length;i+=4*997)s.add(d[i]+','+d[i+1]+','+d[i+2]);
      return s.size;}""")
    ok(px > 10, 'холст почти одноцветный — карта не нарисовалась (%d оттенков)' % px)
    page.click('#introGo')
    page.screenshot(path=os.path.join(SHOTS, '01-obshchiy-vid.png'))
    ok(not errs, 'ошибки в консоли: ' + '; '.join(errs[:4]))
    ctx.close(); return 'холст: %d различимых оттенков' % px

@test('заставка открывается и закрывается', 'загрузка')
def t_intro(b):
    ctx, page, errs = open_map(b, intro=False)
    ok(page.locator('#intro').is_visible(), 'заставка не показана при первом входе')
    page.click('#introGo')
    ok(not page.locator('#intro').is_visible(), 'заставка не закрылась')
    ok(page.evaluate("localStorage.getItem('hbm.seen')") == '1', 'флаг hbm.seen не записан')
    page.click('#brand')
    ok(page.locator('#intro').is_visible(), 'заставка не открывается по клику на шапку')
    page.keyboard.press('Escape')
    ok(not page.locator('#intro').is_visible(), 'Esc не закрывает заставку')
    ok(not errs, '; '.join(errs[:3]))
    ctx.close()

@test('все слои переключаются', 'слои')
def t_layers(b):
    ctx, page, errs = open_map(b)
    ids = page.evaluate("LAYERS.map(l=>[l.id,l.t])")
    checked = []
    for lid, typ in ids:
        c = chip(page, lid)
        ok(c.count() == 1, 'нет кнопки слоя ' + lid)
        if typ == 'tog':
            before = page.evaluate("id=>S[id]===true", lid)
            c.click(); page.wait_for_timeout(80)
            after = page.evaluate("id=>S[id]===true", lid)
            ok(before != after, 'слой %s не переключился' % lid)
            c.click(); page.wait_for_timeout(60)          # вернуть как было
        else:
            # заливка: повторный клик по включённой снимает её
            c.click(); page.wait_for_timeout(80)
            if not page.evaluate("id=>S.fill===id", lid):
                ok(page.evaluate("S.fill") == 'none', 'заливка снялась не в «нет»')
                c.click(); page.wait_for_timeout(80)
            ok(page.evaluate("id=>S.fill===id", lid), 'заливка %s не включилась' % lid)
        pressed = c.get_attribute('aria-pressed')
        ok(pressed in ('true', 'false'), 'у слоя %s нет состояния' % lid)
        checked.append(lid)
    ok(not errs, '; '.join(errs[:3]))
    ctx.close(); return 'проверено слоёв: %d' % len(checked)

@test('вкладки списка наполняются', 'список')
def t_tabs(b):
    ctx, page, errs = open_map(b)
    tabs = page.locator('#tabs button')
    n = tabs.count()
    ok(n >= 4, 'вкладок всего %d' % n)
    counts = {}
    for i in range(n):
        tb = tabs.nth(i)
        name = tb.inner_text()
        tb.click(); page.wait_for_timeout(120)
        ok(tb.get_attribute('aria-selected') == 'true', 'вкладка %s не выделилась' % name)
        rows = page.locator('#list .row').count()
        ok(rows > 0, 'вкладка %s пустая' % name)
        counts[name] = rows
    # вкладки должны помещаться в одну строку — эту ошибку уже ловили
    rects = page.evaluate("""()=>[...document.querySelectorAll('#tabs button')].map(b=>b.getBoundingClientRect().top)""")
    ok(max(rects) - min(rects) < 2, 'вкладки разъехались на две строки')
    ok(not errs, '; '.join(errs[:3]))
    ctx.close(); return ', '.join('%s: %d' % kv for kv in counts.items())

@test('поиск фильтрует список', 'список')
def t_search(b):
    ctx, page, errs = open_map(b)
    page.fill('#q', 'MERCEL'); page.wait_for_timeout(200)
    found = page.locator('#list .row').count()
    ok(found > 0, 'поиск по MERCEL ничего не нашёл')
    page.fill('#q', 'ъыъыъы'); page.wait_for_timeout(200)
    ok(page.locator('#list .row').count() == 0, 'мусорный запрос дал результаты')
    ok(page.locator('#list .empty').count() > 0, 'нет сообщения о пустом результате')
    page.fill('#q', ''); page.wait_for_timeout(200)
    ok(page.locator('#list .row').count() > 0, 'список не вернулся после очистки поиска')
    ok(not errs, '; '.join(errs[:3]))
    ctx.close(); return 'MERCEL: %d совпадений' % found

@test('открывается досье каждого объекта', 'досье')
def t_all_cards(b):
    ctx, page, errs = open_map(b)
    res = page.evaluate("""()=>{
      const src=[['dist',DISTRICTS],['gang',GANGS],['poi',POIS],['nomad',NOMADS],['corp',ALLCORP]];
      const bad=[]; let n=0, empty=0;
      for(const [t,arr] of src) for(const o of arr){
        try{ openCard(t,o.id); n++;
          const body=document.getElementById('dBody');
          const ttl=document.getElementById('dTitle').textContent.trim();
          if(!ttl||body.textContent.trim().length<20) {empty++; bad.push(t+':'+o.id+' пусто');}
        }catch(e){ bad.push(t+':'+o.id+' — '+e.message); }
      }
      return {n,empty,bad:bad.slice(0,8),types:src.map(s=>s[0]+':'+s[1].length)};
    }""")
    ok(not res['bad'], 'битые карточки: ' + '; '.join(res['bad']))
    ok(not errs, '; '.join(errs[:3]))
    page.evaluate("openCard('dist',DISTRICTS[0].id)")
    page.click('#dClose'); page.wait_for_timeout(120)
    ok(not page.locator('#dossier').evaluate("e=>e.classList.contains('open')"), 'досье не закрывается')
    ctx.close(); return 'открыто карточек: %d (%s)' % (res['n'], ', '.join(res['types']))

@test('зум и панорама', 'карта')
def t_zoom_pan(b):
    ctx, page, errs = open_map(b)
    k0, tx0, ty0 = view(page)
    bx = stage_box(page)
    cx, cy = bx['x'] + bx['width'] * .6, bx['y'] + bx['height'] * .5
    page.mouse.move(cx, cy); page.mouse.wheel(0, -600); page.wait_for_timeout(150)
    k1 = view(page)[0]
    ok(k1 > k0 * 1.05, 'колесо не приближает (%.3f → %.3f)' % (k0, k1))
    page.click('#zout'); page.wait_for_timeout(200)
    ok(view(page)[0] < k1, 'кнопка − не отдаляет')
    page.click('#zin'); page.wait_for_timeout(200)
    tx1 = view(page)[1]
    drag(page, cx, cy, cx - 160, cy - 90)
    k2, tx2, ty2 = view(page)
    ok(abs(tx2 - tx1) > 60, 'карта не тянется мышью (Δtx=%.1f)' % (tx2 - tx1))
    page.click('#zfit'); page.wait_for_timeout(450)
    k3, tx3, ty3 = view(page)
    ok(abs(k3 - k0) < k0 * .02 and abs(tx3 - tx0) < 3, 'кнопка «вся карта» не вернула вид')
    ok(not errs, '; '.join(errs[:3]))
    ctx.close(); return 'зум %.2f→%.2f, возврат к %.2f' % (k0, k1, k3)

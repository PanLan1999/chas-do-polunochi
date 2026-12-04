# -*- coding: utf-8 -*-
"""Тесты меток персонажей: постановка, правка, перетаскивание, перенос."""
import math
from tharness import *


def open_party(b, zoom=(1845, 850, 3.0), ctx=None):
    ctx, page, errs = open_map(b, ctx=ctx)
    page.evaluate("z=>zoomToW(z[0],z[1],z[2])", list(zoom))
    page.wait_for_timeout(500)
    chip(page, 'party').click()
    page.wait_for_timeout(150)
    return ctx, page, errs


def put_marker(page, fx=.5, fy=.45):
    """Включает режим и ставит метку. Возвращает координаты клика."""
    page.click('#party [data-a="add"]')
    page.wait_for_timeout(100)
    bx = stage_box(page)
    cx, cy = bx['x'] + bx['width'] * fx, bx['y'] + bx['height'] * fy
    click_map(page, cx, cy)
    return cx, cy


@test('метка ставится кликом по карте', 'метки')
def t_party_add(b):
    ctx, page, errs = open_party(b)
    ok(page.locator('#party').is_visible(), 'панель персонажей не появилась')
    ok(page.evaluate("PARTY.length") == 0, 'метки взялись из ниоткуда')
    cx, cy = put_marker(page)
    ok(page.evaluate("PARTY.length") == 1, 'метка не встала')
    wx, wy = c2w(page, cx, cy)
    m = page.evaluate("[PARTY[0].x,PARTY[0].y,PARTY[0].n,PARTY[0].c]")
    ok(math.hypot(m[0] - wx, m[1] - wy) < 0.6,
       'метка встала не туда: %.1f,%.1f вместо %.1f,%.1f' % (m[0], m[1], wx, wy))
    ok(page.evaluate("partyArm") is False, 'режим не снялся после постановки')
    ok(page.locator('#party .pt-row').count() == 1, 'метки нет в списке')
    ok(not errs, '; '.join(errs[:3]))
    ctx.close()
    return 'метка «%s», цвет %s' % (m[2], m[3])


@test('имя и заметка правятся в списке', 'метки')
def t_party_text(b):
    ctx, page, errs = open_party(b)
    put_marker(page)
    page.fill('#party .pt-name', 'Кайл Ренделл')
    page.wait_for_timeout(150)
    ok(page.evaluate("PARTY[0].n") == 'Кайл Ренделл', 'имя не сохранилось')
    page.fill('#party .pt-note', 'сессия 14, склад MERCEL')
    page.wait_for_timeout(150)
    ok(page.evaluate("PARTY[0].note") == 'сессия 14, склад MERCEL', 'заметка не сохранилась')
    saved = page.evaluate("JSON.parse(localStorage.getItem('hbm.party'))")
    ok(saved[0][0] == 'Кайл Ренделл', 'правка не легла в память браузера')
    ok(saved[0][4] == 'сессия 14, склад MERCEL', 'заметка не легла в память браузера')
    ok(not errs, '; '.join(errs[:3]))
    ctx.close()
    return 'подпись и строка «где и когда» сохраняются сразу'


@test('цвет метки меняется палитрой', 'метки')
def t_party_color(b):
    ctx, page, errs = open_party(b)
    put_marker(page)
    was = page.evaluate("PARTY[0].c")
    page.click('#party .pt-dot')
    page.wait_for_timeout(120)
    n = page.locator('#party .pt-pick button').count()
    ok(n == 8, 'в палитре %d цветов вместо 8' % n)
    page.locator('#party .pt-pick button').nth(5).click()
    page.wait_for_timeout(150)
    now = page.evaluate("PARTY[0].c")
    ok(now != was, 'цвет не поменялся')
    ok(page.locator('#party .pt-pick').count() == 0, 'палитра не закрылась после выбора')
    ok(page.evaluate("JSON.parse(localStorage.getItem('hbm.party'))[0][1]") == now,
       'цвет не сохранился')
    ok(not errs, '; '.join(errs[:3]))
    ctx.close()
    return '%s → %s' % (was, now)


@test('метка тянется мышью, карта при этом стоит', 'метки')
def t_party_drag(b):
    ctx, page, errs = open_party(b)
    cx, cy = put_marker(page)
    x0, y0 = page.evaluate("[PARTY[0].x,PARTY[0].y]")
    tx0 = view(page)[1]
    drag(page, cx, cy - 15, cx + 120, cy + 70)
    x1, y1 = page.evaluate("[PARTY[0].x,PARTY[0].y]")
    tx1 = view(page)[1]
    ok(math.hypot(x1 - x0, y1 - y0) > 1, 'метка не сдвинулась')
    ok(abs(tx1 - tx0) < 1, 'вместе с меткой уехала карта (Δtx=%.1f)' % (tx1 - tx0))
    k = view(page)[0]
    ok(abs((x1 - x0) * k - 120) < 12 and abs((y1 - y0) * k - 70) < 12,
       'метка съехала не туда: %.0f,%.0f px вместо 120,70' % ((x1 - x0) * k, (y1 - y0) * k))
    ok(page.evaluate("JSON.parse(localStorage.getItem('hbm.party'))[0][2]") == round(x1, 1),
       'новое место не сохранилось')
    ok(not errs, '; '.join(errs[:3]))
    ctx.close()
    return 'метка переехала на %.0f px, карта не дрогнула' % math.hypot((x1 - x0) * k, (y1 - y0) * k)


@test('клики по панели персонажей не ставят метки', 'метки')
def t_party_no_leak(b):
    ctx, page, errs = open_party(b)
    put_marker(page)
    page.click('#party [data-a="add"]')      # снова в режим постановки
    page.wait_for_timeout(100)
    ok(page.evaluate("partyArm") is True, 'режим не включился')
    for sel in ('#party .pt-note', '#party .pt-name', '#party .pt-hint',
                '#party .pt-top b'):
        if page.locator(sel).count() == 0:
            continue
        page.click(sel, force=True)
        page.wait_for_timeout(120)
        ok(page.evaluate("PARTY.length") == 1,
           'клик по %s поставил метку под панелью' % sel)
    ok(not errs, '; '.join(errs[:3]))
    ctx.close()
    return 'панель не пропускает клики на карту'


@test('метки не накладываются друг на друга', 'метки')
def t_party_stack(b):
    ctx, page, errs = open_party(b)
    cx, cy = put_marker(page)
    page.click('#party [data-a="add"]')
    page.wait_for_timeout(100)
    click_map(page, cx + 4, cy + 4)          # почти в ту же точку
    ok(page.evaluate("PARTY.length") == 1, 'вторая метка легла поверх первой')
    ok(page.evaluate("partyArm") is True,
       'после отказа режим постановки снялся — игрок решит, что метка встала')
    click_map(page, cx + 140, cy + 90)       # режим ещё включён, ставим в стороне
    ok(page.evaluate("PARTY.length") == 2, 'вторая метка не встала в стороне')
    cols = page.evaluate("[PARTY[0].c,PARTY[1].c]")
    ok(cols[0] != cols[1], 'обеим меткам достался один цвет')
    page.screenshot(path=os.path.join(SHOTS, '03-metki.png'))
    ok(not errs, '; '.join(errs[:3]))
    ctx.close()
    return 'соседняя метка отбита, цвета разные: %s и %s' % tuple(cols)


@test('кнопки «→» и «×» работают', 'метки')
def t_party_go_del(b):
    ctx, page, errs = open_party(b)
    cx, cy = put_marker(page)
    page.click('#zfit')
    page.wait_for_timeout(450)
    k0 = view(page)[0]
    page.click('#party [data-a="go"]')
    page.wait_for_timeout(600)
    k1, tx1, ty1 = view(page)
    ok(k1 > k0, 'кнопка «→» не приблизила (%.2f → %.2f)' % (k0, k1))
    bx = stage_box(page)
    mx, my = page.evaluate("[PARTY[0].x,PARTY[0].y]")
    sx, sy = mx * k1 + tx1, my * k1 + ty1
    ok(abs(sx - bx['width'] / 2) < bx['width'] * .25 and
       abs(sy - bx['height'] / 2) < bx['height'] * .25,
       'метка после «→» не в середине экрана')
    page.click('#party [data-a="del"]')
    page.wait_for_timeout(200)
    ok(page.evaluate("PARTY.length") == 0, 'метка не удалилась')
    ok(page.locator('#party .pt-hint').count() > 0, 'нет подсказки при пустом списке')
    ok(page.evaluate("JSON.parse(localStorage.getItem('hbm.party')).length") == 0,
       'удаление не сохранилось')
    ok(not errs, '; '.join(errs[:3]))
    ctx.close()


@test('метки переживают перезагрузку страницы', 'метки')
def t_party_persist(b):
    ctx, page, errs = open_party(b)
    put_marker(page, .45, .40)
    page.fill('#party .pt-name', 'Ниса')
    page.fill('#party .pt-note', 'ушла в Вентуру')
    page.wait_for_timeout(200)
    page.click('#party [data-a="add"]')
    page.wait_for_timeout(100)
    bx = stage_box(page)
    click_map(page, bx['x'] + bx['width'] * .65, bx['y'] + bx['height'] * .62)
    before = page.evaluate("PARTY.map(m=>[m.n,m.c,+m.x.toFixed(1),+m.y.toFixed(1),m.note])")
    page.close()
    ctx2, page2, errs2 = open_map(b, ctx=ctx)          # тот же браузер и хранилище
    after = page2.evaluate("PARTY.map(m=>[m.n,m.c,+m.x.toFixed(1),+m.y.toFixed(1),m.note])")
    ok(after == before, 'после перезагрузки метки другие:\n  было %s\n  стало %s'
       % (before, after))
    ok(page2.evaluate("S.party") is True, 'слой меток выключен, метки не видно')
    ok(page2.locator('#party').is_visible(), 'панель не открылась при готовых метках')
    ok(chip(page2, 'party').get_attribute('aria-pressed') == 'true',
       'кнопка слоя не подсвечена')
    ok(not errs2, '; '.join(errs2[:3]))
    ctx.close()
    return 'две метки восстановлены с именами и заметками'


@test('код переносит метки на другое устройство', 'метки')
def t_party_code(b):
    ctx, page, errs = open_party(b)
    put_marker(page, .45, .40)
    page.fill('#party .pt-name', 'Док')
    page.fill('#party .pt-note', 'клиника, Уоттс')
    page.wait_for_timeout(200)
    code = page.evaluate("partyEncode()")
    ok(code and len(code) > 10, 'код пустой')
    ok('+' not in code and '/' not in code, 'в коде символы, которые ломают ссылку')
    src = page.evaluate("PARTY.map(m=>[m.n,m.c,+m.x.toFixed(1),+m.y.toFixed(1),m.note])")
    ctx.close()

    # чистый браузер, метки приезжают ссылкой
    ctx2, page2, errs2 = open_map(b, hash='#p=' + code)
    got = page2.evaluate("PARTY.map(m=>[m.n,m.c,+m.x.toFixed(1),+m.y.toFixed(1),m.note])")
    ok(got == src, 'ссылка привезла не то:\n  было %s\n  стало %s' % (src, got))
    ok(page2.evaluate("S.party") is True, 'слой не включился при метках из ссылки')
    ok(page2.evaluate("localStorage.getItem('hbm.party')"), 'метки из ссылки не сохранились')
    ok(not errs2, '; '.join(errs2[:3]))
    ctx2.close()

    # тот же код, но вставленный кнопкой
    ctx3, page3, errs3 = open_party(b)
    answers, seen = [code], []

    def dlg(d):
        seen.append(d.type)
        d.accept(answers.pop(0) if answers and d.type == 'prompt' else '')
    page3.on('dialog', dlg)
    page3.click('#party [data-a="paste"]')
    page3.wait_for_timeout(300)
    got3 = page3.evaluate("PARTY.map(m=>[m.n,m.c,+m.x.toFixed(1),+m.y.toFixed(1),m.note])")
    ok(got3 == src, 'кнопка «Вставить код» привезла не то: %s' % got3)
    answers.append('это не код')
    page3.click('#party [data-a="paste"]')
    page3.wait_for_timeout(400)
    ok(page3.evaluate("PARTY.length") == 1, 'мусорный код снёс метки')
    ok('alert' in seen, 'на битый код нет предупреждения')
    ok(not errs3, '; '.join(errs3[:3]))
    ctx3.close()
    return 'код длиной %d символов, ссылка и вставка дают то же самое' % len(code)


@test('линейка и персонажи не наезжают друг на друга', 'вёрстка')
def t_stack_panels(b):
    ctx, page, errs = open_party(b)
    put_marker(page)
    chip(page, 'ruler').click()
    page.wait_for_timeout(250)
    p = page.locator('#party').bounding_box()
    r = page.locator('#ruler').bounding_box()
    ok(r['y'] >= p['y'] + p['height'] - 1,
       'панели наложились: персонажи %.0f..%.0f, линейка с %.0f'
       % (p['y'], p['y'] + p['height'], r['y']))
    page.click('#ruler .rl-arm')
    page.wait_for_timeout(200)
    r2 = page.locator('#ruler').bounding_box()
    p2 = page.locator('#party').bounding_box()
    ok(r2['y'] >= p2['y'] + p2['height'] - 1, 'панели разъехались после включения режима')
    page.screenshot(path=os.path.join(SHOTS, '04-dve-paneli.png'))
    ok(not errs, '; '.join(errs[:3]))
    ctx.close()
    return 'линейка встаёт под персонажами, зазор %.0f px' % (r['y'] - p['y'] - p['height'])

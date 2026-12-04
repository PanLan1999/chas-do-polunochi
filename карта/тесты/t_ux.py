# -*- coding: utf-8 -*-
"""Тесты удобства (v20, patch22.py): сворачиваемый указатель, точность
значков, досье и кнопки масштаба, скрытые слои, тачпад, рамка мира,
подписи без наложений, поиск по всем вкладкам, ссылки на досье, легенда,
подсказка у курсора, клавиатура, телефон."""
import re
from tharness import *

OVERLAP = """()=>{
  const vis=e=>e.style.display!=='none';
  const poi=[...document.querySelectorAll('.poi')].filter(e=>vis(e)&&!e.classList.contains('mute'))
    .map(e=>e.querySelector('.pt').getBoundingClientRect()).filter(r=>r.width>0);
  const dist=[...document.querySelectorAll('.lab.dist')].filter(e=>vis(e)&&e.style.opacity==='1')
    .map(e=>e.getBoundingClientRect());
  const cross=(a,b)=>a.left<b.right-1&&a.right>b.left+1&&a.top<b.bottom-1&&a.bottom>b.top+1;
  let pp=0,pd=0;
  for(let i=0;i<poi.length;i++){
    for(let j=i+1;j<poi.length;j++)if(cross(poi[i],poi[j]))pp++;
    for(const d of dist)if(cross(poi[i],d))pd++;
  }
  return [poi.length,pp,pd];
}"""


def rail_w(page):
    return page.locator('#rail').bounding_box()['width']


@test('указатель сворачивается, карта не сдвигается', 'указатель')
def t_rail_collapse(b):
    ctx, page, errs = open_map(b)
    page.evaluate("zoomToW(1845,850,2)")
    page.wait_for_timeout(300)
    bx = stage_box(page)
    cx, cy = bx['x'] + bx['width'] * .5, bx['y'] + bx['height'] * .5
    wx, wy = c2w(page, cx, cy)
    page.click('#mobToggle')
    page.wait_for_timeout(450)
    ok(rail_w(page) < 2, 'указатель не свернулся (%.0f px)' % rail_w(page))
    bx1 = stage_box(page)
    ok(bx1['width'] > bx['width'] + 250,
       'карта не забрала место указателя (%.0f → %.0f)' % (bx['width'], bx1['width']))
    sx, sy = w2c(page, wx, wy)
    ok(abs(sx - cx) < 1.5 and abs(sy - cy) < 1.5,
       'карта сдвинулась на %.1f, %.1f px' % (sx - cx, sy - cy))
    ok(page.get_attribute('#mobToggle', 'aria-expanded') == 'false',
       'кнопка не сообщает, что указатель свёрнут')
    ok(page.evaluate("localStorage.getItem('hbm.rail')") == '0', 'состояние не запомнено')
    page.keyboard.press('BracketLeft')
    page.wait_for_timeout(450)
    ok(rail_w(page) > 280, 'клавиша [ не развернула указатель')
    page.click('#railTab')
    page.wait_for_timeout(450)
    ok(rail_w(page) < 2, 'язычок у края не сворачивает указатель')
    page.reload(wait_until='load')
    page.wait_for_selector('#boot.gone')
    page.wait_for_timeout(60)                  # меньше длины перехода: анимации быть не должно
    ok(rail_w(page) < 2, 'после перезагрузки указатель развернулся или сворачивается у всех на глазах')
    page.keyboard.press('/')
    page.wait_for_timeout(500)
    ok(rail_w(page) > 280, 'клавиша / не развернула указатель')
    ok(page.evaluate("document.activeElement.id") == 'q', 'клавиша / не поставила курсор в поиск')
    ok(not errs, '; '.join(errs[:3]))
    ctx.close()
    return 'карта забрала %.0f px и не сдвинулась; ☰, язычок и [ работают, состояние помнится' \
        % (bx1['width'] - bx['width'])


PIN_DEV = """()=>{const st=document.getElementById('stage').getBoundingClientRect(); let m=0,n=0;
  for(const L of PLAB){ if(L.off)continue;
    const r=L.el.querySelector('.pin').getBoundingClientRect();
    m=Math.max(m,Math.hypot(r.left+r.width/2-st.left-L.sx, r.top+r.height/2-st.top-L.sy)); n++; }
  return [m,n,PLAB.filter(L=>!L.off&&L.el.classList.contains('flip')).length];}"""


@test('значок места стоит точно в своей координате', 'точность')
def t_pin_anchor(b):
    res = []
    for touch in (False, True):
        c = b.new_context(viewport={'width': 1440, 'height': 900}, device_scale_factor=1,
                          has_touch=touch)
        ctx, page, errs = open_map(b, ctx=c)
        if touch:                      # пальцевые отступы включает (hover:none)
            c.new_cdp_session(page).send('Emulation.setEmulatedMedia',
                                         {'features': [{'name': 'hover', 'value': 'none'}]})
            page.wait_for_timeout(100)
        worst, flips = 0, 0
        for kk in (0.5, 1.6, 4.0):
            page.evaluate("z=>zoomTo(34.05,-118.25,z)", kk)
            page.wait_for_timeout(300)
            m, n, f = page.evaluate(PIN_DEV)
            worst, flips = max(worst, m), flips + f
        page.evaluate("fit()")
        page.wait_for_timeout(300)
        m, n, f = page.evaluate(PIN_DEV)          # общий план: тут подписи у края переносятся влево
        worst, flips = max(worst, m), flips + f
        ok(worst < 1.5, '%s: значок отстоит от своей точки на %.1f px'
           % ('палец' if touch else 'мышь', worst))
        ok(not errs, '; '.join(errs[:3]))
        res.append(worst)
        c.close()
    return 'наибольшее отклонение: мышь %.2f px, палец %.2f px (было 116 и 125 px)' % tuple(res)


@test('досье не закрывает кнопки масштаба', 'досье')
def t_ctl_visible(b):
    ctx, page, errs = open_map(b)
    page.evaluate("openCard('dist','downtown')")
    page.wait_for_timeout(600)
    at = page.evaluate("""()=>{const r=document.getElementById('zin').getBoundingClientRect();
       const e=document.elementFromPoint(r.x+r.width/2,r.y+r.height/2); return e&&(e.id||e.className);}""")
    ok(at == 'zin', 'кнопку «+» закрывает %s' % at)
    k0 = view(page)[0]
    page.click('#zin')
    page.wait_for_timeout(350)
    ok(view(page)[0] > k0 * 1.2, '«+» при открытом досье не приближает')
    ok(page.evaluate("S.sel") == 'downtown', 'клик по «+» закрыл досье')
    page.click('#lgToggle')
    page.wait_for_timeout(150)
    ok(page.evaluate("S.sel") == 'downtown', 'клик по легенде закрыл досье')
    ok(not errs, '; '.join(errs[:3]))
    ctx.close()
    return 'при открытом досье «+» виден и работает, досье остаётся открытым'


@test('выключенный слой не кликается', 'слои')
def t_hidden_layer(b):
    ctx, page, errs = open_map(b)
    cid, at = page.evaluate("(()=>{const c=CORPS.find(c=>c.k==='hq');return [c.id,c.at]})()")
    page.evaluate("a=>zoomTo(a[0],a[1],5)", at)
    page.wait_for_timeout(300)
    w = page.evaluate("a=>P(a[0],a[1])", at)
    chip(page, 'corps').click()
    page.wait_for_timeout(200)
    cx, cy = w2c(page, w[0], w[1])
    hov = page.evaluate("p=>{const e=document.elementFromPoint(p[0],p[1]);return e.classList.contains('lm')}",
                        [cx, cy])
    ok(not hov, 'здание выключенного слоя ловит мышь')
    click_map(page, cx, cy)
    ok(page.evaluate("[S.selType,S.sel]") != ['corp', cid], 'здание выключенного слоя открыло досье')
    page.evaluate("close_()")
    chip(page, 'corps').click()
    page.wait_for_timeout(200)
    cx, cy = w2c(page, w[0], w[1])
    click_map(page, cx, cy)
    ok(page.evaluate("[S.selType,S.sel]") == ['corp', cid], 'включённый слой перестал кликаться')
    ok(not errs, '; '.join(errs[:3]))
    ctx.close()
    return 'со слоем «Корпы» выключенным %s не ловит клик, со включённым — открывается' % cid


@test('клик по карте не прыгает камерой', 'карта')
def t_click_no_jump(b):
    ctx, page, errs = open_map(b)
    page.evaluate("zoomToW(1845,850,6)")
    page.wait_for_timeout(300)
    bx = stage_box(page)
    k0, tx0, ty0 = view(page)
    click_map(page, bx['x'] + bx['width'] * .35, bx['y'] + bx['height'] * .5)
    page.wait_for_timeout(500)
    k1, tx1, ty1 = view(page)
    ok(page.evaluate("S.selType") in ('dist', 'corp', 'poi'), 'клик по карте не открыл досье')
    ok(abs(k1 - k0) < 1e-6, 'масштаб сменился: %.2f → %.2f' % (k0, k1))
    ok(abs(tx1 - tx0) < 1 and abs(ty1 - ty0) < 1,
       'карта уехала на %.0f, %.0f px' % (tx1 - tx0, ty1 - ty0))
    page.evaluate("close_()")
    page.wait_for_timeout(300)
    px, py = bx['x'] + bx['width'] * .92, bx['y'] + bx['height'] * .5
    wx, wy = c2w(page, px, py)
    click_map(page, px, py)
    page.wait_for_timeout(700)
    sx, sy = w2c(page, wx, wy)
    dl = page.locator('#dossier').bounding_box()['x']
    ok(sx < dl - 20, 'точка клика осталась под досье (%.0f, край досье %.0f)' % (sx, dl))
    ok(abs(view(page)[0] - k0) < 1e-6, 'досье у правого края поменяло масштаб')
    ok(not errs, '; '.join(errs[:3]))
    ctx.close()
    return 'клик в середине: камера стоит; у правого края: карта отъехала из-под досье, масштаб тот же'


@test('тачпад и колесо зумят соразмерно прокрутке', 'карта')
def t_trackpad(b):
    ctx, page, errs = open_map(b)
    bx = stage_box(page)
    page.mouse.move(bx['x'] + bx['width'] / 2, bx['y'] + bx['height'] / 2)
    k0 = view(page)[0]
    for i in range(10):
        page.mouse.wheel(0, -4)
        page.wait_for_timeout(16)
    page.wait_for_timeout(200)
    tp = view(page)[0] / k0
    ok(tp < 1.15, 'десять мелких событий тачпада увеличили в %.2f раза' % tp)
    k1 = view(page)[0]
    page.mouse.wheel(0, -100)
    page.wait_for_timeout(200)
    wh = view(page)[0] / k1
    ok(1.1 < wh < 1.3, 'щелчок колеса дал ×%.2f' % wh)
    ok(not errs, '; '.join(errs[:3]))
    ctx.close()
    return 'тачпад 10 × 4 px: ×%.2f (было ×5,23), щелчок колеса 100 px: ×%.2f' % (tp, wh)


@test('карту не утащить за край и не отдалить в точку', 'карта')
def t_bounds(b):
    ctx, page, errs = open_map(b)
    bx = stage_box(page)
    for i in range(6):
        drag(page, bx['x'] + bx['width'] - 50, bx['y'] + 300, bx['x'] + 50, bx['y'] + 300, steps=5)
    share = page.evaluate("""()=>{const L=WA[0]*k+tx,R=WB[0]*k+tx,T=WA[1]*k+ty,B=WB[1]*k+ty;
      return Math.max(0,Math.min(R,cw)-Math.max(L,0))*Math.max(0,Math.min(B,ch)-Math.max(T,0))/(cw*ch);}""")
    ok(share > 0.1, 'после шести рывков на экране %.0f%% карты' % (share * 100))
    page.evaluate("fit()")
    page.mouse.move(bx['x'] + bx['width'] / 2, bx['y'] + bx['height'] / 2)
    for i in range(30):
        page.mouse.wheel(0, 300)
        page.wait_for_timeout(5)
    page.wait_for_timeout(200)
    kk, kf = page.evaluate("[k,fitView()[0]]")
    ok(kk >= kf * 0.69, 'отдалилось до %.3f при общем плане %.3f' % (kk, kf))
    ok(not errs, '; '.join(errs[:3]))
    ctx.close()
    return 'после рывков видно %.0f%% карты, отдаление упирается в %.0f%% общего плана' \
        % (share * 100, kk / kf * 100)


@test('перезагрузка после ссылки с метками не теряет правки', 'метки')
def t_party_hash_reload(b):
    ctx, page, errs = open_map(b)
    page.evaluate("PARTY.push({n:'Исходное',c:'#22d3ee',x:1845,y:850,note:''})")
    code = page.evaluate("partyEncode()")
    other = page.evaluate("partySet([['Чужой','#a3e635',1900,900,'']]),partyEncode()")
    ctx.close()
    ctx, page, errs = open_map(b, hash='#p=' + code)
    ok('p=' not in page.evaluate("location.hash"), 'код меток остался в адресе')
    page.fill('#party .pt-name', 'Переименовал')
    page.wait_for_timeout(200)
    page.reload(wait_until='load')
    page.wait_for_selector('#boot.gone')
    names = page.evaluate("PARTY.map(m=>m.n)")
    ok(names == ['Переименовал'], 'после перезагрузки правка пропала: %s' % names)
    seen = []
    page.on('dialog', lambda d: (seen.append(d.type), d.dismiss()))
    page.evaluate("c=>{location.hash='p='+c}", other)
    page.reload(wait_until='load')
    page.wait_for_selector('#boot.gone')
    ok('confirm' in seen, 'чужие метки по ссылке заменили свои без вопроса')
    ok(page.evaluate("PARTY.map(m=>m.n)") == ['Переименовал'], 'после отказа свои метки пропали')
    ok(not errs, '; '.join(errs[:3]))
    ctx.close()
    return 'код уходит из адреса после загрузки; чужие метки — только с согласия'


@test('подписи мест не налезают друг на друга', 'подписи')
def t_label_overlap(b):
    ctx, page, errs = open_map(b)
    got = []
    for la, lo, kk in ((34.05, -118.25, 1.6), (34.05, -118.25, 3.5), (33.90, -118.10, 1.0),
                       (33.20, -117.30, 2.0)):
        page.evaluate("z=>zoomTo(z[0],z[1],z[2])", [la, lo, kk])
        page.wait_for_timeout(400)
        n, pp, pd = page.evaluate(OVERLAP)
        ok(pp == 0, 'зум %.1f: %d пар подписей мест налезают друг на друга' % (kk, pp))
        ok(pd == 0, 'зум %.1f: %d подписей мест налезают на названия районов' % (kk, pd))
        got.append(n)
    ok(not errs, '; '.join(errs[:3]))
    ctx.close()
    return 'на четырёх видах подписано мест: %s, наложений нет (было 26 пар на зуме 1,6)' \
        % ', '.join(map(str, got))


@test('поиск показывает находки во всех вкладках', 'список')
def t_search_tabs(b):
    ctx, page, errs = open_map(b)
    page.fill('#q', 'MERCEL')
    page.wait_for_timeout(200)
    cnt = page.evaluate("[...document.querySelectorAll('#tabs .cnt')].map(e=>+e.textContent)")
    ok(len(cnt) == 4 and cnt[2] > 0, 'нет счётчиков находок во вкладках: %s' % cnt)
    top = page.evaluate("[...document.querySelectorAll('#tabs button')].map(b=>b.getBoundingClientRect().top)")
    ok(max(top) - min(top) < 2, 'со счётчиками вкладки разъехались на две строки')
    over = page.evaluate("""()=>{const r=document.getElementById('rail').getBoundingClientRect();
      return Math.max(...[...document.querySelectorAll('#tabs button')].map(b=>{
        const c=b.getBoundingClientRect(); return Math.max(c.right-r.right, b.scrollWidth-b.clientWidth);}));}""")
    ok(over <= 1, 'со счётчиками вкладки не влезают в указатель на %.0f px' % over)
    page.fill('#q', 'черных потрошит')                     # «е» вместо «ё»
    page.wait_for_timeout(200)
    ok(sum(page.evaluate("[...document.querySelectorAll('#tabs .cnt')].map(e=>+e.textContent)")) > 0,
       'поиск различает «е» и «ё»')
    # запрос, которого нет в районах, но есть в других вкладках, — берём из самих данных
    q = page.evaluate("""(()=>{for(const o of ALLCORP.concat(POIS)){
        const w=norm(o.n).split(/[^a-zа-я0-9-]+/).find(x=>x.length>=5); if(!w)continue;
        const F=found(w); if(!F.dist.length&&F.corp.length+F.poi.length)return w;}
      return null;})()""")
    ok(q, 'не нашлось запроса для проверки пустой вкладки')
    page.fill('#q', q)
    page.wait_for_timeout(150)
    page.click('#tabs [data-tab="dist"]')
    page.wait_for_timeout(150)
    ok(page.locator('#list .empty [data-jump]').count() > 0, 'пустая вкладка не предлагает другие')
    page.locator('#list .empty [data-jump]').first.click()
    page.wait_for_timeout(150)
    ok(page.locator('#list .row').count() > 0, 'переход из пустой вкладки ничего не показал')
    ok(page.locator('#list .row mark, #list .row .snip').count() > 0, 'совпадение не подсвечено')
    page.focus('#q')
    page.keyboard.press('Enter')
    page.wait_for_timeout(300)
    ok(page.evaluate("S.sel") is not None, 'Enter в поиске не открыл первое найденное')
    ok(not errs, '; '.join(errs[:3]))
    ctx.close()
    return '«MERCEL»: %s по вкладкам; «е» = «ё»; пустая вкладка ведёт к находкам («%s»)' \
        % ('/'.join(map(str, cnt)), q)


@test('ссылка #o= открывает досье, «назад» возвращает', 'досье')
def t_deeplink_back(b):
    ctx, page, errs = open_map(b, hash='#o=gang.hoovers')
    ok(not page.locator('#intro').is_visible(), 'заставка закрыла досье, открытое по ссылке')
    ok(page.evaluate("[S.selType,S.sel]") == ['gang', 'hoovers'], 'ссылка не открыла досье Хуверов')
    page.locator('#dBody .lnk[data-t="dist"]').first.click()
    page.wait_for_timeout(500)
    ok(page.evaluate("S.selType") == 'dist', 'ссылка внутри досье не сработала')
    ok(page.locator('#dBack').is_visible(), 'нет кнопки «назад»')
    ok('Hoover' in page.inner_text('#dBackN'), 'кнопка «назад» не говорит, куда вернёт')
    page.click('#dBack')
    page.wait_for_timeout(500)
    ok(page.evaluate("[S.selType,S.sel]") == ['gang', 'hoovers'], '«назад» не вернул к банде')
    ok(not page.locator('#dBack').is_visible(), '«назад» видна, хотя возвращаться некуда')
    page.wait_for_timeout(400)
    ok('o=gang.hoovers' in page.evaluate("location.hash"), 'адрес не помнит открытое досье')
    page.keyboard.press('Escape')
    page.wait_for_timeout(500)
    ok(page.evaluate("S.sel") is None, 'Esc не закрыл досье')
    ok('o=' not in page.evaluate("location.hash"), 'закрытое досье осталось в адресе')
    ok(not errs, '; '.join(errs[:3]))
    ctx.close()
    return '#o=gang.hoovers открывает досье, «назад» возвращает, адрес следит за досье'


@test('легенда сворачивается и объясняет заливку', 'легенда')
def t_legend(b):
    ctx, page, errs = open_map(b)
    h0 = page.locator('#legend').bounding_box()['height']
    page.click('#lgToggle')
    page.wait_for_timeout(150)
    h1 = page.locator('#legend').bounding_box()['height']
    ok(h1 < h0 * 0.5, 'легенда не свернулась (%.0f → %.0f px)' % (h0, h1))
    ok('OpenStreetMap' in page.inner_text('#legend .attr'), 'свёрнутая легенда спрятала лицензию OSM')
    page.reload(wait_until='load')
    page.wait_for_selector('#boot.gone')
    ok(page.locator('#legend').bounding_box()['height'] < h0 * 0.5, 'после перезагрузки легенда развернулась')
    page.click('#lgToggle')
    page.wait_for_timeout(150)
    chip(page, 'gangs').click()
    page.wait_for_timeout(150)
    ok('банд' in page.inner_text('#lgFill').lower(), 'при заливке бандами легенда говорит об угрозе')
    chip(page, 'gangs').click()
    page.wait_for_timeout(150)
    ok('выключ' in page.inner_text('#lgFill').lower(), 'без заливки легенда этого не говорит')
    chip(page, 'danger').click()
    page.wait_for_timeout(150)
    ok('угроз' in page.inner_text('#lgFill').lower(), 'шкала угрозы не вернулась')
    ok(page.locator('#legend .sym.dash').count() == 1 and page.locator('#legend .sym.hollow').count() == 1,
       'в условных знаках нет приблизительного места или указателя за край')
    ok(not errs, '; '.join(errs[:3]))
    ctx.close()
    return 'легенда сворачивается до %.0f px из %.0f и помнит это; верх следует за заливкой' % (h1, h0)


@test('подсказка у района называет его банды', 'подсказка')
def t_tooltip(b):
    ctx, page, errs = open_map(b)
    did, gangs, anc = page.evaluate("""(()=>{const d=DISTRICTS.find(d=>gangsOf[d.id].length>=2);
      return [d.id,gangsOf[d.id].slice(0,5).map(g=>G[g].n),ANCHOR[d.id]]})()""")
    page.evaluate("a=>zoomToW(a[0],a[1],1.2)", anc)
    page.wait_for_timeout(400)
    cx, cy = w2c(page, anc[0], anc[1])
    spot = None
    for dx, dy in ((0, 0), (30, 25), (-30, 25), (30, -25), (-30, -25), (60, 0), (-60, 0)):
        hitd = page.evaluate("p=>{const e=document.elementFromPoint(p[0],p[1]);"
                             "return e&&e.classList.contains('dz')?e.dataset.id:null}", [cx + dx, cy + dy])
        if hitd == did:
            spot = (cx + dx, cy + dy)
            break
    ok(spot, 'не нашлось места над районом %s без значков' % did)
    page.mouse.move(spot[0] - 3, spot[1])
    page.mouse.move(*spot)
    page.wait_for_timeout(450)
    ok(page.locator('#tip').is_visible(), 'подсказка над районом не появилась')
    txt = page.inner_text('#tip')
    miss = [g for g in gangs if g not in txt]
    ok(not miss, 'в подсказке нет банд: %s' % ', '.join(miss))
    page.mouse.down()
    page.mouse.move(spot[0] + 60, spot[1] + 30, steps=4)
    ok(not page.locator('#tip').is_visible(), 'подсказка висит, пока тянут карту')
    page.mouse.up()
    ok(not errs, '; '.join(errs[:3]))
    ctx.close()
    return 'над районом %s подсказка: угроза и банды (%d)' % (did, len(gangs))


@test('клавиши: + − 0, стрелки и цепочка Esc', 'клавиатура')
def t_keys(b):
    ctx, page, errs = open_map(b)
    k0, tx0, ty0 = view(page)
    page.keyboard.press('+')
    page.wait_for_timeout(300)
    ok(view(page)[0] > k0 * 1.3, 'клавиша + не приближает')
    page.keyboard.press('-')
    page.wait_for_timeout(300)
    ok(abs(view(page)[0] - k0) < k0 * 0.02, 'клавиша − не отдаляет обратно')
    page.keyboard.press('ArrowRight')
    page.wait_for_timeout(300)
    ok(view(page)[1] < tx0 - 50, 'стрелка не двигает карту')
    page.keyboard.press('0')
    page.wait_for_timeout(450)
    ok(abs(view(page)[1] - tx0) < 3, 'клавиша 0 не вернула общий план')
    page.evaluate("openCard('dist','downtown')")
    page.wait_for_timeout(400)
    page.fill('#q', 'якудза')
    page.keyboard.press('Escape')
    ok(page.input_value('#q') == '' and page.evaluate("S.sel") == 'downtown',
       'первый Esc должен очистить поиск и не трогать досье')
    page.keyboard.press('Escape')
    ok(page.evaluate("document.activeElement.id") != 'q', 'второй Esc не убрал курсор из поиска')
    page.keyboard.press('Escape')
    ok(page.evaluate("S.sel") is None, 'третий Esc не закрыл досье')
    ok(not errs, '; '.join(errs[:3]))
    ctx.close()
    return '+ − 0 и стрелки работают; Esc: поиск → курсор → досье'


@test('заставка: клик мимо закрывает, цифры по данным', 'загрузка')
def t_intro_v20(b):
    ctx, page, errs = open_map(b, intro=False)
    ok(page.locator('#intro').is_visible(), 'заставка не показана при первом входе')
    page.mouse.click(12, 450)
    page.wait_for_timeout(150)
    ok(not page.locator('#intro').is_visible(), 'клик мимо обложки и текста не закрыл заставку')
    ok(page.evaluate("localStorage.getItem('hbm.seen')") == '1', 'закрытие кликом мимо не запомнено')
    want = page.evaluate("[DISTRICTS.length,GANGS.length,NOMADS.length,CORPS.length,POLICE.length,POIS.length]")
    got = [int(x) for x in re.findall(r'\d+', page.inner_text('#introCount'))]
    ok(got == want, 'цифры на заставке %s, по данным %s' % (got, want))
    og = page.get_attribute('meta[property="og:description"]', 'content')
    ok([int(x) for x in re.findall(r'\d+', og)] == want, 'превью ссылки врёт: ' + og)
    ok(not errs, '; '.join(errs[:3]))
    text = page.inner_text('#introCount')
    ctx.close()
    return 'на заставке и в превью: «%s»' % text


@test('телефон: шапка в одну строку, боком — досье сбоку', 'мобильный')
def t_mobile_v20(b):
    out = []
    for w, h in ((390, 844), (844, 390)):
        c = b.new_context(viewport={'width': w, 'height': h}, device_scale_factor=2,
                          is_mobile=True, has_touch=True)
        ctx, page, errs = open_map(b, ctx=c)
        iw = page.evaluate("innerWidth")
        ok(iw == w, '%d×%d: страница шире экрана, браузер отдалил её до %d px' % (w, h, iw))
        mh = page.locator('.mast').bounding_box()['height']
        ok(mh < (110 if h > w else 60), '%d×%d: шапка %.0f px' % (w, h, mh))
        tops = page.evaluate("[...document.querySelectorAll('#layers .chip')].map(e=>Math.round(e.getBoundingClientRect().top))")
        ok(len(set(tops)) == 1, '%d×%d: фишки слоёв в несколько строк' % (w, h))
        page.evaluate("openCard('dist','downtown')")
        page.wait_for_timeout(600)
        d = page.locator('#dossier').bounding_box()
        if w > h:
            ok(d['width'] < w * 0.7, 'боком досье закрывает всю карту (%.0f px)' % d['width'])
            at = page.evaluate("""()=>{const r=document.getElementById('zin').getBoundingClientRect();
               const e=document.elementFromPoint(r.x+r.width/2,r.y+r.height/2);return e&&e.id}""")
            ok(at == 'zin', 'боком досье закрывает кнопки масштаба')
            a = page.locator('.legend .attr').bounding_box()
            ok(a['x'] + a['width'] <= d['x'] + 1, 'боком досье закрывает лицензию OSM')
        else:
            y0 = d['y']
            box = page.locator('.dsr-top').bounding_box()
            sx, sy = box['x'] + 60, box['y'] + 30
            page.mouse.move(sx, sy)
            page.mouse.down()
            page.mouse.move(sx, sy - 120, steps=6)
            page.mouse.up()
            page.wait_for_timeout(400)
            ok(page.locator('#dossier').bounding_box()['y'] < y0 - 100, 'шторка не тянется вверх')
        ok(not errs, '; '.join(errs[:3]))
        out.append('%d×%d: шапка %.0f px' % (w, h, mh))
        c.close()
    return '; '.join(out) + '; шторка тянется вверх, боком досье сбоку'

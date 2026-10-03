# -*- coding: utf-8 -*-
"""Удобство: сворачиваемый указатель и разбор карты глазами UI/UX.

Кусков сборки (h1.txt, h2.txt, d2…d6) в репозитории нет, поэтому патч
правит готовую страницу v19 и собирает из неё v20, index.html и
Hour before Midnight.html. Каждая замена проверяет, что её якорь
встречается ровно один раз: повторный прогон по v20 упадёт сразу.

Что чинится (всё подтверждено замером в Chrome, см. тесты/t_ux.py):
- значок места стоял не в своей координате: кнопка центрировалась вместе
  с подписью, и значок уезжал влево на полширины надписи — до 116 px,
  это 8 км на зуме 1,6; без подписи — на 6 px (11 px на сенсорном экране);
- открытое досье закрывало кнопки масштаба, а клик по ним закрыл бы досье;
- здания выключенного слоя оставались кликабельными и подсвечивались;
- ссылка #p= оставалась в адресе: перезагрузка затирала правки меток;
- тачпад зумил в пять раз быстрее колеса — шаг считался от числа событий;
- карту можно было утащить за край и отдалить до точки;
- «→» у метки ставил её на 190 px левее центра, даже без досье;
- клик по карте прыгал камерой к центру района и сбивал зум;
- на телефоне фишки слоёв переносились в три строки — шапка 183 px;
- подписи мест налезали друг на друга (26 пар на зуме 1,6 в центре);
- клик мимо заставки её не закрывал; цифры на заставке устарели;
- в легенде не было пунктирного и пустого значка, ЧВК был квадратом;
- черновая точка корпорации теряла свой цвет и становилась жёлтой;
- бледный текст (--ink-faint) давал 3,6:1 — ниже нормы WCAG AA.

Что добавлено: указатель сворачивается (☰, язычок у края, клавиша [),
подсказка у курсора с бандами района, плавные перелёты, «назад» в досье,
ссылка на досье (#o=), поиск по всем вкладкам со счётчиками и кусочком
текста, сворачиваемая легенда, клавиши / + − 0 и стрелки, боковое досье
на телефоне в альбомной ориентации."""
import io, os, re, shutil

SRC = 'la-2121-v19-novye-bandy.html'
OUT = 'la-2121-v20-udobstvo.html'
s = io.open(SRC, encoding='utf-8-sig').read()


def rep(old, new, n=1):
    global s
    c = s.count(old)
    assert c == n, 'ожидалось %d вхождений, найдено %d:\n%s' % (n, c, old[:300])
    s = s.replace(old, new)


def rep_between(a, b, new):
    """Заменяет кусок от начала a до конца b включительно."""
    global s
    assert s.count(a) == 1, 'начало не единственное:\n' + a[:200]
    assert s.count(b) == 1, 'конец не единственный:\n' + b[:200]
    i = s.index(a)
    j = s.index(b) + len(b)
    assert j > i, 'конец раньше начала: ' + a[:60]
    s = s[:i] + new + s[j:]


# ═══ 0. сколько всего на карте — для заставки и превью ссылки ═════
def block(name):
    i = s.index('const %s=[' % name)
    return s[i:s.index('\n];', i)]


def count(name):
    return len(re.findall(r"\{id:'([^']+)'", block(name)))


def plural(n, a, b, c):
    m, d = n % 100, n % 10
    return '%d %s' % (n, c if 10 < m < 20 else a if d == 1 else b if 2 <= d <= 4 else c)


N = {k: count(k) for k in ('DISTRICTS', 'GANGS', 'NOMADS', 'CORPS', 'POLICE', 'POIS')}
COUNTS = ', '.join([
    plural(N['DISTRICTS'], 'район', 'района', 'районов'),
    plural(N['GANGS'], 'банда', 'банды', 'банд'),
    plural(N['NOMADS'], 'племя', 'племени', 'племён') + ' кочевников',
    plural(N['CORPS'], 'корпорация', 'корпорации', 'корпораций') + ' и ЧВК',
    plural(N['POLICE'], 'служба', 'службы', 'служб') + ' правопорядка']) + \
    ' и ' + plural(N['POIS'], 'место', 'места', 'мест')
print('на карте:', COUNTS)

# ═══ 1. стили ═════════════════════════════════════════════════════
rep("  --ink-faint:#6b6484;",
    "  --ink-faint:#7f7899;      /* 4,6:1 к фону — норма WCAG AA; было #6b6484, 3,6:1 */")
# столбец сетки обязан уметь сжиматься: иначе строка фишек шириной 950 px
# раздвигает страницу, а мобильный Chrome в ответ отдаляет её целиком
rep(".app{height:100dvh;display:grid;grid-template-rows:auto minmax(0,1fr)}",
    ".app{height:100vh;height:100dvh;display:grid;grid-template-rows:auto minmax(0,1fr);\n"
    "  grid-template-columns:minmax(0,1fr)}")

CSS = r"""
/* ═══ v20 · удобство ══════════════════════════════════════════════
   Сворачиваемый указатель, значки точно на месте, подписи без
   наложений, подсказка у курсора, сворачиваемая легенда. */
/* спрятанные досье и указатель уезжают за край .body, а не документа:
   иначе мобильный Chrome видит лишнюю ширину и отдаляет страницу целиком */
.body{overflow:hidden}
.search{position:relative}
.search input{padding-right:34px}
.qkey{position:absolute;right:18px;top:50%;transform:translateY(-50%);pointer-events:none;
  font:600 11px/1 var(--f-mono);color:var(--ink-faint);border:1px solid var(--line-2);
  border-radius:3px;padding:3px 6px}
.search input:focus~.qkey,.search input:not(:placeholder-shown)~.qkey{display:none}
@media (hover:none){.qkey{display:none}.search input{padding-right:10px}}

/* шапка: фишки в одну строку, что не влезло — листается вбок */
.layers{flex-wrap:nowrap;overflow-x:auto;min-width:0;scrollbar-width:none;
  padding:4px 3px;margin:-4px 0 -4px auto}
.layers::-webkit-scrollbar{display:none}
.layers .chip{flex:0 0 auto}
.layers.fade-r{-webkit-mask-image:linear-gradient(90deg,#000 calc(100% - 40px),transparent);
  mask-image:linear-gradient(90deg,#000 calc(100% - 40px),transparent)}
.layers.fade-l{-webkit-mask-image:linear-gradient(90deg,transparent,#000 40px);
  mask-image:linear-gradient(90deg,transparent,#000 40px)}
.layers.fade-l.fade-r{
  -webkit-mask-image:linear-gradient(90deg,transparent,#000 40px,#000 calc(100% - 40px),transparent);
  mask-image:linear-gradient(90deg,transparent,#000 40px,#000 calc(100% - 40px),transparent)}
.lsep{flex:0 0 1px;align-self:stretch;margin:3px 5px;background:var(--line-2)}
@media (max-width:1280px){.clock{display:none}}

/* указатель сворачивается: ☰ в шапке, язычок у края карты, клавиша [ */
.railtab{display:none;position:absolute;left:0;top:16px;z-index:13;width:14px;height:56px;
  padding:0;place-items:center;background:var(--panel);
  border:1px solid var(--line-2);border-left:0;border-radius:0 4px 4px 0;
  color:var(--ink-dim);font:700 14px/1 var(--f-mono);transition:color .15s,background .15s}
.railtab:hover{color:var(--cyan);background:#150f28}
@media (min-width:901px){
  .mobtoggle{display:grid;place-items:center;width:34px;height:32px;border:1px solid var(--line-2);
    border-radius:2px;color:var(--ink-dim);flex:0 0 auto;font-size:15px;
    transition:color .15s,border-color .15s}
  .mobtoggle:hover{color:var(--cyan);border-color:var(--neon-2)}
  .mobtoggle[aria-expanded="false"]{color:var(--cyan);border-color:rgba(34,211,238,.45)}
  .body{transition:grid-template-columns .22s cubic-bezier(.3,.7,.2,1)}
  .body.rail-off{grid-template-columns:0 minmax(0,1fr)}
  .rail{overflow:hidden}
  .rail>*{min-width:295px}
  .body.rail-off .rail{visibility:hidden;border-right-width:0;transition:visibility 0s .22s}
  .railtab{display:grid}
  .preload .body,.preload .body .rail{transition:none!important}   /* восстановленное — без анимации */
  .ctl{transition:right .28s cubic-bezier(.22,.8,.3,1)}
  .body.card-open .ctl{right:426px}          /* досье не закрывает кнопки масштаба */
}

/* значок стоит точно в координате места: подпись растёт вправо и его не двигает */
.poi{margin:0;transform:translate(-11.5px,-50%);--pc:var(--sodium)}
.poi.corp{--pc:var(--cyan)}.poi.pmc{--pc:#ff7a7a}.poi.police{--pc:#60a5fa}
.poi.hazard{--pc:var(--alarm)}.poi.venue{--pc:#f0abfc}.poi.off{--pc:var(--ink-faint)}
.poi.draft .pin i{background:none;border:1.5px dashed var(--pc);box-shadow:none}
.poi .pin::after{content:"";position:absolute;inset:-5px;border-radius:50%;border:2px solid var(--pc);
  opacity:0;transform:scale(.5);transition:opacity .15s,transform .15s;pointer-events:none}
.poi.hl,.poi.sel{z-index:2}
.poi.hl .pin::after{opacity:.85;transform:none}
.poi.sel .pin::after{opacity:1;transform:none;animation:pinpulse 1.8s ease-out infinite}
.poi.sel .pt{color:var(--pc)}
@keyframes pinpulse{0%{box-shadow:0 0 0 0 var(--pc)}70%,100%{box-shadow:0 0 0 10px transparent}}
.poi.flip{flex-direction:row-reverse;transform:translate(calc(11.5px - 100%),-50%)}
@media (hover:none){.poi{margin:0;transform:translate(-16.5px,-50%)}
  .poi.flip{transform:translate(calc(16.5px - 100%),-50%)}}
.overlay.measure .lab,.overlay.measure .shield{display:block!important}
.overlay.measure .poi{display:flex!important}
.overlay.measure .poi .pt{display:inline!important}

/* здания из лора кликаются, только когда их видно */
#map.lm-off .lm,#map.no-corps .lm.k-corp,#map.no-police .lm.k-police,#map.no-pois .lm.k-poi{display:none}
.lm.sel{fill:rgba(34,211,238,.16);stroke:#22d3ee;stroke-width:1.6;vector-effect:non-scaling-stroke}

/* подсказка у курсора */
.tip{position:absolute;left:0;top:0;z-index:16;pointer-events:none;max-width:270px;display:grid;
  gap:4px;padding:8px 10px 7px;background:rgba(9,6,20,.96);border:1px solid var(--line-2);
  border-radius:3px;box-shadow:0 10px 28px rgba(0,0,0,.55);font-size:12px;line-height:1.35;
  color:var(--ink-dim)}
.tip b{font-family:var(--f-label);font-size:13.5px;letter-spacing:.05em;text-transform:uppercase;
  color:var(--ink);font-weight:700}
.tip i{display:inline-block;width:8px;height:8px;border-radius:1px;margin-right:7px}
.tip .tp-g{display:grid;gap:2px}
.tip .tp-m{color:var(--ink-faint)}
.tip em{font-style:normal;font-family:var(--f-label);font-size:10.5px;letter-spacing:.12em;
  text-transform:uppercase;color:var(--ink-faint);padding-top:4px;border-top:1px solid var(--line)}

/* легенда сворачивается до масштаба и лицензии */
.lg-head{display:flex;align-items:center;justify-content:space-between;gap:10px;width:100%;
  margin:-3px 0 7px;padding:3px 0;font-family:var(--f-label);font-size:11px;letter-spacing:.16em;
  text-transform:uppercase;color:var(--ink-dim);text-align:left}
.lg-head:hover{color:var(--cyan)}
.lg-head i{font-style:normal;font-size:10px;transition:transform .2s}
.legend.min .lg-head{margin-bottom:0}
.legend.min .lg-head i{transform:rotate(-90deg)}
.legend.min .lg-body{display:none}
.legend.min .attr .full,.legend:not(.min) .attr .short{display:none}
.lg-note{margin:0 0 10px;font-size:11.5px;line-height:1.45;color:var(--ink-dim)}
.legend .sym{width:10px;height:10px;flex:0 0 auto;border-radius:50%;background:var(--c)}
.legend .sym.sq{border-radius:1px}
.legend .sym.dia{border-radius:1px;transform:rotate(45deg) scale(.82)}
.legend .sym.dash{background:none;border:1.5px dashed var(--sodium)}
.legend .sym.hollow{background:none;border:1.5px solid var(--ink-faint)}

/* досье: назад и ссылка */
.dsr-back{display:inline-flex;align-items:center;gap:6px;max-width:calc(100% - 80px);margin:0 0 9px;
  padding:3px 9px 3px 7px;border:1px solid var(--line-2);border-radius:2px;font-family:var(--f-label);
  font-size:12px;letter-spacing:.05em;color:var(--ink-dim);white-space:nowrap;overflow:hidden}
.dsr-back span:last-child{overflow:hidden;text-overflow:ellipsis}
.dsr-back:hover{color:var(--cyan);border-color:var(--neon-2)}
.dsr-link{position:absolute;top:12px;right:44px;width:26px;height:26px;border:1px solid var(--line-2);
  border-radius:2px;color:var(--ink-faint);display:grid;place-items:center}
.dsr-link:hover{color:var(--cyan);border-color:var(--cyan)}
.dsr-link.ok{color:var(--rad);border-color:var(--rad)}
.dsr-top h2{padding-right:64px}

/* указатель: счётчики во вкладках, кусочек досье под найденным */
.tabs{grid-template-columns:repeat(4,minmax(0,1fr))}   /* вкладка не шире четверти, даже со счётчиком */
.tabs button{white-space:nowrap;overflow:hidden}
.tabs.q button{letter-spacing:0;padding-left:0;padding-right:0}
.tabs .cnt{display:inline-block;margin-left:3px;min-width:14px;padding:0 2px;border-radius:7px;
  background:rgba(34,211,238,.16);color:var(--cyan);font:600 9.5px/14px var(--f-mono);
  letter-spacing:0;vertical-align:1px}
.tabs .cnt.z{background:none;color:var(--ink-faint)}
.row{flex-wrap:wrap}
.row .snip{flex:0 0 100%;padding-left:18px;font-size:11.5px;line-height:1.4;color:var(--ink-faint);
  overflow:hidden;display:-webkit-box;-webkit-line-clamp:2;-webkit-box-orient:vertical}
.row mark{background:rgba(34,211,238,.2);color:var(--cyan);border-radius:2px;padding:0 1px}
.empty .jump{display:flex;flex-wrap:wrap;gap:6px;margin-top:10px}
.empty .jump button{padding:5px 10px;border:1px solid var(--line-2);border-radius:2px;
  font-family:var(--f-label);font-size:12px;letter-spacing:.06em;text-transform:uppercase;
  color:var(--cyan)}
.empty .jump button:hover{border-color:var(--cyan)}
.intro kbd{font:600 11px var(--f-mono);padding:1px 5px;border:1px solid var(--line-2);
  border-radius:3px;color:var(--ink)}
@media (hover:none){.intro .keys{display:none}}

/* телефон */
@media (max-width:900px){
  .layers{flex-wrap:nowrap;padding:4px 2px;margin:-4px 0}
  .lsep{margin:4px 3px}
  .railtab{display:none}
  .legend .attr .full{display:none}
  .legend .attr .short,.legend:not(.min) .attr .short{display:inline}
  .lg-head{width:auto;flex:0 0 auto;margin:0;padding:4px 8px;border:1px solid var(--line-2);
    border-radius:2px;font-size:10.5px;letter-spacing:.1em}
  .lg-head i{display:none}
  .legend:not(.min){flex-wrap:wrap}
  .legend:not(.min) .lg-body{display:block;flex:0 0 100%;order:-1;max-height:46vh;overflow:auto;
    padding:4px 2px 8px;border-bottom:1px solid var(--line)}
  .legend:not(.min) .lg-body h4{display:block}
  .legend:not(.min) .lg-body ul{display:grid}
  .legend:not(.min) .lg-body .scale,.legend:not(.min) .lg-body .scl{display:flex}
  .dossier.full{height:calc(100% - 10px)}
  .dsr-link{width:34px;height:34px;top:14px;right:52px}
  .dsr-top h2{padding-right:86px}
}
/* телефон боком: шапка в одну строку, досье — боковой панелью, а не шторкой на всю карту */
@media (max-width:900px) and (max-height:500px) and (orientation:landscape){
  .mast{flex-wrap:nowrap;padding-top:calc(6px + env(safe-area-inset-top));padding-bottom:6px}
  .layers{width:auto;flex:1 1 auto;margin-left:4px}
  .mark span{display:none}
  .dossier{top:0;bottom:0;left:auto;right:0;width:min(420px,58%);height:auto;
    transform:translateX(100%);border-top:0;border-left:1px solid var(--line-2);border-radius:0}
  .dossier.open{transform:none}
  .dossier::before{display:none}
  .body.card-open .ctl{right:calc(min(420px,58%) + 10px)}
  .body.card-open .legend{right:calc(min(420px,58%) + 8px)}   /* лицензия OSM не уходит под досье */
}
"""
rep('\n</style>', CSS + '</style>')

# ═══ 2. разметка ══════════════════════════════════════════════════
rep('<meta property="og:description" content="36 районов, 36 банд, 38 корпораций и ЧВК, 40 мест. Наведи, кликни, читай досье.">',
    '<meta property="og:description" content="%s. Наведи, кликни, читай досье.">' % (COUNTS[0].upper() + COUNTS[1:]))

rep('<button class="mobtoggle" id="mobToggle" aria-label="Указатель">☰</button>',
    '<button class="mobtoggle" id="mobToggle" type="button" aria-label="Указатель" aria-controls="rail"'
    ' aria-expanded="true" title="Свернуть указатель · клавиша [">☰</button>')

rep('<div class="search"><input id="q" type="search" placeholder="Поиск: район, банда, корпорация, место" autocomplete="off"></div>',
    '<div class="search"><input id="q" type="search" placeholder="Район, банда, корпорация, место"'
    ' autocomplete="off" aria-label="Поиск по названиям и тексту досье"'
    ' title="Поиск по названиям и тексту досье · клавиша /"><kbd class="qkey" aria-hidden="true">/</kbd></div>')

rep('''      <div class="ruler" id="ruler" hidden></div>
''', '''      <div class="ruler" id="ruler" hidden></div>
      <button class="railtab" id="railTab" type="button" aria-controls="rail" aria-expanded="true"
              aria-label="Свернуть указатель">‹</button>
      <div class="tip" id="tip" hidden></div>
''')

rep('''        <button id="zin" aria-label="Приблизить">+</button>
        <button id="zout" aria-label="Отдалить">−</button>
        <button id="zfit" aria-label="Показать всё">FIT</button>''',
    '''        <button id="zin" type="button" aria-label="Приблизить" title="Приблизить · клавиша +">+</button>
        <button id="zout" type="button" aria-label="Отдалить" title="Отдалить · клавиша −">−</button>
        <button id="zfit" type="button" aria-label="Показать всю карту" title="Вся карта · клавиша 0">FIT</button>''')

rep_between('      <div class="legend">',
            'сеттинг «Час до полуночи».</div>\n      </div>',
'''      <div class="legend" id="legend">
        <button class="lg-head" id="lgToggle" type="button" aria-expanded="true" aria-controls="lgBody"><span>Легенда</span><i aria-hidden="true">▾</i></button>
        <div class="lg-body" id="lgBody">
          <div id="lgFill">
            <h4>Уровень угрозы</h4>
            <div class="scale">
              <div style="background:var(--d1)"></div><div style="background:var(--d2)"></div>
              <div style="background:var(--d3)"></div><div style="background:var(--d4)"></div>
              <div style="background:var(--d5)"></div>
            </div>
            <div class="scl"><span>1 · корп-порядок</span><span>5 · без закона</span></div>
          </div>
          <h4>Условные знаки</h4>
          <ul>
            <li><b class="sym sq" style="--c:var(--cyan)"></b>Корпорация, завод, лаборатория</li>
            <li><b class="sym dia" style="--c:#ff7a7a"></b>ЧВК и корп-охрана</li>
            <li><b class="sym sq" style="--c:#60a5fa"></b>Полиция</li>
            <li><b class="sym" style="--c:#f0abfc"></b>Бар, клуб, арена</li>
            <li><b class="sym" style="--c:var(--sodium)"></b>Ориентир, порт, клиника</li>
            <li><b class="sym" style="--c:var(--alarm)"></b>Опасная зона</li>
            <li><b class="sym dash"></b>Место указано приблизительно</li>
            <li><b class="sym hollow"></b>Указатель за край карты</li>
          </ul>
        </div>
        <div class="bar"></div>
        <div class="barlab" id="scalebar">20 км</div>
        <div class="attr"><span class="full">Подложка: улицы, вода и застройка — данные © участников <b>OpenStreetMap</b>, лицензия ODbL. Границы районов, зоны банд и точки — сеттинг «Час до полуночи».</span><span class="short">© участники <b>OpenStreetMap</b>, ODbL</span></div>
      </div>''')

LINK_SVG = ('<svg viewBox="0 0 16 16" width="14" height="14" aria-hidden="true"><path d="M6.5 9.5l3-3M7 4.6'
            'l1.2-1.2a2.6 2.6 0 0 1 3.7 3.7L10.7 8.3M9 11.4l-1.2 1.2a2.6 2.6 0 0 1-3.7-3.7L5.3 7.7" '
            'fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round"/></svg>')
rep('''      <div class="dsr-top">
        <div class="dsr-kicker" id="dKick">Район</div>
        <h2 id="dTitle">—</h2>
        <div class="en" id="dEn"></div>
        <button class="close" id="dClose" aria-label="Закрыть">✕</button>
      </div>''', '''      <div class="dsr-top">
        <button class="dsr-back" id="dBack" type="button" hidden title="Вернуться к предыдущему досье"><span aria-hidden="true">←</span><span id="dBackN">назад</span></button>
        <div class="dsr-kicker" id="dKick">Район</div>
        <h2 id="dTitle">—</h2>
        <div class="en" id="dEn"></div>
        <button class="dsr-link" id="dLink" type="button" hidden title="Скопировать ссылку на это досье" aria-label="Скопировать ссылку на это досье">%s</button>
        <button class="close" id="dClose" type="button" aria-label="Закрыть" title="Закрыть · Esc">✕</button>
      </div>''' % LINK_SVG)

rep('<div class="intro" id="intro" hidden>',
    '<div class="intro" id="intro" hidden role="dialog" aria-modal="true" aria-label="О карте Hour Before Midnight">')

rep('''      Тридцать шесть районов, тридцать шесть банд, тридцать восемь корпораций и ЧВК,
      сорок мест, от бара VALHALLA до плавучего космодрома у Оушенсайда.</p>''',
    '''      <span id="introCount">%s</span> — от бара VALHALLA до плавучего
      космодрома у Оушенсайда.</p>''' % COUNTS)

rep('''        Метку можно перетащить, а список — передать другому кодом.</li>
    </ul>''', '''        Метку можно перетащить, а список — передать другому кодом.</li>
      <li><b>Указатель слева</b> сворачивается кнопкой ☰ или клавишей <kbd>[</kbd> —
        тогда карте достаётся весь экран.</li>
      <li class="keys"><b>Клавиши:</b> <kbd>/</kbd> поиск, <kbd>+</kbd> <kbd>−</kbd> масштаб,
        <kbd>0</kbd> вся карта, стрелки — сдвиг, <kbd>Esc</kbd> закрывает открытое.</li>
    </ul>''')

# ранний скрипт: заставку не показываем тому, кто пришёл по ссылке на досье,
# а свёрнутый указатель восстанавливаем до первой отрисовки — без прыжка
rep("""try{if(!localStorage.getItem('hbm.seen'))document.getElementById('intro').hidden=false;}
catch(e){document.getElementById('intro').hidden=false;}""",
    """try{if(!localStorage.getItem('hbm.seen')&&!/[#&]o=/.test(location.hash))
  document.getElementById('intro').hidden=false;}
catch(e){document.getElementById('intro').hidden=false;}
document.documentElement.classList.add('preload');
try{if(localStorage.getItem('hbm.rail')==='0'&&window.innerWidth>900)
  document.querySelector('.body').classList.add('rail-off');}catch(e){}""")

# ═══ 3. скрипт ════════════════════════════════════════════════════
# ── 3.1 здания из лора помечены слоем: выключенный слой не кликается
rep('''    return `<path class="lm" data-t="${L.type}" data-id="${L.id}" d="${d}"/>`;''',
    '''    const kc=L.type==='poi'?'k-poi':C[L.id]&&C[L.id].k==='police'?'k-police':'k-corp';
    return `<path class="lm ${kc}" data-t="${L.type}" data-id="${L.id}" d="${d}"/>`;''')

# ── 3.2 линейка: посчитанные отрезки не пересчитываются при каждой новой точке
rep_between('function rulerCalc(){', '''    RULER.legs.push(leg); RULER.total+=leg.len;
  }
  rulerPanel(); apply();
}''', r'''const LEGC=new Map();                   // посчитанные отрезки: A* не гоняем заново
function rulerCalc(){
  RULER.legs.length=0; RULER.total=0;
  for(let i=1;i<RULER.pts.length;i++){
    const a=RULER.pts[i-1], b=RULER.pts[i];
    const key=RULER.mode+'|'+a.x+'|'+a.y+'|'+b.x+'|'+b.y;
    let leg=LEGC.get(key);
    if(!leg){
      const straight=Math.hypot(b.x-a.x,b.y-a.y);
      leg={pts:[[a.x,a.y],[b.x,b.y]],len:straight,road:false,fail:false};
      if(RULER.mode==='road'){
        const r=routePath(a.x,a.y,b.x,b.y);
        if(r&&r.len<straight*6){leg={pts:r.pts,len:r.len,road:true,fail:false};}
        else leg.fail=true;              // улицы этих точек не связаны
      }
      LEGC.set(key,leg);
      if(LEGC.size>300)LEGC.delete(LEGC.keys().next().value);
    }
    RULER.legs.push(leg); RULER.total+=leg.len;
  }
  rulerPanel(); apply();
}''')

# ── 3.3 клик по карте открывает досье, не дёргая камеру
rep('''    el.addEventListener('click',e=>{e.stopPropagation();
      if(!moved)openCard(el.dataset.t,el.dataset.id)});''',
    '''    el.addEventListener('click',e=>{e.stopPropagation();
      if(!moved)openCard(el.dataset.t,el.dataset.id,{fly:false})});''')
rep('''    el.addEventListener('click',e=>{e.stopPropagation();if(!moved)openCard('dist',el.dataset.id)});''',
    '''    el.addEventListener('click',e=>{e.stopPropagation();
      if(moved)return;
      const r=stage.getBoundingClientRect();
      openCard('dist',el.dataset.id,{fly:false,at:[(e.clientX-r.left-tx)/k,(e.clientY-r.top-ty)/k]});});''')

# ── 3.4 значки мест: подпись для экранного диктора, важность для раскладки подписей
rep('''    b.dataset.id=o.id; b.dataset.t=kind;
    b.innerHTML=`<span class="pin"><i></i></span><span class="pt">${o.n}</span>`;
    b.addEventListener('click',e=>{e.stopPropagation();if(!moved)openCard(kind,o.id)});
    add(b,P(o.at[0],o.at[1]),kind==='corp'?(o.k==='police'?'police':'corp'):'poi');
  };''', '''    b.dataset.id=o.id; b.dataset.t=kind;
    b.setAttribute('aria-label',o.n);
    b.innerHTML=`<span class="pin"><i></i></span><span class="pt">${esc(o.n)}</span>`;
    b.addEventListener('click',e=>{e.stopPropagation();if(!moved)openCard(kind,o.id,{fly:false})});
    add(b,P(o.at[0],o.at[1]),kind==='corp'?(o.k==='police'?'police':'corp'):'poi');
    const L=labels[labels.length-1];
    L.t=kind; L.id=o.id; L.okind=o.k; L.rk=RANK[o.k]||2;
  };''')
rep('''  DLAB=labels.filter(l=>l.kind==='dist').sort((a,b)=>b.pri-a.pri);
}
let DLAB=[];''', '''  DLAB=labels.filter(l=>l.kind==='dist').sort((a,b)=>b.pri-a.pri);
  PLAB=labels.filter(l=>l.t).sort((a,b)=>b.rk-a.rk);
  SLAB=labels.filter(l=>l.kind==='shield');
  GLAB=labels.filter(l=>l.kind==='geo');
  measureLabels();
}
let DLAB=[], PLAB=[], SLAB=[], GLAB=[];''')

# ── 3.5 кадр и подписи
rep("function apply(){ if(!raf) raf=requestAnimationFrame(frame); }",
    "function apply(){ clampView(); if(!raf) raf=requestAnimationFrame(frame); }")
rep_between('function frame(){', '''    else{L.el.style.opacity='1'; placed.push(r);}
  }
}''', r'''function frame(){
  raf=0; drawBase();
  document.getElementById('world').setAttribute('transform',`translate(${tx} ${ty}) scale(${k})`);
  svg.classList.toggle('lm-off',k<3.2);         // здания из лора видны и кликаются только вблизи
  svg.classList.toggle('no-corps',!S.corps);
  svg.classList.toggle('no-police',!S.police);
  svg.classList.toggle('no-pois',!S.pois);
  for(const L of labels){
    const x=tx+L.w[0]*k, y=ty+L.w[1]*k;
    const vis=L.kind==='corp'?S.corps:L.kind==='police'?S.police:L.kind==='poi'?S.pois:
              L.kind==='shield'?(S.streets&&k>0.55&&k<6):true;
    const off=!vis||x<-190||x>cw+190||y<-90||y>ch+90;
    L.el.style.display=off?'none':'';
    L.sx=x; L.sy=y; L.off=off;
    if(off)continue;
    L.el.style.left=x+'px'; L.el.style.top=y+'px';
  }
  placeLabels();
  const km=(120/k)*0.11132;
  const nice=[0.2,0.5,1,2,5,10,20,50,100,200].reduce((a,b)=>Math.abs(b-km)<Math.abs(a-km)?b:a);
  const bar=document.querySelector('.legend .bar');
  if(bar){bar.style.width=(nice/0.11132*k).toFixed(0)+'px';
          document.getElementById('scalebar').textContent=nice<1?nice*1000+' м':nice+' км';}
}
/* ── подписи ──────────────────────────────────────────────────────
   Подписи не налезают друг на друга. Сначала выбранное место, потом
   районы (крупные важнее), места по важности, номера трасс и география —
   в оставшееся место. Значок места виден всегда, прячется только надпись:
   её покажет подсказка у курсора. */
const RANK={hq:6,police:5,pmc:5,hazard:5,port:4,landmark:4,venue:4,clinic:3,lab:3,edu:3,plant:2,off:2};
function measureLabels(){                     // размер подписи от зума не зависит — меряем раз
  ov.classList.add('measure');
  for(const L of labels){
    const e=L.t?L.el.querySelector('.pt'):L.el;
    L.mw=e.offsetWidth; L.mh=e.offsetHeight;
  }
  ov.classList.remove('measure');
}
function placeLabels(){
  const placed=[], pins=[];
  const free=(r,own)=>{                       // own: undefined — значки не мешают, null — мешают все
    for(const q of placed)if(r[0]<q[2]&&r[2]>q[0]&&r[1]<q[3]&&r[3]>q[1])return false;
    if(own!==undefined)for(const q of pins)
      if(q[4]!==own&&r[0]<q[2]&&r[2]>q[0]&&r[1]<q[3]&&r[3]>q[1])return false;
    return true;
  };
  for(const L of PLAB)if(!L.off)pins.push([L.sx-7,L.sy-7,L.sx+7,L.sy+7,L]);
  // подпись справа от значка, а если там тесно или край экрана — слева
  const poiBox=(L,left)=>{const h=(L.mh||16)/2+1, w=L.mw||60;
    return left?[L.sx-13-w,L.sy-h,L.sx-9,L.sy+h]:[L.sx+9,L.sy-h,L.sx+13+w,L.sy+h];};
  const inside=r=>r[0]>=2&&r[2]<=cw-2;
  for(const L of PLAB)if(L.sel&&!L.off){
    const left=!inside(poiBox(L,false))&&inside(poiBox(L,true));
    L.el.classList.remove('mute'); L.el.classList.toggle('flip',left); placed.push(poiBox(L,left));
  }
  const s=Math.max(.72,Math.min(1.45,0.66+k*0.36));
  for(const L of DLAB){
    if(L.off)continue;
    L.el.style.transform=`translate(-50%,-50%) scale(${s.toFixed(2)})`;
    if(k<0.1){L.el.style.opacity='0';continue;}
    const w=(L.mw||90)*s, h=(L.mh||26)*s;
    const r=[L.sx-w/2-5,L.sy-h/2-3,L.sx+w/2+5,L.sy+h/2+3];
    if(free(r)){L.el.style.opacity='1'; placed.push(r);}
    else L.el.style.opacity='0';
  }
  const poiText=k>=0.95;
  for(const L of PLAB){
    if(L.off||L.sel)continue;
    let side=-1;                                // -1 — без подписи, 0 — справа, 1 — слева
    if(poiText||L.okind==='off')for(const left of [false,true]){
      const r=poiBox(L,left);
      if(inside(r)&&free(r,L)){placed.push(r); side=left?1:0; break;}
    }
    L.el.classList.toggle('mute',side<0);
    L.el.classList.toggle('flip',side===1);
  }
  for(const L of SLAB){
    if(L.off)continue;
    const w=(L.mw||34)/2+1, h=(L.mh||14)/2+1, r=[L.sx-w,L.sy-h,L.sx+w,L.sy+h];
    const ok=free(r,null); L.el.style.visibility=ok?'':'hidden'; if(ok)placed.push(r);
  }
  for(const L of GLAB){
    if(L.off)continue;
    const w=(L.mw||100)/2, h=(L.mh||16)/2, r=[L.sx-w,L.sy-h,L.sx+w,L.sy+h];
    const ok=k<=2.2&&free(r); L.el.style.opacity=ok?'.9':'0'; if(ok)placed.push(r);
  }
}''')

# ── 3.6 масштаб: рамка мира, свободная от досье часть экрана, перелёты
rep_between('function fit(){', '''  tx=x-(x-tx)*(nk/k); ty=y-(y-ty)*(nk/k); k=nk; apply();
}''', r'''/* Рамка мира: дальше неё карту не утащить, мельче — не отдалить. */
const WA=P(34.84,-120.42), WB=P(32.46,-116.40), KMAX=34;
function fitView(){
  const bw=WB[0]-WA[0], bh=WB[1]-WA[1], nk=Math.min(cw/bw,ch/bh)*0.98;
  return [nk,(cw-bw*nk)/2-WA[0]*nk,(ch-bh*nk)/2-WA[1]*nk];
}
const kMin=()=>cw?fitView()[0]*0.7:0.12;
function fit(){const v=fitView(); k=v[0]; tx=v[1]; ty=v[2]; apply();}
function clampView(){
  if(!cw||!ch)return;
  const km=kMin();
  if(k<km){tx=cw/2-(cw/2-tx)*(km/k); ty=ch/2-(ch/2-ty)*(km/k); k=km;}
  const L=WA[0]*k+tx, R=WB[0]*k+tx, T=WA[1]*k+ty, B=WB[1]*k+ty;
  const mx=Math.min(cw*0.3,(R-L)*0.5), my=Math.min(ch*0.3,(B-T)*0.5);
  if(R<mx)tx+=mx-R; else if(L>cw-mx)tx-=L-(cw-mx);
  if(B<my)ty+=my-B; else if(T>ch-my)ty-=T-(ch-my);
}
/* Часть сцены, которую не закрывает досье: цель ставим в её середину. */
function viewArea(){
  let x1=cw, y1=ch;
  if(S.sel&&cw){
    const w=dos.offsetWidth, h=dos.offsetHeight;
    if(w>=cw-4)y1=Math.max(ch*0.3,ch-h);      // нижняя карточка на телефоне
    else x1=Math.max(cw*0.35,cw-w);           // боковая панель
  }
  return [0,0,x1,y1];
}
function zoomToW(wx,wy,nk){
  k=Math.min(KMAX,Math.max(kMin(),nk||1.6));
  const a=viewArea();
  tx=(a[0]+a[2])/2-wx*k; ty=(a[1]+a[3])/2-wy*k; apply();
}
function zoomTo(lat,lon,nk){const w=P(lat,lon);zoomToW(w[0],w[1],nk);}
function zoomBy(f,px,py){
  stopFly();
  const x=px===undefined?cw/2:px, y=py===undefined?ch/2:py;
  const nk=Math.min(KMAX,Math.max(kMin(),k*f));
  tx=x-(x-tx)*(nk/k); ty=y-(y-ty)*(nk/k); k=nk; apply();
}
/* ── плавные перелёты ─────────────────────────────────────────────
   Масштаб меняется по логарифму, точка в центре экрана едет по прямой.
   Касание карты, колесо или клавиша перелёт прерывают. */
let fly=0;
const calm=()=>!!window.matchMedia&&matchMedia('(prefers-reduced-motion: reduce)').matches;
function stopFly(){if(fly){cancelAnimationFrame(fly);fly=0;dragging=false;}}
function goView(nk,ntx,nty,ms){
  stopFly(); hideTip();
  if(!cw||ms===0||calm()){k=nk;tx=ntx;ty=nty;apply();return;}
  const k0=k, sx=cw/2, sy=ch/2;
  const ax=(sx-tx)/k0, ay=(sy-ty)/k0, bx=(sx-ntx)/nk, by=(sy-nty)/nk;
  if(Math.abs(nk/k0-1)<1e-4&&Math.hypot(ntx-tx,nty-ty)<0.5){apply();return;}
  const dur=ms||Math.min(420,260+Math.abs(Math.log(nk/k0))*60), t0=performance.now();
  const step=now=>{
    const p=Math.min(1,(now-t0)/dur), e=p<.5?4*p*p*p:1-Math.pow(-2*p+2,3)/2;
    if(p<1){
      k=k0*Math.pow(nk/k0,e); tx=sx-(ax+(bx-ax)*e)*k; ty=sy-(ay+(by-ay)*e)*k;
      dragging=true; fly=requestAnimationFrame(step);
      if(raf){cancelAnimationFrame(raf);raf=0;}
      frame();
    }else{fly=0; dragging=false; k=nk; tx=ntx; ty=nty; apply();}
  };
  fly=requestAnimationFrame(step);
}
function flyToW(wx,wy,nk,ms){
  nk=Math.min(KMAX,Math.max(kMin(),nk||k));
  const a=viewArea();
  goView(nk,(a[0]+a[2])/2-wx*nk,(a[1]+a[3])/2-wy*nk,ms);
}
/* Вписать прямоугольник мира в свободную от досье часть экрана. */
function fitBox(b,kmax,ms){
  const a=viewArea(), pad=48;
  const W=Math.max(80,a[2]-a[0]-pad*2), H=Math.max(80,a[3]-a[1]-pad*2);
  const nk=Math.min(kmax||4.5,Math.max(kMin(),
    Math.min(W/Math.max(0.5,b[2]-b[0]),H/Math.max(0.5,b[3]-b[1]))));
  goView(nk,(a[0]+a[2])/2-(b[0]+b[2])/2*nk,(a[1]+a[3])/2-(b[1]+b[3])/2*nk,ms);
}
/* Цель не должна уйти под досье: ушла — сдвигаем карту, масштаб не трогаем. */
function ensureVisible(wx,wy,ms){
  const a=viewArea(), m=56, sx=wx*k+tx, sy=wy*k+ty;
  const dx=sx>a[2]-m?a[2]-m-sx:0, dy=sy>a[3]-m?a[3]-m-sy:0;
  if(dx||dy)goView(k,tx+dx,ty+dy,ms);
}
function zoomStep(f){                         // кнопки и клавиши — плавный шаг
  const a=viewArea(), x=(a[0]+a[2])/2, y=(a[1]+a[3])/2;
  const nk=Math.min(KMAX,Math.max(kMin(),k*f));
  goView(nk,x-(x-tx)*(nk/k),y-(y-ty)*(nk/k),180);
}
function fitAnimated(){const v=fitView(); goView(v[0],v[1],v[2],300);}
function ringBox(ids){
  let x0=1e9,y0=1e9,x1=-1e9,y1=-1e9;
  for(const id of ids)for(const a of RING[id]||[])for(let i=0;i<a.length;i+=2){
    if(a[i]<x0)x0=a[i]; if(a[i]>x1)x1=a[i];
    if(a[i+1]<y0)y0=a[i+1]; if(a[i+1]>y1)y1=a[i+1];
  }
  return x1>x0?[x0,y0,x1,y1]:null;
}''')

# ── 3.7 ввод
rep('''stage.addEventListener('pointerdown',e=>{
  pointers.set(e.pointerId,{x:e.clientX,y:e.clientY});''',
    '''stage.addEventListener('pointerdown',e=>{
  stopFly(); hideTip();
  if(e.target.closest&&e.target.closest(UISEL))return;   // кнопки и легенда карту не тянут
  pointers.set(e.pointerId,{x:e.clientX,y:e.clientY});''')
rep("    if(pinch0>0){const nk=Math.min(34,Math.max(0.12,pk0*dd/pinch0));",
    "    if(pinch0>0){const nk=Math.min(KMAX,Math.max(kMin(),pk0*dd/pinch0));")
rep('''  const cel=document.getElementById('coord');
  if(cel)cel.textContent=''', '''  const cel=document.getElementById('coord');
  if(cel&&e.target.closest&&e.target.closest('#stage'))cel.textContent=''')
rep('''stage.addEventListener('wheel',e=>{e.preventDefault();
  const r=stage.getBoundingClientRect();
  dragging=true; zoomBy(e.deltaY<0?1.18:1/1.18,e.clientX-r.left,e.clientY-r.top); idleRedraw();},{passive:false});
document.getElementById('zin').onclick=()=>zoomBy(1.4);
document.getElementById('zout').onclick=()=>zoomBy(1/1.4);
document.getElementById('zfit').onclick=()=>{fit();close_()};
const UISEL='#ruler,#party,.ctl,.legend';''',
    '''/* Колесо мыши шагает щелчками по ~100 px, тачпад шлёт десятки мелких
   событий: масштаб считаем от величины прокрутки, а не от числа событий. */
stage.addEventListener('wheel',e=>{e.preventDefault(); stopFly(); hideTip();
  const r=stage.getBoundingClientRect();
  let d=e.deltaY*(e.deltaMode===1?16:e.deltaMode===2?ch:1);
  if(e.ctrlKey)d*=2.5;                         // щипок на тачпаде приходит колесом с Ctrl
  d=Math.max(-240,Math.min(240,d));
  dragging=true; zoomBy(Math.exp(-d*0.0016),e.clientX-r.left,e.clientY-r.top); idleRedraw();},{passive:false});
document.getElementById('zin').onclick=()=>zoomStep(1.5);
document.getElementById('zout').onclick=()=>zoomStep(1/1.5);
document.getElementById('zfit').onclick=()=>{close_(); fitAnimated();};
const UISEL='#ruler,#party,.ctl,.legend,.railtab,.tip';''')
rep("stage.addEventListener('click',()=>{if(!moved&&!RULER.arm&&S.sel)close_()});",
    '''stage.addEventListener('click',e=>{          // клик по пустой карте закрывает досье, по кнопкам — нет
  if(e.target.closest&&e.target.closest(UISEL))return;
  if(!moved&&!RULER.arm&&S.sel)close_();
});''')
rep("    if(a==='go'){zoomToW(PARTY[i].x,PARTY[i].y,Math.max(k,3.2)); return;}",
    "    if(a==='go'){flyToW(PARTY[i].x,PARTY[i].y,Math.max(k,3.2)); return;}")
# Esc теперь разбирает один обработчик внизу — по старшинству того, что открыто
rep('''document.addEventListener('keydown',e=>{
  if(e.key!=='Escape'||!RULER.arm)return;
  const iv=document.getElementById('intro'); if(iv&&!iv.hidden)return;
  rulerArm(false); e.stopImmediatePropagation();
});
''', '')

# ── 3.8 раскраска: легенда объясняет включённую заливку; подсветка значка
rep('''    el.setAttribute('stroke',stroke); el.setAttribute('stroke-width',sw);
  });
  apply();
}''', '''    el.setAttribute('stroke',stroke); el.setAttribute('stroke-width',sw);
  });
  legendFill();
  apply();
}''')
rep('''function hoverDist(id){
  svg.querySelectorAll('.dz').forEach(el=>{el.style.filter=el.dataset.id===id?'brightness(2)':''});''',
    '''function hoverDist(id){
  if(hoverDist.on===id)return; hoverDist.on=id;
  svg.querySelectorAll('.dz').forEach(el=>{el.style.filter=el.dataset.id===id?'brightness(2)':''});''')
rep('''    el.style.color=el.dataset.id===id?'#22d3ee':'';});
}''', r'''    el.style.color=el.dataset.id===id?'#22d3ee':'';});
}
/* Значок под строкой указателя, на которую навели. */
function hlPin(t,id){
  ov.querySelectorAll('.poi.hl').forEach(e=>e.classList.remove('hl'));
  if(!t)return;
  const e=ov.querySelector(`.poi[data-t="${t}"][data-id="${id}"]`);
  if(e)e.classList.add('hl');
}''')

# ── 3.9 метки по ссылке: #p= убираем из адреса, чужие метки не затирают свои молча
rep('''function partyLoad(){
  try{
    const h=location.hash.match(/[#&]p=([^&]+)/);
    if(h&&partyDecode(h[1])){partySave(); return;}
    const t=localStorage.getItem(PKEY);
    if(t)partySet(JSON.parse(t));
  }catch(e){}
}''', r'''function partyLoad(){
  let mine=null;
  try{const t=localStorage.getItem(PKEY); if(t)mine=JSON.parse(t);}catch(e){}
  const h=location.hash.match(/[#&]p=([^&]+)/);
  if(h){
    hashSet('p','');             // иначе перезагрузка снова привезёт метки из ссылки и затрёт правки
    const prev=Array.isArray(mine)?mine:[];
    if(partyDecode(h[1])){
      const same=JSON.stringify(partyPack())===JSON.stringify(prev);
      if(same||!prev.length||confirm('По ссылке пришли метки персонажей ('+PARTY.length+
          '). Заменить ими свои ('+prev.length+')?')){partySave(); return;}
    }
  }
  partySet(mine);
}''')

# ── 3.10 фишки слоёв: группы, подсказки, листание вбок
rep_between("const LAYERS=[{id:'danger',t:'fill',n:'Угроза'}",
            '''  aria-pressed="${l.t==='fill'?(S.fill===l.id):S[l.id]}">${l.n}</button>`).join('');''',
r'''const LAYERS=[
 {id:'danger',t:'fill',g:1,n:'Угроза',d:'Залить районы по уровню угрозы: от корп-порядка до беззакония'},
 {id:'gangs',t:'fill',g:1,n:'Банды',d:'Залить районы цветом банды, которая их держит'},
 {id:'build',t:'tog',g:2,n:'Застройка',d:'Кварталы и здания'},
 {id:'streets',t:'tog',g:2,n:'Улицы',d:'Улицы, проспекты и номера трасс'},
 {id:'corps',t:'tog',g:2,n:'Корпы и ЧВК',d:'Корпорации, заводы, лаборатории и ЧВК'},
 {id:'police',t:'tog',g:2,n:'Полиция',d:'Полиция и силы правопорядка'},
 {id:'pois',t:'tog',g:2,n:'Места',d:'Бары, клубы, ориентиры, порты и опасные зоны'},
 {id:'geo',t:'tog',g:2,n:'Катастрофа',d:'Пустоши, затопленный берег и зона ядерного удара'},
 {id:'party',t:'tog',g:3,n:'Персонажи',d:'Метки персонажей игроков'},
 {id:'ruler',t:'tog',g:3,n:'Линейка',d:'Измерить расстояние напрямую или по улицам'}];
const layEl=document.getElementById('layers');
function syncLayerChips(){
  layEl.querySelectorAll('.chip').forEach(c=>c.setAttribute('aria-pressed',
    c.dataset.t==='fill'?(S.fill===c.dataset.l):S[c.dataset.l]));
}

/* Заливка, слои и инструменты разделены чертой — три разных смысла. */
layEl.innerHTML=LAYERS.map((l,i)=>(i&&LAYERS[i-1].g!==l.g?'<span class="lsep" aria-hidden="true"></span>':'')+
  `<button class="chip" type="button" data-l="${l.id}" data-t="${l.t}" title="${l.d}"
  aria-pressed="${l.t==='fill'?(S.fill===l.id):S[l.id]}">${l.n}</button>`).join('');
/* Фишкам не хватило места — листаются вбок, край тает и подсказывает, что там ещё. */
function chipFade(){
  const m=layEl.scrollWidth-layEl.clientWidth;
  layEl.classList.toggle('fade-l',m>2&&layEl.scrollLeft>2);
  layEl.classList.toggle('fade-r',m>2&&layEl.scrollLeft<m-2);
}
layEl.addEventListener('scroll',chipFade,{passive:true});
layEl.addEventListener('wheel',e=>{             // колесо мыши листает фишки вбок
  if(layEl.scrollWidth<=layEl.clientWidth||Math.abs(e.deltaX)>Math.abs(e.deltaY))return;
  layEl.scrollLeft+=e.deltaY; e.preventDefault();
},{passive:false});
window.addEventListener('resize',chipFade);''')

# ── 3.11 указатель: поиск по всем вкладкам, счётчики, кусочек текста, клавиши
rep_between("document.getElementById('tabs').addEventListener('click',e=>{",
            '''listEl.addEventListener('pointerleave',()=>{
  if(S.selType!=='gang'&&S.hoverGang){S.hoverGang=null;paint();}
});''', r'''document.getElementById('tabs').addEventListener('click',e=>{
  const b=e.target.closest('button'); if(!b)return;
  setTab(b.dataset.tab);
});
document.getElementById('tabs').addEventListener('keydown',e=>{    // ← → между вкладками
  if(e.key!=='ArrowLeft'&&e.key!=='ArrowRight')return;
  const ts=[...document.querySelectorAll('#tabs button')];
  const i=ts.findIndex(b=>b.dataset.tab===S.tab);
  const n=ts[(i+(e.key==='ArrowRight'?1:ts.length-1))%ts.length];
  setTab(n.dataset.tab); n.focus(); e.preventDefault();
});
function setTab(t){
  S.tab=t;
  document.querySelectorAll('#tabs button').forEach(x=>x.setAttribute('aria-selected',x.dataset.tab===t));
  renderList(); listEl.scrollTop=0;
}
/* Поиск не различает «е» и «ё»: «черные» найдёт «Чёрных». */
const norm=s=>String(s||'').toLowerCase().replace(/ё/g,'е');
const qEl=document.getElementById('q');
qEl.addEventListener('input',e=>{
  S.q=norm(e.target.value.trim()); renderList(); listEl.scrollTop=0;});
qEl.addEventListener('keydown',e=>{             // ↓ — в список, Enter — первое найденное
  const r=listEl.querySelector('.row');
  if(e.key==='ArrowDown'&&r){r.focus(); e.preventDefault();}
  else if(e.key==='Enter'&&r&&S.q){r.click(); e.preventDefault();}
});
const hit=(s,q)=>!q||norm(s).includes(q);
const txt=o=>(Array.isArray(o.x)?o.x.join(' '):o.x)||'';
const TABN={dist:'Районы',gang:'Банды',corp:'Власть',poi:'Места'};
const CGR={hq:'Штаб-квартиры и офисы',plant:'Заводы и производства',lab:'Лаборатории и наука',
           edu:'Университеты',pmc:'Частные военные компании',police:'Силы правопорядка'};
const PGR={venue:'Бары, клубы, арены',landmark:'Ориентиры',port:'Порты и транспорт',
           clinic:'Клиники и чёрный рынок',hazard:'Опасные зоны',off:'За краем карты'};
/* Ищем по всему, что видно в досье, а не только по названию. */
const FIELDS=o=>[o.n,o.alt,o.en,o.q,(o.t||[]).join(' · '),txt(o),o.st,o.ch,o.ca,o.rel,o.job,o.where];
const hitAny=(o,q)=>!q||FIELDS(o).some(f=>f&&norm(f).includes(q));
function found(q){
  return {dist:DISTRICTS.filter(o=>hitAny(o,q)), gang:GANGS.filter(o=>hitAny(o,q)),
          nomad:NOMADS.filter(o=>hitAny(o,q)), corp:ALLCORP.filter(o=>hitAny(o,q)),
          poi:POIS.filter(o=>hitAny(o,q))};
}
/* Совпало не имя, а текст досье — показываем кусочек вокруг совпадения. */
function snip(o,q){
  if(!q||norm(o.n).includes(q))return '';
  for(const f of FIELDS(o).slice(1)){
    if(!f)continue;
    const s=String(f), i=norm(s).indexOf(q);
    if(i<0)continue;
    const a=Math.max(0,i-26), b=Math.min(s.length,i+q.length+44);
    return '<span class="snip">'+(a?'…':'')+esc(s.slice(a,i))+'<mark>'+esc(s.slice(i,i+q.length))+
      '</mark>'+esc(s.slice(i+q.length,b))+(b<s.length?'…':'')+'</span>';
  }
  return '';
}
function markHit(n,q){
  const s=String(n), i=q?norm(s).indexOf(q):-1;
  if(i<0)return esc(s);
  return esc(s.slice(0,i))+'<mark>'+esc(s.slice(i,i+q.length))+'</mark>'+esc(s.slice(i+q.length));
}

function renderList(){
  const q=S.q, F=found(q);
  const cnt={dist:F.dist.length,gang:F.gang.length+F.nomad.length,corp:F.corp.length,poi:F.poi.length};
  const tabs=document.getElementById('tabs');
  tabs.classList.toggle('q',!!q);
  tabs.querySelectorAll('button').forEach(b=>{       // счётчики во вкладках — пока ищем
    const t=b.dataset.tab;
    b.innerHTML=TABN[t]+(q?`<span class="cnt${cnt[t]?'':' z'}">${cnt[t]}</span>`:'');
  });
  const row=(t,o,sw,sub,tt)=>`<button class="row" data-t="${t}" data-id="${o.id}"
      aria-current="${S.selType===t&&S.sel===o.id}"${tt?` title="${tt}"`:''}>${sw}
      <span class="nm">${markHit(o.n,q)}</span>${sub?`<span class="sub">${sub}</span>`:''}${snip(o,q)}</button>`;
  const dot=(c,round)=>`<span class="swatch" style="${round?'border-radius:50%;':''}background:${c}"></span>`;
  let h='';
  if(S.tab==='dist'){
    h=F.dist.map(d=>row('dist',d,`<span class="sev" style="background:${DHEX[d.d]}"></span>`,
      DAREA[d.id]?DAREA[d.id]+' км²':'','Угроза '+d.d+' · '+DNAME[d.d])).join('');
  }else if(S.tab==='gang'){
    for(const gk in GGROUPS){
      const it=F.gang.filter(g=>g.grp===gk);
      if(!it.length)continue;
      h+=`<div class="grp">${GGROUPS[gk]}</div>`+it.map(g=>row('gang',g,dot(g.col),g.terr.length||'—',
        g.terr.length?'Держит районов: '+g.terr.length:'Своей территории на карте нет')).join('');
    }
    if(F.nomad.length)h+='<div class="grp">Племена кочевников</div>'+
      F.nomad.map(t=>row('nomad',t,dot(t.col))).join('');
  }else if(S.tab==='corp'){
    for(const gk in CGR){
      const it=F.corp.filter(c=>c.k===gk);
      if(!it.length)continue;
      h+=`<div class="grp">${CGR[gk]}</div>`+it.map(c=>row('corp',c,dot(CDOT(c)))).join('');
    }
  }else{
    for(const gk in PGR){
      const it=F.poi.filter(p=>p.k===gk);
      if(!it.length)continue;
      h+=`<div class="grp">${PGR[gk]}</div>`+it.map(p=>row('poi',p,dot(PDOT(p),1))).join('');
    }
  }
  if(!h){
    const other=Object.keys(TABN).filter(t=>t!==S.tab&&cnt[t]);
    h=q&&other.length
      ?`<div class="empty">Во вкладке «${TABN[S.tab]}» ничего нет, но нашлось в других:<span class="jump">${
          other.map(t=>`<button type="button" data-jump="${t}">${TABN[t]} · ${cnt[t]}</button>`).join('')}</span></div>`
      :'<div class="empty">Ничего не найдено. Попробуй «понтоны», «якудза», «завод» или «карантин».</div>';
  }
  listEl.innerHTML=h;
}
/* Выбранная строка не должна прятаться за краем списка. */
function revealRow(){
  const a=listEl.querySelector('.row[aria-current="true"]'); if(!a)return;
  const L=listEl.getBoundingClientRect(), r=a.getBoundingClientRect();
  if(!L.height||!r.height)return;
  if(r.top<L.top+30)listEl.scrollTop-=L.top+30-r.top;
  else if(r.bottom>L.bottom-6)listEl.scrollTop+=r.bottom-L.bottom+6;
}
listEl.addEventListener('click',e=>{
  const j=e.target.closest('[data-jump]');
  if(j){setTab(j.dataset.jump); return;}
  const b=e.target.closest('.row'); if(!b)return;
  openCard(b.dataset.t,b.dataset.id);
  if(window.innerWidth<=900)rail(false);
});
listEl.addEventListener('keydown',e=>{           // ↑ ↓ по строкам списка
  if(e.key!=='ArrowDown'&&e.key!=='ArrowUp')return;
  const rows=[...listEl.querySelectorAll('.row')], i=rows.indexOf(document.activeElement);
  if(i<0)return;
  if(e.key==='ArrowUp'&&i===0){qEl.focus(); e.preventDefault(); return;}
  rows[Math.min(rows.length-1,i+(e.key==='ArrowDown'?1:-1))].focus(); e.preventDefault();
});
/* Наведение на строку подсвечивает объект на карте. */
listEl.addEventListener('pointerover',e=>{
  const b=e.target.closest('.row'); if(!b)return;
  const t=b.dataset.t, id=b.dataset.id;
  if(t==='gang'&&S.hoverGang!==id){S.hoverGang=id; paint();}
  hoverDist(t==='dist'?id:null);
  hlPin(t==='corp'||t==='poi'?t:null,id);
});
listEl.addEventListener('pointerleave',()=>{
  const back=S.selType==='gang'?S.sel:null;     // вернуть подсветку выбранной банды
  if(S.hoverGang!==back){S.hoverGang=back; paint();}
  hoverDist(null); hlPin(null);
});''')

# ── 3.12 досье: «назад», ссылка, камера отдельно от содержимого
rep('''function openCard(type,id){
  S.selType=type; S.sel=id; S.hoverGang=type==='gang'?id:null;''',
    '''const HIST=[];                                  // откуда пришли — для кнопки «назад»
const objOf=(t,id)=>t==='dist'?D[id]:t==='gang'?G[id]:t==='corp'?C[id]:t==='nomad'?NOM[id]:t==='poi'?Q[id]:null;
function openCard(type,id,opt){
  opt=opt||{};
  if(!objOf(type,id))return;                    // битая ссылка в адресе — молча мимо
  if(S.sel&&!(S.selType===type&&S.sel===id)&&!opt.back){
    HIST.push([S.selType,S.sel]); if(HIST.length>40)HIST.shift();}
  S.selType=type; S.sel=id; S.hoverGang=type==='gang'?id:null;''')
# камера переехала в focusOn: досье открывается и без перелёта
rep('''    const a=ANCHOR[d.id]||P(d.c[0],d.c[1]);
    zoomToW(a[0],a[1],Math.max(0.7,Math.min(4.5,58/Math.sqrt(Math.max(12,DAREA[d.id]||60)))));
''', '')
rep('''      let ax=0,ay=0,n=0;
      g.terr.forEach(t=>{const a=ANCHOR[t]; if(a){ax+=a[0];ay+=a[1];n++;}});
      if(n)zoomToW(ax/n,ay/n,g.terr.length>2?0.42:0.85);
''', '')
rep('''    zoomTo(c.at[0],c.at[1],3.6);
''', '')
rep('''    zoomTo(p.at[0],p.at[1],p.k==='off'?1.1:3.8);
''', '')

rep_between('''  body.innerHTML=h; body.scrollTop=0;
  dos.classList.add('open');''', '''  top.addEventListener('pointercancel',()=>{on=false;});
})();''', r'''  body.innerHTML=h; body.scrollTop=0;
  dos.classList.add('open'); bodyEl.classList.add('card-open');
  const pv=HIST[HIST.length-1];
  document.getElementById('dBack').hidden=!pv;
  if(pv){const o=objOf(pv[0],pv[1]); document.getElementById('dBackN').textContent=o?o.n:'назад';}
  document.getElementById('hint').style.opacity='0';
  markSel(); hashCard();
  paint(); renderList(); revealRow();
  focusOn(type,id,opt);
}
/* Куда смотрит камера. Из указателя и по ссылкам — перелёт к объекту
   целиком; по клику на карте — камера стоит, а цель лишь не прячется
   под досье: человек и так видит, куда нажал. */
function focusOn(type,id,opt){
  const ms=opt.instant?0:undefined;
  if(opt.fly===false){
    const o=objOf(type,id), w=opt.at||(o&&o.at?P(o.at[0],o.at[1]):null);
    if(w)ensureVisible(w[0],w[1],ms);
    return;
  }
  if(type==='dist'){const b=ringBox([id]); if(b)fitBox(b,4.5,ms); return;}
  if(type==='gang'){
    const g=G[id];
    if(g.terr.length){const b=ringBox(g.terr); if(b)fitBox(b,3.5,ms); return;}
    const ps=(g.spots||[]).map(s=>Q[s]).filter(p=>p&&p.at).map(p=>P(p.at[0],p.at[1]));
    if(ps.length===1)flyToW(ps[0][0],ps[0][1],Math.max(k,2.6),ms);
    else if(ps.length){
      let x0=1e9,y0=1e9,x1=-1e9,y1=-1e9;
      for(const p of ps){x0=Math.min(x0,p[0]);x1=Math.max(x1,p[0]);y0=Math.min(y0,p[1]);y1=Math.max(y1,p[1]);}
      fitBox([x0-6,y0-6,x1+6,y1+6],3.2,ms);
    }
    return;
  }
  if(type==='corp'){const w=P(C[id].at[0],C[id].at[1]); flyToW(w[0],w[1],3.6,ms); return;}
  if(type==='poi'){const p=Q[id], w=P(p.at[0],p.at[1]); flyToW(w[0],w[1],p.k==='off'?1.1:3.8,ms);}
}
function close_(){
  S.sel=null; S.selType=null; S.hoverGang=null; HIST.length=0;
  dos.classList.remove('open','full'); bodyEl.classList.remove('card-open');
  markSel(); hashCard(); paint(); renderList();
}
document.getElementById('dClose').onclick=close_;
document.getElementById('dBack').onclick=()=>{const p=HIST.pop(); if(p)openCard(p[0],p[1],{back:true});};
document.getElementById('dBody').addEventListener('click',e=>{
  const b=e.target.closest('.lnk'); if(!b)return; openCard(b.dataset.t,b.dataset.id);});
/* Ссылка на досье имеет смысл только с сайта: путь к файлу у каждого свой. */
(function(){
  const b=document.getElementById('dLink');
  if(!/^https?:$/.test(location.protocol))return;
  b.hidden=false;
  b.addEventListener('click',()=>{
    const u=location.href.split('#')[0]+'#o='+S.selType+'.'+S.sel;
    const done=()=>{b.classList.add('ok'); b.title='Ссылка скопирована';
      setTimeout(()=>{b.classList.remove('ok'); b.title='Скопировать ссылку на это досье';},1600);};
    if(navigator.clipboard&&navigator.clipboard.writeText)
      navigator.clipboard.writeText(u).then(done,()=>prompt('Ссылка на досье:',u));
    else prompt('Ссылка на досье:',u);
  });
})();
/* Выбранное место выделено на карте: пульс у значка, обводка у здания. */
function markSel(){
  for(const L of PLAB){
    const v=S.selType===L.t&&S.sel===L.id;
    if(L.sel!==v){L.sel=v; L.el.classList.toggle('sel',v);}
  }
  svg.querySelectorAll('.lm.sel').forEach(e=>e.classList.remove('sel'));
  if(S.selType==='corp'||S.selType==='poi'){
    const e=svg.querySelector(`.lm[data-t="${S.selType}"][data-id="${S.sel}"]`);
    if(e)e.classList.add('sel');
  }
}
/* Адрес помнит открытое досье: ссылкой можно поделиться, перезагрузка его не теряет.
   Параметры после # правим по одному, остальные не трогаем. */
function hashSet(key,val){
  const parts=location.hash.replace(/^#/,'').split('&').filter(x=>x&&x.split('=')[0]!==key);
  if(val)parts.push(key+'='+val);
  const h=parts.length?'#'+parts.join('&'):'';
  if(h===location.hash)return;
  try{history.replaceState(history.state,'',h||location.pathname+location.search);}catch(e){}
}
let hashT=0;
function hashCard(){                             // не чаще раза в 300 мс — браузер душит частую смену адреса
  clearTimeout(hashT);
  hashT=setTimeout(()=>hashSet('o',S.sel?S.selType+'.'+S.sel:''),300);
}
/* ── указатель слева ─────────────────────────────────────────────
   На телефоне — выдвижная панель. На компьютере сворачивается в ноль:
   карта забирает место и не сдвигается (resize ведёт tx за краем сцены). */
const railEl=document.getElementById('rail'), railBack=document.getElementById('railback');
const bodyEl=document.querySelector('.body'), mobT=document.getElementById('mobToggle'),
      railTab=document.getElementById('railTab');
const narrow=()=>window.innerWidth<=900;
function rail(v){railEl.classList.toggle('open',v); railBack.classList.toggle('on',v); syncRail();}
function railDesk(v,save){
  if(!v&&railEl.contains(document.activeElement))document.activeElement.blur();
  bodyEl.classList.toggle('rail-off',!v);
  if(save)try{localStorage.setItem('hbm.rail',v?'1':'0');}catch(e){}
  syncRail();
}
const railShown=()=>narrow()?railEl.classList.contains('open'):!bodyEl.classList.contains('rail-off');
function toggleRail(){if(narrow())rail(!railEl.classList.contains('open')); else railDesk(!railShown(),true);}
function syncRail(){
  const v=railShown(), t=(v?'Свернуть':'Показать')+' указатель';
  for(const b of [mobT,railTab]){b.setAttribute('aria-expanded',String(v)); b.title=t+' · клавиша [';}
  railTab.setAttribute('aria-label',t); railTab.textContent=v?'‹':'›';
}
mobT.onclick=toggleRail; railTab.onclick=toggleRail;
railBack.addEventListener('click',()=>rail(false));
window.addEventListener('resize',syncRail);
/* Шторку досье на телефоне можно смахнуть вниз, а потянув вверх — развернуть. */
(function(){
  const top=document.querySelector('.dsr-top');
  let sy=0,on=false;
  const sheet=()=>narrow()&&dos.offsetWidth>=cw-4;   // шторка снизу, а не боковая панель
  top.addEventListener('pointerdown',e=>{
    if(!sheet()||e.target.closest('button'))return;
    on=true; sy=e.clientY;
    try{top.setPointerCapture(e.pointerId);}catch(err){}   // жест не теряется за краем шапки
  });
  top.addEventListener('pointermove',e=>{
    if(!on)return;
    const d=e.clientY-sy;
    if(d>64){on=false; if(dos.classList.contains('full'))dos.classList.remove('full'); else close_();}
    else if(d<-40){on=false; dos.classList.add('full');}
  });
  top.addEventListener('pointerup',()=>{on=false;});
  top.addEventListener('pointercancel',()=>{on=false;});
})();''')

# ── 3.13 запуск, подсказка у курсора, легенда, заставка, клавиатура
rep_between('function resize(){',
            "window.addEventListener('keydown',e=>{if(e.key==='Escape'&&!intro.hidden)showIntro(false);});",
r'''let stL=null, stT=null;
function resize(){
  const r=stage.getBoundingClientRect();
  const first=cw===0;
  // край сцены уехал (свернули указатель, повернули экран) — карта стоит на месте
  if(!first&&stL!==null){tx+=stL-r.left; ty+=stT-r.top;}
  stL=r.left; stT=r.top;
  cw=r.width; ch=r.height; dpr=Math.min(2,window.devicePixelRatio||1);
  cv.width=Math.round(cw*dpr); cv.height=Math.round(ch*dpr);
  if(first){if(cw>0)fit(); return;}
  // холст после смены размера пуст: рисуем сразу, иначе мигнёт пустым кадром
  dragging=true; idleRedraw();
  if(raf){cancelAnimationFrame(raf); raf=0;}
  clampView(); frame(); chipFade();
}

/* ═══ подсказка у курсора ═══════════════════════════════════════
   Район — угроза и банды, что его делят; место без подписи — что это.
   Над районом подсказка выжидает четверть секунды, чтобы не мельтешить. */
const tip=document.getElementById('tip');
let tipKey='', tipT=0, tipX=0, tipY=0;
function hideTip(){clearTimeout(tipT); tipKey=''; if(!tip.hidden)tip.hidden=true;}
function placeTip(){
  const rb=stage.getBoundingClientRect(), w=tip.offsetWidth, h=tip.offsetHeight;
  let x=tipX-rb.left+16, y=tipY-rb.top+18;
  if(x+w>cw-6)x=tipX-rb.left-w-12;
  if(y+h>ch-6)y=tipY-rb.top-h-12;
  tip.style.transform=`translate(${Math.max(4,x)}px,${Math.max(4,y)}px)`;
}
function tipFor(el){
  if(el.classList.contains('dz')){
    const d=D[el.dataset.id]; if(!d)return null;
    const gs=gangsOf[d.id].map(g=>G[g]).filter(Boolean);
    return ['d:'+d.id,`<b>${esc(d.n)}</b><span><i style="background:${DHEX[d.d]}"></i>Угроза ${d.d} · ${DNAME[d.d]}</span>`+
      (gs.length?'<span class="tp-g">'+gs.slice(0,5).map(g=>
        `<span><i style="background:${g.col}"></i>${esc(g.n)}</span>`).join('')+
        (gs.length>5?`<span class="tp-m">и ещё ${gs.length-5}</span>`:'')+'</span>'
       :'<span class="tp-m">Улицы ни за одной бандой не закреплены</span>')];
  }
  const o=el.dataset.t==='corp'?C[el.dataset.id]:Q[el.dataset.id];
  if(!o)return null;
  return [el.dataset.t+':'+o.id,`<b>${esc(o.n)}</b><span class="tp-m">${esc(KIND[o.k]||'')}${
    o.draft?' · место приблизительное':''}</span>`];
}
stage.addEventListener('pointermove',e=>{
  if(e.pointerType!=='mouse'||down||pdrag||fly||pointers.size>1){hideTip(); return;}
  const el=e.target.closest?e.target.closest('.dz,.poi,.lm'):null;
  // у подписанного значка подсказка не нужна — имя и так видно
  const r=el&&!(el.classList.contains('poi')&&!el.classList.contains('mute'))?tipFor(el):null;
  if(!r){hideTip(); return;}
  tipX=e.clientX; tipY=e.clientY;
  if(r[0]===tipKey){if(!tip.hidden)placeTip(); return;}
  hideTip(); tipKey=r[0];
  const act=RULER.arm?'Клик — точка линейки':partyArm?'Клик — поставить метку':'Клик — досье';
  tipT=setTimeout(()=>{tip.innerHTML=r[1]+`<em>${act}</em>`; tip.hidden=false; placeTip();},
                  el.classList.contains('dz')?260:60);
});
stage.addEventListener('pointerleave',hideTip);

/* ═══ легенда ═══════════════════════════════════════════════════
   Сворачивается до масштаба и лицензии OSM — та видна всегда. */
const legEl=document.getElementById('legend');
const legKey=()=>narrow()?'hbm.legend.m':'hbm.legend';
const LGDANGER=document.getElementById('lgFill').innerHTML;
function legendSet(open,save){
  legEl.classList.toggle('min',!open);
  const b=document.getElementById('lgToggle');
  b.setAttribute('aria-expanded',String(open));
  b.title=open?'Свернуть легенду':'Развернуть легенду';
  if(save)try{localStorage.setItem(legKey(),open?'1':'0');}catch(e){}
}
function legendInit(){                           // на телефоне по умолчанию свёрнута
  let v=null; try{v=localStorage.getItem(legKey());}catch(e){}
  legendSet(v===null?!narrow():v==='1');
  document.getElementById('lgToggle').addEventListener('click',
    ()=>legendSet(legEl.classList.contains('min'),true));
}
/* Верх легенды объясняет ту заливку, что включена сейчас. */
let legFill='danger';
function legendFill(){
  if(legFill===S.fill)return;
  legFill=S.fill;
  const el=document.getElementById('lgFill');
  if(S.fill==='danger')el.innerHTML=LGDANGER;
  else if(S.fill==='gangs')el.innerHTML='<h4>Заливка — банды</h4><p class="lg-note">Район залит цветом '+
    'банды, что держит его первой. Наведи на банду в указателе — подсветится вся её территория.</p>';
  else el.innerHTML='<h4>Заливка выключена</h4><p class="lg-note">Включи «Угроза» или «Банды» в шапке.</p>';
}
/* Сколько всего на карте — считаем по данным, чтобы заставка не врала. */
const plural=(n,a,b,c)=>{const m=n%100,d=n%10; return n+' '+(m>10&&m<20?c:d===1?a:d>1&&d<5?b:c);};
function fillCounts(){
  const el=document.getElementById('introCount'); if(!el)return;
  el.textContent=[plural(DISTRICTS.length,'район','района','районов'),
    plural(GANGS.length,'банда','банды','банд'),
    plural(NOMADS.length,'племя','племени','племён')+' кочевников',
    plural(CORPS.length,'корпорация','корпорации','корпораций')+' и ЧВК',
    plural(POLICE.length,'служба','службы','служб')+' правопорядка'].join(', ')+
    ' и '+plural(POIS.length,'место','места','мест');
}

buildSVG(); buildLabels(); renderList(); rulerPanel();
partyLoad(); if(PARTY.length)S.party=true; partyPanel(); syncLayerChips();
fillTimeline(); fillCounts(); syncRail(); legendInit();
if(window.ResizeObserver)new ResizeObserver(resize).observe(stage);
else window.addEventListener('resize',resize);   // Safari до 13.4
resize(); paint(); chipFade();
requestAnimationFrame(()=>requestAnimationFrame(()=>document.documentElement.classList.remove('preload')));
if(document.fonts){                               // пришли шрифты — подписи стали другой ширины
  const re=()=>{measureLabels(); apply(); chipFade();};
  if(document.fonts.addEventListener)document.fonts.addEventListener('loadingdone',re);
  if(document.fonts.ready)document.fonts.ready.then(re);
}
document.getElementById('boot').classList.add('gone');
/* Подсказка внизу — для первого знакомства: уходит после первого касания
   карты, а если легенда её закрывает — не показывается вовсе. */
(function(){
  const h=document.getElementById('hint');
  if(matchMedia('(hover:none)').matches)
    h.textContent='Щипок — зум · Тап — досье · ☰ — указатель';
  const a=h.getBoundingClientRect(), b=legEl.getBoundingClientRect();
  if(a.width&&a.left<b.right&&a.right>b.left&&a.top<b.bottom&&a.bottom>b.top){h.hidden=true; return;}
  let gone=false;
  const bye=()=>{if(gone)return; gone=true; h.style.opacity='0'; setTimeout(()=>{h.hidden=true;},450);};
  setTimeout(()=>{if(!gone&&!S.sel)h.style.opacity='.6';},2200);
  setTimeout(bye,15000);
  stage.addEventListener('pointerdown',bye,{once:true});
  stage.addEventListener('wheel',bye,{once:true,passive:true});
})();
/* Ссылка вида #o=gang.hoovers сразу открывает досье. */
(function(){
  const m=location.hash.match(/[#&]o=(dist|gang|corp|poi|nomad)\.([\w-]+)/);
  if(m&&objOf(m[1],m[2]))openCard(m[1],m[2],{instant:true});
})();

/* ═══ заставка ════════════════════════════════════════════════ */
const intro=document.getElementById('intro');
const introGo=document.getElementById('introGo');
function showIntro(v){
  intro.hidden=!v;
  if(v)setTimeout(()=>introGo.focus({preventScroll:true}),30);
  else try{localStorage.setItem('hbm.seen','1');}catch(e){}   // закрыл любым способом — значит, видел
}
introGo.addEventListener('click',()=>showIntro(false));
document.getElementById('brand').addEventListener('click',()=>showIntro(true));
intro.addEventListener('click',e=>{                 // мимо обложки и текста — закрыть
  if(!e.target.closest('.intro-cover,.intro-txt'))showIntro(false);});
if(!intro.hidden)setTimeout(()=>introGo.focus({preventScroll:true}),30);

/* ═══ клавиатура ══════════════════════════════════════════════
   Esc закрывает самое верхнее: заставку, режим линейки или меток,
   поиск, выдвижной указатель, досье. Остальное — только вне полей ввода. */
function focusSearch(){
  if(narrow())rail(true); else if(!railShown())railDesk(true,true);
  setTimeout(()=>{qEl.focus(); qEl.select();},narrow()?270:40);
}
document.addEventListener('keydown',e=>{
  const t=e.target, typing=!!t&&(t.tagName==='INPUT'||t.tagName==='TEXTAREA'||t.isContentEditable);
  if(e.key==='Escape'){
    if(!intro.hidden){showIntro(false); return;}
    if(RULER.arm){rulerArm(false); return;}
    if(partyArm){partyArm=false; partyPanel(); return;}
    if(t===qEl&&qEl.value){qEl.value=''; S.q=''; renderList(); return;}
    if(typing){t.blur(); return;}
    if(narrow()&&railEl.classList.contains('open')){rail(false); return;}
    if(S.sel)close_();
    return;
  }
  if(typing||e.altKey||e.ctrlKey||e.metaKey||!intro.hidden)return;
  const kk=e.key, c=e.code;                       // code — чтобы работало и в русской раскладке
  if(c==='BracketLeft'||kk==='[')toggleRail();
  else if(c==='Slash'||kk==='/')focusSearch();
  else if(kk==='+'||kk==='='||c==='NumpadAdd')zoomStep(1.5);
  else if(kk==='-'||kk==='_'||c==='NumpadSubtract')zoomStep(1/1.5);
  else if(kk==='0'||c==='Numpad0'){if(S.sel)close_(); fitAnimated();}
  else if(/^Arrow/.test(kk)&&(t===document.body||t===document.documentElement||
          (t.closest&&t.closest('#stage')))){
    const d=Math.round(Math.min(cw,ch)*0.18);
    goView(k,tx+(kk==='ArrowLeft'?d:kk==='ArrowRight'?-d:0),ty+(kk==='ArrowUp'?d:kk==='ArrowDown'?-d:0),160);
  }
  else return;
  e.preventDefault();
});''')

# ═══ 4. проверки и запись ═════════════════════════════════════════
assert s.count('<!doctype html>') == 1 and s.count('</html>') == 1
assert s.index('<meta charset="utf-8">') < 1024
for gone in ('placeDistrictLabels', 'zoomBy(1.4)', 'zoomToW(ax/n', "if(e.key!=='Escape'||!RULER.arm)"):
    assert gone not in s, 'осталось старое: ' + gone
assert '.poi{margin:0;transform:translate(-11.5px,-50%)' in s, 'значок места не привязан к точке'
for name in (OUT, 'index.html', 'Hour before Midnight.html'):
    io.open(name, 'w', encoding='utf-8-sig', newline='').write(s)
print('%s, index.html, Hour before Midnight.html — %d КБ' % (OUT, len(s.encode('utf-8')) // 1024))
# -*- coding: utf-8 -*-
"""Племена кочевников и лента времени.

Страты и справки сняты по решению авторов, маршруты кочевий тоже:
выдуманной географии на карте не будет. Остаются карточки шести племён
в списке банд и хронология мира в заставке."""
import io

# ═══ 1. разметка и стили ════════════════════════════════════════
h1 = io.open('h1.txt', encoding='utf-8').read()

CSS = """.tl-h{margin:16px 0 6px;font-family:var(--f-label);font-size:11px;letter-spacing:.16em;
  text-transform:uppercase;color:var(--ink-faint)}
.tl{list-style:none;margin:0;padding:0 0 0 12px;display:grid;gap:5px;
  max-height:172px;overflow:auto;border-left:1px solid var(--line-2)}
.tl li{display:grid;grid-template-columns:44px 1fr;gap:10px;align-items:baseline;
  font-size:12.5px;line-height:1.45;color:var(--ink-dim)}
.tl li b{font-family:var(--f-mono);font-size:12px;color:var(--cyan)}
.tl li:last-child b{color:var(--neon)}
"""
assert '.lm{fill:#0000;' in h1
h1 = h1.replace('.lm{fill:#0000;', CSS + '.lm{fill:#0000;', 1)

I0 = """    <button class="enter" id="introGo">Открыть карту</button>"""
I1 = """    <div class="tl-h">Как мир до этого дошёл</div>
    <ol class="tl" id="tl"></ol>
    <button class="enter" id="introGo">Открыть карту</button>"""
assert I0 in h1
h1 = h1.replace(I0, I1, 1)
io.open('h1.txt', 'w', encoding='utf-8', newline='').write(h1)
print('h1: лента времени в заставке')

# ═══ 2. логика ══════════════════════════════════════════════════
h2 = io.open('h2.txt', encoding='utf-8').read()
REP = []

# племена — отдельной группой в конце списка банд
REP.append(("""  }else if(S.tab==='corp'){""",
            """    const nm=NOMADS.filter(t=>hit(t.n,q)||hit(t.alt,q)||hit(t.q,q)||hit(txt(t),q));
    if(nm.length)h+='<div class="grp">Племена кочевников</div>'+nm.map(t=>
      `<button class="row" data-t="nomad" data-id="${t.id}"
        aria-current="${S.selType==='nomad'&&S.sel===t.id}">
        <span class="swatch" style="background:${t.col}"></span>
        <span class="nm">${t.n}</span></button>`).join('');
  }else if(S.tab==='corp'){"""))

CARD = """  else if(type==='nomad'){
    const t=NOM[id];
    kick.textContent='Племя кочевников'; ttl.textContent=t.n; en.textContent=t.alt||'';
    if(t.q)h+=`<p class="quote">«${esc(t.q)}»</p>`;
    h+=paras(t);
    h+=`<div class="sect">Почерк</div><dl class="meta">
      <dt>Кто это</dt><dd>${esc(t.st)}</dd><dt>Быт</dt><dd>${esc(t.ca)}</dd>
      <dt>Чем живут</dt><dd>${esc(t.job)}</dd>
      <dt>Где встречают</dt><dd>${esc(t.where)}</dd></dl>`;
    h+=`<p class="note"><b>Без точки на карте.</b> ${esc(NOMNOTE)}</p>`;
  }
  else{
    const p=Q[id];"""
REP.append(("""  else{
    const p=Q[id];""", CARD))

REP.append(("buildSVG(); buildLabels(); renderList(); rulerPanel();",
            "buildSVG(); buildLabels(); renderList(); rulerPanel(); fillTimeline();"))

n = 0
for a, b in REP:
    assert a in h2, 'не найдено: ' + a[:60]
    h2 = h2.replace(a, b, 1); n += 1

BLOCK = """/* ═══ племена кочевников и лента времени ═══════════════════════ */
const NOM={}; NOMADS.forEach(t=>NOM[t.id]=t);
function fillTimeline(){
  const el=document.getElementById('tl');
  if(!el)return;
  el.innerHTML=TIMELINE.map(e=>`<li><b>${e[0]}</b><span>${esc(e[1])}</span></li>`).join('')+
    `<li><b>NB</b><span>${esc(TLNOTE)}</span></li>`;
}
"""
ANCHOR = "const LAYERS=[{id:'danger',t:'fill',n:'Угроза'}"
assert ANCHOR in h2
h2 = h2.replace(ANCHOR, BLOCK + ANCHOR, 1)
io.open('h2.txt', 'w', encoding='utf-8', newline='').write(h2)
print('h2: карточки племён и лента времени,', n, 'правок')

# ═══ 3. вожаки банд пустошей из лора ════════════════════════════
d3 = io.open('d3.txt', encoding='utf-8').read()
D3 = [
 ("""{id:'sabbath',n:'Sabbath, bloody sabbath',alt:'Шабаш',grp:'wst',col:'#7c2d12',terr:[],
 q:'Их недоброе имя заставляет кочевников дрожать от ужаса.',
 st:'Сатанисты и любители панк-блэк-металла.',ch:'—',ca:'—',rel:'База в Юте.',
 x:['Безумная банда сатанистов, которую считают одной из самых жестоких на пустошах. Их влияние простирается далеко за пределы базы в Юте.'],
 nozone:'Пустоши, база в Юте.'}""",
  """{id:'sabbath',n:'Sabbath, bloody sabbath',alt:'Шабаш',grp:'wst',col:'#7c2d12',terr:[],
 q:'Их недоброе имя заставляет кочевников дрожать от ужаса.',
 st:'Сатанисты и любители панк-блэк-металла: татуировки, символика, мусорная кибернетика.',
 ch:'Мусорный хром, чем страшнее, тем лучше.',ca:'—',
 rel:'Вожак — Чёрный Адам, харизматичная и загадочная фигура, способная на сложные стратегические решения.',
 x:['Безумная банда сатанистов, которую считают одной из самых жестоких на пустошах. Своих они называют Чертями, а информаторы и наводчицы банды — Ведьмы — часто оказываются проститутками в придорожных барах и мотелях.','Грабежи, насилие, контрабанда, торговля людьми и имплантами. Плюс кровавые ритуалы — Шабаши, на которых, по слухам, доходит до жертвоприношений: этим людям в радость чужая боль. Репутация позволяет им держать союзников среди других опасных фракций и облагать данью мирных обитателей пустошей.','Жители пустошей боятся даже упоминания Шабаша: неосторожность легко делает человека следующей жертвой. Их встречают в Чула-Висте и Сан-Диего, но чаще всего — глубоко в пустошах.'],
 nozone:'Пустоши и база в Юте; заходят в Чула-Висту и Сан-Диего.'}"""),
 ("""{id:'abuelas',n:'Las Abuelas',alt:'Лос Абуэлас',grp:'wst',col:'#be123c',terr:[],
 q:'Одна из самых жестоких группировок от Лос-Анджелеса до Мехико.',
 st:'—',ch:'—',ca:'—',rel:'Особенно преуспели в торговле людьми.',""",
  """{id:'abuelas',n:'Las Abuelas',alt:'Лос Абуэлас',grp:'wst',col:'#be123c',terr:[],
 q:'Одна из самых жестоких группировок от Лос-Анджелеса до Мехико.',
 st:'—',ch:'—',ca:'—',
 rel:'Во главе — El Jefe, беспощадная и чертовски прозорливая женщина, которая тянет лапы ко всему, что на пустошах плохо лежит. Против их господства в Мексике бьются и банды, и племена кочевников.',"""),
 ("""{id:'rattlesnakes',n:'Rattlesnakes',alt:'Гремучие Змеи',grp:'wst',col:'#a16207',terr:[],
 q:'Производство и контрабанда дерьмовых и опасных синтетических наркотиков.',
 st:'Наркоторговцы и часто наркоманы.',ch:'—',ca:'—',rel:'—',""",
  """{id:'rattlesnakes',n:'Rattlesnakes',alt:'Гремучие Змеи',grp:'wst',col:'#a16207',terr:[],
 q:'Производство и контрабанда дерьмовых и опасных синтетических наркотиков.',
 st:'Наркоторговцы и часто наркоманы.',ch:'—',ca:'Передвижные лаборатории.',
 rel:'Анархическая структура с ярко выделенным лидером по прозвищу Гадюка — жестоким и беспощадным, держащим на себе всё производство и сбыт.',"""),
]
m = 0
for a, b in D3:
    assert a in d3, 'd3: не найдено ' + a[:50]
    d3 = d3.replace(a, b, 1); m += 1
io.open('d3.txt', 'w', encoding='utf-8', newline='').write(d3)
print('d3: вожаки пустошей из лора,', m, 'карточки')

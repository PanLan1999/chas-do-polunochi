# -*- coding: utf-8 -*-
"""Линейка перестаёт быть ловушкой: режим постановки точек включается и
выключается явно, а панель больше не пропускает клики на карту под собой.

Правит исходники разово: route_gen.js и patch10.py."""
import io

# ── 1. route_gen.js: состояние «взведена» ───────────────────────
js = io.open('route_gen.js', encoding='utf-8').read()

A0 = "const RULER={pts:[],legs:[],mode:'road',total:0};"
A1 = "const RULER={pts:[],legs:[],mode:'road',total:0,arm:false,dn:null};"
assert A0 in js
js = js.replace(A0, A1, 1)

B0 = """function rulerUndo(){RULER.pts.pop(); rulerCalc();}"""
B1 = """function rulerUndo(){RULER.pts.pop(); rulerCalc();}
/* Взвести или снять режим постановки точек. Снятая линейка не мешает
   карте: линии видно, но клики работают как обычно. */
function rulerArm(v){
  RULER.arm=!!v&&!!S.ruler;
  stage.classList.toggle('ruler-on',RULER.arm);
  rulerPanel();
}"""
assert B0 in js
js = js.replace(B0, B1, 1)

C0 = """  el.hidden=!S.ruler;
  stage.classList.toggle('ruler-on',S.ruler);
  if(!S.ruler)return;"""
C1 = """  el.hidden=!S.ruler;
  if(!S.ruler){RULER.arm=false; stage.classList.remove('ruler-on'); return;}
  stage.classList.toggle('ruler-on',RULER.arm);"""
assert C0 in js
js = js.replace(C0, C1, 1)

D0 = """    ${RULER.pts.length<2
      ? '<p class="rl-hint">Ткни по карте или по объекту — поставится точка. Вторая точка даст расстояние.</p>'
      : '<ul class="rl-list">'+legs+'</ul><div class="rl-total"><span>Всего</span><b>'+kmTxt(RULER.total)+'</b></div>'}
    <div class="rl-btns">
      <button data-a="undo">Убрать точку</button>
      <button data-a="clear">Очистить</button>
    </div>`;"""
D1 = """    <button type="button" class="rl-arm" data-a="arm" aria-pressed="${RULER.arm}">${
      RULER.arm?'Готово — хватит точек':'Ставить точки'}</button>
    <p class="rl-hint">${RULER.arm
      ? 'Клик по карте или по объекту ставит точку. Карту можно тянуть как обычно — от перетаскивания точка не появится. Закончить: «Готово», двойной клик или Esc.'
      : 'Режим точек снят, карта работает как обычно. Измеренное никуда не делось — нажми «Ставить точки», чтобы продолжить.'}</p>
    ${RULER.pts.length<2 ? ''
      : '<ul class="rl-list">'+legs+'</ul><div class="rl-total"><span>Всего</span><b>'+kmTxt(RULER.total)+'</b></div>'}
    <div class="rl-btns">
      <button type="button" data-a="undo"${RULER.pts.length?'':' disabled'}>Убрать точку</button>
      <button type="button" data-a="clear"${RULER.pts.length?'':' disabled'}>Очистить</button>
    </div>`;"""
assert D0 in js
js = js.replace(D0, D1, 1)

E0 = """        <button data-m="line" aria-pressed="${RULER.mode==='line'}">Напрямую</button>
        <button data-m="road" aria-pressed="${RULER.mode==='road'}">По улицам</button>"""
E1 = """        <button type="button" data-m="line" aria-pressed="${RULER.mode==='line'}">Напрямую</button>
        <button type="button" data-m="road" aria-pressed="${RULER.mode==='road'}">По улицам</button>"""
assert E0 in js
js = js.replace(E0, E1, 1)

io.open('route_gen.js', 'w', encoding='utf-8', newline='').write(js)
print('route_gen.js: режим постановки точек стал явным')

# ── 2. patch10.py: обработчики ──────────────────────────────────
p = io.open('patch10.py', encoding='utf-8').read()

assert "if(id==='ruler')rulerPanel();" in p
p = p.replace("if(id==='ruler')rulerPanel();", "if(id==='ruler')rulerArm(S.ruler);", 1)

HEAD = " # линейка перехватывает клик раньше районов, зданий и меток\n"
START = p.index(HEAD)
END = p.index('"});"),', START) + len('"});"),')

NEW = r''' # клик после перетаскивания точку не ставит: помним, где палец лёг
 ("  down=true;moved=false;px0=e.clientX;py0=e.clientY;stage.classList.add('drag');",
  "  down=true;moved=false;px0=e.clientX;py0=e.clientY;stage.classList.add('drag');\n"
  "  RULER.dn=[e.clientX,e.clientY];"),
 # линейка перехватывает клик раньше районов, зданий и меток, но только
 # когда взведена — и никогда над собственной панелью и кнопками карты
 ("stage.addEventListener('click',()=>{if(!moved&&S.sel)close_()});",
  "const UISEL='#ruler,.ctl,.legend';\n"
  "stage.addEventListener('click',e=>{\n"
  "  if(!S.ruler||!RULER.arm)return;\n"
  "  if(e.target.closest&&e.target.closest(UISEL))return;\n"
  "  e.stopPropagation();\n"
  "  const dn=RULER.dn?Math.hypot(e.clientX-RULER.dn[0],e.clientY-RULER.dn[1]):0;\n"
  "  if(moved||dn>6)return;\n"
  "  const el=e.target.closest?e.target.closest('.poi,.lm'):null;\n"
  "  let wx,wy,nm='';\n"
  "  if(el&&el.dataset.id){\n"
  "    const o=el.dataset.t==='corp'?C[el.dataset.id]:Q[el.dataset.id];\n"
  "    if(o&&o.at){const w=P(o.at[0],o.at[1]); wx=w[0]; wy=w[1]; nm=o.n;}\n"
  "  }\n"
  "  if(wx===undefined){\n"
  "    const r=stage.getBoundingClientRect();\n"
  "    wx=(e.clientX-r.left-tx)/k; wy=(e.clientY-r.top-ty)/k;\n"
  "  }\n"
  "  rulerAdd(wx,wy,nm);\n"
  "},true);\n"
  "stage.addEventListener('dblclick',e=>{\n"
  "  if(!RULER.arm)return;\n"
  "  if(e.target.closest&&e.target.closest(UISEL))return;\n"
  "  rulerUndo(); rulerArm(false);\n"
  "},true);\n"
  "stage.addEventListener('click',()=>{if(!moved&&!RULER.arm&&S.sel)close_()});\n"
  "(function(){\n"
  "  const rp=document.getElementById('ruler');\n"
  "  rp.addEventListener('pointerdown',e=>e.stopPropagation());\n"
  "  rp.addEventListener('click',e=>{\n"
  "    e.stopPropagation();\n"
  "    const m=e.target.closest('[data-m]');\n"
  "    if(m){RULER.mode=m.dataset.m; rulerCalc(); return;}\n"
  "    const a=e.target.closest('[data-a]'); if(!a)return;\n"
  "    if(a.dataset.a==='arm')rulerArm(!RULER.arm);\n"
  "    else if(a.dataset.a==='undo')rulerUndo();\n"
  "    else rulerClear();\n"
  "  });\n"
  "})();\n"
  "document.addEventListener('keydown',e=>{\n"
  "  if(e.key!=='Escape'||!RULER.arm)return;\n"
  "  const iv=document.getElementById('intro'); if(iv&&!iv.hidden)return;\n"
  "  rulerArm(false); e.stopImmediatePropagation();\n"
  "});"),'''

p = p[:START] + NEW + p[END:]

CSS0 = ".stage.ruler-on{cursor:crosshair}"
CSS1 = """.rl-arm{width:100%;font-family:var(--f-label);font-size:11px;letter-spacing:.08em;
  text-transform:uppercase;padding:8px 6px;margin-bottom:8px;border:1px solid var(--line-2);
  color:var(--ink-dim);background:#0d0819;cursor:pointer}
.rl-arm[aria-pressed="true"]{background:var(--cyan);border-color:var(--cyan);
  color:#04141a;font-weight:700}
.rl-mode button,.rl-btns button{cursor:pointer}
.rl-btns button[disabled]{opacity:.35;cursor:default}
.stage.ruler-on{cursor:crosshair}"""
assert CSS0 in p
p = p.replace(CSS0, CSS1, 1)

io.open('patch10.py', 'w', encoding='utf-8', newline='').write(p)
print('patch10.py: панель не пропускает клики, режим снимается кнопкой, Esc и двойным кликом')

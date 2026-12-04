# -*- coding: utf-8 -*-
"""Метки персонажей на карте.

Игроки после перерыва не помнят, где остановились. Метка — булавка с
именем, цветом и строчкой «где и когда», её можно двигать мышкой. Живёт
в браузере, переносится кодом: общего сервера у файла карты нет."""
import io

# ── 1. код ──────────────────────────────────────────────────────
h2 = io.open('h2.txt', encoding='utf-8').read()
pg = io.open('party_gen.js', encoding='utf-8').read()
ANCH = "const LAYERS=[{id:'danger',t:'fill',n:'Угроза'}"
assert ANCH in h2
h2 = h2.replace(ANCH, pg + '\n' + ANCH, 1)

REP = [
 ("const S={fill:'danger',corps:true,police:true,pois:true,geo:true,streets:true,build:true,ruler:false,",
  "const S={fill:'danger',corps:true,police:true,pois:true,geo:true,streets:true,build:true,ruler:false,party:false,"),
 (" {id:'ruler',t:'tog',n:'Линейка'}];",
  " {id:'party',t:'tog',n:'Персонажи'},\n {id:'ruler',t:'tog',n:'Линейка'}];"),
 ("  if(id==='ruler')rulerArm(S.ruler);",
  "  if(id==='ruler')rulerArm(S.ruler);\n"
  "  if(id==='party'){partyArm=false; pickFor=null; partyPanel();}"),
 ("const UISEL='#ruler,.ctl,.legend';", "const UISEL='#ruler,#party,.ctl,.legend';"),
 # метки рисуются самыми верхними
 ("  drawRuler();\n}", "  drawRuler();\n  drawParty();\n}"),
 # тащим метку вместо карты
 ("  down=true;moved=false;px0=e.clientX;py0=e.clientY;stage.classList.add('drag');\n"
  "  RULER.dn=[e.clientX,e.clientY];",
  "  if(S.party&&!(e.target.closest&&e.target.closest(UISEL))){\n"
  "    const rb=stage.getBoundingClientRect();\n"
  "    const hit=partyHit(e.clientX-rb.left,e.clientY-rb.top);\n"
  "    if(hit){pdrag=hit; moved=false; px0=e.clientX; py0=e.clientY; return;}\n"
  "  }\n"
  "  down=true;moved=false;px0=e.clientX;py0=e.clientY;stage.classList.add('drag');\n"
  "  RULER.dn=[e.clientX,e.clientY];"),
 ("  if(!down)return;\n  const dx=e.clientX-px0, dy=e.clientY-py0;",
  "  if(pdrag){\n"
  "    pdrag.x=wx; pdrag.y=wy;\n"
  "    if(Math.abs(e.clientX-px0)+Math.abs(e.clientY-py0)>3)moved=true;\n"
  "    apply(); return;\n"
  "  }\n"
  "  if(!down)return;\n  const dx=e.clientX-px0, dy=e.clientY-py0;"),
 ("const up=e=>{\n  pointers.delete(e.pointerId);",
  "const up=e=>{\n  pointers.delete(e.pointerId);\n"
  "  if(pdrag){pdrag=null; partySave(); partyPanel(); apply();\n"
  "    setTimeout(()=>{moved=false},30); return;}"),
 # ставим метку по клику, когда режим включён
 ("stage.addEventListener('click',e=>{\n  if(!S.ruler||!RULER.arm)return;",
  "stage.addEventListener('click',e=>{\n"
  "  if(!S.party||!partyArm)return;\n"
  "  if(e.target.closest&&e.target.closest(UISEL))return;\n"
  "  e.stopPropagation();\n"
  "  if(moved)return;\n"
  "  const rb=stage.getBoundingClientRect();\n"
  "  partyAdd((e.clientX-rb.left-tx)/k,(e.clientY-rb.top-ty)/k);\n"
  "},true);\n"
  "stage.addEventListener('click',e=>{\n  if(!S.ruler||!RULER.arm)return;"),
 ("buildSVG(); buildLabels(); renderList(); rulerPanel(); fillTimeline();",
  "buildSVG(); buildLabels(); renderList(); rulerPanel();\n"
  "partyLoad(); if(PARTY.length)S.party=true; partyPanel(); syncLayerChips();\n"
  "fillTimeline();"),
]
n = 0
for a, b in REP:
    assert a in h2, 'не найдено: ' + a[:64]
    h2 = h2.replace(a, b, 1); n += 1

# кнопки панели персонажей
PANEL = """(function(){
  const pp=document.getElementById('party');
  pp.addEventListener('pointerdown',e=>e.stopPropagation());
  pp.addEventListener('input',e=>{                 // имя и заметку правим на лету
    const row=e.target.closest('.pt-row'); if(!row)return;
    const m=PARTY[+row.dataset.i]; if(!m)return;
    if(e.target.dataset.a==='name')m.n=e.target.value.slice(0,28)||'Персонаж';
    if(e.target.dataset.a==='note')m.note=e.target.value.slice(0,64);
    partySave(); apply();
  });
  pp.addEventListener('click',e=>{
    e.stopPropagation();
    const b=e.target.closest('button'); if(!b)return;
    const row=b.closest('.pt-row'), i=row?+row.dataset.i:-1, a=b.dataset.a;
    if(a==='add'){partyArm=!partyArm; partyPanel(); return;}
    if(a==='pick'){pickFor=pickFor===i?null:i; partyPanel(); return;}
    if(a==='col'){PARTY[i].c=b.dataset.c; pickFor=null; partySave(); partyPanel(); apply(); return;}
    if(a==='go'){zoomToW(PARTY[i].x,PARTY[i].y,Math.max(k,3.2)); return;}
    if(a==='del'){PARTY.splice(i,1); pickFor=null; partySave(); partyPanel(); apply(); return;}
    if(a==='copy'){
      const code=partyEncode();
      const done=()=>{b.textContent='Скопировано'; setTimeout(()=>{b.textContent='Скопировать код'},1600);};
      if(navigator.clipboard&&navigator.clipboard.writeText)
        navigator.clipboard.writeText(code).then(done,()=>prompt('Код меток — скопируй вручную:',code));
      else prompt('Код меток — скопируй вручную:',code);
      return;
    }
    if(a==='paste'){
      const t=prompt('Вставь код меток. Свои метки будут заменены.');
      if(t&&partyDecode(t)){partySave(); S.party=true; partyPanel(); syncLayerChips(); apply();}
      else if(t)alert('Код не читается. Скопируй его целиком, без переносов.');
      return;
    }
  });
  window.addEventListener('resize',stackPanels);
})();
"""
A2 = "(function(){\n  const rp=document.getElementById('ruler');"
assert A2 in h2
h2 = h2.replace(A2, PANEL + A2, 1)

# общая перерисовка кнопок слоёв нужна и панели персонажей
SYNC = """function syncLayerChips(){
  layEl.querySelectorAll('.chip').forEach(c=>c.setAttribute('aria-pressed',
    c.dataset.t==='fill'?(S.fill===c.dataset.l):S[c.dataset.l]));
}
"""
A3 = "const layEl=document.getElementById('layers');"
assert A3 in h2
h2 = h2.replace(A3, A3 + "\n" + SYNC.strip() + "\n", 1)
io.open('h2.txt', 'w', encoding='utf-8', newline='').write(h2)
print('h2: метки персонажей,', n, 'правок')

# ── 2. разметка и стили ─────────────────────────────────────────
h1 = io.open('h1.txt', encoding='utf-8').read()
CSS = """.party{position:absolute;left:14px;top:14px;z-index:15;width:264px;
  max-width:calc(100% - 28px);background:rgba(10,6,22,.94);border:1px solid var(--line-2);
  border-radius:3px;padding:10px 11px;backdrop-filter:blur(6px)}
.pt-top{display:flex;align-items:center;justify-content:space-between;gap:8px;margin-bottom:9px}
.pt-top b{font-family:var(--f-label);font-size:12px;letter-spacing:.16em;
  text-transform:uppercase;color:var(--sodium)}
.pt-add{font-family:var(--f-label);font-size:11px;letter-spacing:.04em;padding:4px 8px;
  border:1px solid var(--line-2);color:var(--ink-dim);background:#0d0819}
.pt-add[aria-pressed="true"]{background:var(--sodium);border-color:var(--sodium);
  color:#1a1005;font-weight:700}
.pt-list{list-style:none;margin:0 0 8px;padding:0;display:grid;gap:8px;
  max-height:40vh;overflow:auto}
.pt-row{display:grid;grid-template-columns:18px 1fr 22px 22px;gap:5px;align-items:center}
.pt-dot{width:14px;height:14px;border-radius:50%;border:1px solid rgba(255,255,255,.35);
  padding:0;cursor:pointer}
.pt-name{grid-column:2;font:600 12.5px var(--f-body,inherit);color:var(--ink);
  background:#0d0819;border:1px solid var(--line);padding:4px 6px;min-width:0}
.pt-note{grid-column:1/-1;font:400 11.5px var(--f-body,inherit);color:var(--ink-dim);
  background:#0d0819;border:1px solid var(--line);padding:3px 6px;min-width:0}
.pt-mini{font-size:13px;line-height:1;color:var(--ink-faint);background:#0d0819;
  border:1px solid var(--line);padding:4px 0;cursor:pointer}
.pt-mini:hover{color:var(--cyan);border-color:var(--neon-2)}
.pt-pick{grid-column:1/-1;display:flex;gap:4px;flex-wrap:wrap}
.pt-pick button{width:18px;height:18px;border-radius:50%;border:1px solid rgba(255,255,255,.3);
  padding:0;cursor:pointer}
.pt-btns{display:flex;gap:5px;margin:2px 0 7px}
.pt-btns button{flex:1;font-family:var(--f-label);font-size:11px;letter-spacing:.05em;
  text-transform:uppercase;padding:6px 4px;border:1px solid var(--line-2);
  color:var(--ink-dim);background:#0d0819;cursor:pointer}
.pt-btns button:hover{color:var(--cyan);border-color:var(--neon-2)}
.pt-hint{margin:0;font-size:11px;line-height:1.45;color:var(--ink-faint)}
.stage.party-on{cursor:crosshair}
"""
assert '.lm{fill:#0000;' in h1
h1 = h1.replace('.lm{fill:#0000;', CSS + '.lm{fill:#0000;', 1)
h1 = h1.replace("""  .ruler{left:8px;top:8px;width:min(76vw,264px);padding:9px 10px}""",
                """  .ruler{left:8px;top:8px;width:min(76vw,264px);padding:9px 10px}
  .party{left:8px;top:8px;width:min(82vw,264px);padding:9px 10px}""", 1)
h1 = h1.replace("""      <div class="ruler" id="ruler" hidden></div>""",
                """      <div class="party" id="party" hidden></div>
      <div class="ruler" id="ruler" hidden></div>""", 1)
H0 = """      <li><b>Поиск слева</b> ищет по названиям и по тексту досье.</li>"""
H1 = """      <li><b>Поиск слева</b> ищет по названиям и по тексту досье.</li>
      <li><b>Слой «Персонажи»</b> — метки игроков: имя, цвет и строчка «где и когда».
        Метку можно перетащить, а список — передать другому кодом.</li>"""
assert H0 in h1
h1 = h1.replace(H0, H1, 1)
io.open('h1.txt', 'w', encoding='utf-8', newline='').write(h1)
print('h1: панель персонажей')

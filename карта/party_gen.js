/* ═══ метки персонажей ═════════════════════════════════════════
   Метка живёт в браузере того, кто её поставил, и переносится на
   другое устройство коротким кодом или ссылкой с #p=. Это важно:
   файл карты у каждого свой, общего сервера у него нет. */
const PCOL=['#22d3ee','#a3e635','#fbbf24','#fb923c','#f472b6','#a78bfa','#ef4444','#e2e8f0'];
const PARTY=[];
let partyArm=false, pdrag=null, pickFor=null;
const PKEY='hbm.party';

function partyPack(){
  return PARTY.map(m=>[m.n,m.c,+m.x.toFixed(1),+m.y.toFixed(1),m.note||'']);
}
function partySet(rows){
  PARTY.length=0;
  if(!Array.isArray(rows))return;
  for(const r of rows){
    if(!Array.isArray(r)||r.length<4)continue;
    PARTY.push({n:String(r[0]||'Персонаж').slice(0,28),
                c:PCOL.indexOf(r[1])>=0?r[1]:PCOL[0],
                x:+r[2]||0, y:+r[3]||0, note:String(r[4]||'').slice(0,64)});
  }
}
function partySave(){
  try{localStorage.setItem(PKEY,JSON.stringify(partyPack()));}catch(e){}
}
function partyLoad(){
  try{
    const h=location.hash.match(/[#&]p=([^&]+)/);
    if(h&&partyDecode(h[1])){partySave(); return;}
    const t=localStorage.getItem(PKEY);
    if(t)partySet(JSON.parse(t));
  }catch(e){}
}
/* код обмена: те же данные в base64, чтобы можно было переслать строкой */
function partyEncode(){
  try{return btoa(unescape(encodeURIComponent(JSON.stringify(partyPack()))))
      .split('+').join('-').split('/').join('_');}catch(e){return '';}
}
function partyDecode(code){
  try{
    const s=decodeURIComponent(escape(atob(String(code).trim()
      .split('-').join('+').split('_').join('/'))));
    const rows=JSON.parse(s);
    if(!Array.isArray(rows))return false;
    partySet(rows);
    return true;
  }catch(e){return false;}
}

/* ── рисование ───────────────────────────────────────────────── */
function partyHit(sx,sy){
  for(let i=PARTY.length-1;i>=0;i--){
    const m=PARTY[i], s=W2S(m.x,m.y);
    if(sx>=s[0]-12&&sx<=s[0]+12+(m.w||0)&&sy>=s[1]-34&&sy<=s[1]+4)return m;
  }
  return null;
}
function drawParty(){
  if(!S.party||!PARTY.length)return;
  ctx.save();
  ctx.lineJoin='round'; ctx.lineCap='round'; ctx.setLineDash([]);
  for(const m of PARTY){
    const s=W2S(m.x,m.y), x=s[0], y=s[1];
    ctx.beginPath();                       // булавка: острие точно в точке
    ctx.moveTo(x,y);
    ctx.lineTo(x-7,y-13); ctx.lineTo(x+7,y-13);
    ctx.closePath();
    ctx.fillStyle=m.c; ctx.fill();
    ctx.beginPath(); ctx.arc(x,y-22,10,0,6.284);
    ctx.fillStyle='#0a0616'; ctx.fill();
    ctx.strokeStyle=m.c; ctx.lineWidth=3; ctx.stroke();
    ctx.fillStyle=m.c;
    ctx.font='700 11px ui-sans-serif,system-ui,sans-serif';
    ctx.textAlign='center'; ctx.textBaseline='middle';
    ctx.fillText((m.n[0]||'?').toUpperCase(),x,y-21.5);
    ctx.font='700 12px ui-sans-serif,system-ui,sans-serif';
    const tw=ctx.measureText(m.n).width;
    const nw=ctx.measureText(m.note||'').width;
    let w=tw+16, h=m.note?30:20;
    if(m.note)w=Math.max(w,nw+16);
    m.w=w;                                  // ширина плашки нужна попаданию мыши
    const bx=x+14, by=y-22-h/2;
    ctx.beginPath();
    if(ctx.roundRect)ctx.roundRect(bx,by,w,h,3); else ctx.rect(bx,by,w,h);
    ctx.fillStyle='rgba(8,5,20,.90)'; ctx.fill();
    ctx.strokeStyle=m.c; ctx.lineWidth=1.2; ctx.stroke();
    ctx.textAlign='left';
    ctx.fillStyle='#f2f0f8';
    ctx.fillText(m.n,bx+8,by+(m.note?11:10));
    if(m.note){
      ctx.font='400 10.5px ui-sans-serif,system-ui,sans-serif';
      ctx.fillStyle='rgba(210,205,230,.75)';
      ctx.fillText(m.note,bx+8,by+22);
    }
  }
  ctx.textAlign='start'; ctx.textBaseline='alphabetic';
  ctx.restore();
}

/* ── панель ──────────────────────────────────────────────────── */
const escAttr=s=>String(s).replace(/&/g,'&amp;').replace(/</g,'&lt;')
  .replace(/>/g,'&gt;').split('"').join('&quot;');

function partyPanel(){
  const el=document.getElementById('party');
  if(!el)return;
  el.hidden=!S.party;
  stage.classList.toggle('party-on',S.party&&partyArm);
  if(!S.party){pickFor=null; stackPanels(); return;}
  const h=[];
  h.push('<div class="pt-top"><b>Персонажи</b>');
  h.push('<button class="pt-add" data-a="add" aria-pressed="'+(partyArm?'true':'false')+'">');
  h.push(partyArm?'Ткни в карту':'+ Метка');
  h.push('</button></div>');
  if(PARTY.length){
    h.push('<ul class="pt-list">');
    PARTY.forEach((m,i)=>{
      h.push('<li class="pt-row" data-i="'+i+'">');
      h.push('<button class="pt-dot" data-a="pick" style="background:'+m.c+'" aria-label="Цвет метки"></button>');
      h.push('<input class="pt-name" data-a="name" maxlength="28" placeholder="Имя персонажа" value="'+escAttr(m.n)+'">');
      h.push('<button class="pt-mini" data-a="go" title="Показать на карте">&rarr;</button>');
      h.push('<button class="pt-mini" data-a="del" title="Убрать метку">&times;</button>');
      h.push('<input class="pt-note" data-a="note" maxlength="64" placeholder="где и когда в последний раз" value="'+escAttr(m.note||'')+'">');
      if(pickFor===i){
        h.push('<div class="pt-pick">');
        for(const c of PCOL)h.push('<button data-a="col" data-c="'+c+'" style="background:'+c+'"></button>');
        h.push('</div>');
      }
      h.push('</li>');
    });
    h.push('</ul>');
  }else{
    h.push('<p class="pt-hint">Метка показывает, где партия остановилась в прошлый раз. Нажми «+ Метка» и ткни в карту.</p>');
  }
  h.push('<div class="pt-btns"><button data-a="copy">Скопировать код</button>');
  h.push('<button data-a="paste">Вставить код</button></div>');
  h.push('<p class="pt-hint">Метки хранятся в этом браузере. Код переносит их другому игроку или на телефон.</p>');
  el.innerHTML=h.join('');
  stackPanels();
}

/* Линейка и персонажи живут в одном углу — раскладываем столбиком. */
function stackPanels(){
  const p=document.getElementById('party'), r=document.getElementById('ruler');
  if(!p||!r)return;
  const top=14;
  p.style.top=top+'px';
  r.style.top=(S.party&&!p.hidden?top+p.offsetHeight+10:top)+'px';
}

function partyAdd(wx,wy){
  for(const m of PARTY)                      // поверх чужой метки новую не ставим
    if(Math.hypot(m.x-wx,m.y-wy)*k<26)return;
  PARTY.push({n:'Персонаж '+(PARTY.length+1),c:PCOL[PARTY.length%PCOL.length],
              x:wx,y:wy,note:''});
  partyArm=false; partySave(); partyPanel(); paint();
}

/* ═══ линейка и маршрут по улицам ══════════════════════════════
   Узлы графа стоят на перекрёстках проспектов — шаг около километра.
   Рёбра идут по самим проспектам, стыки районов сшиваются отдельно:
   у соседних районов сетки под разными углами и сами по себе не сходятся. */
const KMU=0.11132;                     // мировая единица в километрах
let RG=null;                           // граф строится при первом измерении

function districtBoxes(){
  const bb={};
  for(let cy=0;cy<GNY;cy++)for(let cx=0;cx<GNX;cx++){
    const v=GRID[cy*GNX+cx]; if(!v)continue;
    const id=DORDER[v-1], x=cx*GC, y=cy*GC, b=bb[id];
    if(!b)bb[id]=[x,y,x+GC,y+GC];
    else{ if(x<b[0])b[0]=x; if(y<b[1])b[1]=y;
          if(x+GC>b[2])b[2]=x+GC; if(y+GC>b[3])b[3]=y+GC; }
  }
  return bb;
}
function buildRouteGraph(){
  const X=[],Y=[],ADJ=[],DID=[],NI=[],NJ=[];
  const key=new Map();
  const bb=districtBoxes();
  const SX=BLX*AVX, SY=BLY*AVY;
  for(const id in bb){
    const F=FRM[id]; if(!F)continue;
    const [x0,y0,x1,y1]=bb[id];
    let fx0=1e9,fy0=1e9,fx1=-1e9,fy1=-1e9;
    for(const [x,y] of [[x0,y0],[x1,y0],[x0,y1],[x1,y1]]){
      const u=x*F.ca+y*F.sa, v=-x*F.sa+y*F.ca;
      if(u<fx0)fx0=u; if(u>fx1)fx1=u;
      if(v<fy0)fy0=v; if(v>fy1)fy1=v;
    }
    const pad=Math.max(F.ax,F.ay)+SX;
    for(let j=Math.floor((fy0-pad)/SY)*AVY; gcy(j)<=fy1+pad; j+=AVY)
      for(let i=Math.floor((fx0-pad)/SX)*AVX; gcx(i)<=fx1+pad; i+=AVX){
        fw(F,gcx(i),gcy(j));
        const wx=FP[0], wy=FP[1];
        const v=cellAt(wx,wy);
        if(!v||DORDER[v-1]!==id)continue;
        key.set(id+'|'+i+'|'+j, X.length);
        X.push(wx); Y.push(wy); ADJ.push([]); DID.push(id); NI.push(i); NJ.push(j);
      }
  }
  const link=(a,b,w)=>{ADJ[a].push(b,w); ADJ[b].push(a,w);};
  /* рёбра вдоль проспектов: середина отрезка обязана быть в том же районе */
  for(let n=0;n<X.length;n++){
    const id=DID[n], F=FRM[id], i=NI[n], j=NJ[n];
    for(let d=0;d<2;d++){
      const i2=i+(d?0:AVX), j2=j+(d?AVY:0);
      const b=key.get(id+'|'+i2+'|'+j2);
      if(b===undefined)continue;
      fw(F,(gcx(i)+gcx(i2))/2,(gcy(j)+gcy(j2))/2);
      const v=cellAt(FP[0],FP[1]);
      if(!v||DORDER[v-1]!==id)continue;
      link(n,b,Math.hypot(X[b]-X[n],Y[b]-Y[n]));
    }
  }
  /* стыки районов: сетки под разными углами, сшиваем по близости */
  const CS=6, H=new Map();
  const hk=(x,y)=>Math.floor(x/CS)*100000+Math.floor(y/CS);
  for(let n=0;n<X.length;n++){
    const k2=hk(X[n],Y[n]), a=H.get(k2);
    if(a)a.push(n); else H.set(k2,[n]);
  }
  for(let n=0;n<X.length;n++){
    const cx=Math.floor(X[n]/CS), cy=Math.floor(Y[n]/CS);
    for(let dx=-1;dx<=1;dx++)for(let dy=-1;dy<=1;dy++){
      const arr=H.get((cx+dx)*100000+(cy+dy));
      if(!arr)continue;
      for(const m of arr){
        if(m<=n||DID[m]===DID[n])continue;
        const d=Math.hypot(X[m]-X[n],Y[m]-Y[n]);
        if(d>8)continue;
        if(!cellAt((X[n]+X[m])/2,(Y[n]+Y[m])/2))continue;
        link(n,m,d*1.15);              // через границу района ехать чуть дольше
      }
    }
  }
  /* ── настоящие трассы из OSM ─────────────────────────────────
     Шоссе и проспекты входят в граф своими вершинами. Вес ребра —
     время: длина, делённая на скорость. Съезд на квартальную сеть
     есть не везде, поэтому заезд на шоссе стоит отдельных денег. */
  const RSPD={motorway:1.75,primary:1.20};   // во сколько раз быстрее квартальной улицы
  const RGAP={motorway:18,primary:4};        // как часто попадается съезд, ед. (18 ≈ 2 км)
  const rk=new Map(), rH=new Map(), rends=[], ramps=[];
  const rnode=(x,y,tag)=>{
    const key=Math.round(x*10)+'|'+Math.round(y*10);
    let n=rk.get(key);
    if(n===undefined){
      n=X.length; rk.set(key,n);
      X.push(x); Y.push(y); ADJ.push([]); DID.push(tag); NI.push(0); NJ.push(0);
      const c=Math.floor(x)*100000+Math.floor(y), a=rH.get(c);
      if(a)a.push(n); else rH.set(c,[n]);
    }
    return n;
  };
  for(const nm in RSPD){
    const L=LAY[nm]; if(!L)continue;
    const sp=RSPD[nm], gap=RGAP[nm], tag='@'+nm[0], hw=nm==='motorway';
    for(const a of L.xy){
      if(a.length<4)continue;
      let prev=-1, px=0, py=0, acc=gap;
      for(let m=0;m<a.length;m+=2){
        const x=a[m], y=a[m+1], n=rnode(x,y,tag);
        if(prev>=0&&n!==prev){
          const d=Math.hypot(x-px,y-py);
          link(prev,n,d/sp);
          acc+=d;
        }
        if(acc>=gap){acc=0; ramps.push(n,hw?1:0);}
        prev=n; px=x; py=y;
      }
      rends.push(rnode(a[0],a[1],tag),rnode(a[a.length-2],a[a.length-1],tag));
    }
  }
  /* Развязку упрощение иногда съедает: конец одной линии повисает
     рядом с другой, не касаясь её. Такие концы сшиваем по близости. */
  for(const n of rends){
    const x=X[n], y=Y[n], a=ADJ[n];
    let best=-1, bd=0.8;
    const cx=Math.floor(x), cy=Math.floor(y);
    for(let dx=-1;dx<=1;dx++)for(let dy=-1;dy<=1;dy++){
      const arr=rH.get((cx+dx)*100000+(cy+dy));
      if(!arr)continue;
      for(const m of arr){
        if(m===n)continue;
        let has=false;
        for(let q=0;q<a.length;q+=2)if(a[q]===m){has=true;break;}
        if(has)continue;
        const d=Math.hypot(X[m]-x,Y[m]-y);
        if(d<bd){bd=d;best=m;}
      }
    }
    if(best>=0)link(n,best,bd);
  }
  /* съезды на квартальную сеть */
  for(let q=0;q<ramps.length;q+=2){
    const n=ramps[q], hw=ramps[q+1];
    const x=X[n], y=Y[n];
    let best=-1, bd=8;
    const cx=Math.floor(x/CS), cy=Math.floor(y/CS);
    for(let dx=-2;dx<=2;dx++)for(let dy=-2;dy<=2;dy++){
      const arr=H.get((cx+dx)*100000+(cy+dy));
      if(!arr)continue;
      for(const m of arr){
        const d=Math.hypot(X[m]-x,Y[m]-y);
        if(d<bd){bd=d;best=m;}
      }
    }
    if(best>=0)link(n,best,bd*1.4+(hw?0.5:0));
  }
  for(const n of rk.values()){                 // теперь и трассы видны линейке
    const c=hk(X[n],Y[n]), a=H.get(c);
    if(a)a.push(n); else H.set(c,[n]);
  }

  /* Проверяем связность и достраиваем перемычки. Мелкий район или
     северная агломерация иначе остаются островом: их узлы просто не
     попадают в радиус сшивки. Перемычка разрешена, если она идёт по
     застройке или вдоль шоссе, а не по океану. */
  const uf=new Int32Array(X.length);
  for(let n=0;n<X.length;n++)uf[n]=n;
  const find=a=>{while(uf[a]!==a){uf[a]=uf[uf[a]];a=uf[a];}return a;};
  const uni=(a,b)=>{a=find(a);b=find(b);if(a===b)return false;uf[a]=b;return true;};
  for(let n=0;n<X.length;n++){
    const a=ADJ[n];
    for(let q=0;q<a.length;q+=2)uni(n,a[q]);
  }
  const size=new Map();
  for(let n=0;n<X.length;n++){const r=find(n);size.set(r,(size.get(r)||0)+1);}
  let trunk=-1,best=0;
  for(const [r,c] of size)if(c>best){best=c;trunk=r;}
  const MAXB=36;                                   // не длиннее четырёх километров
  const cand=[];
  for(let n=0;n<X.length;n++){
    if(find(n)===trunk)continue;                   // ствол ищут к себе, не наоборот
    const cx=Math.floor(X[n]/CS), cy=Math.floor(Y[n]/CS);
    const R=Math.ceil(MAXB/CS);
    for(let dx=-R;dx<=R;dx++)for(let dy=-R;dy<=R;dy++){
      const arr=H.get((cx+dx)*100000+(cy+dy));
      if(!arr)continue;
      for(const m of arr){
        if(m===n||find(m)===find(n))continue;
        const d=Math.hypot(X[m]-X[n],Y[m]-Y[n]);
        if(d<=MAXB)cand.push([d,n,m]);
      }
    }
  }
  cand.sort((p,q)=>p[0]-q[0]);
  for(const [d,a,b] of cand){
    if(find(a)===find(b))continue;
    if(!bridgeOk(X[a],Y[a],X[b],Y[b]))continue;
    link(a,b,d*1.3); uni(a,b);                     // объезд по трассе длиннее
  }
  return {X,Y,ADJ,DID,NI,NJ,H,CS,hk};
}
/* Можно ли протянуть перемычку: она идёт по застройке или вдоль шоссе. */
function bridgeOk(x0,y0,x1,y1){
  if(!ridxDone)buildRoadIndex();
  let ok=0;
  for(let s=1;s<=6;s++){
    const t=s/7, x=x0+(x1-x0)*t, y=y0+(y1-y0)*t;
    if(cellAt(x,y)){ok++;continue;}
    const l=roadsAt(x,y);
    if(l&&onRoad(l,x,y))ok++;
  }
  return ok>=4;
}
/* Геометрия ребра. Проспект между перекрёстками гнётся ровно так же,
   как нарисован на карте, поэтому маршрут ложится на улицу, а не режет
   кварталы хордой. Стыки и перемычки остаются прямыми. */
function edgeGeom(u,v){
  const g=RG, out=[[g.X[u],g.Y[u]]];
  const di=g.NI[v]-g.NI[u], dj=g.NJ[v]-g.NJ[u];
  const avenue=g.DID[u]===g.DID[v]&&
    ((Math.abs(di)===AVX&&dj===0)||(Math.abs(dj)===AVY&&di===0));
  if(avenue){
    const F=FRM[g.DID[u]];
    const x0=gcx(g.NI[u]), y0=gcy(g.NJ[u]);
    const x1=gcx(g.NI[v]), y1=gcy(g.NJ[v]);
    for(let s=1;s<=8;s++){
      const t=s/8;
      fw(F,x0+(x1-x0)*t,y0+(y1-y0)*t);
      out.push([FP[0],FP[1]]);
    }
  }else out.push([g.X[v],g.Y[v]]);
  return out;
}
const plen=(p,i0,i1)=>{let s=0;
  for(let q=i0+1;q<=i1;q++)s+=Math.hypot(p[q][0]-p[q-1][0],p[q][1]-p[q-1][1]);
  return s;};
/* Ближайшая улица к точке: ребро графа и место разреза на нём. */
function nearestEdge(x,y){
  const g=RG; let bd=1e18, res=null;
  for(let r=0;r<9;r++){
    const cx=Math.floor(x/g.CS), cy=Math.floor(y/g.CS);
    for(let dx=-r;dx<=r;dx++)for(let dy=-r;dy<=r;dy++){
      if(r&&Math.max(Math.abs(dx),Math.abs(dy))!==r)continue;
      const arr=g.H.get((cx+dx)*100000+(cy+dy));
      if(!arr)continue;
      for(const u of arr){
        const a=g.ADJ[u];
        for(let q=0;q<a.length;q+=2){
          const v=a[q];
          if(v<u)continue;                      // ребро смотрим один раз
          const gm=edgeGeom(u,v);
          for(let s=1;s<gm.length;s++){
            const px=gm[s-1][0], py=gm[s-1][1];
            const ex=gm[s][0]-px, ey=gm[s][1]-py;
            const dd=ex*ex+ey*ey;
            let t=dd?((x-px)*ex+(y-py)*ey)/dd:0;
            t=t<0?0:t>1?1:t;
            const qx=px+ex*t, qy=py+ey*t;
            let d=(qx-x)*(qx-x)+(qy-y)*(qy-y);
            if(g.DID[u]==='@m'&&g.DID[v]==='@m')d*=9;   // на шоссе так просто не заедешь
            if(d<bd){bd=d; res={u,v,gm,seg:s,px:qx,py:qy};}
          }
        }
      }
    }
    if(res&&r>=2)break;                          // два кольца клеток покрывают ребро целиком
  }
  if(!res)return null;
  res.toU=plen(res.gm,0,res.seg-1)+Math.hypot(res.px-res.gm[res.seg-1][0],
                                              res.py-res.gm[res.seg-1][1]);
  res.toV=plen(res.gm,res.seg,res.gm.length-1)+Math.hypot(res.px-res.gm[res.seg][0],
                                                          res.py-res.gm[res.seg][1]);
  return res;
}
/* Кусок разрезанного ребра от точки разреза до узла n. */
function edgeSide(e,n){
  const out=[[e.px,e.py]];
  if(n===e.u){for(let s=e.seg-1;s>=0;s--)out.push(e.gm[s]);}
  else{for(let s=e.seg;s<e.gm.length;s++)out.push(e.gm[s]);}
  return out;
}
/* A* по графу проспектов. Концы сидят на улице, а не на перекрёстке. */
function routePath(ax,ay,bx,by){
  if(!RG)RG=buildRouteGraph();
  const g=RG;
  const ea=nearestEdge(ax,ay), eb=nearestEdge(bx,by);
  if(!ea||!eb)return null;
  const finish=pts=>{
    let len=0;
    for(let q=1;q<pts.length;q++)
      len+=Math.hypot(pts[q][0]-pts[q-1][0],pts[q][1]-pts[q-1][1]);
    return {pts,len};
  };
  if(ea.u===eb.u&&ea.v===eb.v){                  // обе точки на одной улице
    const pts=[[ax,ay],[ea.px,ea.py]];
    if(ea.seg<eb.seg)for(let s=ea.seg;s<eb.seg;s++)pts.push(ea.gm[s]);
    else for(let s=ea.seg-1;s>=eb.seg;s--)pts.push(ea.gm[s]);
    pts.push([eb.px,eb.py],[bx,by]);
    return finish(pts);
  }
  const n=g.X.length;
  const dist=new Float64Array(n).fill(Infinity), prev=new Int32Array(n).fill(-1);
  const done=new Uint8Array(n);
  const hx=eb.px, hy=eb.py;
  const heap=[], hf=[];                       // простая двоичная куча
  const push=(node,f)=>{
    heap.push(node); hf.push(f);
    let c=heap.length-1;
    while(c>0){const p=(c-1)>>1; if(hf[p]<=hf[c])break;
      [heap[p],heap[c]]=[heap[c],heap[p]]; [hf[p],hf[c]]=[hf[c],hf[p]]; c=p;}
  };
  const pop=()=>{
    const top=heap[0];
    const ln=heap.pop(), lf=hf.pop();
    if(heap.length){heap[0]=ln; hf[0]=lf; let c=0;
      for(;;){const l=c*2+1, r=l+1; let m=c;
        if(l<heap.length&&hf[l]<hf[m])m=l;
        if(r<heap.length&&hf[r]<hf[m])m=r;
        if(m===c)break;
        [heap[m],heap[c]]=[heap[c],heap[m]]; [hf[m],hf[c]]=[hf[c],hf[m]]; c=m;}}
    return top;
  };
  const H2=(u)=>Math.hypot(g.X[u]-hx,g.Y[u]-hy)/1.75;   // быстрее шоссе не бывает
  dist[ea.u]=ea.toU; push(ea.u,ea.toU+H2(ea.u));
  if(dist[ea.v]>ea.toV){dist[ea.v]=ea.toV; push(ea.v,ea.toV+H2(ea.v));}
  let guard=0;
  while(heap.length&&guard++<400000){
    const u=pop();
    if(done[u])continue;
    done[u]=1;
    if(done[eb.u]&&done[eb.v])break;
    const a=g.ADJ[u];
    for(let q=0;q<a.length;q+=2){
      const v=a[q], w=a[q+1], nd=dist[u]+w;
      if(nd<dist[v]){dist[v]=nd; prev[v]=u; push(v,nd+H2(v));}
    }
  }
  const cu=dist[eb.u]+eb.toU, cv=dist[eb.v]+eb.toV;
  if(!isFinite(cu)&&!isFinite(cv))return null;   // улицы этих точек не связаны
  const end=cu<=cv?eb.u:eb.v;
  const back=[];
  for(let v=end;v!==-1;v=prev[v])back.push(v);
  back.reverse();
  const pts=[[ax,ay]];
  for(const p of edgeSide(ea,back[0]))pts.push(p);
  for(let q=1;q<back.length;q++){
    const gm=edgeGeom(back[q-1],back[q]);
    for(let s=1;s<gm.length;s++)pts.push(gm[s]);
  }
  const tail=edgeSide(eb,end);
  for(let s=tail.length-2;s>=0;s--)pts.push(tail[s]);
  pts.push([bx,by]);
  return finish(pts);
}
/* ── линейка ──────────────────────────────────────────────────── */
const RULER={pts:[],legs:[],mode:'road',total:0,arm:false,dn:null};
const kmTxt=u=>{const km=u*KMU;
  return km<1?(km*1000).toFixed(0)+' м':km.toFixed(km<10?2:1).replace('.',',')+' км';};
function rulerAdd(wx,wy,name){
  RULER.pts.push({x:wx,y:wy,n:name||''});
  rulerCalc();
}
function rulerCalc(){
  RULER.legs.length=0; RULER.total=0;
  for(let i=1;i<RULER.pts.length;i++){
    const a=RULER.pts[i-1], b=RULER.pts[i];
    const straight=Math.hypot(b.x-a.x,b.y-a.y);
    let leg={pts:[[a.x,a.y],[b.x,b.y]],len:straight,road:false,fail:false};
    if(RULER.mode==='road'){
      const r=routePath(a.x,a.y,b.x,b.y);
      if(r&&r.len<straight*6){leg={pts:r.pts,len:r.len,road:true,fail:false};}
      else leg.fail=true;              // улицы этих точек не связаны
    }
    RULER.legs.push(leg); RULER.total+=leg.len;
  }
  rulerPanel(); apply();
}
function rulerClear(){RULER.pts.length=0; RULER.legs.length=0; RULER.total=0; rulerPanel(); apply();}
function rulerUndo(){RULER.pts.pop(); rulerCalc();}
/* Взвести или снять режим постановки точек. Снятая линейка не мешает
   карте: линии видно, но клики работают как обычно. */
function rulerArm(v){
  RULER.arm=!!v&&!!S.ruler;
  stage.classList.toggle('ruler-on',RULER.arm);
  rulerPanel();
}
function rulerPanel(){
  const el=document.getElementById('ruler');
  if(!el)return;
  el.hidden=!S.ruler;
  if(!S.ruler){RULER.arm=false; stage.classList.remove('ruler-on'); return;}
  stage.classList.toggle('ruler-on',RULER.arm);
  const legs=RULER.legs.map((l,i)=>{
    const a=RULER.pts[i], b=RULER.pts[i+1];
    const nm=(a.n||('точка '+(i+1)))+' → '+(b.n||('точка '+(i+2)));
    return `<li><span>${nm}</span><b>${l.fail?'нет пути':kmTxt(l.len)}</b></li>`;
  }).join('');
  el.innerHTML=`
    <div class="rl-top">
      <b>Линейка</b>
      <div class="rl-mode">
        <button type="button" data-m="line" aria-pressed="${RULER.mode==='line'}">Напрямую</button>
        <button type="button" data-m="road" aria-pressed="${RULER.mode==='road'}">По улицам</button>
      </div>
    </div>
    <button type="button" class="rl-arm" data-a="arm" aria-pressed="${RULER.arm}">${
      RULER.arm?'Готово — хватит точек':'Ставить точки'}</button>
    <p class="rl-hint">${RULER.arm
      ? 'Клик по карте или по объекту ставит точку. Карту можно тянуть как обычно — от перетаскивания точка не появится. Закончить: «Готово», двойной клик или Esc.'
      : 'Режим точек снят, карта работает как обычно. Измеренное никуда не делось — нажми «Ставить точки», чтобы продолжить.'}</p>
    ${RULER.pts.length<2 ? ''
      : '<ul class="rl-list">'+legs+'</ul><div class="rl-total"><span>Всего</span><b>'+kmTxt(RULER.total)+'</b></div>'}
    <div class="rl-btns">
      <button type="button" data-a="undo"${RULER.pts.length?'':' disabled'}>Убрать точку</button>
      <button type="button" data-a="clear"${RULER.pts.length?'':' disabled'}>Очистить</button>
    </div>`;
}
function drawRuler(){
  if(!S.ruler||!RULER.pts.length)return;
  const W2=(x,y)=>[x*k+tx,y*k+ty];
  ctx.save();
  ctx.lineJoin='round'; ctx.lineCap='round';
  const parts=[];
  for(const l of RULER.legs){
    if(l.road&&l.pts.length>3){
      parts.push({pts:[l.pts[0],l.pts[1]],walk:true,road:false,fail:false,len:0,mute:true});
      parts.push({pts:l.pts.slice(1,l.pts.length-1),road:true,fail:false,len:l.len});
      parts.push({pts:[l.pts[l.pts.length-2],l.pts[l.pts.length-1]],
                  walk:true,road:false,fail:false,len:0,mute:true});
    }else parts.push(l);
  }
  for(const l of parts){
    ctx.beginPath();
    l.pts.forEach((p,i)=>{const s=W2(p[0],p[1]); i?ctx.lineTo(s[0],s[1]):ctx.moveTo(s[0],s[1]);});
    if(l.road){
      ctx.strokeStyle='rgba(4,2,12,.85)'; ctx.lineWidth=7; ctx.setLineDash([]); ctx.stroke();
      ctx.strokeStyle='#22d3ee'; ctx.lineWidth=3; ctx.stroke();
    }else if(l.walk){                      // от точки до проезжей части
      ctx.strokeStyle='rgba(34,211,238,.8)'; ctx.lineWidth=1.6;
      ctx.setLineDash([5,5]); ctx.stroke(); ctx.setLineDash([]);
    }else{
      ctx.strokeStyle='rgba(4,2,12,.8)'; ctx.lineWidth=6; ctx.setLineDash([]); ctx.stroke();
      ctx.strokeStyle=l.fail?'#ff2d6f':'#ffb020'; ctx.lineWidth=2.2;
      ctx.setLineDash([9,7]); ctx.stroke(); ctx.setLineDash([]);
    }
    if(l.mute)continue;
    const m=l.pts[Math.floor(l.pts.length/2)];
    const s=W2(m[0],m[1]);
    const txt=l.fail?'нет пути по улицам':kmTxt(l.len);
    ctx.font='600 12px ui-monospace,Consolas,monospace';
    const w=ctx.measureText(txt).width+12;
    ctx.fillStyle='rgba(6,4,16,.9)'; ctx.fillRect(s[0]-w/2,s[1]-24,w,18);
    ctx.strokeStyle='rgba(34,211,238,.5)'; ctx.lineWidth=1;
    ctx.strokeRect(s[0]-w/2,s[1]-24,w,18);
    ctx.fillStyle=l.fail?'#ff8aae':'#dff8ff'; ctx.textAlign='center'; ctx.textBaseline='middle';
    ctx.fillText(txt,s[0],s[1]-15);
  }
  RULER.pts.forEach((p,i)=>{
    const s=W2(p.x,p.y);
    ctx.beginPath(); ctx.arc(s[0],s[1],6,0,6.284);
    ctx.fillStyle='#06040f'; ctx.fill();
    ctx.strokeStyle='#22d3ee'; ctx.lineWidth=2; ctx.stroke();
    ctx.fillStyle='#22d3ee'; ctx.font='600 10px ui-monospace,Consolas,monospace';
    ctx.textAlign='center'; ctx.textBaseline='middle';
    ctx.fillText(String(i+1),s[0],s[1]+0.5);
  });
  ctx.restore();
}

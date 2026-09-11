const ANG=0.505, CA=Math.cos(ANG), SA=Math.sin(ANG);
const ART=12;                 // шаг суперквартала ≈ 1,33 км — на нём меняется характер
const BLX=2.35, BLY=1.12;     // шаг улиц вдоль и поперёк: 260 м и 125 м.
                              // Кварталы вытянутые — как в любом настоящем городе
const SWL=0.09, SWA=0.26;     // ширина улицы и проспекта (1 ед ≈ 111 м)
const AVX=4, AVY=8;           // каждая четвёртая и каждая восьмая — проспект

/* Детерминированный шум: одна и та же клетка всегда даёт один и тот же
   квартал, поэтому карта не «дышит» при панораме. */
function mk(bx,by){
  const s=(Math.imul(bx,73856093)^Math.imul(by,19349663))>>>0;
  return i=>{
    let h=(s^Math.imul(i|0,83492791))>>>0;
    h=Math.imul(h^(h>>>15),2246822507);
    h=Math.imul(h^(h>>>13),3266489909);
    return ((h^(h>>>16))>>>0)/4294967296;
  };
}
function h1(i){
  let h=Math.imul((i|0)^0x9e3779b9,2246822507)>>>0;
  h=Math.imul(h^(h>>>13),3266489909);
  return ((h^(h>>>16))>>>0)/4294967296;
}
const shade=(c,f)=>'#'+[1,3,5].map(i=>
  Math.round(Math.min(255,parseInt(c.slice(i,i+2),16)*f)).toString(16).padStart(2,'0')).join('');
function pick(rec,h){let a=0;for(let i=0;i<rec.length;i++){a+=rec[i][1];if(h<a)return rec[i][0];}return rec[0][0];}

/* Улица номер i лежит в одном и том же месте для всего района — кто бы её
   ни рисовал. Поэтому сетка не рвётся на границах суперкварталов. */
function gcx(i){ return i*BLX+(h1(i)-0.5)*BLX*0.30; }
function gcy(j){ return j*BLY+(h1(j+9871)-0.5)*BLY*0.30; }

/* Кадр района: свой угол сетки и своя кривизна улиц.
   В настоящем Лос-Анджелесе сетки соседних районов расходятся на десятки
   градусов, а в холмах улицы гнутся — именно это видно со спутника. */
const FRM={};
(function(){
  const core={downtown:0.66,wilshire:0.505,century:0.505,hollywood:0.19,westla:0.50,
    beverly:0.42,westwood:0.50,santamonica:0.28,venice:0.32,eastla:0.62,sela:0.60,
    orange:0.61,sfv:0.02,nwla:0.05,pasadena:0.58,griffith:0.16,wilmington:0.02,
    swla:0.58,marina:0.30,sandiego:0.44,oceanside:0.36,inland:0.03,riverside:0.05};
  const curvy=new Set(['griffith','belair','brentwood','nwla','simi','malibu','pasadena',
    'chula','santabarbara','santaynez','riverside','nela','sandiego','vista','sanbern',
    'ventura','oceanside','marina','dump']);
  DORDER.forEach((id,n)=>{
    const a=core[id]!==undefined?core[id]:0.505+(h1(n*7919+13)-0.5)*0.95;
    const cv=curvy.has(id);
    FRM[id]={ang:a,ca:Math.cos(a),sa:Math.sin(a),
      ax:cv?0.34+h1(n*13+1)*0.40:0, wx:6.2832/(24+h1(n*13+2)*36), px:h1(n*13+3)*6.2832,
      ay:cv?0.28+h1(n*13+4)*0.34:0, wy:6.2832/(28+h1(n*13+5)*40), py:h1(n*13+6)*6.2832};
  });
})();
const FRMDEF={ang:ANG,ca:CA,sa:SA,ax:0,wx:1,px:0,ay:0,wy:1,py:0};
/* Кривизна: улица уходит вбок тем сильнее, чем дальше по ней идёшь. */
const FP=[0,0];
function fw(F,x,y){
  const px=F.ax?x+F.ax*Math.sin(y*F.wx+F.px):x;
  const py=F.ay?y+F.ay*Math.sin(x*F.wy+F.py):y;
  FP[0]=px*F.ca-py*F.sa; FP[1]=px*F.sa+py*F.ca;
}
function quad(p,cx,cy,w,h,a){
  if(!a){p.rect(cx-w/2,cy-h/2,w,h);return;}
  const c=Math.cos(a),s=Math.sin(a),hw=w/2,hh=h/2;
  const ax=c*hw,ay=s*hw,bx=-s*hh,by=c*hh;
  p.moveTo(cx-ax-bx,cy-ay-by); p.lineTo(cx+ax-bx,cy+ay-by);
  p.lineTo(cx+ax+bx,cy+ay+by); p.lineTo(cx-ax+bx,cy-ay+by); p.closePath();
}
function blockPath(p,F,x0,y0,x1,y1){
  fw(F,x0,y0); p.moveTo(FP[0],FP[1]);
  fw(F,x1,y0); p.lineTo(FP[0],FP[1]);
  fw(F,x1,y1); p.lineTo(FP[0],FP[1]);
  fw(F,x0,y1); p.lineTo(FP[0],FP[1]);
  p.closePath();
}

/* Характер городской ткани.
   mode — как застраивается квартал, dep — глубина застройки от улицы,
   lot — длина участка вдоль улицы, gap — разрыв между домами,
   skip — доля пустых участков, roof — доля высотных, gb — тон земли. */
const CH={
 mega:   {gb:2, mode:'slab',  dep:3.0,  lot:[2.6,5.0], gap:.22, skip:.06, roof:.86},
 tower:  {gb:2, mode:'slab',  dep:1.6,  lot:[0.6,1.4], gap:.14, skip:.16, roof:.58},
 mid:    {gb:1, mode:'perim', dep:.42,  lot:[.20,.52], gap:.030,skip:.10, roof:.17},
 dense:  {gb:1, mode:'perim', dep:.30,  lot:[.13,.34], gap:.022,skip:.10, roof:.07},
 shanty: {gb:0, mode:'fill',  dep:.15,  lot:[.07,.17], gap:.014,skip:.15, roof:.01, jag:.22},
 ind:    {gb:0, mode:'shed',  dep:1.3,  lot:[1.0,3.0], gap:.14, skip:.18, roof:.13},
 hangar: {gb:2, mode:'shed',  dep:2.0,  lot:[1.8,4.2], gap:.20, skip:.30, roof:.07},
 estate: {gb:0, mode:'villa', dep:.26,  lot:[.20,.34], gap:.24, skip:.40, roof:.02},
 open:   {gb:0, mode:'villa', dep:.24,  lot:[.18,.30], gap:.40, skip:.62, roof:.02},
 pontoon:{gb:1, mode:'strip', dep:.34,  lot:[.5,1.4],  gap:.10, skip:.20, roof:.12},
 agro:   {gb:0, mode:'strip', dep:.22,  lot:[1.6,3.4], gap:.09, skip:.10, roof:.01},
 ruin:   {gb:0, mode:'perim', dep:.28,  lot:[.12,.32], gap:.05, skip:.52, roof:.01, jag:.16},
 garbage:{gb:0, mode:'dump',  dep:0,    lot:[1,1],     gap:0,   skip:1,   roof:0},
 park:   {gb:0, mode:'park',  dep:0,    lot:[1,1],     gap:0,   skip:1,   roof:0}
};
const CHDEF=CH.dense;

/* ── магистрали OSM: под ними не должно быть домов ─────────────── */
const RC=4, RIDX=new Map();
let ridxDone=false;
function buildRoadIndex(){
  const W={motorway:0.50,primary:0.30,secondary:0.19};
  for(const nm in W){
    const L=LAY[nm]; if(!L)continue;
    const w=W[nm];
    for(const a of L.xy){
      for(let i=0;i+3<a.length;i+=2){
        const rec=[a[i],a[i+1],a[i+2],a[i+3],w];
        const p=w+0.4;
        const cx0=Math.floor((Math.min(rec[0],rec[2])-p)/RC), cx1=Math.floor((Math.max(rec[0],rec[2])+p)/RC);
        const cy0=Math.floor((Math.min(rec[1],rec[3])-p)/RC), cy1=Math.floor((Math.max(rec[1],rec[3])+p)/RC);
        if((cx1-cx0+1)*(cy1-cy0+1)>40)continue;
        for(let cx=cx0;cx<=cx1;cx++)for(let cy=cy0;cy<=cy1;cy++){
          const key=cx*100000+cy, arr=RIDX.get(key);
          if(arr)arr.push(rec); else RIDX.set(key,[rec]);
        }
      }
    }
  }
  ridxDone=true;
}
const roadsAt=(x,y)=>RIDX.get(Math.floor(x/RC)*100000+Math.floor(y/RC));
function onRoad(list,x,y){
  if(!list)return false;
  for(let i=0;i<list.length;i++){
    const s=list[i], dx=s[2]-s[0], dy=s[3]-s[1], L=dx*dx+dy*dy;
    let t=L?((x-s[0])*dx+(y-s[1])*dy)/L:0;
    t=t<0?0:t>1?1:t;
    const px=s[0]+dx*t-x, py=s[1]+dy*t-y;
    if(px*px+py*py<s[4]*s[4])return true;
  }
  return false;
}

/* ── нарезка квартала ─────────────────────────────────────────── */
function lots(len,lo,hi,gap,H,s,out){
  out.length=0;
  let p=0,i=0;
  while(p<len-1e-6&&i<90){
    let w=lo+H(s+i)*(hi-lo);
    if(len-p-w<lo*0.8)w=len-p;
    const bl=w-gap;
    if(bl>0.025)out.push(p+w/2,bl);
    p+=w; i++;
  }
}

const LT=[];
let LMIN=0, DMIN=0;   // нижний предел участка и глубины, задаётся зумом
/* Ряд домов вдоль улицы: по красной линии, вплотную друг к другу. */
function row(x,y,w,h,horiz,c,H,s,em){
  const len=horiz?w:h, dep=horiz?h:w;
  if(len<c.lot[0]*0.6||dep<0.03)return;
  lots(len,Math.max(c.lot[0],LMIN),Math.max(c.lot[1],LMIN*1.7),c.gap,H,s,LT);
  for(let i=0;i<LT.length;i+=2){
    if(H(s+511+i)<c.skip)continue;
    const o=LT[i], ln=LT[i+1];
    let d=dep*(0.70+H(s+733+i)*0.30);
    if(d<DMIN)d=Math.min(dep,DMIN);
    const tall=H(s+907+i)<c.roof;
    const jag=c.jag?(H(s+1097+i)-0.5)*c.jag:0;
    if(horiz) em(x+o, y+d/2, ln, d, tall, jag);
    else      em(x+d/2, y+o, d, ln, tall, jag);
  }
}
/* Периметральный квартал: застройка по всем сторонам, двор внутри. */
function perim(x,y,w,h,c,H,s,em){
  const d=Math.min(c.dep*(0.8+H(s+3)*0.45), Math.min(w,h)*0.5);
  if(Math.min(w,h)<d*2.5||H(s+5)<0.16){ fillBlk(x,y,w,h,c,H,s,em,d); return; }
  row(x,y,w,d,1,c,H,s+17,em);
  row(x,y+h-d,w,d,1,c,H,s+37,em);
  row(x,y+d,d,h-2*d,0,c,H,s+57,em);
  row(x+w-d,y+d,d,h-2*d,0,c,H,s+77,em);
}
/* Сплошная застройка рядами с проулками между ними. */
function fillBlk(x,y,w,h,c,H,s,em,d){
  const dd=Math.max(d||c.dep,DMIN);
  const n=Math.max(1,Math.round(h/(dd*1.75)));
  const rh=h/n;
  for(let j=0;j<n;j++) row(x,y+j*rh,w,rh*0.84,1,c,H,s+101*j+13,em);
}
/* Крупные объёмы: башни и плиты. Участок делится на неравные части,
   часть остаётся площадью — поэтому это не одна коробка на квартал. */
const SLC=[];
function slab(x,y,w,h,c,H,s,em){
  SLC.length=0; SLC.push(x,y,w,h);
  const lim=Math.max(c.lot[1],LMIN*2)*1.05;
  for(let pass=0;pass<2;pass++){
    const n=SLC.length;
    for(let q=0;q<n;q+=4){
      const cx=SLC[q],cy=SLC[q+1],cw=SLC[q+2],ch=SLC[q+3];
      if(Math.max(cw,ch)<lim||H(s+pass*29+q*7)<0.22)continue;
      const f=0.34+H(s+pass*31+q*11)*0.32;
      if(cw>=ch){SLC[q+2]=cw*f; SLC.push(cx+cw*f,cy,cw*(1-f),ch);}
      else{SLC[q+3]=ch*f; SLC.push(cx,cy+ch*f,cw,ch*(1-f));}
    }
  }
  for(let q=0;q<SLC.length;q+=4){
    if(H(s+701+q)<c.skip)continue;
    const ins=c.gap*(0.4+H(s+811+q)*1.4);
    const bw=SLC[q+2]-ins*2, bh=SLC[q+3]-ins*2;
    if(bw<0.1||bh<0.1)continue;
    em(SLC[q]+SLC[q+2]/2,SLC[q+1]+SLC[q+3]/2,bw,bh,H(s+907+q)<c.roof,0);
  }
}
/* Цеха и ангары: длинные корпуса поперёк участка, между ними дворы. */
function shed(x,y,w,h,c,H,s,em){
  const alongW=w>=h;
  const len=alongW?w:h, dep=alongW?h:w;
  const n=Math.max(1,Math.round(dep/(Math.max(c.dep,DMIN)*1.6)));
  const t=dep/n;
  for(let j=0;j<n;j++){
    const ll=c.lot[0]+H(s+j*29+1)*(c.lot[1]-c.lot[0]);
    const cnt=Math.max(1,Math.round(len/ll));
    const seg=len/cnt;
    for(let i=0;i<cnt;i++){
      if(H(s+j*29+i*7+3)<c.skip)continue;
      const bl=Math.max(0.1,seg-c.gap), bd=t*(0.58+H(s+j*29+i*7+5)*0.26);
      const tall=H(s+j*29+i*7+9)<c.roof;
      if(alongW) em(x+seg*(i+0.5),y+t*(j+0.5),bl,bd,tall,0);
      else       em(x+t*(j+0.5),y+seg*(i+0.5),bd,bl,tall,0);
    }
  }
}
/* Особняки: редкие дома на больших участках. */
function villa(x,y,w,h,c,H,s,em){
  const step=Math.max(c.lot[1],LMIN*1.4)+c.gap;
  const nx=Math.max(1,Math.round(w/step)), ny=Math.max(1,Math.round(h/step));
  const cw2=w/nx, ch2=h/ny;
  for(let j=0;j<ny;j++)for(let i=0;i<nx;i++){
    const q=s+j*131+i*17;
    if(H(q)<c.skip)continue;
    const bw=Math.min(cw2*0.72,Math.max(c.lot[0],LMIN)+H(q+1)*(c.lot[1]-c.lot[0]));
    const bh=Math.min(ch2*0.72,bw*(0.62+H(q+2)*0.66));
    em(x+cw2*(i+0.5)+(H(q+3)-0.5)*cw2*0.22,
       y+ch2*(j+0.5)+(H(q+4)-0.5)*ch2*0.22, bw,bh,H(q+5)<c.roof,0);
  }
}
/* Ленты: понтонные плиты и гидропонные поля. */
function stripBlk(x,y,w,h,c,H,s,em){
  const alongW=w>=h;
  const across=alongW?h:w;
  const n=Math.max(1,Math.round(across/(Math.max(c.dep,DMIN)*1.7)));
  const st=across/n;
  for(let j=0;j<n;j++){
    if(H(s+j*23)<c.skip)continue;
    const bd=st*(0.60+H(s+j*23+2)*0.24);
    const tall=H(s+j*23+4)<c.roof;
    if(alongW) em(x+w/2,y+st*(j+0.5),w*0.97,bd,tall,0);
    else       em(x+st*(j+0.5),y+h/2,bd,h*0.97,tall,0);
  }
}

function latticeBox(){
  const c=[[vx0,vy0],[vx1,vy0],[vx0,vy1],[vx1,vy1]].map(([x,y])=>[x*CA+y*SA,-x*SA+y*CA]);
  return [Math.min(...c.map(p=>p[0])),Math.min(...c.map(p=>p[1])),
          Math.max(...c.map(p=>p[0])),Math.max(...c.map(p=>p[1]))];
}

/* Улицы рисуются целиком: одна линия от края застройки района до другого
   края, а не по кусочку на квартал. Одиночный провал в растре (278 м на
   клетку) улицу не рвёт, а конец линии уточняется делением пополам — чтобы
   улица упиралась ровно в берег, реку или границу района, а не обрывалась
   за квартал до неё. */
const SPX=[], SPY=[], SPT=[], SOK=[];
function lineRun(p,F,fixed,vert,a0,a1,st,id,minLen){
  SPX.length=0; SPY.length=0; SPT.length=0; SOK.length=0;
  const at=t=>{ if(vert)fw(F,fixed,t); else fw(F,t,fixed); };
  const good=t=>{ at(t); const v=cellAt(FP[0],FP[1]); return !!v&&DORDER[v-1]===id; };
  for(let t=a0;t<=a1;t+=st){
    at(t);
    SPX.push(FP[0]); SPY.push(FP[1]); SPT.push(t);
    const v=cellAt(FP[0],FP[1]);
    SOK.push(v&&DORDER[v-1]===id?1:0);
  }
  const n=SOK.length;
  for(let i=1;i<n-1;i++){                       // перешагиваем провалы в один-два шага
    if(SOK[i]||!SOK[i-1])continue;
    for(let g=1;g<=2&&i+g<n;g++)
      if(SOK[i+g]){ for(let q=0;q<g;q++)SOK[i+q]=1; break; }
  }
  let i=0;
  while(i<n){
    if(!SOK[i]){i++;continue;}
    let j=i; while(j+1<n&&SOK[j+1])j++;
    // уточняем оба конца: где город кончается на самом деле
    let t0=SPT[i], t1=SPT[j];
    if(i>0){ let a=SPT[i], b=SPT[i-1];
      for(let it=0;it<3;it++){const m=(a+b)/2; if(good(m))a=m; else b=m;} t0=a; }
    if(j<n-1){ let a=SPT[j], b=SPT[j+1];
      for(let it=0;it<3;it++){const m=(a+b)/2; if(good(m))a=m; else b=m;} t1=a; }
    if(t1-t0>=minLen){
      at(t0); p.moveTo(FP[0],FP[1]);
      for(let q=i;q<=j;q++)p.lineTo(SPX[q],SPY[q]);
      at(t1); p.lineTo(FP[0],FP[1]);
    }
    i=j+1;
  }
}
function streetPass(ids,str,avn,mz){
  const half=[[vx0,vy0],[vx1,vy0],[vx0,vy1],[vx1,vy1]];
  for(const id of ids){
    const F=FRM[id]; if(!F)continue;
    let fx0=1e9,fy0=1e9,fx1=-1e9,fy1=-1e9;
    for(const [x,y] of half){
      const u=x*F.ca+y*F.sa, v=-x*F.sa+y*F.ca;
      if(u<fx0)fx0=u; if(u>fx1)fx1=u;
      if(v<fy0)fy0=v; if(v>fy1)fy1=v;
    }
    const pad=Math.max(F.ax,F.ay)+BLX;
    fx0-=pad; fx1+=pad; fy0-=pad; fy1+=pad;
    const sx=BLX*mz, sy=BLY*mz;
    const stX=(F.ax||F.ay)?sy*0.5:sy, stY=(F.ax||F.ay)?sx*0.5:sx;
    const minL=Math.max(1.6,sy*1.2);
    let i0=Math.floor(fx0/BLX); i0-=((i0%mz)+mz)%mz;
    let j0=Math.floor(fy0/BLY); j0-=((j0%mz)+mz)%mz;
    for(let i=i0;gcx(i)<=fx1;i+=mz)
      lineRun((i%(AVX*mz)===0)?avn:str,F,gcx(i),1,fy0,fy1,stX,id,minL);
    for(let j=j0;gcy(j)<=fy1;j+=mz)
      lineRun((j%(AVY*mz)===0)?avn:str,F,gcy(j),0,fx0,fx1,stY,id,minL);
  }
}

let OSW=null;
function drawCity(){
  const sp=ART*k;                             // суперквартал на экране, px
  if(sp<22)return;
  const detail = sp>=104 && !dragging;        // отдельные здания
  if(detail&&!ridxDone)buildRoadIndex();
  LMIN=2.8/k; DMIN=2.4/k;
  const mz=Math.max(1,Math.round(30/(BLX*k)));  // квартал не мельче 30 px
  const [lx0,ly0,lx1,ly1]=latticeBox();
  const ground={}, walls={}, dark={}, light={}, roofs={};
  const field=new Path2D(), mound=new Path2D(), park=new Path2D();
  const str=new Path2D(), avn=new Path2D();
  const seen=new Set();
  let budget=detail?58000:36000;
  if(!OSW)OSW=P(OCEANSTATION.at[0],OCEANSTATION.at[1]);
  const OSR2=Math.pow(OCEANSTATION.r*1.2,2);

  for(let SY=Math.floor(ly0/ART);SY*ART<ly1&&budget>0;SY++){
    for(let SX=Math.floor(lx0/ART);SX*ART<lx1&&budget>0;SX++){
      const X=SX*ART, Y=SY*ART;
      const ccx=X+ART/2, ccy=Y+ART/2;
      const wcx=ccx*CA-ccy*SA, wcy=ccx*SA+ccy*CA;
      let sv=cellAt(wcx,wcy);
      if(!sv)for(let q=0;q<4&&!sv;q++){          // растр дырявый — пробуем углы
        const ax=ccx+(q&1?0.3:-0.3)*ART, ay=ccy+(q&2?0.3:-0.3)*ART;
        sv=cellAt(ax*CA-ay*SA,ax*SA+ay*CA);
      }
      if(!sv)continue;
      const did0=DORDER[sv-1];
      seen.add(did0);
      const H=mk(SX,SY);
      const chr=pick(REC[did0]||RECDEF,H(0));
      const c=CH[chr]||CHDEF;
      const F=FRM[did0]||FRMDEF;

      if(chr==='park'){                            // зелень с рваным краем
        const gk=did0+'|0';
        let pg=ground[gk]; if(!pg)pg=ground[gk]=new Path2D();
        quad(pg,wcx,wcy,ART,ART,ANG);
        for(let a=0;a<10;a++){
          const th=a/10*6.28319, q=ART*(0.40+H(70+a)*0.10);
          const fx=ccx+Math.cos(th)*q*(1+H(80+a)*0.2);
          const fy=ccy+Math.sin(th)*q*(1+H(90+a)*0.2);
          const px=fx*CA-fy*SA, py=fx*SA+fy*CA;
          a?park.lineTo(px,py):park.moveTo(px,py);
        }
        park.closePath(); budget-=2; continue;
      }
      if(chr==='garbage'){
        quad(field,wcx,wcy,ART,ART,ANG);
        const n=2+Math.floor(H(3)*4);
        for(let i=0;i<n;i++){                      // отвалы мусора
          const mx=X+H(10+i*3)*ART, my=Y+H(11+i*3)*ART, rr=ART*(0.10+H(12+i*3)*0.16);
          for(let a=0;a<=8;a++){
            const th=a/9*6.28319, q=rr*(0.5+H(60+i*11+a)*0.8);
            const fx=mx+Math.cos(th)*q, fy=my+Math.sin(th)*q;
            const px=fx*CA-fy*SA, py=fx*SA+fy*CA;
            a?mound.lineTo(px,py):mound.moveTo(px,py);
          }
          mound.closePath();
        }
        budget-=6;
        if(H(2)>0.86){                             // редкое поселение мусорщиков
          const gk=did0+'|0';
          let pg=ground[gk]; if(!pg)pg=ground[gk]=new Path2D();
          const px=X+ART*0.18+H(4)*ART*0.5, py=Y+ART*0.18+H(5)*ART*0.5;
          const sw=ART*0.24, sh=ART*0.2;
          const gx=px+sw/2, gy=py+sh/2;
          quad(pg,gx*CA-gy*SA,gx*SA+gy*CA,sw,sh,ANG);
          if(detail){
            let pw=walls[did0]; if(!pw)pw=walls[did0]=new Path2D();
            fillBlk(px,py,sw,sh,CH.shanty,H,900,(cx,cy,w,h,t,j)=>{
              quad(pw,cx*CA-cy*SA,cx*SA+cy*CA,w,h,ANG+j); budget--;
            },CH.shanty.dep);
          }
        }
        continue;
      }

      /* кварталы в кадре района; сетка общая для всего района */
      let fx0=1e9,fy0=1e9,fx1=-1e9,fy1=-1e9;
      for(let q=0;q<4;q++){
        const ax=X+(q&1?ART:0), ay=Y+(q&2?ART:0);
        const px=ax*CA-ay*SA, py=ax*SA+ay*CA;
        const u=px*F.ca+py*F.sa, v2=-px*F.sa+py*F.ca;
        if(u<fx0)fx0=u; if(u>fx1)fx1=u;
        if(v2<fy0)fy0=v2; if(v2>fy1)fy1=v2;
      }
      const pad=Math.max(F.ax,F.ay);
      let i0=Math.floor((fx0-pad)/BLX)-1; const i1=Math.ceil((fx1+pad)/BLX)+1;
      let j0=Math.floor((fy0-pad)/BLY)-1; const j1=Math.ceil((fy1+pad)/BLY)+1;
      i0-=((i0%mz)+mz)%mz; j0-=((j0%mz)+mz)%mz;

      for(let j=j0;j<=j1&&budget>0;j+=mz)for(let i=i0;i<=i1&&budget>0;i+=mz){
        const x0=gcx(i), x1=gcx(i+mz), y0=gcy(j), y1=gcy(j+mz);
        const fcx=(x0+x1)/2, fcy=(y0+y1)/2;
        fw(F,fcx,fcy);
        const bwx=FP[0], bwy=FP[1];                  // центр квартала в мире
        // квартал рисует тот суперквартал, в котором лежит его центр — иначе двоился бы
        if(Math.floor((bwx*CA+bwy*SA)/ART)!==SX||Math.floor((-bwx*SA+bwy*CA)/ART)!==SY)continue;
        const v=cellAt(bwx,bwy); if(!v)continue;
        // чужой район рисует себя сам, в своём кадре — иначе кварталы наложатся
        if(DORDER[v-1]!==did0)continue;
        const ddx=bwx-OSW[0], ddy=bwy-OSW[1];
        if(ddx*ddx+ddy*ddy<OSR2)continue;            // площадка космодрома
        const bw=x1-x0-SWL, bh=y1-y0-SWL;
        if(bw<0.06||bh<0.06)continue;
        const gk=did0+'|'+c.gb;
        let pg=ground[gk]; if(!pg)pg=ground[gk]=new Path2D();
        blockPath(pg,F,x0+SWL/2,y0+SWL/2,x1-SWL/2,y1-SWL/2);
        budget--;
        if(!detail)continue;
        if(lmNear(bwx,bwy,1.4))continue;             // тут стоит здание из лора
        const rl=roadsAt(bwx,bwy);
        let pw=walls[did0]; if(!pw)pw=walls[did0]=new Path2D();
        let pd=dark[did0];  if(!pd)pd=dark[did0]=new Path2D();
        let pl=light[did0]; if(!pl)pl=light[did0]=new Path2D();
        let ph=roofs[did0]; if(!ph)ph=roofs[did0]=new Path2D();
        const s0=(j*67+i*13)|0;
        const em=(cx,cy,w,h,tall,jag)=>{
          if(budget<=0||w<0.03||h<0.03)return;
          fw(F,cx,cy);
          const ex=FP[0], ey=FP[1];
          if(rl&&onRoad(rl,ex,ey))return;            // здесь проходит магистраль
          const tn=H(cx*31+cy*17+7);
          quad(tn<0.28?pd:tn>0.88?pl:pw,ex,ey,w,h,F.ang+jag);
          budget--;
          if(tall){
            quad(ph,ex,ey,w*0.46,h*0.46,F.ang+jag);
            if(H(cx*53+cy*29)<0.4)quad(ph,ex,ey,w*0.22,h*0.22,F.ang+jag);
          }
        };
        const bx=x0+SWL/2, by=y0+SWL/2;
        const bch=H(s0*7+5);                         // не все кварталы одинаковы
        if(bch<0.06)continue;                        // пустырь, парковка, стройка
        if(bch<0.12&&c.mode!=='villa'&&c.mode!=='slab'){
          const ins=Math.max(0.03,Math.min(bw,bh)*0.09);   // один объём во весь квартал
          em(bx+bw/2,by+bh/2,bw-ins*2,bh-ins*2,H(s0+9)<0.34,0);
          continue;
        }
        const md=c.mode;
        if(md==='slab')       slab(bx,by,bw,bh,c,H,s0,em);
        else if(md==='shed')  shed(bx,by,bw,bh,c,H,s0,em);
        else if(md==='villa') villa(bx,by,bw,bh,c,H,s0,em);
        else if(md==='strip') stripBlk(bx,by,bw,bh,c,H,s0,em);
        else if(md==='fill')  fillBlk(bx,by,bw,bh,c,H,s0,em,c.dep);
        else                  perim(bx,by,bw,bh,c,H,s0,em);
      }
    }
  }
  if(S.streets)streetPass(seen,str,avn,mz);

  ctx.save();
  ctx.translate(tx,ty); ctx.scale(k,k);
  ctx.fillStyle='#141007'; ctx.fill(field);
  ctx.fillStyle='#3a3120'; ctx.fill(mound);
  const GB=[0.36,0.46,0.58];
  for(const gk in ground){
    const p=gk.split('|');
    ctx.fillStyle=shade((URB[p[0]]||URBDEF)[0],GB[+p[1]]);
    ctx.fill(ground[gk]);
  }
  ctx.fillStyle='#0f1a12'; ctx.fill(park);
  if(S.streets){
    ctx.lineCap='round'; ctx.lineJoin='round';
    ctx.strokeStyle='rgba(120,94,170,.34)'; ctx.lineWidth=SWL; ctx.stroke(str);
    ctx.strokeStyle='rgba(178,126,236,.40)'; ctx.lineWidth=SWA; ctx.stroke(avn);
  }
  for(const id in walls){ctx.fillStyle=(URB[id]||URBDEF)[0];ctx.fill(walls[id]);}
  for(const id in dark){ctx.fillStyle=shade((URB[id]||URBDEF)[0],0.74);ctx.fill(dark[id]);}
  for(const id in light){ctx.fillStyle=shade((URB[id]||URBDEF)[0],1.32);ctx.fill(light[id]);}
  ctx.globalAlpha=.40;
  for(const id in roofs){ctx.fillStyle=(URB[id]||URBDEF)[1];ctx.fill(roofs[id]);}
  ctx.globalAlpha=1;
  ctx.restore();
}

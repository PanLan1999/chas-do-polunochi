/* ═══ здания из лора ═══════════════════════════════════════════
   Каждая корпорация, база и точка интереса — не булавка, а след здания
   на земле: башня с площадью, кампус, цеха, база за периметром.
   Здание разворачивается по уличной сетке своего района. */
const LMK={
 hq:    {w:3.4,h:2.8,t:'tower',   c:'#22d3ee'},
 plant: {w:5.2,h:3.4,t:'shed',    c:'#22d3ee'},
 lab:   {w:2.6,h:2.2,t:'campus',  c:'#22d3ee'},
 edu:   {w:4.0,h:3.2,t:'campus',  c:'#22d3ee'},
 pmc:   {w:3.4,h:2.6,t:'compound',c:'#ff7a7a'},
 police:{w:2.0,h:1.7,t:'compound',c:'#60a5fa'},
 clinic:{w:1.7,h:1.4,t:'campus',  c:'#ffb020'},
 venue: {w:0.8,h:0.6,t:'single',  c:'#f0abfc'},
 landmark:{w:1.6,h:1.3,t:'single',c:'#ffb020'},
 port:  {w:7.0,h:3.0,t:'quay',    c:'#ffb020'}
};
function strHash(s){
  let h=2166136261>>>0;
  for(let i=0;i<s.length;i++){h^=s.charCodeAt(i);h=Math.imul(h,16777619);}
  return h>>>0;
}
/* Корпуса: p — площадь или двор, b — корпус, r — высотное ядро. */
function lmParts(t,W,Hh,r){
  const P=[];
  const add=(k,x,y,w,h)=>{if(w>0.04&&h>0.04)P.push([k,x,y,w,h]);};
  if(t==='tower'){
    add('p',0,0,W,Hh);
    const tw=W*(0.34+r(1)*0.16), th=Hh*(0.36+r(2)*0.18);
    const ox=(r(3)-0.5)*W*0.22, oy=(r(4)-0.5)*Hh*0.2;
    add('b',ox,oy,tw,th); add('r',ox,oy,tw*0.5,th*0.5);
    add('b',-W*0.30,Hh*(0.22+r(5)*0.1),W*0.30,Hh*0.28);
    add('b',W*(0.26+r(6)*0.08),-Hh*0.24,W*0.26,Hh*0.36);
    if(r(7)>0.45)add('b',-W*0.28,-Hh*0.28,W*0.22,Hh*0.22);
  }else if(t==='campus'){
    add('p',0,0,W,Hh);
    const nx=2+Math.floor(r(1)*2), ny=2;
    for(let j=0;j<ny;j++)for(let i=0;i<nx;i++){
      const q=10+j*7+i*3;
      if(r(q)<0.18)continue;
      const cw=W/nx, ch=Hh/ny;
      add('b',-W/2+cw*(i+0.5),-Hh/2+ch*(j+0.5),cw*(0.62+r(q+1)*0.2),ch*(0.55+r(q+2)*0.22));
      if(r(q+3)>0.7)add('r',-W/2+cw*(i+0.5),-Hh/2+ch*(j+0.5),cw*0.28,ch*0.26);
    }
  }else if(t==='compound'){
    add('p',0,0,W,Hh);
    add('b',-W*0.22,-Hh*0.20,W*0.42,Hh*0.40);
    add('b',W*0.24,-Hh*0.24,W*0.34,Hh*0.28);
    add('b',W*0.10,Hh*0.28,W*0.56,Hh*0.22);
    if(r(2)>0.4)add('b',-W*0.32,Hh*0.30,W*0.22,Hh*0.20);
  }else if(t==='shed'){
    add('p',0,0,W,Hh);
    const n=3+Math.floor(r(1)*2);
    for(let j=0;j<n;j++){
      if(r(20+j)<0.12)continue;
      const t2=Hh/n;
      add('b',(r(30+j)-0.5)*W*0.10,-Hh/2+t2*(j+0.5),W*(0.72+r(40+j)*0.2),t2*0.62);
    }
  }else if(t==='quay'){
    add('p',0,0,W,Hh);
    for(let j=0;j<3;j++)
      add('b',(r(50+j)-0.5)*W*0.1,-Hh/2+Hh/3*(j+0.5),W*(0.8+r(60+j)*0.16),Hh/3*0.34);
    add('b',-W*0.36,0,W*0.16,Hh*0.5);
  }else{
    add('b',0,0,W,Hh);
    if(r(1)>0.5)add('b',W*0.62,Hh*0.16,W*0.4,Hh*0.6);
    if(r(2)>0.82)add('r',0,0,W*0.5,Hh*0.5);
  }
  return P;
}
const LMS=[], LMBK=new Map();
(function lmInit(){
  const push=(o,type)=>{
    const spec=LMK[o.k]; if(!spec||!o.at)return;
    const w=P(o.at[0],o.at[1]);
    const s=strHash(o.id);
    const r=i=>{let h=(s^Math.imul(i,83492791))>>>0;
      h=Math.imul(h^(h>>>15),2246822507); h=Math.imul(h^(h>>>13),3266489909);
      return ((h^(h>>>16))>>>0)/4294967296;};
    const W=spec.w*(0.85+r(90)*0.3), Hh=spec.h*(0.85+r(91)*0.3);
    const v=cellAt(w[0],w[1]);
    const fr=v?FRM[DORDER[v-1]]:null;
    const base=fr?fr.ang:ANG;
    const ang=base+(r(92)-0.5)*0.10;
    const R=Math.max(W,Hh)*0.62;
    const L={id:o.id,type:type,c:spec.c,X:w[0],Y:w[1],ang:ang,r:R,
             parts:lmParts(spec.t,W,Hh,r)};
    LMS.push(L);
    const RB=R+1.6;
    for(let a=Math.floor((w[0]-RB)/ART);a<=Math.floor((w[0]+RB)/ART);a++)
      for(let b=Math.floor((w[1]-RB)/ART);b<=Math.floor((w[1]+RB)/ART);b++){
        const key=a*100000+b, arr=LMBK.get(key);
        if(arr)arr.push(L); else LMBK.set(key,[L]);
      }
  };
  ALLCORP.forEach(o=>push(o,'corp'));
  POIS.forEach(o=>push(o,'poi'));
})();
/* Занято ли место зданием из лора — чтобы процедурная застройка не лезла внутрь. */
function lmNear(x,y,pad){
  const arr=LMBK.get(Math.floor(x/ART)*100000+Math.floor(y/ART));
  if(!arr)return false;
  for(const L of arr){
    const dx=x-L.X, dy=y-L.Y, r=L.r+(pad||0);
    if(dx*dx+dy*dy<r*r)return true;
  }
  return false;
}
function drawLandmarks(){
  if(k<3.2)return;
  ctx.save();
  ctx.translate(tx,ty); ctx.scale(k,k);
  ctx.lineWidth=Math.max(0.02,1.3/k);
  for(const L of LMS){
    if(L.X<vx0-8||L.X>vx1+8||L.Y<vy0-8||L.Y>vy1+8)continue;
    const vis=L.type==='corp'?(C[L.id]&&C[L.id].k==='police'?S.police:S.corps):S.pois;
    if(!vis)continue;
    const cr=Math.cos(L.ang), sr=Math.sin(L.ang);
    const pl=new Path2D(), bd=new Path2D(), rf=new Path2D();
    for(const [kd,dx,dy,w,h] of L.parts){
      const cx=L.X+dx*cr-dy*sr, cy=L.Y+dx*sr+dy*cr;
      quad(kd==='p'?pl:kd==='r'?rf:bd,cx,cy,w,h,L.ang);
    }
    ctx.fillStyle=shade(L.c,0.26); ctx.fill(pl);
    ctx.fillStyle=shade(L.c,0.42); ctx.fill(bd);
    ctx.strokeStyle=L.c; ctx.globalAlpha=.75; ctx.stroke(bd); ctx.globalAlpha=1;
    ctx.fillStyle=shade(L.c,0.85); ctx.fill(rf);
  }
  ctx.restore();
}
/* Контуры зданий для интерактивного слоя. */
function lmSVG(){
  return LMS.map(L=>{
    const cr=Math.cos(L.ang), sr=Math.sin(L.ang);
    const ca=cr, sa=sr;
    let d='';
    for(const [kd,dx,dy,w,h] of L.parts){
      if(kd==='r')continue;
      const cx=L.X+dx*cr-dy*sr, cy=L.Y+dx*sr+dy*cr;
      const ax=ca*w/2, ay=sa*w/2, bx=-sa*h/2, by=ca*h/2;
      const pts=[[cx-ax-bx,cy-ay-by],[cx+ax-bx,cy+ay-by],
                 [cx+ax+bx,cy+ay+by],[cx-ax+bx,cy-ay+by]];
      d+='M'+pts.map(p=>p[0].toFixed(2)+' '+p[1].toFixed(2)).join('L')+'Z';
    }
    return `<path class="lm" data-t="${L.type}" data-id="${L.id}" d="${d}"/>`;
  }).join('');
}

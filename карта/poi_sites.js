/* ═══ здания из лора: площадки на земле ═══════════════════════════════
   Точка из лора — не значок, а то, что стоит на земле: аэродром — полосами
   и ангарами, порт — причалами и кранами, университет — кампусом, стадион —
   чашей трибун, эпицентр — бетонной заплатой. Площадку строит функция из
   SITES в метрах от якоря (обычно — координаты карточки); строится она один
   раз, когда попадает в поле зрения, и дальше рисуется готовыми путями по
   тем же слоям, что и город. Место, которое площадка заняла, процедурная
   застройка обходит (lmNear). Здание не встаёт на дорогу OSM и в воду,
   причал — наоборот, только на воду: это проверяет растровая маска
   площадки (шаг 14 м). Размеры — с настоящих объектов, README карты,
   раздел «Точки на земле». */
const SM=1/111.32;                         // метр в единицах мира
const DEG=Math.PI/180;
const hdg=h=>h-90;                         // курс по компасу → угол на карте, градусы
function strHash(s){
  let h=2166136261>>>0;
  for(let i=0;i<s.length;i++){h^=s.charCodeAt(i);h=Math.imul(h,16777619);}
  return h>>>0;
}

/* ── материалы: слой как у города (0 земля … 8 краны), цвет, прозрачность ── */
const SMAT={};
function smat(n,L,col,o){o=o||{}; SMAT[n]={L,col,a:o.a||1,min:o.min||0,cap:o.cap||'round'};}
// земля
smat('pave',0,u=>mix(shade(u[0],0.40),'#383741',0.66)); smat('plaza',0,u=>shade(u[0],0.56));
smat('res',0,u=>shade(u[0],0.40)); smat('rich',0,u=>mix(shade(u[0],0.34),'#14402a',0.58));
smat('poor',0,u=>mix(shade(u[0],0.32),'#33271c',0.45));
smat('conc',0,'#36353f'); smat('cap',0,'#4a4853'); smat('lawn',0,'#17402a'); smat('park',0,'#11291b');
smat('scrub',0,'#1b2016'); smat('field',0,'#1c2a14'); smat('dirt',0,'#2c241b'); smat('sand',0,'#463b28');
smat('waste',0,'#221b12'); smat('oil',0,'#18130e'); smat('dump',0,'#171108');
smat('deck',0,u=>mix(shade(u[0],0.5),'#2d5868',0.55)); smat('basin',0,'#04030e'); smat('lake',0,'#0a1730');
smat('runway',0,'#1c1b22'); smat('apron',0,'#34333c'); smat('mildirt',0,'#2f2e22'); smat('base0',0,'#25262f');
// детали земли
smat('lot',1,'#2a2930'); smat('crop',1,'#283b16'); smat('crop2',1,'#33421a'); smat('mound',1,'#3d3320');
smat('pond',1,'#15506c'); smat('sport',1,'#1d5233'); smat('track',1,'#5e3a3c'); smat('tar',1,'#050406');
smat('sheen',1,'rgba(150,90,220,.30)'); smat('dplaza',1,u=>shade(u[0],0.74)); smat('dsand',1,'#5a4c32');
smat('taxi',1,'#28272f'); smat('ddeck',1,u=>mix(shade(u[0],0.6),'#3a6878',0.55)); smat('dconc',1,'#4c4a55');
smat('ash',1,'#2e2a2a'); smat('rust',1,'#4a2c1e'); smat('dlawn',1,'#1d5233');
// проезды и разметка
smat('road',2,'rgba(120,94,170,.62)',{min:0.8}); smat('lane',2,'rgba(118,96,168,.42)',{min:0.6});
smat('path',2,'rgba(196,204,160,.30)',{min:0.5}); smat('rail',2,'rgba(160,150,135,.55)',{min:0.6});
smat('mark',2,'rgba(235,235,245,.55)',{min:0.5,cap:'butt'}); smat('markY',2,'rgba(255,207,115,.7)',{min:0.5,cap:'butt'});
smat('kerb',2,'rgba(230,70,80,.75)',{min:0.5,cap:'butt'}); smat('stars',2,'rgba(255,214,120,.8)',{min:1.2,cap:'butt'});
// деревья и вода
smat('tree',3,'#1e4a2b'); smat('palm',3,'#2f6a3a'); smat('pool',3,'#36bfe0'); smat('scrubt',3,'#2c2c19');
smat('water',3,'#15506c'); smat('cage',3,'#2a7486'); smat('weed',3,'#1f4d3a');
// низкие здания
smat('low',4,u=>shade(u[0],1.22)); smat('com',4,u=>mix(u[0],'#a395d6',0.38));
smat('ind',4,u=>mix(u[0],'#7b7782',0.6)); smat('logi',4,u=>mix(u[0],'#aeabb8',0.7));
smat('white',4,'#b9b5c6'); smat('trav',4,'#b3aa95'); smat('stone',4,'#8a8273'); smat('brick',4,'#7e4b3c');
smat('tile',4,'#9c5641'); smat('stucco',4,'#c4bba9'); smat('shack',4,u=>mix(shade(u[0],1.1),'#7a6050',0.45));
smat('tarp',4,'#35507e'); smat('ruin',4,u=>mix(shade(u[0],0.55),'#3b3537',0.62)); smat('tank',4,'#cbc6d8');
smat('glass',4,'#5cb2c4',{a:0.62}); smat('dome',4,'#8fe3ea',{a:0.55});
smat('c0',4,'#9a4a3c'); smat('c1',4,'#2f7a72'); smat('c2',4,'#3d5c9a'); smat('c3',4,'#a08a4c'); smat('c4',4,'#77768a');
smat('ship',4,'#24222e'); smat('raft',4,'#4d6670'); smat('hangar',4,'#6e6b79'); smat('red',4,'#b8323b');
smat('black',4,'#1a191f'); smat('grey',4,'#77768a'); smat('copper',4,'#4f9e8f'); smat('gold',4,'#c9a23a');
smat('stand',4,'#57526b'); smat('neon',4,'#ff4fd8'); smat('neonc',4,'#22d3ee'); smat('neony',4,'#ffcf73');
smat('wreck',4,'#5a4a44'); smat('green4',4,'#3e8d60');
// фирменные и ведомственные цвета
smat('mil',4,'#5b6142'); smat('milr',4,'#4a4f35'); smat('arm',4,'#5d6b7e'); smat('armd',4,'#3a4560');
smat('navy',4,'#2c4a8a'); smat('tan',4,'#8b7d5a'); smat('sypher',4,'#d9dce6'); smat('teal',4,'#2f8a8a');
smat('ximei',4,'#c43b30'); smat('enn',4,'#3b6fd0'); smat('mercel',4,'#3e8d60'); smat('volia',4,'#7a8f3a');
smat('ibm',4,'#2a4a9a'); smat('angk',4,'#c9a23a');
// высотные
smat('h1',6,u=>u[0]); smat('h2',6,u=>shade(u[0],1.16)); smat('h3',6,u=>shade(u[0],1.38));
smat('hglass',6,'#62b6cc'); smat('hmirror',6,'#bfe4f6'); smat('hblack',6,'#25242d'); smat('hwhite',6,'#d6d2e0');
smat('hmega',6,u=>mix(shade(u[0],0.9),'#8a8698',0.35)); smat('hred',6,'#c23a42');
// крыши и огни
smat('roof',7,u=>u[1],{a:0.42}); smat('pad',7,'#e9e4ff',{a:0.5}); smat('light',7,'#ffcf73');
smat('plane',7,'#dcd8ec'); smat('rgreen',7,'#2f7a4a',{a:0.8}); smat('solar',7,'#2a4580'); smat('flare',7,'#ff9a3c');
smat('rneon',7,'#ff4fd8'); smat('rcyan',7,'#22d3ee'); smat('rred',7,'#e0464f'); smat('rwhite',7,'#e8e6f0');
smat('rdark',7,'#15141a',{a:0.7});
// линии поверх всего
smat('crane',8,'#ff7a3d',{min:0.8}); smat('craneb',8,'#4fb3ff',{min:0.8}); smat('pipe',8,'rgba(205,195,175,.6)',{min:0.5});
smat('fence',8,'rgba(255,96,110,.45)',{min:0.8}); smat('wall',8,'#8f8a9c',{min:1}); smat('wire',8,'rgba(210,205,230,.30)',{min:0.5});
smat('tram',8,'#d9d2bd',{min:1}); smat('boom',8,'rgba(255,140,80,.85)',{min:0.6}); smat('neonl',8,'#ff4fd8',{min:0.8});
smat('cyanl',8,'#22d3ee',{min:0.8}); smat('yell',8,'#ffcf73',{min:0.8});
smat('qwall',8,'#d2c98e',{min:1.6}); smat('orngl',8,'rgba(255,140,40,.8)',{min:1.2});

/* Цвет обводки «это та самая точка» — как у значков на карте. */
const SITE_KC={hq:'#22d3ee',plant:'#22d3ee',lab:'#22d3ee',edu:'#22d3ee',pmc:'#ff7a7a',police:'#60a5fa',
  clinic:'#ffb020',venue:'#f0abfc',landmark:'#ffb020',port:'#ffb020',hazard:'#a3e635'};

/* ── реестр ───────────────────────────────────────────────────────────── */
const SITEL=[], SITEBK=new Map(), SITEM={};
function siteReg(o,type){
  const def=SITES[o.id]; if(!def||!o.at)return;
  const at=def.at||o.at, w=P(at[0],at[1]);
  const fr=frameOf(w[0],w[1]);
  const a=def.a===undefined||def.a==='f'?(fr?fr.ang:ANG):def.a*DEG;
  const v=cellAt(w[0],w[1]), did=def.did||(v?DORDER[v-1]:o.dist)||'';
  const hw=(def.box?def.box[0]/2:(def.r||300))*SM, hh=(def.box?def.box[1]/2:(def.r||300))*SM;
  const bx=def.box&&def.box[2]?P(def.box[2][0],def.box[2][1]):w;      // центр рамки, если не у якоря
  const St={id:o.id,type,kind:o.k,def,X:w[0],Y:w[1],a,R:Math.max(hw,hh),did,u:URB[did]||URBDEF,
            bb:[bx[0]-hw,bx[1]-hh,bx[0]+hw,bx[1]+hh],
            k0:def.k0||2.6,kc:SITE_KC[o.k]||'#ffb020',built:false,lay:null,shd:null,key:null,mk:null,cl:[],n:0,drop:0,nk:0};
  SITEL.push(St); SITEM[o.id]=St;
  const B=St.bb;
  for(let a_=Math.floor((B[0]-1.6)/ART);a_<=Math.floor((B[2]+1.6)/ART);a_++)
    for(let b=Math.floor((B[1]-1.6)/ART);b<=Math.floor((B[3]+1.6)/ART);b++){
      const key=a_*100000+b, arr=SITEBK.get(key);
      if(arr)arr.push(St); else SITEBK.set(key,[St]);
    }
}

/* ── растровая маска площадки: море, вода, дороги OSM с отступом, занятое ──
   бит 1 — море, 2 — озеро или река, 4 — дорога, 8 — занято площадкой */
const SRES=0.125;
let SCV=null;
function siteCanvas(nx,ny){
  if(!SCV)SCV=document.createElement('canvas');
  SCV.width=nx; SCV.height=ny;
  return SCV.getContext('2d',{willReadFrequently:true});
}
/* Шаг маски — 14 м; у длинных площадок (стена на границе) — крупнее,
   чтобы холст не вырос больше 1800 точек по стороне. */
function siteMask(St){
  const x0=St.bb[0]-0.8, y0=St.bb[1]-0.8, W=St.bb[2]-St.bb[0]+1.6, H=St.bb[3]-St.bb[1]+1.6;
  const res=Math.max(SRES,Math.max(W,H)/1800), nx=Math.ceil(W/res), ny=Math.ceil(H/res);
  const c=siteCanvas(nx,ny);
  c.setTransform(1/res,0,0,1/res,-x0/res,-y0/res);
  const ring=(L,fill,col,w)=>{
    if(!L)return;
    c.beginPath();
    for(let i=0,j=0;i<L.xy.length;i++,j+=4){
      const b=L.bb; if(b[j+2]<x0||b[j]>x0+W||b[j+3]<y0||b[j+1]>y0+H)continue;
      const a=L.xy[i]; c.moveTo(a[0],a[1]);
      for(let m=2;m<a.length;m+=2)c.lineTo(a[m],a[m+1]);
    }
    if(fill){c.fillStyle=col; c.fill();} else {c.strokeStyle=col; c.lineWidth=w; c.stroke();}
  };
  c.globalCompositeOperation='source-over';
  c.fillStyle='#000'; c.fillRect(x0,y0,W,H);
  ring(LAY.ocean,true,'#ff0000'); ring(LAY.isles,true,'#000000');
  c.globalCompositeOperation='lighter';
  ring(LAY.water,true,'#00ff00');
  c.lineCap='round'; c.lineJoin='round';
  ring(LAY.motorway,false,'#0000ff',0.75); ring(LAY.primary,false,'#0000ff',0.45); ring(LAY.secondary,false,'#0000ff',0.285);
  const d=c.getImageData(0,0,nx,ny).data, m=new Uint8Array(nx*ny);
  for(let i=0;i<nx*ny;i++)m[i]=(d[i*4]>127?1:0)|(d[i*4+1]>127?2:0)|(d[i*4+2]>127?4:0);
  St.mk={x0,y0,nx,ny,res,m};
}
function maskAt(mk,X,Y){
  const i=Math.floor((X-mk.x0)/mk.res), j=Math.floor((Y-mk.y0)/mk.res);
  return (i<0||j<0||i>=mk.nx||j>=mk.ny)?0:mk.m[j*mk.nx+i];
}
/* Занятое площадкой — в ту же маску, бит 8. */
function siteClaimMask(St){
  const mk=St.mk, c=siteCanvas(mk.nx,mk.ny);
  c.setTransform(1/mk.res,0,0,1/mk.res,-mk.x0/mk.res,-mk.y0/mk.res);
  c.globalCompositeOperation='source-over';
  c.fillStyle='#000'; c.fillRect(mk.x0,mk.y0,mk.nx*mk.res,mk.ny*mk.res);
  c.fillStyle='#fff'; c.beginPath();
  for(const p of St.cl){c.moveTo(p[0],p[1]); for(let i=2;i<p.length;i+=2)c.lineTo(p[i],p[i+1]);}   // без closePath: заливка замыкает сама
  c.fill();
  const d=c.getImageData(0,0,mk.nx,mk.ny).data;
  for(let i=0;i<mk.nx*mk.ny;i++)if(d[i*4]>96)mk.m[i]|=8;
}

/* ── построение ───────────────────────────────────────────────────────
   g — набор кистей в метрах: x — вдоль оси площадки, y — поперёк (вниз
   на экране при нулевом угле). Каждая фигура проверяется маской:
   здание — суша без дорог, o.sea — только вода, o.wet — без проверки
   берега (причал, дамба), o.free — без проверок вообще. */
let SITEDBG=null;                            // тесты: [id, материал, слой, мировой многоугольник]
const SHX=new Float64Array(64), SHY=new Float64Array(64);
function siteBuild(St){
  St.built=true;
  if(!ridxDone)buildRoadIndex();
  siteMask(St);
  const mk=St.mk, U=St.u, BK=new Map(), SHD=new Path2D(), KEY=new Path2D();
  let OX=St.X, OY=St.Y, A=St.a, CA_=Math.cos(A), SA_=Math.sin(A), LODD=0, SEED=strHash(St.id);
  const stack=[];
  const wx=(x,y)=>OX+(x*CA_-y*SA_)*SM, wy=(x,y)=>OY+(x*SA_+y*CA_)*SM;
  const rnd=i=>{let h=(SEED^Math.imul(i|0,83492791))>>>0;
    h=Math.imul(h^(h>>>15),2246822507); h=Math.imul(h^(h>>>13),3266489909);
    return ((h^(h>>>16))>>>0)/4294967296;};
  const bucket=(m,lod,lw,dash,under)=>{
    const key=m+'|'+lod+'|'+lw+'|'+(dash||'')+(under?'|u':'');
    let b=BK.get(key);
    if(!b){const M=SMAT[m]||SMAT.low;
      if(!SMAT[m]&&SITEDBG)SITEDBG.push([St.id,'NOMAT',m]);
      b={m,L:M.L,lod,lw,dash:dash?dash.split(',').map(Number):null,c:typeof M.col==='function'?M.col(U):M.col,
         a:M.a,min:M.min,cap:M.cap,p:new Path2D(),under:!!under};
      BK.set(key,b);}
    return b;
  };
  /* проверка подошвы: точки сетки с шагом ≤12 м по локальному многоугольнику */
  const want=(o,L)=>o.free?0:o.sea?2:o.water?4:o.wet?3:(L===4||L===6||o.chk)?1:0;
  const okAt=(X,Y,w)=>{
    const v=maskAt(mk,X,Y);
    if(w===1)return !(v&7);
    if(w===2)return (v&1)&&!(v&4);
    if(w===3)return !(v&4);
    if(w===4)return (v&3)&&!(v&4);
    return true;
  };
  const okLocal=(pts,w)=>{                    // pts — локальные вершины
    if(!w)return true;
    let x0=1e9,y0=1e9,x1=-1e9,y1=-1e9;
    for(let i=0;i<pts.length;i+=2){const x=pts[i],y=pts[i+1];
      if(x<x0)x0=x; if(x>x1)x1=x; if(y<y0)y0=y; if(y>y1)y1=y;}
    const nx=Math.max(1,Math.ceil((x1-x0)/12)), ny=Math.max(1,Math.ceil((y1-y0)/12));
    const poly=pts.length>8;
    for(let i=0;i<=nx;i++)for(let j=0;j<=ny;j++){
      let x=x0+(x1-x0)*i/nx, y=y0+(y1-y0)*j/ny;
      if(poly&&!inPolyL(pts,x,y)){continue;}
      if(!okAt(wx(x,y),wy(x,y),w))return false;
    }
    return true;
  };
  const toW=(pts)=>{const out=new Array(pts.length);
    for(let i=0;i<pts.length;i+=2){out[i]=wx(pts[i],pts[i+1]); out[i+1]=wy(pts[i],pts[i+1]);} return out;};
  const shadow=(wp,H)=>{
    const len=Math.min(1.1,H*SM*0.28), vx=len*0.74, vy=len*0.58, n=wp.length>>1;
    if(n>30)return;
    for(let i=0;i<n;i++){SHX[i]=wp[i*2]; SHY[i]=wp[i*2+1]; SHX[i+n]=wp[i*2]+vx; SHY[i+n]=wp[i*2+1]+vy;}
    const idx=[]; for(let i=0;i<2*n;i++)idx.push(i);
    idx.sort((a,b)=>SHX[a]-SHX[b]||SHY[a]-SHY[b]);
    const cr=(o,a,b)=>(SHX[a]-SHX[o])*(SHY[b]-SHY[o])-(SHY[a]-SHY[o])*(SHX[b]-SHX[o]);
    const h=[];
    for(const i of idx){while(h.length>=2&&cr(h[h.length-2],h[h.length-1],i)<=0)h.pop(); h.push(i);}
    const lo=h.length+1;
    for(let q=idx.length-2;q>=0;q--){const i=idx[q];
      while(h.length>=lo&&cr(h[h.length-2],h[h.length-1],i)<=0)h.pop(); h.push(i);}
    h.pop();
    SHD.moveTo(SHX[h[0]],SHY[h[0]]); for(let q=1;q<h.length;q++)SHD.lineTo(SHX[h[q]],SHY[h[q]]);
  };
  const emit=(pts,m,o)=>{                     // многоугольник в локальных метрах
    o=o||{};
    const M=SMAT[m]||SMAT.low, w=want(o,M.L);
    if(BUDS<=0)return false;
    if(!okLocal(pts,w)){St.drop++; if(o.key&&SITEDBG)SITEDBG.push([St.id,'DROP',m,toW(pts)]); return false;}
    const wp=toW(pts), p=bucket(m,o.lod===undefined?LODD:o.lod,0,'',o.under).p;
    p.moveTo(wp[0],wp[1]); for(let i=2;i<wp.length;i+=2)p.lineTo(wp[i],wp[i+1]);
    if(o.H)shadow(wp,o.H);
    if(o.key){KEY.moveTo(wp[0],wp[1]); for(let i=2;i<wp.length;i+=2)KEY.lineTo(wp[i],wp[i+1]); KEY.lineTo(wp[0],wp[1]); St.nk++;}
    if(o.claim||((M.L===0||M.L===4||M.L===6)&&o.claim!==0))St.cl.push(wp);
    if(o.occ||((M.L===4||M.L===6)&&o.occ!==0))occAdd(wp);
    if(SITEDBG)SITEDBG.push([St.id,m,M.L,wp,w]);
    St.n++; BUDS--;
    return true;
  };
  /* что уже стоит на площадке — многоугольники в мировых координатах с рамками */
  const OCC=[];
  const aabb=wp=>{let x0=1e9,y0=1e9,x1=-1e9,y1=-1e9;
    for(let i=0;i<wp.length;i+=2){if(wp[i]<x0)x0=wp[i]; if(wp[i]>x1)x1=wp[i]; if(wp[i+1]<y0)y0=wp[i+1]; if(wp[i+1]>y1)y1=wp[i+1];}
    return [x0,y0,x1,y1];};
  const occAdd=wp=>{OCC.push({b:aabb(wp),p:wp});};
  /* пересекаются ли два выпуклых многоугольника (теорема о разделяющей оси) */
  const sep=(a,b)=>{
    for(const P_ of [a,b]){
      const n=P_.length>>1;
      for(let i=0;i<n;i++){
        const j=(i+1)%n, nx=P_[j*2+1]-P_[i*2+1], ny=P_[i*2]-P_[j*2];
        let a0=1e18,a1=-1e18,b0=1e18,b1=-1e18;
        for(let q=0;q<a.length;q+=2){const v=a[q]*nx+a[q+1]*ny; if(v<a0)a0=v; if(v>a1)a1=v;}
        for(let q=0;q<b.length;q+=2){const v=b[q]*nx+b[q+1]*ny; if(v<b0)b0=v; if(v>b1)b1=v;}
        if(a1<b0||b1<a0)return true;
      }
    }
    return false;
  };
  const occHit=wp=>{const B=aabb(wp);
    for(const o of OCC){const b=o.b; if(b[0]>B[2]||b[2]<B[0]||b[1]>B[3]||b[3]<B[1])continue; if(!sep(wp,o.p))return true;}
    return false;};
  const rectPts=(x,y,w,h,r)=>{
    const c=Math.cos((r||0)*DEG), s=Math.sin((r||0)*DEG), hw=w/2, hh=h/2;
    return [x-c*hw+s*hh,y-s*hw-c*hh, x+c*hw+s*hh,y+s*hw-c*hh, x+c*hw-s*hh,y+s*hw+c*hh, x-c*hw-s*hh,y-s*hw+c*hh];
  };
  const circPts=(x,y,rx,ry,r,n)=>{
    const c=Math.cos((r||0)*DEG), s=Math.sin((r||0)*DEG), out=[];
    for(let i=0;i<n;i++){const t=i/n*2*Math.PI, u=Math.cos(t)*rx, v=Math.sin(t)*ry;
      out.push(x+u*c-v*s,y+u*s+v*c);}
    return out;
  };
  const g={
    rnd, id:St.id, did:St.did,
    lod(n){LODD=n;},
    /* прямоугольник: центр, размеры, материал; o.r — доворот в градусах, o.H — высота, м */
    rect(x,y,w,h,m,o){return emit(rectPts(x,y,w,h,o&&o.r),m,o);},
    poly(pts,m,o){return emit(pts,m,o);},
    circ(x,y,r,m,o){
      const n=r>60?40:r>15?24:12;
      return emit(circPts(x,y,r,r,0,n),m,o);
    },
    ell(x,y,rx,ry,m,o){return emit(circPts(x,y,rx,ry,o&&o.r,32),m,o);},
    /* кольцо (трибуны, вал): наружный контур по часовой, внутренний — против */
    ring(x,y,rx,ry,t,m,o){
      o=o||{};
      const M=SMAT[m], n=48, out=circPts(x,y,rx,ry,o.r,n), inn=circPts(x,y,rx-t,ry-t,o.r,n);
      if(!okLocal(out,want(o,M.L))){St.drop++; return false;}
      const p=bucket(m,o.lod===undefined?LODD:o.lod,0,'').p;
      const a=toW(out), b=toW(inn);
      p.moveTo(a[0],a[1]); for(let i=2;i<a.length;i+=2)p.lineTo(a[i],a[i+1]); p.lineTo(a[0],a[1]);
      p.moveTo(b[0],b[1]); for(let i=b.length-2;i>=0;i-=2)p.lineTo(b[i],b[i+1]);
      if(o.key){KEY.moveTo(a[0],a[1]); for(let i=2;i<a.length;i+=2)KEY.lineTo(a[i],a[i+1]); KEY.lineTo(a[0],a[1]); St.nk++;}
      if(o.claim)St.cl.push(a);
      if(SITEDBG)SITEDBG.push([St.id,m,M.L,a,want(o,M.L)]);
      St.n++; return true;
    },
    /* сектор кольца: амфитеатр, трибуна у поля; углы в градусах от оси x */
    arcb(x,y,r0,r1,a0,a1,m,o){
      const pts=[], n=Math.max(6,Math.ceil(Math.abs(a1-a0)/8));
      for(let i=0;i<=n;i++){const t=(a0+(a1-a0)*i/n)*DEG; pts.push(x+Math.cos(t)*r1,y+Math.sin(t)*r1);}
      for(let i=n;i>=0;i--){const t=(a0+(a1-a0)*i/n)*DEG; pts.push(x+Math.cos(t)*r0,y+Math.sin(t)*r0);}
      return emit(pts,m,o);
    },
    /* ломаная шириной w метров; o.dash — "штрих,пробел" в метрах; o.close — замкнуть */
    line(pts,m,w,o){
      o=o||{};
      const M=SMAT[m]||SMAT.lane;
      if(o.chk){for(let i=0;i<pts.length;i+=2)if(!okAt(wx(pts[i],pts[i+1]),wy(pts[i],pts[i+1]),o.chk)){St.drop++; return false;}}
      const dash=o.dash?o.dash.split(',').map(v=>(+v*SM).toFixed(4)).join(','):'';
      const p=bucket(m,o.lod===undefined?LODD:o.lod,+(w*SM).toFixed(4),dash).p;
      p.moveTo(wx(pts[0],pts[1]),wy(pts[0],pts[1]));
      for(let i=2;i<pts.length;i+=2)p.lineTo(wx(pts[i],pts[i+1]),wy(pts[i],pts[i+1]));
      if(o.close)p.lineTo(wx(pts[0],pts[1]),wy(pts[0],pts[1]));
      if(o.claim)St.cl.push(toW(bufLine(pts,o.claim===true?w:o.claim,o.close)));
      if(o.key){St.nk++; for(let i=0;i<pts.length;i+=2)
        (i?KEY.lineTo(wx(pts[i],pts[i+1]),wy(pts[i],pts[i+1])):KEY.moveTo(wx(pts[i],pts[i+1]),wy(pts[i],pts[i+1])));}
      St.n++; return true;
    },
    /* занятое место без рисования */
    claim(pts){St.cl.push(toW(pts));},
    claimR(x,y,w,h,r){St.cl.push(toW(rectPts(x,y,w,h,r)));},
    claimC(x,y,r){St.cl.push(toW(circPts(x,y,r,r,0,24)));},
    /* можно ли тут строить (локальные метры) */
    land(x,y){return !(maskAt(mk,wx(x,y),wy(x,y))&3);},
    sea(x,y){return !!(maskAt(mk,wx(x,y),wy(x,y))&1);},
    road(x,y){return !!(maskAt(mk,wx(x,y),wy(x,y))&4);},
    free(x,y,w,h,r){return okLocal(rectPts(x,y,w,h,r),1);},
    freeSea(x,y,w,h,r){return okLocal(rectPts(x,y,w,h,r),2);},
    /* выпуклая оболочка всего поставленного, раздутая на m метров, — в локальных метрах */
    hull(m){
      const P_=[];
      for(const o of OCC)for(let i=0;i<o.p.length;i+=2)P_.push([o.p[i],o.p[i+1]]);
      if(P_.length<3)return [];
      P_.sort((a,b)=>a[0]-b[0]||a[1]-b[1]);
      const cr=(o,a,b)=>(a[0]-o[0])*(b[1]-o[1])-(a[1]-o[1])*(b[0]-o[0]);
      const lo=[], up=[];
      for(const p of P_){while(lo.length>=2&&cr(lo[lo.length-2],lo[lo.length-1],p)<=0)lo.pop(); lo.push(p);}
      for(let i=P_.length-1;i>=0;i--){const p=P_[i]; while(up.length>=2&&cr(up[up.length-2],up[up.length-1],p)<=0)up.pop(); up.push(p);}
      const H=lo.slice(0,-1).concat(up.slice(0,-1));
      let cx=0, cy=0; for(const p of H){cx+=p[0]; cy+=p[1];} cx/=H.length; cy/=H.length;
      const out=[];
      for(const p of H){const dx=p[0]-cx, dy=p[1]-cy, d=Math.hypot(dx,dy)||1, X=p[0]+dx/d*(m||0)*SM, Y=p[1]+dy/d*(m||0)*SM;
        const ex=(X-OX)/SM, ey=(Y-OY)/SM; out.push(ex*CA_+ey*SA_,-ex*SA_+ey*CA_);}
      return out;
    },
    /* квартал вокруг точки: прямоугольник по осям площадки, растущий во все
       стороны до дорог OSM и воды (и до уже поставленного); [x0,y0,x1,y1] или null */
    block(x,y,max){
      const n=OCC.length;                     // рамки поставленного — проверка без выделения памяти
      const ok=(px,py)=>{const X=wx(px,py), Y=wy(px,py); if(maskAt(mk,X,Y)&7)return false;
        for(let i=0;i<n;i++){const b=OCC[i].b; if(X>=b[0]&&X<=b[2]&&Y>=b[1]&&Y<=b[3])return false;} return true;};
      if(!ok(x,y))return null;
      let x0=x,x1=x,y0=y,y1=y; const st=6, M=max||400;
      const col=(xx,ya,yb)=>{for(let t=ya;t<yb;t+=st)if(!ok(xx,t))return false; return ok(xx,yb);};
      const row=(yy,xa,xb)=>{for(let t=xa;t<xb;t+=st)if(!ok(t,yy))return false; return ok(xb,yy);};
      for(let grow=true;grow;){grow=false;
        if(x1-x0<M&&col(x1+st,y0,y1)){x1+=st; grow=true;}
        if(x1-x0<M&&col(x0-st,y0,y1)){x0-=st; grow=true;}
        if(y1-y0<M&&row(y1+st,x0,x1)){y1+=st; grow=true;}
        if(y1-y0<M&&row(y0-st,x0,x1)){y0-=st; grow=true;}
      }
      return [x0,y0,x1,y1];
    },
    /* ближайшее к точке свободное место под прямоугольник w×h — спираль с шагом 12 м */
    spot(x,y,w,h,max){
      for(let d=0;d<=(max||300);d+=12)for(let i=0;i<(d?Math.ceil(d/6):1);i++){
        const t=i/Math.ceil(d/6||1)*2*Math.PI, px=x+Math.cos(t)*d, py=y+Math.sin(t)*d;
        if(okLocal(rectPts(px,py,w,h,0),1)&&!occHit(toW(rectPts(px,py,w,h,0))))return [px,py];
      }
      return null;
    },
    /* подложка по оболочке всего поставленного: земля площадки целиком */
    base(m,mat){const H=g.hull(m); if(H.length>=6)emit(H,mat,{claim:1,under:1});},
    /* занято ли уже чем-то из этой площадки (рамки с запасом m метров) */
    occ(x,y,w,h,r,m){return occHit(toW(rectPts(x,y,w+(m||0)*2,h+(m||0)*2,r)));},
    /* сколько метров по направлению (dx,dy) до смены суша ↔ море; −1 — не нашлось */
    shore(x,y,dx,dy,max){
      const L=Math.hypot(dx,dy)||1; dx/=L; dy/=L;
      const s0=!!(maskAt(mk,wx(x,y),wy(x,y))&3);
      for(let t=7;t<=(max||2000);t+=7)if(!!(maskAt(mk,wx(x+dx*t,y+dy*t),wy(x+dx*t,y+dy*t))&3)!==s0)return t;
      return -1;
    },
    wet(x,y){return !!(maskAt(mk,wx(x,y),wy(x,y))&3);},
    /* сколько метров по направлению до первой точки, где маска (bits) включается (on) или гаснет */
    ray(x,y,dx,dy,max,bits,on){
      const L=Math.hypot(dx,dy)||1; dx/=L; dy/=L;
      for(let t=0;t<=(max||2000);t+=6){const v=!!(maskAt(mk,wx(x+dx*t,y+dy*t),wy(x+dx*t,y+dy*t))&bits); if(v===!!on)return t;}
      return -1;
    },
    /* координаты: точка карты → локальные метры; перенос начала и поворот */
    at(lat,lon){const q=P(lat,lon), dx=(q[0]-OX)/SM, dy=(q[1]-OY)/SM; return [dx*CA_+dy*SA_,-dx*SA_+dy*CA_];},
    go(lat,lon,a){const q=P(lat,lon); OX=q[0]; OY=q[1]; if(a!==undefined){A=a*DEG; CA_=Math.cos(A); SA_=Math.sin(A);}},
    move(x,y,a){const X=wx(x,y), Y=wy(x,y); OX=X; OY=Y; if(a!==undefined){A+=a*DEG; CA_=Math.cos(A); SA_=Math.sin(A);}},
    push(){stack.push([OX,OY,A,LODD]);},
    pop(){[OX,OY,A,LODD]=stack.pop(); CA_=Math.cos(A); SA_=Math.sin(A);},
    ang(){return A/DEG;},
    /* остров из слоя isles, внутри которого точка */
    isle(x,y){
      const L=LAY.isles, X=wx(x,y), Y=wy(x,y);
      for(let i=0,j=0;i<L.xy.length;i++,j+=4){
        const b=L.bb; if(X<b[j]||X>b[j+2]||Y<b[j+1]||Y>b[j+3])continue;
        const a=L.xy[i]; if(!inPolyW(a,X,Y))continue;
        const out=[];
        for(let m=0;m<a.length;m+=2){const dx=(a[m]-OX)/SM, dy=(a[m+1]-OY)/SM; out.push(dx*CA_+dy*SA_,-dx*SA_+dy*CA_);}
        return out;
      }
      return null;
    }
  };
  const osmLocal=(cls,x,y,s0,s1)=>{
    const run=osmRun(cls,wx(x,y),wy(x,y),s0,s1), out=[];
    for(let i=0;i<run.length;i+=2){const dx=(run[i]-OX)/SM, dy=(run[i+1]-OY)/SM; out.push(dx*CA_+dy*SA_,-dx*SA_+dy*CA_);}
    return out;
  };
  g.osm=osmLocal;                             // настоящая дорога у точки — локальная ломаная
  let BUDS=60000;
  try{ St.def.b(g,St); }
  catch(e){ console.error('площадка '+St.id+': '+e.message); }
  /* пути — по слоям */
  St.lay=[[],[],[],[],[],[],[],[],[]];
  for(const b of BK.values())St.lay[b.L].push(b);
  for(const a of St.lay)a.sort((p,q)=>(q.under?1:0)-(p.under?1:0));   // подложка — под всем
  St.shd=SHD; St.key=KEY;
  siteClaimMask(St);
  /* контур для кликов */
  const el=typeof svg!=='undefined'&&svg.querySelector(`.lm[data-id="${St.id}"]`);
  if(el)el.setAttribute('d',siteOutline(St));
}
function inPolyL(p,x,y){
  let c=false;
  for(let i=0,j=p.length-2;i<p.length;j=i,i+=2){
    const xi=p[i],yi=p[i+1],xj=p[j],yj=p[j+1];
    if((yi>y)!==(yj>y)&&x<(xj-xi)*(y-yi)/(yj-yi)+xi)c=!c;
  }
  return c;
}
const inPolyW=inPolyL;
/* Полоса вдоль ломаной — чтобы линейную площадку можно было занять и кликнуть. */
function bufLine(p,w,close){
  const n=p.length>>1, L=[], R=[], h=w/2;
  for(let i=0;i<n;i++){
    const a=Math.max(0,i-1), b=Math.min(n-1,i+1);
    let dx=p[b*2]-p[a*2], dy=p[b*2+1]-p[a*2+1]; const d=Math.hypot(dx,dy)||1; dx/=d; dy/=d;
    L.push(p[i*2]-dy*h,p[i*2+1]+dx*h); R.push(p[i*2]+dy*h,p[i*2+1]-dx*h);
  }
  const out=L.slice();
  for(let i=n-1;i>=0;i--)out.push(R[i*2],R[i*2+1]);
  return out;
}
/* Настоящая дорога: ближайшая к точке ломаная класса cls, кусок от s0 до s1 м
   (отрицательные — назад по ходу ломаной). */
/* концы ломаных класса — чтобы сшивать соседние куски одной улицы:
   в OSM улица порезана на отрезки от перекрёстка до перекрёстка */
const OSMEND={};
function osmEnds(cls){
  if(OSMEND[cls])return OSMEND[cls];
  const m=new Map(), key=(x,y)=>Math.round(x*16)*1000003+Math.round(y*16);
  LAY[cls].xy.forEach((a,i)=>{for(const e of [0,a.length-2]){const k2=key(a[e],a[e+1]); const v=m.get(k2); if(v)v.push(i); else m.set(k2,[i]);}});
  return OSMEND[cls]={m,key};
}
function osmRun(cls,X,Y,s0,s1){
  const L=LAY[cls]; if(!L)return [];
  let best=-1, bd=1e9, bm=0, bt=0;
  for(let i=0,j=0;i<L.xy.length;i++,j+=4){
    const b=L.bb; if(X<b[j]-3||X>b[j+2]+3||Y<b[j+1]-3||Y>b[j+3]+3)continue;
    const a=L.xy[i];
    for(let m=0;m+3<a.length;m+=2){
      const dx=a[m+2]-a[m], dy=a[m+3]-a[m+1], l2=dx*dx+dy*dy;
      let t=l2?((X-a[m])*dx+(Y-a[m+1])*dy)/l2:0; t=t<0?0:t>1?1:t;
      const px=a[m]+dx*t-X, py=a[m+1]+dy*t-Y, dd=px*px+py*py;
      if(dd<bd){bd=dd; best=i; bm=m; bt=t;}
    }
  }
  if(best<0)return [];
  /* сшиваем вперёд и назад, выбирая продолжение, которое меньше всего поворачивает */
  const E=osmEnds(cls), used=new Set([best]);
  let line=Array.from(L.xy[best]);
  const len=a=>{let s=0; for(let i=0;i+3<a.length;i+=2)s+=Math.hypot(a[i+2]-a[i],a[i+3]-a[i+1]); return s;};
  const extend=(fwd,need)=>{
    for(let it=0;it<40&&len(line)<need;it++){
      const n=line.length, ex=fwd?line[n-2]:line[0], ey=fwd?line[n-1]:line[1];
      const px=fwd?line[n-4]:line[2], py=fwd?line[n-3]:line[3];
      let dx=ex-px, dy=ey-py; const d=Math.hypot(dx,dy)||1; dx/=d; dy/=d;
      const cand=E.m.get(E.key(ex,ey))||[]; let pick=null, pd=-2;
      for(const c of cand){if(used.has(c))continue; const a=L.xy[c];
        const atStart=Math.abs(a[0]-ex)+Math.abs(a[1]-ey)<0.2;
        const qx=atStart?a[2]-a[0]:a[a.length-4]-a[a.length-2], qy=atStart?a[3]-a[1]:a[a.length-3]-a[a.length-1];
        const qd=Math.hypot(qx,qy)||1, dot=(qx*dx+qy*dy)/qd;
        if(dot>pd){pd=dot; pick=[c,atStart];}}
      if(!pick||pd<0.5)break;
      used.add(pick[0]);
      let a=Array.from(L.xy[pick[0]]);
      if(!pick[1]){const r=[]; for(let i=a.length-2;i>=0;i-=2)r.push(a[i],a[i+1]); a=r;}
      if(fwd)line=line.concat(a.slice(2));
      else{const r=[]; for(let i=a.length-2;i>=0;i-=2)r.push(a[i],a[i+1]); line=r.slice(0,-2).concat(line);}
    }
  };
  /* где на исходном куске точка привязки */
  const a0_=L.xy[best]; let s=0;
  for(let m=0;m<bm;m+=2)s+=Math.hypot(a0_[m+2]-a0_[m],a0_[m+3]-a0_[m+1]);
  s+=bt*Math.hypot(a0_[bm+2]-a0_[bm],a0_[bm+3]-a0_[bm+1]);
  const before=len(line);
  extend(false,before+Math.max(0,-s0*SM-s)+1);
  s+=len(line)-before;
  extend(true,s+s1*SM+1);
  const cum=[0];
  for(let m=0;m+3<line.length;m+=2)cum.push(cum[cum.length-1]+Math.hypot(line[m+2]-line[m],line[m+3]-line[m+1]));
  const A0=s+s0*SM, A1=s+s1*SM, out=[];
  const pt=t=>{
    t=Math.max(0,Math.min(cum[cum.length-1],t));
    let q=0; while(q<cum.length-2&&cum[q+1]<t)q++;
    const f=(t-cum[q])/((cum[q+1]-cum[q])||1);
    return [line[q*2]+(line[q*2+2]-line[q*2])*f,line[q*2+1]+(line[q*2+3]-line[q*2+1])*f];
  };
  let p_=pt(A0); out.push(p_[0],p_[1]);
  for(let q=1;q<cum.length-1;q++)if(cum[q]>A0&&cum[q]<A1)out.push(line[q*2],line[q*2+1]);
  p_=pt(A1); out.push(p_[0],p_[1]);
  return out;
}
/* Контур для кликов: занятое место, но не больше 300 фигур — самые крупные.
   Иначе у фавел Мега-Блоков путь выходил в полмегабайта и SVG тормозил. */
function siteOutline(St){
  let polys=St.cl;
  if(polys.length>300){
    const area=p=>{let x0=1e9,y0=1e9,x1=-1e9,y1=-1e9;
      for(let i=0;i<p.length;i+=2){if(p[i]<x0)x0=p[i]; if(p[i]>x1)x1=p[i]; if(p[i+1]<y0)y0=p[i+1]; if(p[i+1]>y1)y1=p[i+1];}
      return (x1-x0)*(y1-y0);};
    polys=polys.map(p=>[area(p),p]).sort((a,b)=>b[0]-a[0]).slice(0,300).map(q=>q[1]);
  }
  let d='';
  for(const p of polys){
    d+='M'+p[0].toFixed(2)+' '+p[1].toFixed(2);
    for(let i=2;i<p.length;i+=2)d+='L'+p[i].toFixed(2)+' '+p[i+1].toFixed(2);
    d+='Z';
  }
  return d;
}

/* Площадки в поле зрения строятся заранее — до того, как город расставит
   дома (lmNear должен знать занятое). За кадр — не дольше 40 мс. */
function sitesEnsure(){
  if(k<1.2)return;
  const m=8, x0=(-tx)/k-m, y0=(-ty)/k-m, x1=(cw-tx)/k+m, y1=(ch-ty)/k+m;
  const t0=performance.now();
  for(const St of SITEL){
    if(St.built||k<St.k0*0.7)continue;
    const B=St.bb; if(B[2]<x0||B[0]>x1||B[3]<y0||B[1]>y1)continue;
    siteBuild(St);
    if(performance.now()-t0>40){apply(); break;}
  }
}
/* Занято ли место площадкой — чтобы процедурная застройка не лезла внутрь. */
function lmNear(x,y,pad){
  const arr=SITEBK.get(Math.floor(x/ART)*100000+Math.floor(y/ART));
  if(!arr)return false;
  for(const St of arr){
    const mk=St.mk; if(!mk)continue;
    if(maskAt(mk,x,y)&8)return true;
    if(pad&&((maskAt(mk,x-pad,y)|maskAt(mk,x+pad,y)|maskAt(mk,x,y-pad)|maskAt(mk,x,y+pad))&8))return true;
  }
  return false;
}
const siteVis=St=>St.type==='corp'?(St.kind==='police'?S.police:S.corps):S.pois;
function drawLandmarks(){
  if(k<1.2)return;
  const vis=[];
  for(const St of SITEL){
    if(!St.built||k<St.k0)continue;
    const B=St.bb; if(B[2]<vx0||B[0]>vx1||B[3]<vy0||B[1]>vy1)continue;
    vis.push(St);
  }
  if(!vis.length)return;
  const lod=k>=22?3:k>=12?2:k>=6?1:0;
  ctx.save();
  ctx.translate(tx,ty); ctx.scale(k,k);
  ctx.lineJoin='round';
  for(let L=0;L<9;L++){
    if(L===5){ctx.fillStyle='rgba(5,2,14,.44)'; for(const St of vis)ctx.fill(St.shd); continue;}
    for(const St of vis)for(const b of St.lay[L]){
      if(b.lod>lod)continue;
      ctx.globalAlpha=b.a;
      if(b.lw){
        ctx.strokeStyle=b.c; ctx.lineWidth=Math.max(b.lw,b.min/k); ctx.lineCap=b.cap;
        if(b.dash)ctx.setLineDash(b.dash);
        ctx.stroke(b.p);
        if(b.dash)ctx.setLineDash([]);
      }else{ctx.fillStyle=b.c; ctx.fill(b.p);}
    }
  }
  ctx.lineCap='butt';
  if(k<12){                                      // издали — мягкий ореол, чтобы точку было видно в застройке
    ctx.globalAlpha=0.28; ctx.lineWidth=5/k;
    for(const St of vis){if(!siteVis(St))continue; ctx.strokeStyle=St.kc; ctx.stroke(St.key);}
  }
  ctx.globalAlpha=0.9; ctx.lineWidth=1.4/k;
  for(const St of vis){if(!siteVis(St))continue; ctx.strokeStyle=St.kc; ctx.stroke(St.key);}
  ctx.globalAlpha=1;
  ctx.restore();
}
/* Контуры площадок для интерактивного слоя: заполняются, когда площадка построена. */
function lmSVG(){
  return SITEL.map(St=>{
    const kc=St.type==='poi'?'k-poi':St.kind==='police'?'k-police':'k-corp';
    return `<path class="lm ${kc}" data-t="${St.type}" data-id="${St.id}" d="${St.built?siteOutline(St):''}"/>`;
  }).join('');
}

/* ── заготовки: из них собраны площадки ──────────────────────────────
   Все размеры — метры. Заготовка рисует вокруг своей точки с доворотом r
   (градусы), поэтому её можно ставить в любом месте площадки. */
smat('rib',7,'rgba(12,8,22,.38)',{min:0.4,cap:'butt'});
smat('cars',7,'#8a86a0'); smat('cars2',7,'#c05a5a'); smat('cars3',7,'#4f7fbf');
function kAt(g,x,y,r,fn){g.push(); g.move(x,y,r||0); fn(); g.pop();}
/* цех: корпус, рёбра кровли, вентиляция */
function kHall(g,x,y,w,h,o){
  o=o||{};
  let ok=false;
  kAt(g,x,y,o.r,()=>{
    ok=g.rect(0,0,w,h,o.m||'ind',{H:o.H||14,key:o.key,lod:o.lod,free:o.free,wet:o.wet,sea:o.sea});
    if(!ok)return;
    if(o.ribs!==0){
      const along=w>=h, L=along?w:h, n=Math.floor(L/(o.rib||16));
      for(let i=1;i<n;i++){
        const t=-L/2+L*i/n;
        g.line(along?[t,-h/2+2,t,h/2-2]:[-w/2+2,t,w/2-2,t],'rib',0.9,{lod:2});
      }
    }
    if(o.units)for(let i=0;i<o.units;i++)
      g.rect((g.rnd(i*7+x)-0.5)*w*0.7,(g.rnd(i*7+y+1)-0.5)*h*0.6,6,4,'roof',{lod:2,free:1});
    if(o.solar)g.rect(0,0,w*0.86,h*0.8,'solar',{lod:1,free:1});
  });
  return ok;
}
/* дом или корпус с крышей-вставкой и тенью */
function kBox(g,x,y,w,h,m,H,o){
  o=o||{};
  let ok=false;
  kAt(g,x,y,o.r,()=>{
    ok=g.rect(0,0,w,h,m,{H,key:o.key,lod:o.lod,free:o.free,wet:o.wet,sea:o.sea});
    if(ok&&o.roof!==0&&w>14&&h>14)
      g.rect(0,0,w*0.62,h*0.62,o.roof||'roof',{lod:o.lod===undefined?1:Math.max(1,o.lod),free:1});
  });
  return ok;
}
/* башня: подиум, ствол, венец, площадка для вертолётов */
function kTower(g,x,y,w,h,H,o){
  o=o||{};
  let ok=false;
  kAt(g,x,y,o.r,()=>{
    if(o.pod)g.rect(0,0,o.pod[0],o.pod[1],o.podm||'com',{H:18,free:o.free});
    ok=g.rect(0,0,w,h,o.m||'h3',{H,key:o.key,free:o.free});
    if(!ok)return;
    g.rect(0,0,w*0.7,h*0.7,o.crown||'roof',{lod:1,free:1});
    if(o.heli)kHeli(g,0,0,Math.min(w,h)*0.3);
  });
  return ok;
}
function kHeli(g,x,y,r){
  g.circ(x,y,r,'pad',{free:1,lod:1});
  g.line([x-r*0.35,y-r*0.45,x-r*0.35,y+r*0.45],'rdark',r*0.14,{lod:2});
  g.line([x+r*0.35,y-r*0.45,x+r*0.35,y+r*0.45],'rdark',r*0.14,{lod:2});
  g.line([x-r*0.35,y,x+r*0.35,y],'rdark',r*0.14,{lod:2});
}
/* стоянка: асфальт, разметка мест, машины */
function kLot(g,x,y,w,h,o){
  o=o||{};
  kAt(g,x,y,o.r,()=>{
    if(!g.rect(0,0,w,h,'lot',{claim:1,chk:o.chk===undefined?1:o.chk}))return;
    const rows=Math.floor(h/17);
    for(let j=0;j<rows;j++){
      const yy=-h/2+8.5+j*17;
      g.line([-w/2+3,yy,w/2-3,yy],'mark',0.3,{lod:3});
      for(let i=0;i<Math.floor(w/2.6)-2;i++)if(g.rnd(i*31+j*7+Math.round(x))<(o.fill||0.55)){
        const cx=-w/2+3+i*2.6, m=g.rnd(i*13+j)<0.2?'cars2':g.rnd(i*17+j)<0.2?'cars3':'cars';
        g.rect(cx,yy+(i%2?-2.6:2.6),1.9,4.6,m,{lod:3,free:1});
      }
    }
  });
}
/* деревья вразброс по прямоугольнику */
function kTrees(g,x0,y0,x1,y1,n,o){
  o=o||{};
  for(let i=0;i<n;i++){
    const x=x0+(x1-x0)*g.rnd(i*2+(o.s||0)), y=y0+(y1-y0)*g.rnd(i*2+1+(o.s||0));
    g.circ(x,y,(o.r||4)*(0.7+g.rnd(i+999)*0.6),o.m||'tree',{lod:o.lod===undefined?2:o.lod,chk:1});
  }
}
/* деревья вдоль ломаной; o.off — отступ вбок, o.both — по обе стороны */
function kAlley(g,pts,step,o){
  o=o||{};
  for(let i=0;i+3<pts.length;i+=2){
    const dx=pts[i+2]-pts[i], dy=pts[i+3]-pts[i+1], L=Math.hypot(dx,dy)||1, n=Math.floor(L/step);
    for(let q=0;q<=n;q++){
      const t=q/Math.max(1,n), nx=-dy/L*(o.off||0), ny=dx/L*(o.off||0);
      g.circ(pts[i]+dx*t+nx,pts[i+1]+dy*t+ny,o.r||3.5,o.m||'tree',{lod:o.lod===undefined?2:o.lod,chk:1});
      if(o.both)g.circ(pts[i]+dx*t-nx,pts[i+1]+dy*t-ny,o.r||3.5,o.m||'tree',{lod:o.lod===undefined?2:o.lod,chk:1});
    }
  }
}
/* ограда: o.wall — стена шириной в метрах, o.towers — вышки через o.step м,
   o.gaps — номера рёбер без ограды (ворота), o.close — замкнуть */
function kFence(g,pts,o){
  o=o||{};
  const n=pts.length>>1, gaps=o.gaps||[];
  for(let i=0;i<n;i++){
    if(!o.close&&i===n-1)break;
    if(gaps.indexOf(i)>=0)continue;
    const j=(i+1)%n;
    g.line([pts[i*2],pts[i*2+1],pts[j*2],pts[j*2+1]],o.wall?'wall':'fence',o.wall||1.2,{lod:o.lod===undefined?1:o.lod});
  }
  if(!o.towers)return;
  for(let i=0;i<n;i++){
    if(!o.close&&i===n-1){g.rect(pts[i*2],pts[i*2+1],7,7,o.tm||'grey',{H:14,lod:1,free:1}); break;}
    const j=(i+1)%n, dx=pts[j*2]-pts[i*2], dy=pts[j*2+1]-pts[i*2+1], L=Math.hypot(dx,dy);
    const m=Math.max(1,Math.round(L/(o.step||200)));
    for(let q=0;q<m;q++){
      const x=pts[i*2]+dx*q/m, y=pts[i*2+1]+dy*q/m;
      g.rect(x,y,7,7,o.tm||'grey',{H:14,lod:1,free:1}); g.circ(x,y,1.6,'light',{lod:2,free:1});
    }
  }
}
/* взлётная полоса: покрытие, ось, торцы, рулёжка с соединениями (o.taxi — смещение, м).
   Если поперёк легла дорога OSM, полоса укорачивается до свободного куска —
   как смещённый порог. Возвращает [x, y, длина] того, что поставлено. */
function kRunway(g,x,y,L,W,o){
  o=o||{};
  let sh=0;
  kAt(g,x,y,o.r,()=>{
    if(o.fit!==0){
      const y0=Math.min(-W/2-12,(o.taxi||0)-20), y1=Math.max(W/2+12,(o.taxi||0)+20);
      const blocked=t=>{for(let v=y0;v<=y1+0.1;v+=(y1-y0)/6)if(g.road(t,v))return true; return false;};
      let t0=-L/2, t1=L/2;
      for(let t=0;t<=L/2;t+=10)if(blocked(t)){t1=t-30; break;}
      for(let t=0;t>=-L/2;t-=10)if(blocked(t)){t0=t+30; break;}
      sh=(t0+t1)/2; g.move(sh,0); L=t1-t0;
    }
    if(o.verge!==0)g.rect(0,(o.taxi||0)/2,L+80,W+60+Math.abs(o.taxi||0),o.verge||'grass',{claim:1,occ:1});
    g.rect(0,0,L,W,'runway',{claim:1,occ:1});
    g.line([-L/2+60,0,L/2-60,0],'mark',Math.max(0.9,W*0.02),{dash:'36,24',lod:1});
    for(const s of [-1,1]){
      for(let i=0;i<8;i++){const yy=-W/2+W*(i+0.5)/8; if(Math.abs(yy)<W*0.1)continue;
        g.line([s*(L/2-8),yy,s*(L/2-38),yy],'mark',W*0.045,{lod:1});}
      g.rect(s*(L/2-320),-W*0.28,50,W*0.12,'mark',{lod:2,free:1}); g.rect(s*(L/2-320),W*0.28,50,W*0.12,'mark',{lod:2,free:1});
    }
    g.line([-L/2,-W/2+1,L/2,-W/2+1],'mark',0.9,{lod:2}); g.line([-L/2,W/2-1,L/2,W/2-1],'mark',0.9,{lod:2});
    if(o.taxi){
      const t=o.taxi, tw=Math.max(18,W*0.5);
      g.rect(0,t,L*0.96,tw,'taxi',{claim:1,occ:1});
      g.line([-L*0.48,t,L*0.48,t],'markY',0.7,{lod:2});
      const nc=o.links||5;
      for(let i=0;i<nc;i++){const xx=-L*0.46+L*0.92*i/(nc-1);
        g.rect(xx,t/2,tw,Math.abs(t),'taxi',{claim:1,occ:1});}
    }
  });
  const r=(o.r||0)*DEG;
  return [x+Math.cos(r)*sh,y+Math.sin(r)*sh,L];
}
/* самолёт: фюзеляж, крыло, стабилизатор (нос — по оси x) */
function kPlane(g,x,y,len,span,r,m){
  kAt(g,x,y,r,()=>{
    m=m||'plane';
    g.rect(0,0,len,len*0.085,m,{lod:1,free:1});
    g.poly([len*0.12,-span/2, len*0.02,-span/2, -len*0.12,-len*0.05, -len*0.12,len*0.05,
            len*0.02,span/2, len*0.12,span/2, len*0.04,len*0.05, len*0.04,-len*0.05],m,{lod:1,free:1});
    g.rect(-len*0.43,0,len*0.08,span*0.34,m,{lod:1,free:1});
  });
}
/* стадион: площадь, чаша трибун, поле, кольцо кровли, мачты */
function kStadium(g,x,y,rx,ry,o){
  o=o||{};
  kAt(g,x,y,o.r,()=>{
    g.ell(0,0,rx+45,ry+45,'plaza',{claim:1});
    g.ell(0,0,rx,ry,'stand',{H:o.H||45,key:o.key});
    g.ell(0,0,rx*0.62,ry*0.58,o.field||'dlawn',{free:1});
    if(!o.arena){
      g.rect(0,0,rx*0.86,ry*0.74,o.field||'dlawn',{free:1});
      g.line([0,-ry*0.37,0,ry*0.37],'mark',0.6,{lod:2}); g.ell(0,0,9,9,'mark',{lod:3,free:1});
    }
    if(o.roof!==0)g.ring(0,0,rx,ry,(rx-rx*0.62)*0.8,'roof',{free:1});
    for(let i=0;i<4;i++){const t=(i*90+45)*DEG; g.circ(Math.cos(t)*(rx+16),Math.sin(t)*(ry+16),3,'light',{lod:2,free:1});}
  });
}
/* резервуарный парк: круги в обваловании */
function kTanks(g,x,y,nx,ny,R,o){
  o=o||{};
  const step=R*2+(o.gap||R*0.9);
  kAt(g,x,y,o.r,()=>{
    const W=nx*step, H=ny*step;
    g.rect(0,0,W+8,H+8,'oil',{claim:1});
    g.line([-W/2,-H/2,W/2,-H/2,W/2,H/2,-W/2,H/2],'pipe',1.4,{close:1,lod:1});
    for(let i=0;i<nx;i++)for(let j=0;j<ny;j++){
      if(g.rnd(i*31+j*7+nx)<(o.miss||0))continue;
      const cx=-W/2+step*(i+0.5), cy=-H/2+step*(j+0.5);
      if(g.circ(cx,cy,R,'tank',{H:R*0.6}))g.circ(cx,cy,R*0.55,'roof',{lod:2,free:1});
    }
  });
}
/* штабели контейнеров рядами */
function kStacks(g,x,y,w,h,o){
  o=o||{};
  const C=['c0','c1','c2','c3','c4'];
  kAt(g,x,y,o.r,()=>{
    if(o.ground!==0)g.rect(0,0,w,h,'apron',{claim:1});
    const bw=o.bw||12.5, bl=o.bl||62;
    let row=0;
    for(let yy=-h/2+bw/2+5;yy<h/2-bw/2;yy+=bw+(row++%2?18:4))
      for(let xx=-w/2+bl/2+6;xx<w/2-bl/2;xx+=bl+8)
        if(g.rnd(Math.round(xx*7+yy*13))>0.12)
          g.rect(xx,yy,bl,bw,C[Math.floor(g.rnd(Math.round(xx+yy*3))*5)],{lod:1,free:1,H:8});
  });
}
/* причальный кран: ноги на причале, стрела над водой (dir — куда вода по y: 1 или −1) */
function kCrane(g,x,y,ang,o){
  o=o||{};
  const m=o.m||'crane';
  kAt(g,x,y,ang,()=>{                                     // ось x — к воде
    g.line([0,-9,0,9],m,2.2,{lod:1}); g.line([-16,-9,-16,9],m,2.2,{lod:1});
    g.line([-32,0,o.reach||55,0],m,3,{lod:0});
  });
}
/* краны вдоль любой кромки воды в прямоугольнике: точка суши, у которой вода
   ближе 32 м, получает кран стрелой к воде; краны не ближе gap друг к другу */
function kEdgeCranes(g,x0,y0,x1,y1,o){
  o=o||{};
  const gap=o.gap||85, got=[], D=[[1,0],[0,1],[-1,0],[0,-1],[0.7,0.7],[-0.7,0.7],[0.7,-0.7],[-0.7,-0.7]];
  for(let y=y0;y<=y1;y+=18)for(let x=x0;x<=x1;x+=18){
    if(!g.land(x,y)||g.road(x,y))continue;
    let best=null;
    for(const [dx,dy] of D){const t=g.shore(x,y,dx,dy,32); if(t>0&&(!best||t<best[0]))best=[t,dx,dy];}
    if(!best||best[0]<12)continue;
    if(got.some(p=>Math.hypot(p[0]-x,p[1]-y)<gap))continue;
    if(o.mask&&!o.mask(x,y))continue;
    got.push([x,y]);
    kCrane(g,x,y,Math.atan2(best[2],best[1])/DEG,{m:o.m,reach:o.reach||50});
  }
  return got.length;
}
/* корабль: корпус с острым носом, надстройка, контейнеры */
function kShip(g,x,y,L,W,r,o){
  o=o||{};
  kAt(g,x,y,r,()=>{
    if(!g.poly([-L/2,-W/2, L/2-W*1.1,-W/2, L/2,0, L/2-W*1.1,W/2, -L/2,W/2],'ship',{sea:!o.free&&!o.water,water:o.water,free:o.free,H:12}))return;
    g.rect(-L/2+L*0.1,0,L*0.08,W*0.9,'rwhite',{lod:1,free:1});
    if(o.cargo!==0){const C=['c0','c1','c2','c3','c4'];
      for(let i=0;i<Math.floor(L*0.68/14);i++)g.rect(-L/2+L*0.22+i*14,0,12,W*0.82,C[(i*7+Math.round(Math.abs(x)))%5],{lod:2,free:1});}
  });
}
/* теплица: стекло и коньки */
function kGreen(g,x,y,w,h,o){
  o=o||{};
  let ok=false;
  kAt(g,x,y,o.r,()=>{
    ok=g.rect(0,0,w,h,o.m||'glass',{H:6,key:o.key,lod:o.lod});
    if(!ok)return;
    const n=Math.floor(w/9);
    for(let i=1;i<n;i++){const t=-w/2+w*i/n; g.line([t,-h/2+1,t,h/2-1],'rcyan',0.5,{lod:2});}
  });
  return ok;
}
/* купол: стекло, рёбра */
function kDome(g,x,y,R,o){
  o=o||{};
  if(!g.circ(x,y,R,o.m||'dome',{H:R*0.5,key:o.key}))return false;
  for(let i=0;i<6;i++){const t=i*30*DEG;
    g.line([x-Math.cos(t)*R,y-Math.sin(t)*R,x+Math.cos(t)*R,y+Math.sin(t)*R],'rcyan',0.6,{lod:2});}
  g.circ(x,y,R*0.55,'rcyan',{lod:3,free:1});
  return true;
}
/* лачуги, навесы, контейнеры-дома — вразброс */
function kShacks(g,x0,y0,x1,y1,n,o){
  o=o||{};
  for(let i=0;i<n;i++){
    const x=x0+(x1-x0)*g.rnd(i*3+(o.s||0)), y=y0+(y1-y0)*g.rnd(i*3+1+(o.s||0));
    const w=(o.w||7)*(0.6+g.rnd(i*3+2)*0.8), h=(o.h||5)*(0.6+g.rnd(i*5+3)*0.8);
    const m=o.m||(g.rnd(i*11)<0.22?'tarp':g.rnd(i*13)<0.15?'wreck':'shack');
    g.rect(x,y,w,h,m,{r:(g.rnd(i*7)-0.5)*40,lod:o.lod===undefined?1:o.lod,wet:o.wet});
  }
}
/* обвалованный склад боеприпасов: земляной холм, бетонный торец с воротами */
function kIgloo(g,x,y,r){
  kAt(g,x,y,r,()=>{
    if(!g.rect(0,0,24,16,'mound',{H:4,chk:1}))return;
    g.rect(13,0,3,10,'dconc',{lod:2,free:1});
  });
}
/* беговая дорожка с футбольным полем */
function kOval(g,x,y,o){
  o=o||{};
  kAt(g,x,y,o.r,()=>{
    if(!g.ell(0,0,88,52,'track',{chk:1}))return;
    g.ell(0,0,74,38,'dlawn',{free:1});
    g.rect(0,0,60,76,'dlawn',{free:1});
  });
}
/* Полоса между настоящими порогами (широта, долгота). Если поперёк легла
   дорога OSM, полоса укорачивается до свободного куска — как смещённый порог. */
function kRunwayLL(g,a,b,W,o){
  const A=g.at(a[0],a[1]), B=g.at(b[0],b[1]), r=Math.atan2(B[1]-A[1],B[0]-A[0])/DEG;
  const q=kRunway(g,(A[0]+B[0])/2,(A[1]+B[1])/2,Math.hypot(B[0]-A[0],B[1]-A[1]),W,Object.assign({},o||{},{r}));
  return [q[0],q[1],q[2],r];
}
/* Плотная укладка корпусов по свободным клеткам прямоугольника (дороги OSM
   и уже поставленное на площадке обходятся): fn(x,y,w,h,номер). */
function kPack(g,x0,y0,x1,y1,cell,o,fn){
  o=o||{};
  const nx=Math.floor((x1-x0)/cell), ny=Math.floor((y1-y0)/cell), F=new Uint8Array(nx*ny);
  for(let i=0;i<nx;i++)for(let j=0;j<ny;j++){
    const cx=x0+(i+0.5)*cell, cy=y0+(j+0.5)*cell;
    F[j*nx+i]=(g.free(cx,cy,cell,cell)&&!g.occ(cx,cy,cell,cell,0,o.margin||6)&&(!o.mask||o.mask(cx,cy)))?1:0;
  }
  if(SITEDBG){let f=0; for(let i=0;i<F.length;i++)f+=F[i]; SITEDBG.push([g.id,'PACK',f+'/'+F.length]);}
  let n=0;
  for(let j=0;j<ny;j++)for(let i=0;i<nx;i++){
    if(!F[j*nx+i])continue;
    const mw=Math.max(1,Math.round((o.maxw||3)*(0.5+0.5*g.rnd(n*7+i)))), mh=Math.max(1,Math.round((o.maxh||2)*(0.5+0.5*g.rnd(n*7+j+3))));
    let w=1; while(w<mw&&i+w<nx&&F[j*nx+i+w])w++;
    let h=1;
    grow: while(h<mh&&j+h<ny){for(let q=0;q<w;q++)if(!F[(j+h)*nx+i+q])break grow; h++;}
    for(let a=0;a<w;a++)for(let b=0;b<h;b++)F[(j+b)*nx+i+a]=0;
    if(o.skip&&g.rnd(n*13+5)<o.skip){n++; continue;}
    const cx=x0+(i+w/2)*cell, cy=y0+(j+h/2)*cell;
    if(o.ground)g.rect(cx,cy,w*cell,h*cell,o.ground);
    fn(cx,cy,w*cell-(o.gap===undefined?18:o.gap),h*cell-(o.gap===undefined?18:o.gap),n++);
  }
}
/* ограда по выпуклой оболочке всего поставленного: где поперёк дорога OSM
   или вода — разрыв (ворота, берег); o.towers — вышки на углах */
function kPerimeter(g,m,o){
  o=o||{};
  const H=g.hull(m), n=H.length>>1; if(n<3)return;
  let run=null;
  const flush=()=>{if(run&&run.length>=4)g.line(run,o.wall?'wall':'fence',o.wall||1.2,{lod:1}); run=null;};
  for(let i=0;i<n;i++){
    const j=(i+1)%n, x0=H[i*2], y0=H[i*2+1], x1=H[j*2], y1=H[j*2+1], q=Math.max(1,Math.ceil(Math.hypot(x1-x0,y1-y0)/20));
    for(let s=0;s<=q;s++){
      const x=x0+(x1-x0)*s/q, y=y0+(y1-y0)*s/q;
      if(g.road(x,y)||(!o.wet&&!g.land(x,y))){flush(); continue;}
      if(!run)run=[x,y]; else run.push(x,y);
    }
  }
  flush();
  if(o.towers)for(let i=0;i<n;i++){const x=H[i*2], y=H[i*2+1];
    if(!g.road(x,y)&&g.land(x,y)){g.rect(x,y,7,7,o.tm||'grey',{H:14,lod:1,free:1}); g.circ(x,y,1.6,'light',{lod:2,free:1});}}
}
smat('grass',0,'#252d1c'); smat('aquaf',0,'#0f2f3b'); smat('steel',0,'#1e2029');
/* точки окружности радиуса R (для колец дорог) */
function ringPts(x,y,R,n){const o=[]; for(let i=0;i<n;i++){const t=i/n*2*Math.PI; o.push(x+Math.cos(t)*R,y+Math.sin(t)*R);} return o;}
/* многоугольник из точек карты */
function llPoly(g,ll){const o=[]; for(const [la,lo] of ll){const p=g.at(la,lo); o.push(p[0],p[1]);} return o;}

/* ═══ площадки по точкам ══════════════════════════════════════════════
   r — радиус площадки, м; a — угол оси в градусах (нет — по уличной сетке);
   at — якорь, если площадка стоит не там, где булавка; k0 — с какого
   масштаба видна. Координаты настоящих объектов — в комментариях. */
const SITES={};

/* Онтэрио: главный авиахаб ARMACHAM на месте аэропорта ONT. Полосы — по
   настоящим порогам: 8L/26R 3718×46 м и 8R/26L 3109×46 м, курс 090° истинный. */
SITES['armacham-ontario']={r:2700,a:0,k0:1.6,b(g){
  const ny=g.at(34.05689,-117.60269)[1], sy=g.at(34.05500,-117.59950)[1];
  g.rect(0,(ny+sy)/2+20,4100,sy-ny+300,'grass');                 // лётное поле
  const ay=ny-125-150;
  g.rect(-100,ay,3300,250,'apron',{occ:1});                      // перрон грузовых шаттлов
  kRunwayLL(g,[34.05688,-117.62282],[34.05690,-117.58256],46,{taxi:-125,links:7,verge:0});
  kRunwayLL(g,[34.05500,-117.61600],[34.05500,-117.58300],46,{verge:0});
  for(let i=0;i<28;i++){
    const x=-1650+i*118, y=ay+(i%2?-62:58);
    if(i%3===1)g.poly([x+28,y, x-18,y-22, x-26,y-22, x-26,y+22, x-18,y+22],'plane',{lod:1,free:1});  // шаттл — дельта
    else kPlane(g,x,y,70,64,i%2?90:-90);
  }
  kTower(g,-100,ay-150,24,24,95,{m:'hglass',key:1});             // диспетчерская
  kPack(g,-1950,ay-245,1950,ay-130,112,{maxw:4,maxh:1,gap:22,ground:'pave'},(x,y,w,h)=>kHall(g,x,y,w,h,{m:'logi',H:22,units:6}));
  kPack(g,-1700,sy+90,1700,sy+380,110,{maxw:2,maxh:2,gap:30,ground:'pave'},(x,y,w,h,i)=>{
    if(i%5===3)kTanks(g,x,y,2,2,Math.min(w,h)/5);
    else kHall(g,x,y,w,h,{m:'hangar',H:30,rib:12});
  });
  g.base(70,'base0');
  kPerimeter(g,60,{towers:1});
}};

/* Бербанк: авиазаводы ARMACHAM и TESCLER на месте старых цехов Lockheed.
   Полосы аэропорта BUR — по настоящим порогам: 15/33 2099 м, 08/26 1768 м.
   Вокруг — сборочные корпуса и гигантские сортировочные центры. */
SITES['aviation-nw']={r:1900,a:0,k0:1.8,b(g){
  g.poly(llPoly(g,[[34.2138,-118.3622],[34.2138,-118.3580],[34.1995,-118.3478],[34.1958,-118.3478],
    [34.1925,-118.3532],[34.1925,-118.3572],[34.1962,-118.3712],[34.1998,-118.3712]]),'grass');
  const R1=kRunwayLL(g,[34.212345,-118.360461],[34.193905,-118.355370],46,{taxi:110,links:5,verge:0});
  kRunwayLL(g,[34.197911,-118.369143],[34.197650,-118.349960],46,{taxi:-95,links:4,verge:0});
  // сборка: к востоку от длинной полосы — ARMACHAM (серо-синие), к югу — TESCLER (белые, красная полоса)
  let main=false;
  kPack(g,250,-1350,1500,250,130,{maxw:4,maxh:2,gap:26},(x,y,w,h,i)=>{
    const ok=kHall(g,x,y,w,h,{m:i%3===2?'white':'hangar',H:34,rib:20,key:!main&&w>300});
    if(ok&&w>300)main=true;
    if(ok&&i%3===2)g.rect(x,y,w,8,'rred',{free:1,lod:1});
    if(ok&&w>200&&h>100)kPlane(g,x,y+h/2+40,62,58,0);
  });
  kPack(g,-1700,380,1600,1400,120,{maxw:5,maxh:2,gap:24},(x,y,w,h)=>kHall(g,x,y,w,h,{m:'logi',H:18,units:8}));
  kPack(g,-1700,-1400,-120,120,110,{maxw:3,maxh:2,gap:22,skip:0.15},(x,y,w,h)=>kHall(g,x,y,w,h,{m:'logi',H:16}));
  g.base(50,'base0');
  kPerimeter(g,50,{});
}};

/* CalGuard на авиабазе Марч: полоса 14/32 — 4054×61 м по настоящим порогам,
   перрон с транспортниками, ангары, казармы, автопарк, вертолётные площадки. */
SITES.calguard={r:2800,a:0,k0:1.8,at:[33.8807,-117.2594],b(g){
  const R=kRunwayLL(g,[33.896431,-117.270636],[33.864994,-117.248281],61,{taxi:-170,links:6});
  g.push(); g.move(R[0],R[1],R[3]);                       // ось полосы: x — к югу-юго-востоку
  g.rect(-200,-420,2600,330,'apron',{occ:1});
  for(let i=0;i<14;i++)kPlane(g,-1350+i*200,-400+(i%2?55:-55),53,52,i%2?90:-90);   // транспортники
  for(let i=0;i<5;i++)kHall(g,-1300+i*620,-690,260,120,{m:'hangar',H:32,rib:14});
  kTower(g,300,-660,20,20,45,{m:'hglass'});
  for(let i=0;i<12;i++)kHeli(g,1200+(i%4)*45,-860-Math.floor(i/4)*45,14);
  g.pop();
  // гарнизон к востоку от лётного поля: штаб, плац, казармы, автопарки
  let hq=false;
  kPack(g,350,-1900,1350,900,75,{maxw:3,maxh:1,gap:18},(x,y,w,h,i)=>{
    if(!hq&&w>140){hq=kBox(g,x,y,w,h*0.8,'stone',22,{key:1}); if(hq)return;}
    if(i%4===1){g.rect(x,y,w,h,'apron'); for(let q=0;q<Math.floor(w/9);q++)g.rect(x-w/2+5+q*9,y,5,10,'mil',{lod:2,free:1});}
    else if(i%9===4)g.rect(x,y,w,h,'dconc');
    else kBox(g,x,y,w,h*0.55,'mil',12,{roof:'milr'});
  });
  g.base(60,'mildirt');
  kPerimeter(g,70,{towers:1});
}};

/* Уайтмен в Пакойме: короткая полоса 12/30 (1256 м по настоящим порогам) —
   ворота контрабанды с севера; вокруг — ряды ангаров, дворы с фурами,
   блокпост ЧВК и мастерские. */
SITES.pacoima={r:1100,a:0,k0:2.6,b(g){
  const R=kRunwayLL(g,[34.26353,-118.41793],[34.25502,-118.40893],23,{taxi:-55,links:4,verge:'dirt'});
  g.push(); g.move(R[0],R[1],R[3]);
  for(let i=0;i<9;i++)kHall(g,-480+i*110,-115,90,22,{m:'hangar',H:6,rib:8});   // ряды Т-ангаров
  for(let i=0;i<6;i++)kHall(g,-420+i*150,-160,120,22,{m:'hangar',H:6,rib:8});
  kPlane(g,-200,-80,14,13,0); kPlane(g,90,-78,12,12,180); kPlane(g,300,-82,20,19,0);
  kTanks(g,560,-130,3,1,8);
  g.pop();
  kPack(g,-650,-450,700,520,60,{maxw:3,maxh:2,gap:16,skip:0.35},(x,y,w,h,i)=>{
    if(i%3===0){g.rect(x,y,w,h,'dirt'); kFence(g,[x-w/2,y-h/2,x+w/2,y-h/2,x+w/2,y+h/2,x-w/2,y+h/2],{close:1,wall:2.5});
      for(let q=0;q<Math.floor(w/22);q++)g.rect(x-w/2+12+q*22,y,6,16,'c'+(q%5),{lod:2,free:1});}
    else kHall(g,x,y,w,h*0.7,{m:'ind',H:9,rib:10});
  });
  kBox(g,R[0]-300,R[1]+120,26,18,'grey',8,{key:1});      // блокпост ЧВК у ворот
  g.base(40,'dirt');
}};

/* Аэрокосмическое ARMACHAM — на бывшей авиабазе Нортон (аэропорт SBD):
   полоса 06/24 3048×61 м по настоящим порогам, сборочные корпуса,
   башня вертикальной сборки и огневой стенд на восточном краю. */
SITES['armacham-sb']={r:2200,a:0,k0:1.8,at:[34.0953,-117.2349],b(g){
  const R=kRunwayLL(g,[34.0907547,-117.2504371],[34.0999559,-117.2193164],61,{taxi:-160,links:6});
  g.push(); g.move(R[0],R[1],R[3]);
  g.rect(0,-200,3400,760,'grass');
  g.rect(-300,-330,2200,220,'apron',{occ:1});
  for(let i=0;i<9;i++)kPlane(g,-1250+i*230,-330,64,58,90);
  kHall(g,-650,-640,620,300,{m:'hangar',H:48,rib:24,key:1});   // главный сборочный корпус
  kHall(g,40,-610,420,240,{m:'hangar',H:40,rib:20});
  kHall(g,560,-590,300,200,{m:'white',H:36,rib:18});
  kTower(g,960,-620,46,46,120,{m:'hwhite'});                 // башня вертикальной сборки
  g.rect(1700,-120,90,60,'dconc',{H:20}); g.rect(1700,-40,30,100,'ash',{free:1});  // огневой стенд
  g.pop();
  kPack(g,-1800,-1300,1800,-500,100,{maxw:4,maxh:2,gap:22,skip:0.1},(x,y,w,h)=>kHall(g,x,y,w,h,{m:'arm',H:18}));
  g.base(60,'base0');
  kPerimeter(g,60,{towers:1});
}};

/* BAEC в долине Санта-Инес: полоса 3 км на курсе 080° (как у соседнего
   аэродрома Санта-Инес — 08/26), ангары частных джетов, испытательный
   центр и логистический хаб снабжения северных форпостов. */
SITES.baec={r:2000,a:hdg(80),k0:1.8,b(g){
  g.rect(0,180,3500,700,'grass');
  const R=kRunway(g,0,330,3000,45,{taxi:-120,links:6,verge:0});
  g.rect(0,90,2400,150,'apron',{occ:1});
  for(let i=0;i<10;i++){kHall(g,-1050+i*230,-30,90,70,{m:'hangar',H:14,rib:10}); kPlane(g,-1050+i*230,60,26,22,-90);}
  let k1=false;
  kPack(g,-1600,-600,-600,-90,90,{maxw:3,maxh:2,gap:20},(x,y,w,h)=>{const ok=kHall(g,x,y,w,h,{m:'white',H:20,key:!k1}); if(ok)k1=true;});
  kPack(g,700,-650,1700,-90,100,{maxw:4,maxh:2,gap:22},(x,y,w,h)=>kHall(g,x,y,w,h,{m:'logi',H:16,units:5}));
  kTower(g,0,-110,18,18,40,{m:'hglass'});
  kTanks(g,1450,140,3,2,9);
  g.base(60,'base0');
  kPerimeter(g,60,{});
}};

/* Гетти-центр: павильоны из травертина на хребте, круглый сад, круглый
   Исследовательский институт, канатный трамвай вниз к стоянке у 405-й.
   Настоящий музей — 34.0780 −118.4741, нижняя станция — у Сепульведы. */
SITES.getty={r:1300,a:0,k0:3,b(g){
  g.poly(llPoly(g,[[34.0756,-118.4740],[34.0766,-118.4792],[34.0791,-118.4792],[34.0815,-118.4770],
    [34.0866,-118.4772],[34.0866,-118.4744],[34.0815,-118.4727],[34.0790,-118.4719],[34.0764,-118.4722]]),'scrub');
  const A=(la,lo)=>g.at(la,lo);
  const m=A(34.0781,-118.4742), ar=A(34.0794,-118.4747), gr=A(34.0779,-118.4769),
        cg=A(34.0772,-118.4757), cc=A(34.0763,-118.4737), lo_=A(34.0855,-118.4757);
  g.poly(llPoly(g,[[34.0772,-118.4730],[34.0772,-118.4753],[34.0798,-118.4756],[34.0802,-118.4735],[34.0790,-118.4728]]),'dplaza',{claim:1});
  // музей: павильоны вокруг двора с фонтаном
  g.rect(m[0],m[1],70,40,'dplaza',{free:1}); g.rect(m[0],m[1]+4,40,10,'pool',{free:1,lod:1});
  kBox(g,m[0]-12,m[1]-46,46,34,'trav',18,{key:1}); kBox(g,m[0]+52,m[1]-14,36,44,'trav',18,{key:1});
  kBox(g,m[0]+44,m[1]+44,40,36,'trav',18,{key:1}); kBox(g,m[0]-4,m[1]+52,44,30,'trav',18,{key:1});
  kBox(g,m[0]-56,m[1]+8,34,48,'trav',18,{key:1});
  g.circ(m[0]-34,m[1]-40,17,'trav',{H:20,key:1});         // вестибюль-ротонда
  g.rect(ar[0],ar[1],90,55,'dplaza',{free:1});
  kBox(g,ar[0]+8,ar[1]-24,22,12,'stone',8);               // верхняя станция трамвая
  kBox(g,ar[0]+70,ar[1]+2,56,26,'trav',16);               // восточный корпус
  kBox(g,ar[0]+30,ar[1]-60,64,24,'trav',14);              // северный корпус
  g.circ(ar[0]+66,ar[1]-46,18,'trav',{H:14});             // аудитория
  // Исследовательский институт — кольцо с круглым двором
  g.ring(gr[0],gr[1],34,34,18,'trav',{H:16,key:1}); g.circ(gr[0],gr[1],14,'dlawn',{free:1});
  kBox(g,gr[0]+44,gr[1]-6,40,16,'trav',12);
  // Центральный сад: бассейн с лабиринтом азалий и зигзаг дорожки
  g.circ(cg[0],cg[1],26,'pond'); g.circ(cg[0],cg[1],20,'tree',{lod:1,free:1}); g.circ(cg[0],cg[1],13,'pond',{lod:1,free:1});
  g.circ(cg[0],cg[1],7,'tree',{lod:2,free:1});
  g.line([m[0]-40,m[1]+30,cg[0]+40,cg[1]-30,cg[0]+10,cg[1]-12,cg[0]+34,cg[1]+2,cg[0]+6,cg[1]+18],'path',2.4,{lod:2});
  // сад кактусов на мысу
  g.circ(cc[0],cc[1],24,'dsand'); kTrees(g,cc[0]-18,cc[1]-18,cc[0]+18,cc[1]+18,14,{m:'palm',r:2,lod:3});
  // трамвай вниз к стоянке и гараж
  g.line([ar[0]+8,ar[1]-30,lo_[0]+10,lo_[1]+20],'tram',3.2,{lod:0});
  kBox(g,lo_[0],lo_[1],70,24,'stone',8);
  kBox(g,lo_[0]-10,lo_[1]-70,130,80,'conc',14,{roof:'lot'});
  kTrees(g,m[0]-260,m[1]-200,m[0]+150,m[1]+180,60,{r:5,s:7});
}};

/* Эпицентр 2088 года: бетонная заплата над воронкой с деформационными
   швами, посты дозиметристов по кромке, вокруг — квартал, отстроенный
   заново кольцами и лучами: дешёвые пятиэтажки на дешёвой земле. */
SITES.nuke={r:1350,a:0,k0:2.2,b(g){
  g.circ(0,0,1190,'poor');
  g.circ(0,0,470,'cap',{key:1});
  for(let t=-450;t<=450;t+=50){const h=Math.sqrt(470*470-t*t)-8; if(h<20)continue;
    g.line([t,-h,t,h],'rib',0.9,{lod:1}); g.line([-h,t,h,t],'rib',0.9,{lod:1});}
  for(let i=0;i<10;i++){
    const a=g.rnd(i)*2*Math.PI, r0=40+g.rnd(i+20)*260, L=60+g.rnd(i+40)*120;
    let x=Math.cos(a)*r0, y=Math.sin(a)*r0; const pts=[x,y];
    for(let q=0;q<4;q++){const b=a+(g.rnd(i*9+q)-0.5)*1.4; x+=Math.cos(b)*L/4; y+=Math.sin(b)*L/4; pts.push(x,y);}
    g.line(pts,'rdark',1.4,{lod:2});
  }
  g.circ(0,0,30,'dconc',{H:5}); g.circ(0,0,10,'markY',{lod:1,free:1});
  for(let i=0;i<8;i++){const a=(i*45+22)*DEG;
    kBox(g,Math.cos(a)*492,Math.sin(a)*492,12,9,'grey',6,{r:i*45+22});
    g.circ(Math.cos(a)*492,Math.sin(a)*492,2.5,'markY',{lod:2,free:1});}
  for(const R of [505,700,900,1100])g.line(ringPts(0,0,R,72),'road',R===505?14:10,{close:1});
  for(let i=0;i<12;i++){const a=(i*30+15)*DEG;
    g.line([Math.cos(a)*505,Math.sin(a)*505,Math.cos(a)*1190,Math.sin(a)*1190],'road',10);}
  for(const R of [600,800,1000])for(const dr of [-66,-33,0,33,66]){
    const RR=R+dr, n=Math.floor(2*Math.PI*RR/70);
    for(let i=0;i<n;i++){
      const a=(i+0.5)/n*2*Math.PI, d=(((a/DEG-15)%30)+30)%30;
      if(d<4||d>26)continue;
      kBox(g,Math.cos(a)*RR,Math.sin(a)*RR,58,14,(i+R/100)%5?'low':'stucco',15,{r:a/DEG+90,roof:0});
    }
  }
}};

/* ── порты ───────────────────────────────────────────────────────────
   Причал — там, где вода: краны ставятся по настоящей кромке (kEdgeCranes),
   насыпные терминалы стоят в море, склады — на суше. */
smat('kawara',4,'#4f566b'); smat('cot0',4,'#c76b8f'); smat('cot1',4,'#4fb3a6'); smat('cot2',4,'#d6b24a');
smat('cot3',4,'#8e7fd6'); smat('fill',0,'#2e2d36');
/* направление берега: две пробы на юг от линии y0 — угол линии берега, градусы */
function coastAngle(g,x0,x1,y0,dy){
  const a=g.shore(x0,y0,0,dy||1,4000), b=g.shore(x1,y0,0,dy||1,4000);
  if(a<0||b<0)return 0;
  return Math.atan2((y0+b*(dy||1))-(y0+a*(dy||1)),x1-x0)/DEG;
}

/* Порт-Уэнеми, 2121: старый ковш (Wharf 1–3) и зона свободной торговли —
   склады с неоном, очереди фур, поле привозных машин. К северу от ковша
   прорыт новый бассейн 300×1200 м; по его берегам — терминалы XIMEI
   (запад) и ANG-KAN (восток), «два дракона» бок о бок. */
SITES.hueneme={r:1300,a:0,k0:2.4,b(g){
  for(let i=0;i<5;i++)for(let j=0;j<4;j++){
    const x=120+i*100, y=-200+j*150;
    if(kHall(g,x,y,82,110,{m:'logi',H:12}))g.line([x-41,y-55,x+41,y-55],'neonl',2,{lod:1});
  }
  kLot(g,350,420,420,90,{fill:0.8});                     // машины с кораблей — Уэнеми возит авто
  g.rect(565,0,40,700,'apron');                           // очередь фур к таможне
  for(let i=0;i<14;i++)g.rect(565,-320+i*48,8,22,'grey',{lod:2,free:1});
  kBox(g,600,-380,40,30,'neony',8,{key:1});               // таможня
  kEdgeCranes(g,-650,-250,80,420,{gap:90,reach:42});
  g.base(30,'base0');
}};
/* новый бассейн — общий для двух терминалов: широта 34.1547…34.1655, долгота −119.2101…−119.2068 */
const HNB=[34.1547,34.1655,-119.2101,-119.2068];
SITES['ximei-oxnard']={r:1300,a:0,k0:2.4,at:[34.1600,-119.2140],b(g){
  const p0=g.at(HNB[1],HNB[2]), p1=g.at(HNB[0],HNB[3]);   // северо-запад и юго-восток бассейна
  g.rect((p0[0]+p1[0])/2,(p0[1]+p1[1])/2,p1[0]-p0[0],p1[1]-p0[1]+60,'basin',{claim:1});
  const xw=p0[0], yc=(p0[1]+p1[1])/2, H=p1[1]-p0[1];
  g.rect(xw-340,yc,680,H,'apron',{claim:1,occ:1});
  kStacks(g,xw-380,yc,H-140,480,{ground:0,r:90});
  for(let y=p0[1]+60;y<p1[1]-40;y+=95)kCrane(g,xw-12,y,0,{reach:50});
  g.line([xw-700,p0[1]-40,xw-700,p1[1]+40],'rail',2.5); g.line([xw-688,p0[1]-40,xw-688,p1[1]+40],'rail',2.5);
  kBox(g,xw-600,p0[1]+40,90,40,'ximei',14,{key:1});
  kShip(g,(p0[0]+p1[0])/2-55,yc-120,330,46,90,{});
}};
SITES['angkan-oxnard']={r:1300,a:0,k0:2.4,at:[34.1600,-119.2035],b(g){
  const p0=g.at(HNB[1],HNB[2]), p1=g.at(HNB[0],HNB[3]);
  const xe=p1[0], yc=(p0[1]+p1[1])/2, H=p1[1]-p0[1], W=Math.min(360,g.at(34.16,-119.2030)[0]-xe);
  g.rect(xe+W/2,yc,W,H,'apron',{claim:1,occ:1});
  kStacks(g,xe+W/2+20,yc,H-140,W-80,{ground:0,r:90});
  for(let y=p0[1]+80;y<p1[1]-40;y+=95)kCrane(g,xe+12,y,180,{m:'craneb',reach:50});
  kBox(g,xe+W-50,p0[1]+60,70,40,'angk',14,{key:1});
  kShip(g,(p0[0]+p1[0])/2+55,yc+200,300,42,90,{});
}};

/* Портовый Хаб у Дана-Пойнт: новый насыпной терминал уходит в море на
   километр (как Pier 400 в Лос-Анджелесе — 2 км²), волнолом, краны по
   внешней кромке, у берега — склады и таможня. */
SITES.porthub={r:2600,a:0,k0:1.8,b(g){
  const ca=coastAngle(g,-900,900,200,1), c0=g.shore(0,200,0,1,3000);
  g.push(); g.move(0,200+c0,ca);                           // ось x — вдоль берега, y — в море
  g.rect(0,580,2500,1060,'fill',{free:1,claim:1,occ:1});
  kStacks(g,-80,520,2100,800,{ground:0});
  for(let x=-1180;x<=1180;x+=95)kCrane(g,x,1100,90,{reach:55});
  for(let y=200;y<=1050;y+=95){kCrane(g,-1240,y,180,{reach:50}); kCrane(g,1240,y,0,{reach:50});}
  g.line([-1650,1500,-900,1700,900,1700,1650,1450],'wall',22,{lod:0});   // волнолом
  kShip(g,-500,1160,360,50,0,{}); kShip(g,450,1165,330,46,180,{});
  kShip(g,-1300,700,280,40,90,{});
  for(let i=0;i<8;i++)g.line([-1100+i*300,60,-1100+i*300,240],'rail',2,{lod:1});
  kBox(g,1050,160,90,50,'neony',14,{key:1,free:1});      // таможня и управление хаба
  g.pop();
  kPack(g,-1300,-1100,900,250,110,{maxw:4,maxh:2,gap:22,ground:'pave'},(x,y,w,h)=>kHall(g,x,y,w,h,{m:'logi',H:16,units:6}));
}};

/* Сан-Педро-Мегапорт: западный берег главного канала и причалы внешней
   гавани — штабели, краны по кромке; управление портовой полиции,
   которая давно договорилась с нужными людьми. */
SITES.sanpedro={r:2600,a:0,k0:1.8,at:[33.7380,-118.2790],b(g){
  kPack(g,-700,-2700,450,2600,100,{maxw:3,maxh:4,gap:14,mask:(x,y)=>{
      for(const [dx,dy] of [[1,0],[0,1],[0,-1],[-1,0]]){const t=g.shore(x,y,dx,dy,360); if(t>0)return true;} return false;}},
    (x,y,w,h,i)=>{if(i%7===3)kHall(g,x,y,w,h,{m:'logi',H:14}); else kStacks(g,x,y,w,h,{});});
  kEdgeCranes(g,-700,-2700,450,2600,{gap:95});
  const pp=g.spot(0,0,60,40,400); if(pp)kBox(g,pp[0],pp[1],60,40,'navy',18,{key:1});   // управление портовой полиции
  kShip(g,250,-900,340,48,90,{}); kShip(g,260,-300,300,44,-90,{});
}};

/* Порт Марина дель Рей: бассейны бывшей яхтенной гавани переделаны под
   грузы — молы стали площадками штабелей, по кромке краны; склады
   и вышки людей картеля. */
SITES.marinaport={r:1300,a:0,k0:2.2,at:[33.9770,-118.4505],b(g){
  kPack(g,-1000,-1100,600,480,70,{maxw:3,maxh:3,gap:12,mask:(x,y)=>{
      for(const [dx,dy] of [[1,0],[0,1],[0,-1],[-1,0]]){const t=g.shore(x,y,dx,dy,160); if(t>0)return true;} return false;}},
    (x,y,w,h,i)=>{if(i%4===2)kHall(g,x,y,w,h,{m:'logi',H:12}); else kStacks(g,x,y,w,h,{bl:40,bw:10});});
  kEdgeCranes(g,-1000,-1100,600,480,{gap:75,reach:36});
  const mp=g.spot(0,0,50,40,500)||[0,0];
  kBox(g,mp[0],mp[1],50,30,'mercel',14,{key:1,free:1});       // контора порта — флаг на крыше
  g.rect(mp[0],mp[1]-22,46,6,'rwhite',{free:1,lod:1}); g.rect(mp[0]-16,mp[1]-22,14,6,'mercel',{free:1,lod:1}); g.rect(mp[0]+16,mp[1]-22,14,6,'rred',{free:1,lod:1});
}};

/* Терминалы VOLIA на южном берегу канала Баллона: причал с кранами,
   за ним — ряд погрузочных центров с доками для фур. */
SITES['volia-marina']={r:900,a:0,k0:2.4,at:[33.9690,-118.4415],b(g){
  kEdgeCranes(g,-700,-250,700,300,{gap:80,reach:34,m:'craneb'});
  kPack(g,-700,-200,700,600,90,{maxw:4,maxh:1,gap:20,ground:'pave'},(x,y,w,h,i)=>{
    if(kHall(g,x,y,w,h*0.7,{m:'volia',H:12,key:i===0}))for(let q=0;q<Math.floor(w/9);q++)g.rect(x-w/2+5+q*9,y+h*0.42,5,12,'logi',{lod:2,free:1});
  });
}};

/* Порт Нью Венис: понтонные пирсы уходят в море от затопленного берега,
   у них баржи и маленькие краны, плавучие склады; волнолом — ряд
   затопленных корпусов. */
SITES.veniceport={r:1200,a:0,k0:2.4,b(g){
  const ca=coastAngle(g,-400,400,-600,1);
  g.push(); g.move(0,0,ca);
  for(let i=0;i<5;i++){
    const x=-480+i*240, c=Math.max(0,g.ray(x,-200,0,1,800,1,true)-200);   // от кромки моря
    g.rect(x,c+260,24,520,'ddeck',{wet:1,claim:1});
    for(let q=0;q<4;q++)kHall(g,x,c+80+q*110,20,60,{m:'raft',H:4,wet:1,ribs:0});
    if(i%2)kShip(g,x+40,c+340,140,22,90,{}); else kShip(g,x-38,c+380,90,18,90,{cargo:0});
    kCrane(g,x+8,c+500,0,{reach:30});
  }
  for(let i=0;i<14;i++)g.rect(-700+i*105,760+(i%2?18:-12),80,16,'wreck',{r:(g.rnd(i)-0.5)*25,sea:1});
  kBox(g,0,40,80,40,'raft',8,{key:1,wet:1});
  g.pop();
}};

/* Нью Пацифик, «Лил Джапан»: город на сваях вдоль берега Малибу и
   понтонные кварталы за ним — каналы, пагода, храм, рыбный рынок,
   резиденция якудза; в воде — красные тории, как у Ицукусимы. */
SITES.newpacific={r:1800,a:0,k0:2.2,at:[34.0300,-118.7000],b(g){
  const ca=coastAngle(g,-600,600,-700,1), c0=g.shore(0,-700,0,1,2000);
  g.push(); g.move(0,-700+c0,ca);                          // x — вдоль берега, y — в море
  for(let x=-1400;x<=1400;x+=60){                          // сваи у берега: узкие дома и мостки
    g.rect(x,90,50,140,'ddeck',{wet:1,claim:1});
    for(let q=0;q<4;q++)g.rect(x-12+(q%2)*24,40+q*30,18,22,q%3?'kawara':'tile',{H:7,wet:1});
  }
  for(let bx=-1300;bx<=1300;bx+=100)for(let by=230;by<=830;by+=80){   // понтонные кварталы с каналами
    if(Math.abs(bx)<90&&by>600)continue;
    if(!g.rect(bx,by,86,66,'ddeck',{sea:1,claim:1}))continue;
    for(let q=0;q<6;q++)g.rect(bx-30+(q%3)*30,by-15+Math.floor(q/3)*30,24,24,(q+bx/100)%4?'kawara':'tile',{H:8,sea:1});
  }
  g.rect(300,330,22,22,'tile',{H:34,sea:1}); for(let q=1;q<5;q++)g.rect(300,330,22-q*4,22-q*4,'kawara',{free:1,lod:1});  // пагода
  g.rect(-220,420,90,70,'ddeck',{sea:1}); g.rect(-220,420,46,30,'gold',{H:14,sea:1});    // храм
  kBox(g,-700,300,130,34,'logi',9,{sea:1});               // рыбный рынок
  g.rect(-420,560,80,60,'ddeck',{sea:1}); kBox(g,-420,560,48,34,'black',10,{key:1,sea:1});  // резиденция якудза
  g.rect(0,1010,10,10,'rred',{sea:1}); g.rect(60,1010,10,10,'rred',{sea:1});            // тории в воде
  g.line([-14,1010,74,1010],'rred',5,{lod:0});
  g.pop();
}};
SITES['tsonda-pac']={r:700,a:0,k0:2.6,b(g){
  kTower(g,0,0,64,44,190,{m:'hglass',key:1,pod:[150,100],podm:'kawara',heli:1});
  kBox(g,-150,-20,110,40,'kawara',14,{roof:'rred'}); kBox(g,150,-20,110,40,'kawara',14,{roof:'rred'});
  g.rect(-130,90,140,90,'dsand',{chk:1}); for(let i=0;i<9;i++)g.circ(-180+g.rnd(i)*100,60+g.rnd(i+9)*60,3,'stone',{lod:2,free:1});  // сухой сад
  g.ell(140,100,60,36,'pond',{chk:1}); g.line([80,100,200,100],'rred',3,{lod:1});                      // пруд и красный мост
  kTrees(g,-260,-110,260,170,90,{r:4});
  g.rect(0,-80,8,8,'rred',{H:10}); g.rect(26,-80,8,8,'rred',{H:10}); g.line([-6,-80,32,-80],'rred',4,{lod:0});   // тории у входа
  g.base(40,'lawn');
  kPerimeter(g,45,{wall:2});
}};

/* Хантингтон-Бич: пирс уходит в море на 570 м с казино на конце; вдоль
   PCH — башни казино с неоном, у Мейн-стрит — бойцовая яма и ряд
   борделей, гаражи-стоянки для туристов. */
SITES.huntington={r:1200,a:0,k0:2.4,b(g){
  const ca=coastAngle(g,-500,500,-300,1), pb=g.at(33.6566,-118.0042);
  g.push(); g.move(pb[0],pb[1],ca);                        // x — вдоль берега, y — в море
  const c0=Math.max(0,g.shore(0,0,0,1,600));
  g.rect(0,c0+285,12,570,'ddeck',{wet:1,claim:1});         // пирс
  g.circ(0,c0+585,32,'neon',{H:12,wet:1,key:1}); g.circ(0,c0+585,18,'rneon',{free:1});
  g.pop();
  const an=g.at(33.6600,-118.0000);                        // башни казино — по линии берега через центр
  const NE=['neonl','cyanl','yell'];
  for(const [x,y] of [[0,0],[-220,-60],[220,60],[-120,180],[140,-170],[-330,140],[330,-120]]){
    const b=kLotBlock(g,an[0]+x,an[1]+y,170,3,60); if(!b)continue;
    const W=b[2]-b[0], H=b[3]-b[1]; if(W<30||H<30)continue;
    g.rect((b[0]+b[2])/2,(b[1]+b[3])/2,W,H,'dplaza');
    for(let q=0;q<Math.floor(W/24);q++)for(const s2 of [0,1]){
      const bx=b[0]+12+q*24, by=s2?b[3]-12:b[1]+12;
      if(kBox(g,bx,by,20,20,q%3?'com':'black',14,{roof:0}))g.line([bx-10,by+(s2?-10:10),bx+10,by+(s2?-10:10)],NE[(q+s2)%3],1.6,{lod:1});
    }
  }
  g.push(); g.move(an[0],an[1],ca);
  for(let i=-3;i<=3;i++){
    const x=i*200+(i%2?30:0), y=(i%2?60:-40);
    if(kTower(g,x,y,52,36,90+((i+3)%3)*35,{m:'hglass',pod:[120,70],podm:'com',key:i===0,crown:i%2?'rneon':'rcyan'}))g.line([x-60,y+36,x+60,y+36],'neonl',2.5,{lod:1});
  }
  g.pop();
  g.push(); g.move(pb[0],pb[1],ca-90);                     // Мейн-стрит — вглубь от пирса
  for(let i=0;i<8;i++){
    const y=-120-i*55;
    for(const s of [-1,1]){if(kBox(g,s*34,y,30,44,'com',12,{roof:0}))g.line([s*19,y-22,s*19,y+22],'neonl',1.6,{lod:1});}
  }
  g.ring(110,-260,46,46,14,'stand',{H:8}); g.circ(110,-260,30,'ash',{free:1});   // бойцовая яма
  kBox(g,-130,-300,110,60,'conc',18,{roof:'lot'}); kBox(g,-130,-430,110,60,'conc',18,{roof:'lot'});
  g.pop();
}};

/* Лагуна-Бич: арт-колония в устье каньона — выставочные площадки фестиваля
   и Sawdust, разукрашенные коттеджи сквоттеров на склонах, палаточные
   улицы вдоль дороги каньона, «галереи» у берега. */
SITES.laguna={r:1200,a:0,k0:2.4,at:[33.5477,-117.7805],b(g){
  const rd=g.osm('primary',0,0,-700,1400);
  for(let i=0;i+3<rd.length;i+=2){                          // палатки вдоль дороги каньона
    const dx=rd[i+2]-rd[i], dy=rd[i+3]-rd[i+1], L=Math.hypot(dx,dy), n=Math.floor(L/7);
    for(let q=0;q<n;q++){const t=q/n, x=rd[i]+dx*t, y=rd[i+1]+dy*t, nx=-dy/L, ny=dx/L;
      for(const s of [-1,1])if(g.rnd(i*97+q*3+s)<0.75)g.rect(x+nx*s*28,y+ny*s*28,5,4,g.rnd(q+i)<0.5?'tarp':'cot3',{r:(g.rnd(q*7)-0.5)*30,lod:1,claim:0});}
  }
  g.arcb(60,-40,10,48,200,340,'stand',{H:4,key:1});        // амфитеатр фестиваля искусств
  for(let a=0;a<6;a++)for(let b=0;b<4;b++)g.rect(-60+a*18,40+b*16,12,10,'cot'+((a+b)%4),{H:3,lod:1});   // ряды Sawdust
  /* колония на склоне к северо-западу от устья каньона: извилистые проезды, плотные коттеджи */
  const C=['cot0','cot1','cot2','cot3','stucco'];
  for(let L=0;L<9;L++){
    const y0=-520+L*62, pts=[];
    for(let x=-900;x<=-80;x+=40)pts.push(x,y0+Math.sin(x/90+L)*22);
    if(!g.free(-490,y0,800,30))continue;
    g.line(pts,'path',4,{lod:1});
    for(let q=0;q+3<pts.length;q+=2)for(const s of [-1,1]){
      const x=pts[q]+((q/2)%2)*20, y=pts[q+1]+s*16;
      kBox(g,x,y,11+g.rnd(q+L*40)*5,9+g.rnd(q+L*41)*4,C[(q/2+L+(s>0?2:0))%5],6,{r:(g.rnd(q*3+L)-0.5)*20,roof:0});
    }
  }
  for(let i=0;i<12;i++)kBox(g,-420+i*28,330+i*14,20,14,'stucco',8,{roof:0});   // «галереи» у берега
  g.claim([-920,-560,-60,-560,-60,0,-920,0]);
}};

/* Оушен-Стейшен: плавучий космодром. В центре — платформа-хаб с гаванью
   для командного судна, ангарами и башней управления; за кольцевым
   волноломом. Стартовые платформы (каждая — как Odyssey, 133×67 м)
   разнесены на 3 км от хаба, площадка посадки ступеней — на 2 км. */
SITES.oceanstation={r:3600,a:0,k0:1.2,b(g){
  const oct=[]; for(let i=0;i<8;i++){const t=(i*45+22.5)*DEG; oct.push(Math.cos(t)*330,Math.sin(t)*330);}
  g.poly(oct,'deck',{sea:1,key:1});
  g.rect(0,120,200,150,'basin',{free:1});                  // гавань командного судна
  kShip(g,0,120,170,32,0,{cargo:0,free:1});
  kHall(g,-170,-60,120,80,{m:'white',H:30,free:1}); kHall(g,170,-60,120,80,{m:'white',H:30,free:1});
  kTower(g,0,-180,34,34,90,{m:'hglass',free:1,heli:1});
  for(let i=0;i<6;i++)g.circ(-250+i*100,-260,14,'tank',{H:16,free:1});
  const br=[]; for(let i=0;i<=40;i++){const t=(70+i*7)*DEG; br.push(Math.cos(t)*640,Math.sin(t)*640);}
  g.line(br,'wall',26,{lod:0});                            // волнолом, проход — к берегу
  for(const a of [160,215,270]){                            // стартовые платформы
    const t=a*DEG, x=Math.cos(t)*3000, y=Math.sin(t)*3000;
    kAt(g,x,y,a,()=>{
      g.rect(0,0,133,67,'deck',{sea:1,claim:1});
      g.rect(-20,0,26,26,'hblack',{H:110,free:1}); g.circ(10,0,6,'rwhite',{free:1});
      g.rect(45,0,40,30,'ash',{free:1});
    });
    g.line([Math.cos(t)*700,Math.sin(t)*700,x*0.96,y*0.96],'mark',3,{dash:'60,60',lod:1});
  }
  g.circ(0,2000,70,'deck',{sea:1}); g.circ(0,2000,40,'pad',{free:1});   // посадка ступеней
  g.line([-22,1978,22,2022],'rdark',5,{lod:1}); g.line([22,1978,-22,2022],'rdark',5,{lod:1});
  g.line([300,-300,2400,-2400],'mark',3,{dash:'60,60',lod:1});   // фарватер к берегу Оушенсайда
  g.claimC(0,0,700);
}};

/* Мегазавод TECSLER: один корпус на километр (как Giga Texas — 1,1 км),
   кровля в фирменных цветах, батарейный завод, покрасочный цех,
   испытательное кольцо и поле готовых машин — людей почти нет. */
SITES['tecsler-sb']={r:1300,a:0,k0:2.2,b(g){
  kHall(g,260,0,1100,360,{m:'white',H:40,key:1,rib:24});
  g.rect(260,0,1100,26,'rred',{free:1}); g.rect(260,-150,1100,40,'solar',{free:1,lod:1});
  g.rect(260,150,1100,40,'solar',{free:1,lod:1});
  let bat=false, pnt=false;
  kPack(g,-700,-650,1200,700,100,{maxw:3,maxh:2,gap:22,ground:'pave'},(x,y,w,h,i)=>{
    if(!bat&&w>=200){bat=kHall(g,x,y,w,h,{m:'black',H:28}); if(bat)return;}            // ячейки батарей
    if(!pnt&&w>=150){pnt=kHall(g,x,y,w,h,{m:'grey',H:22}); if(pnt)return;}             // покраска
    if(i%3===0){g.rect(x,y,w,h,'lot'); const m=['rred','rwhite','rdark','cars'];
      for(let a=0;a<Math.floor(w/5);a++)for(let q=0;q<Math.floor(h/9);q++)g.rect(x-w/2+3+a*5,y-h/2+5+q*9,2.2,4.8,m[(a+q)%4],{lod:3,free:1}); return;}   // поле готовых машин
    kHall(g,x,y,w,h,{m:i%2?'white':'grey',H:16});
  });
  const tr=[];
  for(let i=0;i<=48;i++){const t=i/48*2*Math.PI; tr.push(640+Math.cos(t)*230,350+Math.sin(t)*95);}
  g.line(tr,'road',12);                                   // испытательное кольцо
  g.ell(640,350,240,105,'apron',{occ:1,claim:1});
  for(let i=0;i<6;i++)for(let j=0;j<9;j++){                // поле готовых машин — в фирменных цветах
    const m=['rred','rwhite','rdark','cars'][(i+j)%4];
    if(!g.rect(-300+j*30,250+i*36,24,30,'lot',{chk:1,occ:1}))continue;
    for(let q=0;q<5;q++)g.rect(-311+j*30+q*5,250+i*36,2.2,4.8,m,{lod:3,free:1});
  }
  g.line([-380,-200,-380,560],'rail',2.5); g.line([-370,-200,-370,560],'rail',2.5);
  kLot(g,880,-260,240,70,{fill:0.15});                    // стоянка смотрителей — почти пустая
  g.base(40,'base0');
  kPerimeter(g,45,{towers:1});
}};

/* ── заготовки промышленности ─────────────────────────────────────── */
smat('facet',7,'rgba(16,26,60,.32)'); smat('sulfur',4,'#d8c24a'); smat('arc',7,'#7fe9ff');
/* технологическая установка НПЗ: колонны, печи, эстакады труб */
function kProcess(g,x,y,w,h,o){
  o=o||{};
  kAt(g,x,y,o.r,()=>{
    if(!g.rect(0,0,w,h,'oil',{chk:1}))return;
    g.line([-w/2+6,0,w/2-6,0],'pipe',3,{lod:1}); g.line([0,-h/2+6,0,h/2-6],'pipe',2,{lod:1});
    const n=Math.max(3,Math.floor(w*h/1500));
    for(let i=0;i<n;i++){
      const cx=(g.rnd(i*3+x)-0.5)*(w-24), cy=(g.rnd(i*3+y+1)-0.5)*(h-24);
      if(Math.abs(cy)<7||Math.abs(cx)<7)continue;
      if(i%3===0)g.circ(cx,cy,3+g.rnd(i)*4,'tank',{H:30+g.rnd(i+5)*40,free:1});
      else g.rect(cx,cy,8+g.rnd(i)*14,6+g.rnd(i+1)*10,'ind',{H:10,free:1});
    }
  });
}
function kFlare(g,x,y){if(g.circ(x,y,3,'grey',{H:70}))g.circ(x,y,8,'flare',{free:1});}
function kCooling(g,x,y,R){if(g.circ(x,y,R,'dconc',{H:R*2.5}))g.circ(x,y,R*0.68,'rdark',{free:1,lod:1});}
/* зеркальная пирамида Sypher: квадрат, две грани в тени */
function kPyramid(g,x,y,s,H,o){
  o=o||{};
  kAt(g,x,y,o.r,()=>{
    if(!g.rect(0,0,s,s,'hmirror',{H,key:o.key}))return;
    g.poly([s/2,-s/2, s/2,s/2, 0,0],'facet',{free:1}); g.poly([-s/2,s/2, s/2,s/2, 0,0],'facet',{free:1});
    g.line([-s/2,-s/2,s/2,s/2],'rib',0.8,{lod:1}); g.line([s/2,-s/2,-s/2,s/2],'rib',0.8,{lod:1});
  });
}

/* Кластер ВПК ARMACHAM в долине (Канога-Парк — Чатсворт, рядом со старыми
   площадками Rocketdyne): сверхквартал за забором — цеха бронетехники и
   ракет, штаб, испытательный трек, стрельбище с валами, радары. */
SITES['armacham-nw']={r:1500,a:0,k0:2.2,b(g){
  kTower(g,-80,-60,70,50,60,{m:'armd',key:1,pod:[150,110],podm:'arm'});
  let tr=false, rg=false;
  kPack(g,-1050,-1200,300,1000,110,{maxw:4,maxh:3,gap:24,ground:'pave'},(x,y,w,h,i)=>{
    if(!tr&&w>=300&&h>=180){tr=true;                       // трек бронетехники
      const p=[]; for(let q=0;q<=40;q++){const t=q/40*2*Math.PI; p.push(x+Math.cos(t)*(w/2-14),y+Math.sin(t)*(h/2-14));}
      g.line(p,'road',9); return;}
    if(!rg&&w>=300&&h<=200){rg=true;                       // стрельбище: полоса между валами
      g.rect(x,y,w,h*0.5,'dirt'); g.rect(x,y-h*0.3,w,10,'mound',{H:4}); g.rect(x,y+h*0.3,w,10,'mound',{H:4});
      g.rect(x+w/2-8,y,10,h*0.5,'mound',{H:6}); return;}
    if(i%9===4){kDome(g,x,y,Math.min(w,h)*0.28,{m:'white'}); return;}
    kHall(g,x,y,w,h,{m:i%3?'arm':'armd',H:20,rib:18,units:4});
  });
  g.base(30,'base0');
  kPerimeter(g,35,{towers:1,wall:3});
}};

/* Мега-Завод Sypher Industries у Ван-Найса: чистые цеха (белые кровли),
   зеркальная пирамида заводоуправления — эхо цитадели в Мохаве, градирни
   энергоблока, площадка обкатки андроидов. Стоит к западу от 405-й. */
SITES['sypher-plant']={r:1100,a:0,k0:2.2,at:[34.2159,-118.4776],b(g){
  kPyramid(g,0,0,110,80,{key:1});
  g.rect(0,95,170,50,'dplaza',{occ:1});
  let cub=false;
  kPack(g,-620,-800,560,760,100,{maxw:4,maxh:2,gap:22,ground:'pave'},(x,y,w,h,i)=>{
    if(!cub&&w>=170&&h>=70){cub=true;                      // энергоблок и градирни
      kHall(g,x,y-h/4,w,h/2,{m:'grey',H:24});
      for(let q=0;q<Math.floor(w/26);q++)kCooling(g,x-w/2+13+q*26,y+h/4,10); return;}
    if(i%8===5){g.rect(x,y,w,h,'dplaza'); for(let q=0;q<12;q++)g.circ(x+(g.rnd(q+i)-0.5)*w*0.8,y+(g.rnd(q+i+40)-0.5)*h*0.8,1.2,'rwhite',{lod:3,free:1}); return;}
    kHall(g,x,y,w,h,{m:'sypher',H:26,rib:22,units:6});
  });
  g.base(30,'base0');
  kPerimeter(g,35,{});
}};

/* Предприятие XIMEI: сборка электроники рядами многоэтажных цехов
   (красные кровли), общежития рабочих, трек для автономных машин.
   Ось — по диагональной сетке улиц Бербанка. */
SITES['ximei-plant']={r:1000,a:45,k0:2.2,b(g){
  let trk=false, hq=false;
  kPack(g,-900,-650,900,650,90,{maxw:5,maxh:1,gap:20,ground:'pave'},(x,y,w,h,i)=>{
    if(!hq&&w>=200){hq=kBox(g,x,y,w*0.6,h,'hglass',40,{key:1}); if(hq)return;}
    if(!trk&&w>=340){trk=true; const p=[];
      for(let q=0;q<=40;q++){const t=q/40*2*Math.PI; p.push(x+Math.cos(t)*(w/2-10),y+Math.sin(t)*(h/2-8));}
      g.line(p,'road',7); return;}
    if(i%4===1){for(let q=0;q<Math.max(1,Math.floor(w/32));q++)kBox(g,x-w/2+16+q*32,y,14,h*0.85,'h2',30,{roof:0}); return;}  // общежития
    kHall(g,x,y,w,h,{m:'ximei',H:24,rib:16,units:4});
  });
  g.base(25,'base0');
  kPerimeter(g,30,{});
}};

/* Заводы полупроводников — в долине Санти, к северу от шоссе 52: ровная
   земля, вода и ток. Модули фабов по 300 м (как Fab 18 TSMC), центральный
   энергоблок с рядами градирен, газовые склады, очистные. Вокруг —
   малоэтажный Сан-Диего, который в их тени теряется. */
SITES['semicon-sd']={r:1300,a:0,k0:2.2,at:[32.8455,-116.9875],b(g){
  let fabs=0, cub=false;
  kPack(g,-900,-700,900,700,110,{maxw:3,maxh:2,gap:22,ground:'pave'},(x,y,w,h,i)=>{
    if(fabs<3&&w>=280&&h>=150){if(kHall(g,x,y,w,h,{m:'white',H:45,rib:25,key:fabs===0,units:10}))fabs++; return;}   // модули фабов
    if(!cub&&w>=200){cub=true; kHall(g,x,y-h/4,w,h/2,{m:'grey',H:30});
      for(let q=0;q<Math.floor(w/30);q++)kCooling(g,x-w/2+15+q*30,y+h/4,11); return;}                         // энергоблок и градирни
    if(i%6===2){kTanks(g,x,y,Math.max(1,Math.floor(w/26)),Math.max(1,Math.floor(h/26)),7); return;}
    if(i%6===4){g.rect(x,y,w,h,'dconc'); for(let q=0;q<2;q++)g.circ(x+(q?w/4:-w/4),y,Math.min(w,h)*0.22,'pond'); return;}
    if(i%6===5){kLot(g,x,y,w,h); return;}
    kHall(g,x,y,w,h,{m:'white',H:22,rib:20});
  });
  const t=g.spot(0,0,40,40,500); if(t)kTower(g,t[0],t[1],40,40,70,{m:'hglass'});
  g.base(25,'base0');
  kPerimeter(g,30,{});
}};

/* Нефтяные Поля Уилмингтона: ректификационные колонны, крекинг, факелы,
   резервуарные парки, градирни, кучи серы. На кромке — жильё из бывших
   морских контейнеров, лужи переливаются нефтью. */
SITES.oilfields={r:1300,a:0,k0:2.2,b(g){
  let main=false;
  kPack(g,-1250,-1150,1250,1150,90,{maxw:3,maxh:2,gap:16},(x,y,w,h,i)=>{
    const d=Math.hypot(x,y);
    if(d>950&&i%3===0){                                   // контейнерные трущобы по краю
      g.rect(x,y,w,h,'oil');
      for(let a=0;a<Math.floor(w/14);a++)for(let b=0;b<Math.floor(h/7);b++)
        if(g.rnd(a*17+b*31+i)<0.7)g.rect(x-w/2+7+a*14,y-h/2+3.5+b*7,12,2.4,'c'+((a+b+i)%5),{lod:2,free:1});
      kShacks(g,x-w/2,y-h/2,x+w/2,y+h/2,6,{m:'tarp',w:9,h:6,s:i});
      return;}
    if(i%5===1){kTanks(g,x,y,Math.max(1,Math.floor(w/44)),Math.max(1,Math.floor(h/44)),17); return;}
    if(i%7===3){g.rect(x,y,w,h,'oil'); for(let q=0;q<Math.floor(w/30);q++)kCooling(g,x-w/2+15+q*30,y,11); return;}
    if(i%11===6){g.rect(x,y,w,h,'oil'); g.rect(x,y,w*0.6,h*0.5,'sulfur',{H:6}); return;}
    kProcess(g,x,y,w,h);
    if(!main){main=true; kTower(g,x,y,14,14,85,{m:'grey',key:1});}
    if(i%4===0)kFlare(g,x+w/2-8,y-h/2+8);
  });
  for(let i=0;i<40;i++){const x=(g.rnd(i)-0.5)*2000, y=(g.rnd(i+300)-0.5)*2000;
    g.ell(x,y,8+g.rnd(i+7)*16,4+g.rnd(i+9)*8,'sheen',{lod:2,r:g.rnd(i+11)*180,chk:1});}
  g.base(20,'oil');
}};

/* MERCEL в Короне: море супер-теплиц между настоящими дорогами; в старом
   круге Гранд-бульвара — управление комплекса, переработка и жильё. */
SITES['mercel-corona']={r:2500,a:0,k0:1.6,b(g){
  const c=g.at(33.8753,-117.5657);                         // центр круга Гранд-бульвара
  kPack(g,-2450,-2450,2450,2450,105,{maxw:4,maxh:3,gap:14,ground:'field',mask:(x,y)=>Math.hypot(x-c[0],y-c[1])>520},
    (x,y,w,h,i)=>{
      if(i%17===8){g.rect(x,y,w,h,'pond'); return;}          // водохранилища полива
      if(i%13===5){g.rect(x,y,w,h,'solar'); return;}
      kGreen(g,x,y,w,h,{key:i===40});
    });
  kBox(g,c[0],c[1],120,80,'mercel',38,{key:1});
  kPack(g,c[0]-420,c[1]-420,c[0]+420,c[1]+420,80,{maxw:3,maxh:1,gap:18,mask:(x,y)=>Math.hypot(x-c[0],y-c[1])<380},
    (x,y,w,h,i)=>i%2?kHall(g,x,y,w,h,{m:'white',H:14}):kBox(g,x,y,w,h*0.6,'low',16,{roof:0}));
  g.base(0,'field');
}};

/* Реактор холодного синтеза EINZIGER: круглый зал реактора, машинные
   залы, градирни, распределительная подстанция; линии 500 кВ уходят к городу. */
SITES.einziger={r:1500,a:0,k0:2,b(g){
  g.ring(0,330,95,95,30,'hwhite',{H:55,key:1}); g.circ(0,330,65,'rdark',{free:1});
  g.circ(0,330,40,'arc',{free:1,lod:1});
  kHall(g,-210,330,120,70,{m:'white',H:30}); kHall(g,210,330,120,70,{m:'white',H:30});
  for(let i=0;i<4;i++)kCooling(g,-300+i*200,560,42);
  g.rect(0,760,360,160,'dconc');
  for(let a=0;a<9;a++)for(let b=0;b<4;b++)g.rect(-160+a*40,700+b*40,10,10,'grey',{H:6});
  for(const [dx,dy] of [[1,0.35],[0.5,1],[-0.2,1],[-1,0.5]]){
    const L=Math.hypot(dx,dy), ux=dx/L, uy=dy/L, p=[0,760];
    for(let s=300;s<=4200;s+=300){p.push(ux*s,760+uy*s); g.rect(ux*s,760+uy*s,8,8,'grey',{lod:1,free:1,occ:0,claim:0});}
    g.line(p,'wire',1.5,{lod:0});
  }
  kLot(g,330,150,160,60);
  kBox(g,0,120,120,40,'hglass',20);
  g.base(60,'base0');
  kPerimeter(g,60,{towers:1});
}};

/* CERCORE: «экспериментальные фермы» под куполами, бассейны водорослей —
   и слишком много охраны для водорослей. */
SITES.cercore={r:1500,a:0,k0:2,b(g){
  const D=[[0,0,110],[-300,-160,80],[260,-200,90],[-260,220,70],[300,230,75],[0,-380,60]];
  D.forEach(([x,y,R],i)=>kDome(g,x,y,R,{key:i===0}));
  for(let i=0;i<8;i++){const y=-120+i*36; g.ell(620,y,110,12,'pond',{chk:1}); g.line([520,y,720,y],'rcyan',0.6,{lod:2});}
  kHall(g,-620,0,140,60,{m:'white',H:12}); kHall(g,-620,90,100,40,{m:'white',H:10});
  g.rect(-620,-90,40,40,'black',{H:4});                    // вход под землю
  g.line([-700,-60,-1500,-900],'road',8);
  g.base(60,'dirt');
  kPerimeter(g,70,{towers:1,wall:2.5});
}};

/* Каннабиноидный кластер VOLIA: большие теплицы корпорации, экстракция,
   а вокруг — частные поля старых сортов, которые не продались. */
SITES['volia-ventura']={r:1100,a:-12,k0:2.2,b(g){
  kHall(g,0,0,160,70,{m:'volia',H:18,key:1});
  kPack(g,-1000,-900,1000,900,110,{maxw:3,maxh:2,gap:20},(x,y,w,h,i)=>{
    const d=Math.hypot(x,y);
    if(d<520)kGreen(g,x,y,w,h);
    else{                                                  // частные фермы: поля, сарай, дом
      g.rect(x,y,w,h,i%2?'crop':'crop2');
      for(let q=1;q<Math.floor(h/10);q++)g.line([x-w/2+4,y-h/2+q*10,x+w/2-4,y-h/2+q*10],'rgreen',1,{lod:2});
      if(i%3===0){kBox(g,x-w/2+16,y-h/2+14,18,12,'low',6,{roof:0}); g.rect(x-w/2+38,y-h/2+14,14,10,'brick',{H:5});}
    }
  });
}};

/* Allmarket: пищевой комбинат — цеха, силосы, холодильники, двор фур, — и
   стеклянный кампус управления с барами и кофейнями. */
SITES['allmarket-ventura']={r:900,a:-12,k0:2.2,b(g){
  let silo=false, office=false;
  kPack(g,-850,-800,850,800,85,{maxw:4,maxh:2,gap:18,ground:'pave'},(x,y,w,h,i)=>{
    if(!office&&x<0&&y<0&&w>=150){office=true;
      g.rect(x,y,w,h,'lawn'); kBox(g,x-w/4,y,w*0.42,h*0.6,'hglass',22,{key:1}); kBox(g,x+w/4,y,w*0.3,h*0.4,'glass',10);
      kTrees(g,x-w/2,y-h/2,x+w/2,y+h/2,14,{r:5,s:i}); return;}
    if(!silo&&w>=120){silo=true;
      for(let a=0;a<Math.floor(w/22);a++)for(let b=0;b<2;b++)g.circ(x-w/2+11+a*22,y-12+b*24,9,'tank',{H:30});
      return;}
    if(i%5===2){g.rect(x,y,w,h,'apron'); for(let q=0;q<Math.floor(w/9);q++)g.rect(x-w/2+5+q*9,y-h/4,4,16,'logi',{lod:2,free:1}); return;}
    kHall(g,x,y,w,h,{m:i%3?'logi':'white',H:14,units:3});
  });
  g.base(25,'base0');
}};

/* MERCEL Polypharm: лаборатории в холмах над Вентурой, теплицы
   лекарственных растений, производство; люки и вентиляция нижних уровней,
   на каждом углу — вышка ACADEMI. */
SITES['mercel-ventura']={r:900,a:0,k0:2.2,b(g){
  kBox(g,250,0,130,70,'mercel',24,{key:1});
  kPack(g,-450,-650,850,650,85,{maxw:3,maxh:2,gap:20},(x,y,w,h,i)=>{
    if(i%3===0)kGreen(g,x,y,w,h);
    else if(i%5===1){g.rect(x,y,w,h,'dconc'); for(let q=0;q<4;q++)g.rect(x-w/3+q*w/4.5,y,6,6,'black',{H:3,free:1});}
    else kHall(g,x,y,w,h,{m:'white',H:16,rib:14});
  });
  g.base(40,'lawn');
  kPerimeter(g,45,{towers:1});
}};

/* Остров TESCLER — весь Терминал-Айленд: автоматические цеха и сборочные
   линии, площадки дронов, в центре — тёмные небоскрёбы с горящими венцами,
   по берегу — дорога роботов-охранников. Людей почти нет. */
SITES['tesler-island']={r:3200,a:0,k0:1.8,b(g){
  const isl=g.isle(0,0); if(!isl)return;
  g.poly(isl,'steel',{claim:1});
  let x0=1e9,y0=1e9,x1=-1e9,y1=-1e9;
  for(let i=0;i<isl.length;i+=2){x0=Math.min(x0,isl[i]); x1=Math.max(x1,isl[i]); y0=Math.min(y0,isl[i+1]); y1=Math.max(y1,isl[i+1]);}
  const twr=[[0,0],[95,-55],[-90,65],[175,35],[-25,-125],[70,125],[-170,-40],[190,-120]];
  twr.forEach(([x,y],i)=>{if(kTower(g,x,y,46,46,200+i*28,{m:'hblack',crown:'rdark',key:i===0}))g.rect(x,y,30,30,i%2?'arc':'rred',{free:1});});
  g.line(isl,'arc',1.6,{close:1,lod:1});                    // берег — дорога роботов-охранников
  kPack(g,x0,y0,x1,y1,120,{maxw:4,maxh:2,gap:26,mask:(x,y)=>inPolyL(isl,x,y)},(x,y,w,h,i)=>{
    if(i%9===4){g.rect(x,y,w,h,'dconc'); for(let a=0;a<Math.floor(w/26);a++)for(let b=0;b<Math.floor(h/26);b++)
      g.circ(x-w/2+13+a*26,y-h/2+13+b*26,6,'pad',{lod:2,free:1}); return;}
    kHall(g,x,y,w,h,{m:i%3?'white':'grey',H:22,rib:20,units:3});
    if(i%2)g.line([x-w/2+6,y,x+w/2-6,y],'arc',1.2,{lod:1});   // сборочная линия под стеклянным коньком
  });
}};

/* Аквафермы Jinguan Biotech: от пляжа Порт-Уэнеми в море уходит главная
   аллея на понтонах, от неё — поперечные; между ними длинные лески водорослей,
   садки креветок и круглые садки рыбы. На конце — плавучий посёлок фермеров. */
SITES['jinguan-farms']={r:6200,a:0,k0:1.6,b(g){
  const sh=g.at(34.1460,-119.1990);                       // берег у пляжа Уэнеми
  const dx=sh[0], dy=sh[1], L=Math.hypot(dx,dy), ux=dx/L, uy=dy/L;
  const a=Math.atan2(uy,ux)/DEG;
  g.push(); g.move(0,0,a);                                 // ось x — к берегу
  g.line([-3400,0,L-20,0],'tram',4,{lod:0,claim:0});        // главная аллея
  for(let s=-3200;s<L-500;s+=420){
    g.line([s,-650,s,650],'tram',2.5,{lod:1});
    for(const side of [-1,1]){
      const t=(s/420)|0, kind=((t%3)+3)%3;
      g.rect(s+210,side*330,330,540,'aquaf',{sea:1,claim:1});
      for(let q=0;q<6;q++){
        const yy=side*(80+q*95), xx=s+210;
        if(kind===0){for(let w=0;w<5;w++)g.line([xx-150,yy-30+w*15,xx+150,yy-30+w*15],'weed',2.2,{lod:1,chk:2});}
        else if(kind===1){for(let w=0;w<4;w++)g.rect(xx-120+w*80,yy,60,32,'cage',{sea:1,lod:1});}
        else{for(let w=0;w<4;w++)if(g.circ(xx-120+w*80,yy,22,'cage',{sea:1,lod:1}))g.circ(xx-120+w*80,yy,17,'water',{free:1,lod:2});}
      }
    }
  }
  for(let i=0;i<40;i++)g.rect(-200+(i%10)*32,(i<20?-1:1)*(40+Math.floor((i%20)/10)*28),22,16,i%5?'raft':'tarp',{sea:1});  // посёлок
  g.rect(-40,0,60,30,'raft',{sea:1,key:1,H:6});                 // контора ферм
  kShip(g,-60,90,80,16,0,{cargo:0}); kShip(g,40,-95,70,14,180,{cargo:0});
  g.claim([-3400,-700,L-260,-700,L-260,700,-3400,700]);
  g.pop();
}};

/* ── ЧВК, армия, полиция ──────────────────────────────────────────── */
/* квартал у точки: пробуем зёрна по сетке в радиусе R и берём самый
   большой свободный прямоугольник между дорогами (локальные метры) */
function kLotBlock(g,x,y,max,pad,R){
  let best=null, ba=0;
  R=R===undefined?120:R;
  const seen=[];                               // затравка внутри уже найденного квартала даст тот же квартал
  for(let dx=-R;dx<=R;dx+=30)for(let dy=-R;dy<=R;dy+=30){
    if(dx*dx+dy*dy>R*R)continue;
    const sx=x+dx, sy=y+dy;
    if(seen.some(b=>sx>=b[0]&&sx<=b[2]&&sy>=b[1]&&sy<=b[3]))continue;
    const b=g.block(sx,sy,max||260); if(!b)continue;
    seen.push(b);
    const a=Math.min(b[2]-b[0],b[3]-b[1])>=30?(b[2]-b[0])*(b[3]-b[1])/(1+Math.hypot(dx,dy)/(R+1)):0;
    if(a>ba){ba=a; best=b;}
  }
  if(!best)return null;
  const p=pad===undefined?4:pad;
  return [best[0]+p,best[1]+p,best[2]-p,best[3]-p];
}

/* ACADEMI на военно-морской станции Сил-Бич: обвалованные склады
   боеприпасов рядами (как у настоящей NWS Seal Beach), штаб и казармы,
   стрельбища и полоса препятствий, клиника кибер-улучшений, у залива
   Анахайм — причал с военными кораблями. */
SITES['academi-newport']={r:2600,a:0,k0:1.8,b(g){
  const b=kLotBlock(g,0,0,300,6);
  if(b){const cx=(b[0]+b[2])/2, cy=(b[1]+b[3])/2;
    kBox(g,cx,cy,Math.min(110,b[2]-b[0]-20),Math.min(60,b[3]-b[1]-20),'tan',26,{key:1});}
  let clinic=false, rng=0;
  kPack(g,-1300,-1500,1900,-120,80,{maxw:4,maxh:1,gap:18,ground:'mildirt'},(x,y,w,h,i)=>{
    if(Math.hypot(x,y)>700){                                 // поле обвалованных складов
      for(let q=0;q<Math.floor(w/45);q++)kIgloo(g,x-w/2+22+q*45,y,90);
      return;}
    if(!clinic&&w>=120){clinic=kBox(g,x,y,w*0.7,h*0.7,'white',18); if(clinic){g.rect(x,y,16,5,'rred',{free:1}); g.rect(x,y,5,16,'rred',{free:1}); return;}}
    if(rng<2&&w>=220){rng++; g.rect(x,y,w,h*0.6,'dirt'); g.rect(x+w/2-6,y,8,h*0.6,'mound',{H:6});
      for(let q=0;q<10;q++)g.rect(x-w/2+10+q*8,y,2,h*0.5,'rdark',{lod:3,free:1}); return;}
    if(i%5===2){g.rect(x,y,w,h,'apron'); for(let q=0;q<Math.floor(w/26);q++)kHeli(g,x-w/2+13+q*26,y,10); return;}
    kBox(g,x,y,w,h*0.5,'tan',12,{roof:'milr'});
  });
  /* корабли в заливе Анахайм */
  const bay=g.at(33.7360,-118.0960);
  for(let i=0;i<3;i++)kShip(g,bay[0]+i*190-190,bay[1]+(i%2?40:-30),150,20,-25,{cargo:0,water:1});
  g.base(50,'mildirt');
  kPerimeter(g,60,{towers:1});
}};

/* MAXXWELL Security на трассе к Мохаве: восьмиугольник взрывозащитной
   стены с вышками, бункер штаба, парк бронемашин, вертолётные площадки,
   ангар и короткая полоса для челноков в зеркальную цитадель. */
SITES.maxxwell={r:1700,a:0,k0:2,b(g){
  const oct=[]; for(let i=0;i<8;i++){const t=(i*45+22.5)*DEG; oct.push(Math.cos(t)*420,Math.sin(t)*420);}
  g.poly(oct,'conc');
  kFence(g,oct,{close:1,wall:6,towers:1,step:160,tm:'black'});
  kBox(g,0,0,80,50,'black',10,{key:1,roof:'arc'});
  kTower(g,-120,-60,8,8,80,{m:'grey'});                      // мачта связи
  kHall(g,180,-150,90,60,{m:'black',H:16});
  g.rect(-170,180,220,120,'apron'); for(let a=0;a<8;a++)for(let b=0;b<3;b++)g.rect(-260+a*26,140+b*34,7,14,'black',{lod:2,free:1});
  for(let i=0;i<6;i++)kHeli(g,-240+i*90,-300,18);
  kRunway(g,1150,0,1200,30,{verge:'dirt',taxi:0});
  g.rect(560,0,260,90,'apron');
}};

/* ESCADRON: передовая база у водохранилища Суитуотер — не на воде, а на
   ровной земле к востоку: периметр из габионов HESCO, жилые контейнеры,
   вертолётные площадки, парк машин, стрельбище. */
SITES.escadron={r:900,a:0,k0:2.4,at:[32.7027,-116.9672],b(g){
  const P_=[-220,-150, 60,-230, 260,-90, 230,170, -40,240, -250,90];
  g.poly(P_,'dirt');
  kFence(g,P_,{close:1,wall:5,towers:1,step:120,tm:'tan'});
  kBox(g,0,0,40,24,'tan',8,{key:1});
  for(let a=0;a<6;a++)for(let b=0;b<3;b++)g.rect(-160+a*26,-90+b*16,20,8,'c3',{H:3});
  for(let i=0;i<4;i++)kHeli(g,120+(i%2)*60,-40+Math.floor(i/2)*60,16);
  g.rect(-90,140,170,60,'apron'); for(let q=0;q<9;q++)g.rect(-160+q*18,140,7,14,'tan',{lod:2,free:1});
  g.rect(-500,0,420,30,'dirt'); g.rect(-292,0,8,30,'mound',{H:5});
}};

/* TST — Tescler Security Technologies: ангары паукотанков и боевых
   роботов, полигон с препятствиями, ульи дронов, площадки турелей,
   лаборатория нанороботов; периметр с автоматическими турелями. */
SITES.tst={r:1000,a:-33,k0:2.4,b(g){
  kHall(g,0,0,160,70,{m:'black',H:20,key:1}); g.rect(0,0,160,8,'rred',{free:1});
  let arena=false;
  kPack(g,-800,-600,800,600,90,{maxw:3,maxh:2,gap:20,ground:'pave'},(x,y,w,h,i)=>{
    if(!arena&&w>=200&&h>=120){arena=true; g.rect(x,y,w,h,'ash');
      for(let q=0;q<26;q++)g.rect(x+(g.rnd(q)-0.5)*w*0.85,y+(g.rnd(q+50)-0.5)*h*0.85,6+g.rnd(q+9)*10,4+g.rnd(q+19)*8,'conc',{H:3,free:1,r:g.rnd(q+29)*90});
      return;}
    if(i%5===1){for(let q=0;q<Math.max(1,Math.floor(w/40));q++)kTower(g,x-w/2+20+q*40,y,12,12,60,{m:'hred'}); return;}
    if(i%5===3){for(let q=0;q<Math.max(1,Math.floor(w/34));q++){g.circ(x-w/2+17+q*34,y,9,'grey',{H:4}); g.line([x-w/2+17+q*34,y,x-w/2+31+q*34,y-8],'rdark',2,{lod:2});} return;}
    kHall(g,x,y,w,h,{m:i%2?'black':'white',H:16,rib:14});
  });
  g.base(25,'base0');
  kPerimeter(g,35,{towers:1,tm:'black'});
}};

/* LAPD: штаб в квартале у городской ратуши — башня с вертолётной площадкой
   и ангаром дронов на крыше, подиум, двор с машинами патруля. */
SITES.lapd={r:450,k0:3,b(g){
  const b=kLotBlock(g,0,0,260,5,90); if(!b)return;
  const cx=(b[0]+b[2])/2, cy=(b[1]+b[3])/2, W=b[2]-b[0], H=b[3]-b[1];
  g.rect(cx,cy,W,H,'dplaza');
  kBox(g,cx,cy,W*0.8,H*0.75,'navy',14,{roof:0});
  kTower(g,cx,cy,Math.min(60,W*0.5),Math.min(40,H*0.5),150,{m:'hglass',key:1,heli:1});
  kLot(g,cx,b[3]-12,W*0.8,20,{fill:0.9,chk:0});
}};
/* SWAT, D-взвод: гараж броневиков, учебная башня для штурма, площадка. */
SITES.swat={r:400,k0:3,b(g){
  const b=kLotBlock(g,0,0,220,5,180); if(!b)return;
  const cx=(b[0]+b[2])/2, cy=(b[1]+b[3])/2, W=b[2]-b[0], H=b[3]-b[1];
  g.rect(cx,cy,W,H,'apron');
  kHall(g,cx-W*0.18,cy,W*0.5,H*0.7,{m:'navy',H:12,key:1});
  kTower(g,cx+W*0.3,cy-H*0.2,14,14,40,{m:'conc'});
  kHeli(g,cx+W*0.3,cy+H*0.22,Math.min(14,W*0.15));
  kFence(g,[b[0],b[1],b[2],b[1],b[2],b[3],b[0],b[3]],{close:1,wall:2});
}};
/* A-FORCE: укреплённый двор — ангар конвертопланов, две площадки,
   командный бункер, взрывозащитные стены. */
SITES.aforce={r:400,k0:3,b(g){
  const b=kLotBlock(g,0,0,220,5,180); if(!b)return;
  const cx=(b[0]+b[2])/2, cy=(b[1]+b[3])/2, W=b[2]-b[0], H=b[3]-b[1];
  g.rect(cx,cy,W,H,'conc');
  kHall(g,cx-W*0.2,cy,W*0.45,H*0.6,{m:'black',H:16,key:1});
  kHeli(g,cx+W*0.25,cy-H*0.22,Math.min(16,W*0.16)); kHeli(g,cx+W*0.25,cy+H*0.22,Math.min(16,W*0.16));
  g.rect(cx,cy+H*0.4,W*0.3,H*0.12,'tan',{H:5});
  kFence(g,[b[0],b[1],b[2],b[1],b[2],b[3],b[0],b[3]],{close:1,wall:3,towers:1,step:80,tm:'black'});
}};

/* ── даунтаун и корпоративные башни ───────────────────────────────── */
/* WHITE ROCK: чёрный монолит без вывесок на тихой площади с водой. */
SITES.whiterock={r:400,k0:3,at:[34.0484,-118.2552],b(g){
  const b=kLotBlock(g,0,0,240,5,200); if(!b)return;
  const cx=(b[0]+b[2])/2, cy=(b[1]+b[3])/2, W=b[2]-b[0], H=b[3]-b[1];
  g.rect(cx,cy,W,H,'dplaza');
  g.rect(cx,cy+H*0.3,W*0.6,H*0.18,'pool',{free:1});
  kTower(g,cx,cy-H*0.08,Math.min(46,W*0.5),Math.min(46,H*0.5),270,{m:'hblack',crown:'rdark',key:1});
}};
/* ENNCOM: Сенчури-Тауэр — сверхвысотка 400 м в синем стекле, венчающая
   Сенчури-Сити; рядом старые треугольные башни Century Plaza, площадь
   с фонтаном и посты охраны. */
SITES['enncom-hq']={r:450,k0:3,b(g){
  const b=kLotBlock(g,0,0,300,5,220); if(!b)return;
  const cx=(b[0]+b[2])/2, cy=(b[1]+b[3])/2, W=b[2]-b[0], H=b[3]-b[1];
  g.rect(cx,cy,W,H,'dplaza');
  const s_=Math.min(110,W*0.62,H*0.62);
  g.poly([cx-s_/2,cy+s_*0.42, cx,cy-s_*0.5, cx+s_/2,cy+s_*0.42],'hglass',{H:400,key:1});   // трёхгранная башня 400 м
  g.poly([cx-s_*0.28,cy+s_*0.24, cx,cy-s_*0.26, cx+s_*0.28,cy+s_*0.24],'enn',{free:1});
  g.circ(cx,cy,s_*0.08,'pad',{free:1});
  if(W>150){g.poly([b[0]+12,cy+22, b[0]+40,cy-24, b[0]+54,cy+26],'h3',{H:150});
            g.poly([b[2]-12,cy+22, b[2]-40,cy-24, b[2]-54,cy+26],'h3',{H:150});}
  g.circ(cx,b[3]-Math.min(18,H*0.12),Math.min(12,H*0.08),'pool',{free:1});
  for(const [dx,dy] of [[-1,-1],[1,-1],[-1,1],[1,1]])g.rect(cx+dx*(W/2-6),cy+dy*(H/2-6),5,5,'enn',{H:3,free:1});
}};

/* Клуб 2112: здание Subway Terminal (417 S Hill St) — бывший терминал
   метро Pacific Electric, закрытого в 1955 году. Под ним — платформы,
   а на северо-запад уходит заброшенный тоннель Белмонт. */
SITES.club2112={r:1800,k0:3,at:[34.0503,-118.2512],b(g){
  const q=g.spot(0,0,56,40,120)||[0,0];
  g.move(q[0],q[1]);
  kBox(g,0,0,56,40,'brick',45,{key:1});
  g.rect(-31,0,8,16,'rred',{free:1});                        // вход с неоном
  g.rect(0,0,140,30,'rred',{free:1,lod:2,claim:0,occ:0});
  const t=g.at(34.0614,-118.2633);                           // портал тоннеля Белмонт
  g.line([0,0,t[0],t[1]],'kerb',4,{dash:'14,10',lod:1});
}};
/* Литл-Италия: старые кирпичные дома у северного Бродвея, пьяцца
   с итальянской церковью Святого Петра, палаццо «Семьи» с внутренним двором. */
SITES.littleitaly={r:400,k0:3,b(g){
  let done=0;
  for(const [x,y] of [[0,0],[120,-80],[-120,80],[140,90],[-130,-90],[0,170],[0,-170]]){
    const b=kLotBlock(g,x,y,160,3); if(!b)continue;
    const cx=(b[0]+b[2])/2, cy=(b[1]+b[3])/2, W=b[2]-b[0], H=b[3]-b[1];
    if(W<30||H<30)continue;
    if(done===0){                                            // пьяцца и церковь
      g.rect(cx,cy,W,H,'dplaza'); kBox(g,cx-W*0.2,cy,Math.min(26,W*0.3),Math.min(44,H*0.6),'stone',16,{key:1});
      g.rect(cx-W*0.2,cy-Math.min(22,H*0.3),8,8,'tile',{H:30,free:1});
      kTrees(g,cx,cy-H*0.4,cx+W*0.45,cy+H*0.4,8,{r:3,lod:1});
    }else if(done===1){                                      // палаццо «Семьи»
      g.rect(cx,cy,W,H,'dplaza'); g.ring(cx,cy,Math.min(W,H)*0.42,Math.min(W,H)*0.42,9,'tile',{H:12}); g.circ(cx,cy,4,'pool',{free:1});
    }else{                                                   // кирпичные дома в два-четыре этажа, плотно, с дворами-колодцами
      g.rect(cx,cy,W,H,'res');
      for(let r=0;r<Math.floor(H/19);r++)for(let q=0;q<Math.floor(W/13);q++){
        if(r>0&&r<Math.floor(H/19)-1&&q>0&&q<Math.floor(W/13)-1&&(q+r)%3===0)continue;     // дворы
        kBox(g,b[0]+6.5+q*13,b[1]+9.5+r*19,11.5,17,(q+r)%4?'brick':(q%2?'tile':'stone'),9+((q*3+r)%3)*3,{roof:0});
      }
    }
    done++;
  }
}};

/* ── бары и клубы ─────────────────────────────────────────────────── */
/* VALHALLA: длинный дом-бар, двор с бронемашинами, тир. */
SITES.valhalla={r:200,k0:3.5,b(g){
  const p=g.spot(0,0,46,40,150); if(!p)return;
  const [x,y]=p;
  kBox(g,x,y-6,40,14,'black',8,{key:1,roof:'rred'});
  g.rect(x,y+12,44,20,'apron');
  for(let q=0;q<4;q++)g.rect(x-16+q*11,y+12,6,12,q%2?'mil':'wreck',{lod:2,free:1});
  g.rect(x+26,y,6,30,'conc',{H:4});
}};
/* DRIVE: бар Street Kidzz и площадка перед ним — рампы, мотоциклы. */
SITES.drive={r:160,k0:3.5,b(g){
  const p=g.spot(0,0,34,30,140); if(!p)return;
  const [x,y]=p;
  kBox(g,x,y-8,22,14,'brick',7,{key:1,roof:'rneon'});
  g.rect(x,y+8,30,16,'dplaza');
  g.arcb(x-8,y+10,2,6,180,360,'conc',{lod:2}); g.arcb(x+8,y+10,2,6,0,180,'conc',{lod:2});
}};
/* RUNNER: клуб в старом складе, очередь у входа, неон по коньку. */
SITES.runner={r:200,k0:3.5,b(g){
  const p=g.spot(0,0,56,40,150); if(!p)return;
  const [x,y]=p;
  kHall(g,x,y-4,50,28,{m:'black',H:10,key:1});
  g.line([x-25,y-4,x+25,y-4],'neonl',2,{lod:1});
  g.rect(x,y+16,40,8,'dplaza');
  for(let q=0;q<14;q++)g.circ(x-18+q*2.8,y+16,0.8,'rneon',{lod:3,free:1});
}};

/* ── кампусы, лаборатории, клиники, резиденции ──────────────────────── */
/* учебный корпус в испанском стиле: черепица, внутренний двор */
function kCourt(g,x,y,w,h,o){
  o=o||{};
  kAt(g,x,y,o.r,()=>{
    const t=Math.min(w,h)*0.28;
    if(!g.rect(0,-h/2+t/2,w,t,o.m||'tile',{H:o.H||14,key:o.key}))return;
    g.rect(0,h/2-t/2,w,t,o.m||'tile',{H:o.H||14});
    g.rect(-w/2+t/2,0,t,h-2*t,o.m||'tile',{H:o.H||14}); g.rect(w/2-t/2,0,t,h-2*t,o.m||'tile',{H:o.H||14});
    g.rect(0,0,w-2*t,h-2*t,'dlawn',{free:1});
  });
}
/* корпус кампуса: прямоугольник с крышей-вставкой, газон вокруг — без проверки газона */
function kCampusFill(g,x0,y0,x1,y1,cell,mats,o){
  o=o||{};
  kPack(g,x0,y0,x1,y1,cell,{maxw:o.maxw||2,maxh:o.maxh||2,gap:o.gap||30,ground:'lawn',skip:o.skip||0.1,mask:o.mask},(x,y,w,h,i)=>{
    const m=mats[i%mats.length];
    if(i%5===3&&w>60)kCourt(g,x,y,w*0.85,h*0.85,{m});
    else kBox(g,x,y,w*0.8,h*0.6,m,14+((i*7)%4)*6,{roof:0});
    if(i%2)kTrees(g,x-w/2,y-h/2,x+w/2,y+h/2,6,{r:4,s:i*9});
  });
}

/* JPL, приватизированная ARMACHAM: террасы корпусов на конусе выноса
   Арройо-Секо, большой цех сборки аппаратов, центр управления полётами,
   космический симулятор, «марсианский двор» с камнями; забор и пост ARMACHAM. */
SITES.jpl={r:1100,a:-15,k0:2.4,b(g){
  kHall(g,-150,-260,150,70,{m:'white',H:24,key:1});       // сборочный цех аппаратов
  kBox(g,60,-320,80,50,'hglass',22);                       // центр управления
  g.circ(-330,-150,22,'white',{H:30});                     // космический симулятор
  g.rect(180,-120,80,50,'dsand',{chk:1}); for(let i=0;i<9;i++)g.circ(150+g.rnd(i)*60,-140+g.rnd(i+9)*40,2.2,'stone',{lod:2,free:1});
  kCampusFill(g,-700,-750,500,250,70,['white','grey','white','arm'],{maxw:3,maxh:1,gap:22});
  kLot(g,300,150,180,60); kLot(g,-500,180,160,60);
  g.base(40,'scrub');
  kPerimeter(g,45,{towers:0});
  kBox(g,350,260,24,14,'arm',6);                           // пост ARMACHAM у ворот
}};

/* Калтех: черепичные корпуса вокруг Оливковой аллеи, круглый Бекман,
   библиотека Милликена с бассейном, черепаший пруд, стадион Турнамент-парк. */
SITES.caltech={r:900,a:0,k0:2.6,b(g){
  g.circ(120,-230,26,'white',{H:22,key:1});                // аудитория Бекмана
  kTower(g,0,-60,24,24,40,{m:'stucco'}); g.rect(0,-10,24,50,'pool',{free:1});   // Милликен и бассейн
  g.ell(-120,-140,22,14,'pond',{chk:1});                    // черепаший пруд
  g.line([-320,-130,330,-130],'path',5,{lod:1});            // Оливковая аллея
  kOval(g,190,160,{r:0});
  kCampusFill(g,-340,-460,370,330,60,['tile','tile','stucco'],{maxw:2,maxh:2,gap:20});
  g.base(20,'lawn');
}};

/* UCLA: кирпичные Ройс-холл и Пауэлл с площадью Диксона, павильон Поли,
   стадион Дрейка, медицинский центр с вертолётной площадкой, общежития
   на холме, сад скульптур; посты охраны по периметру. */
SITES.ucla={r:1300,a:0,k0:2.2,b(g){
  const A=(la,lo)=>g.at(la,lo);
  const q=A(34.0722,-118.4420), pa=A(34.0702,-118.4468), dr=A(34.0715,-118.4484), mc=A(34.0665,-118.4460),
        sg=A(34.0755,-118.4400), rh=A(34.0725,-118.4520);
  g.rect(q[0],q[1],140,60,'dlawn',{chk:0});
  kBox(g,q[0]-95,q[1],50,90,'brick',22,{key:1}); kBox(g,q[0]+95,q[1],60,70,'brick',22);   // Ройс и Пауэлл
  g.circ(q[0]+95,q[1],12,'tile',{free:1});
  g.ell(pa[0],pa[1],58,46,'stand',{H:24}); g.ell(pa[0],pa[1],34,24,'dplaza',{free:1});   // павильон Поли
  kOval(g,dr[0],dr[1],{});
  kHall(g,mc[0],mc[1],200,110,{m:'white',H:40}); kHeli(g,mc[0]+40,mc[1],16);
  g.rect(sg[0],sg[1],160,120,'lawn'); kTrees(g,sg[0]-80,sg[1]-60,sg[0]+80,sg[1]+60,30,{r:4});
  for(let i=0;i<6;i++)kBox(g,rh[0]-110+(i%3)*110,rh[1]-50+Math.floor(i/3)*100,40,40,'h2',45,{roof:0});
  kCampusFill(g,-900,-850,700,700,80,['brick','brick','stucco','white'],{maxw:2,maxh:2,gap:26});
  g.base(25,'lawn');
  kPerimeter(g,30,{towers:1,tm:'navy'});
}};

/* UCR: колокольня и старый кампус, корпоративные академии в стекле,
   частные школы за оградами, пустые общежития — то, что осталось от
   студенческого города; к западу от шоссе — опытные цитрусовые сады. */
SITES.ucr={r:1700,a:0,k0:2.2,b(g){
  kTower(g,0,0,12,12,50,{m:'stone',key:1}); g.rect(0,60,120,70,'dlawn',{chk:1});
  kCampusFill(g,-150,-600,800,350,70,['brick','stucco','white'],{maxw:2,maxh:2,gap:22,mask:(x,y)=>Math.hypot(x,y)>60});
  for(const [x,y,m] of [[650,-500,'arm'],[750,250,'mercel']]){const p=g.spot(x,y,90,60,250); if(p)kBox(g,p[0],p[1],90,60,'hglass',30,{roof:m});}
  for(let i=0;i<6;i++){const p=g.spot(-80+i*120,480,40,26,200); if(p)kBox(g,p[0],p[1],40,26,'ruin',14,{roof:0});}
  const cg=g.at(33.9660,-117.3440);                        // цитрусовые сады опытной станции
  for(let a=-14;a<=14;a++)for(let b=-8;b<=8;b++)g.circ(cg[0]+a*24,cg[1]+b*24,4,'tree',{lod:1,chk:1});
  g.base(30,'lawn');
}};

/* Учебный центр им. Маккейна: центрифуга, бассейн невесомости, стенд
   с макетом ракеты, корпуса тренажёров, плац с флагами, общежития. */
SITES.mccain={r:800,a:0,k0:2.6,b(g){
  const b=kLotBlock(g,0,200,700,10,250)||[-300,0,300,400];
  const cx=(b[0]+b[2])/2, cy=(b[1]+b[3])/2;
  g.circ(cx-120,cy-60,32,'white',{H:16,key:1});            // центрифуга
  kHall(g,cx+60,cy-80,110,50,{m:'arm',H:18}); g.rect(cx+60,cy-80,70,26,'pool',{free:1,lod:1});   // бассейн невесомости
  kTower(g,cx+180,cy+60,12,12,70,{m:'hwhite'}); kTower(g,cx+200,cy+60,8,8,85,{m:'black'});      // макет ракеты у башни
  g.rect(cx-60,cy+90,120,60,'dplaza'); for(let i=0;i<5;i++)g.circ(cx-100+i*20,cy+60,1.5,'rwhite',{lod:2,free:1});
  kCampusFill(g,b[0],b[1],b[2],b[3],60,['arm','white','grey'],{maxw:2,maxh:1,gap:20});
  g.base(20,'lawn');
  kPerimeter(g,25,{});
}};

/* Президентская библиотека Рейгана: на вершине холма — здание в стиле
   калифорнийских миссий вокруг двора, павильон «Борта номер один» со
   стеклянной стеной, могила на западной лужайке; серпантин подъезда. */
SITES.reagan={r:1300,a:0,k0:2.4,b(g){
  const hill=[]; for(let i=0;i<16;i++){const t=i/16*2*Math.PI, r=560+g.rnd(i)*180; hill.push(Math.cos(t)*r,Math.sin(t)*r*0.85);}
  g.poly(hill,'scrub');
  g.ell(0,0,240,190,'lawn');
  kCourt(g,0,0,150,110,{m:'tile',H:12,key:1});
  kHall(g,140,-40,110,70,{m:'white',H:20,ribs:0}); g.rect(140,-40,40,70,'glass',{free:1});
  kPlane(g,140,-40,46,44,0);
  g.arcb(-130,10,20,36,90,270,'stone',{H:2}); g.circ(-130,10,8,'dlawn',{free:1});   // могила
  g.line([-60,120,-30,140],'wall',3,{lod:2});                // кусок Берлинской стены
  const p=[];
  for(let i=0;i<=60;i++){const t=i/60; p.push(Math.sin(t*Math.PI*3.2)*150*(1-t*0.3),140+t*620);}
  g.line(p,'road',9);                                       // серпантин подъезда по склону
  kLot(g,-120,240,140,50,{chk:0}); kLot(g,120,240,140,50,{chk:0});
}};

/* Штаб исследований Sypher в Пасадине: зеркальная пирамида поменьше
   мохавской — и стеклянные крылья лабораторий в саду. */
SITES['sypher-lab']={r:400,k0:3,b(g){
  const b=kLotBlock(g,0,0,300,6,200); if(!b)return;
  const cx=(b[0]+b[2])/2, cy=(b[1]+b[3])/2, W=b[2]-b[0], H=b[3]-b[1];
  g.rect(cx,cy,W,H,'lawn');
  const s=Math.min(90,W*0.5,H*0.5);
  kPyramid(g,cx,cy,s,60,{key:1});
  if(W>s+60){kBox(g,b[0]+(W-s)/4,cy,(W-s)/2-16,H*0.6,'sypher',14); kBox(g,b[2]-(W-s)/4,cy,(W-s)/2-16,H*0.6,'sypher',14);}
}};
/* CHERON: офис исследовательского подразделения — стекло и двор с лабораториями. */
SITES['cheron-lab']={r:350,k0:3,b(g){
  const b=kLotBlock(g,0,0,240,6,180); if(!b)return;
  const cx=(b[0]+b[2])/2, cy=(b[1]+b[3])/2, W=b[2]-b[0], H=b[3]-b[1];
  g.rect(cx,cy,W,H,'dplaza');
  kCourt(g,cx,cy,Math.min(110,W-10),Math.min(80,H-10),{m:'hglass',H:30,key:1});
}};
/* IBMMG: квантовый вычислительный корпус — глухой зал с градирнями на
   кровле, криогенные цистерны, подстанция; ничего лишнего. */
SITES['ibmmg-lab']={r:600,a:0,k0:2.6,b(g){
  kHall(g,0,0,160,90,{m:'ibm',H:18,key:1,ribs:0});
  for(let a=0;a<6;a++)for(let b=0;b<2;b++)g.circ(-60+a*24,-20+b*40,7,'rdark',{lod:1,free:1});
  for(let q=0;q<4;q++)g.circ(130,-30+q*22,8,'tank',{H:12});
  g.rect(-140,60,70,50,'dconc'); for(let a=0;a<3;a++)for(let b=0;b<2;b++)g.rect(-160+a*20,48+b*24,8,8,'grey',{H:5});
  kLot(g,40,110,140,40);
  g.base(40,'lawn');
  kPerimeter(g,40,{});
}};
/* Первый офис и музей TECSLER: старый двухэтажный офис 2000-х, белый
   павильон музея, шоурум и площадка с машинами всех поколений. */
SITES['tecsler-museum']={r:350,k0:3,b(g){
  const b=kLotBlock(g,0,0,220,6,180); if(!b)return;
  const cx=(b[0]+b[2])/2, cy=(b[1]+b[3])/2, W=b[2]-b[0], H=b[3]-b[1];
  g.rect(cx,cy,W,H,'dplaza');
  kBox(g,cx-W*0.25,cy,Math.min(40,W*0.3),Math.min(24,H*0.4),'stucco',8,{roof:0});
  g.ell(cx+W*0.15,cy,Math.min(50,W*0.25),Math.min(30,H*0.3),'rwhite',{H:12,key:1});
  for(let q=0;q<10;q++)g.rect(cx-W*0.4+q*W*0.08,cy+H*0.38,2.2,4.8,q%3?'rred':'rdark',{lod:3,free:1});
}};
/* MERCEL, клиника за миллионы в Санта-Барбаре: белая вилла под черепицей
   в саду, бассейны, площадка для вертолёта, охраняемые ворота. */
SITES['mercel-clinic']={r:350,k0:3,b(g){
  const b=kLotBlock(g,0,0,240,6,180); if(!b)return;
  const cx=(b[0]+b[2])/2, cy=(b[1]+b[3])/2, W=b[2]-b[0], H=b[3]-b[1];
  g.rect(cx,cy,W,H,'lawn');
  kCourt(g,cx-W*0.12,cy,Math.min(80,W*0.6),Math.min(56,H*0.6),{m:'stucco',H:12,key:1});
  g.rect(cx-W*0.12,cy,Math.min(80,W*0.6)*0.3,Math.min(56,H*0.6)*0.2,'pool',{free:1});
  if(W>90)kHeli(g,b[2]-18,cy-H*0.25,12);
  kTrees(g,b[0],b[1],b[2],b[3],20,{m:'palm',r:3});
}};
/* Резиденции TETRAVALLE, EINZIGER, CERCORE: три усадьбы за общей стеной
   и закрытый клуб между ними — не производят, демонстрируют статус. */
SITES['euro-res']={r:700,a:0,k0:2.6,b(g){
  const b=kLotBlock(g,0,0,520,8,320); if(!b)return;
  const cx=(b[0]+b[2])/2, cy=(b[1]+b[3])/2, W=b[2]-b[0], H=b[3]-b[1];
  g.rect(cx,cy,W,H,'rich');
  const along=W>=H, n=3, cw=(along?W:H)/n;
  for(let i=0;i<n;i++){
    const x=along?b[0]+cw*(i+0.5):cx, y=along?cy:b[1]+cw*(i+0.5), w=along?cw-14:W-14, h=along?H-14:cw-14;
    g.rect(x,y,w,h,'lawn');
    kCourt(g,x,y-h*0.08,Math.min(70,w*0.6),Math.min(50,h*0.5),{m:i===1?'stone':'stucco',H:12,key:i===0});
    g.rect(x,y+h*0.3,Math.min(30,w*0.3),Math.min(12,h*0.12),'pool',{free:1});
    kTrees(g,x-w/2,y-h/2,x+w/2,y+h/2,Math.round(w*h/700),{r:4,s:i*40});
  }
  const c=g.spot(cx,cy,40,26,60); if(c)kBox(g,c[0],c[1],40,26,'trav',10);    // закрытый клуб
  kFence(g,[b[0],b[1],b[2],b[1],b[2],b[3],b[0],b[3]],{close:1,wall:2.5,gaps:[2]});
}};

/* Частный инвестклуб WHITE ROCK: старый особняк клуба с садом за стеной. */
SITES['wr-club']={r:300,k0:3,b(g){
  const b=kLotBlock(g,0,0,160,5,150); if(!b)return;
  const cx=(b[0]+b[2])/2, cy=(b[1]+b[3])/2, W=b[2]-b[0], H=b[3]-b[1];
  g.rect(cx,cy,W,H,'lawn');
  kCourt(g,cx,cy-H*0.15,Math.min(50,W*0.7),Math.min(36,H*0.5),{m:'stucco',H:10,key:1});
  kFence(g,[b[0],b[1],b[2],b[1],b[2],b[3],b[0],b[3]],{close:1,wall:2});
  kTrees(g,b[0],cy+H*0.1,b[2],b[3],8,{r:3});
}};
/* Лаборатории Sypher в холмах: корпуса, врезанные в склон, порталы
   подземных уровней, радары; двойная ограда с колючкой и вышками,
   серпантин к посту на въезде. */
SITES['sypher-hills']={r:900,a:0,k0:2.6,b(g){
  const p=g.spot(150,-150,320,220,450)||[150,-150];
  const [x,y]=p;
  for(let i=0;i<7;i++)kBox(g,x-120+i*42,y-60+i*24,80,18,'sypher',8,{key:i===0,roof:0});   // террасы в склоне
  for(let i=0;i<4;i++)g.rect(x+150,y-70+i*34,16,10,'black',{H:3});                          // порталы нижних уровней
  kDome(g,x-150,y+80,16,{m:'white'}); kDome(g,x-110,y+120,11,{m:'white'}); kHeli(g,x+40,y+110,14);
  g.line([x+60,y+140,x+150,y+220,x+120,y+300,x+210,y+380],'road',7);                         // серпантин к посту
  kBox(g,x+210,y+380,14,10,'black',5,{roof:0});
  g.base(70,'scrub');
  kPerimeter(g,80,{towers:1}); kPerimeter(g,95,{});
}};

/* ── арены, трассы, башни ─────────────────────────────────────────── */
smat('asph',1,'#1f1e25'); smat('hmte',6,'#6a6680');

/* Клуб Blackout в промзоне Оушенсайда: клуб в старом складе, стоянка,
   прямая для дрэг-заездов со стартовыми огнями, будка тотализатора. */
SITES.blackout={r:700,k0:2.8,b(g){
  const p=g.spot(0,0,60,34,300)||[0,0];
  kHall(g,p[0],p[1],56,30,{m:'black',H:9,key:1}); g.line([p[0]-28,p[1]-15,p[0]+28,p[1]-15],'neonl',2,{lod:1});
  kLot(g,p[0],p[1]+50,90,50,{fill:0.85});
  const q=g.spot(p[0],p[1]-120,420,30,400);
  if(q){kRunway(g,q[0],q[1],402,16,{verge:'lot',fit:0});
    for(let i=0;i<5;i++)g.circ(q[0]-196,q[1]-8+i*4,1.4,i<3?'rred':'markY',{lod:2,free:1});
    kBox(g,q[0]-150,q[1]-28,12,8,'neony',4,{roof:0});}
}};

/* Эмпайр Арена, Помона: крытый мегастадион UCFL (чаша 300×250 м),
   площадь, гаражи-стоянки, гостиницы и бары города-арены. */
SITES['empire-arena']={r:800,k0:2.4,b(g){
  const p=g.spot(-30,0,330,290,400)||[0,0];
  kStadium(g,p[0],p[1],150,125,{H:55,key:1,arena:1,field:'dplaza'});
  g.ell(p[0],p[1],42,34,'rneon',{free:1,lod:1});            // ринг-октагон под куполом
  const s=[[p[0]-250,p[1]-150],[p[0]+250,p[1]-150],[p[0]-250,p[1]+160],[p[0]+250,p[1]+160]];
  s.forEach(([x,y],i)=>{const q=g.spot(x,y,i%2?70:110,60,200); if(!q)return;
    if(i%2)kTower(g,q[0],q[1],40,30,90,{m:'h3',crown:'rneon'}); else kBox(g,q[0],q[1],110,60,'conc',22,{roof:'lot'});});
}};

/* Трасса SANTA-YNEZ-EXXFORMULA: скоростной трёховал 4 км с виражами
   (как Талладега), боксы и пит-лейн, главная трибуна; вокруг — стадионы,
   спорт-бары вдоль дороги и гаражные мастерские. */
SITES.exxformula={r:2600,a:0,k0:1.8,at:[34.5750,-120.1057],b(g){
  g.push(); g.move(-380,0);                                 // центр овала западнее главной трибуны
  const T=[];                                               // трёховал: южный вираж, выгнутая прямая, северный вираж
  for(let i=0;i<=20;i++){const t=Math.PI-i/20*Math.PI; T.push(Math.cos(t)*300,500+Math.sin(t)*300);}
  T.push(380,0);
  for(let i=0;i<=20;i++){const t=-i/20*Math.PI; T.push(Math.cos(t)*300,-500+Math.sin(t)*300);}
  T.push(-300,500);
  g.poly(T,'grass',{claim:1});
  g.line(T,'asph',20,{close:1}); g.line(T,'mark',1,{close:1,lod:2});
  const R=[-150,350, -150,-350, 80,-420, 160,-200, 40,0, 160,200, 80,420];   // дорожное кольцо внутри
  g.line(R,'asph',12,{close:1});
  g.line([250,-480,330,0,250,480],'taxi',14);                // пит-лейн
  for(let i=0;i<14;i++)kBox(g,226,-420+i*62,18,52,'white',8,{roof:0});   // боксы
  g.rect(470,0,60,900,'stand',{H:30,key:1}); g.rect(500,0,18,900,'roof',{free:1});   // главная трибуна
  g.pop();
  for(const [x,y] of [[700,-900],[800,900],[-1300,1400]]){const q=g.spot(x,y,300,250,500); if(q)kStadium(g,q[0],q[1],110,85,{H:30});}
  const rd=g.osm('secondary',300,0,-1200,1200);
  for(let i=0;i+3<rd.length;i+=2){const dx=rd[i+2]-rd[i], dy=rd[i+3]-rd[i+1], L=Math.hypot(dx,dy), n=Math.floor(L/40);
    for(let q=0;q<n;q++){const t=q/n, x=rd[i]+dx*t+(-dy/L)*45, y=rd[i+1]+dy*t+(dx/L)*45;
      if(q%3===0)kBox(g,x,y,22,14,'com',6,{roof:0}); else if(q%3===1)kHall(g,x,y,26,18,{m:'ind',H:6,ribs:0});}}
}};

/* Mega Tower Eight: одна из первых восьми башен Оушенсайда — 600 м,
   подошва 120×120; у подножия — рынок, променады на опорах расходятся
   крестом, вокруг — трущобы. Рядом мёртвый хаб, который так и не открыли. */
SITES.mte8={r:700,k0:2.6,b(g){
  const b=kLotBlock(g,0,0,500,4,200)||[-200,-200,200,200];
  const cx=(b[0]+b[2])/2, cy=(b[1]+b[3])/2, W=b[2]-b[0], H=b[3]-b[1];
  g.rect(cx,cy,W,H,'poor');
  kShacks(g,b[0],b[1],b[2],b[3],Math.floor(W*H/260),{s:7});
  g.rect(cx,cy,190,190,'dplaza',{free:1});
  for(let a=0;a<8;a++)for(let q=0;q<8;q++)g.rect(cx-80+a*22,cy-80+q*22,8,6,'c'+((a+q)%5),{lod:2,free:1});   // рынок
  kTower(g,cx,cy,120,120,600,{m:'hmte',crown:'rdark',key:1,heli:1});
  for(const [dx,dy] of [[1,0],[-1,0],[0,1],[0,-1]])g.line([cx+dx*60,cy+dy*60,cx+dx*Math.min(W/2,220),cy+dy*Math.min(H/2,220)],'dplaza',10,{lod:0});
  const q=g.spot(cx+W/2+40,cy,120,40,300); if(q){kHall(g,q[0],q[1],110,30,{m:'ruin',H:12}); g.line([q[0]-55,q[1]+24,q[0]+55,q[1]+24],'rail',2);}
}};

/* ── достопримечательности ────────────────────────────────────────── */
/* Обсерватория Гриффита: здание с тремя медными куполами на вершине,
   газон с монументом астрономам — вокруг бетон и грязь бывшего парка. */
SITES['griffith-obs']={r:600,a:0,k0:2.8,b(g){
  const H=[];
  for(let i=0;i<14;i++){const t=i/14*2*Math.PI, r=330+g.rnd(i)*120; H.push(Math.cos(t)*r,Math.sin(t)*r*0.8);}
  g.poly(H,'dirt');
  for(let i=0;i<10;i++)g.rect((g.rnd(i+30)-0.5)*500,(g.rnd(i+60)-0.5)*380,40+g.rnd(i)*60,30+g.rnd(i+5)*40,'conc',{r:g.rnd(i+7)*90});
  g.rect(0,60,130,90,'lawn');
  kBox(g,0,0,72,30,'stone',18,{key:1,roof:0});
  g.circ(0,0,13,'copper',{H:28}); g.circ(-32,0,6,'copper',{H:20}); g.circ(32,0,6,'copper',{H:20});
  g.rect(0,70,4,4,'white',{H:12});                           // монумент астрономам
  kLot(g,-130,30,70,40,{chk:0}); kLot(g,130,30,70,40,{chk:0});
  const rd=[0,105, 60,170, -40,250, 70,330, -20,420];
  g.line(rd,'road',8);
}};

/* Зоопарк ЛА: вольеры по континентам вдоль кольцевой дорожки, пруды,
   павильоны, площадь у входа и стоянка у шоссе. Греческий театр —
   амфитеатр на 6000 мест у обсерватории, на своём месте. */
SITES.zoo={r:3600,a:0,k0:2.6,b(g){
  g.ell(-80,0,430,300,'park');
  const loop=[]; for(let i=0;i<=36;i++){const t=i/36*2*Math.PI; loop.push(-80+Math.cos(t)*300,Math.sin(t)*200);}
  g.line(loop,'path',6,{lod:1});
  const M=['dlawn','dirt','dsand','dlawn','dirt'];
  for(let i=0;i<34;i++){
    const t=i/34*2*Math.PI, r=i%2?250:350, x=-80+Math.cos(t)*r*1.1, y=Math.sin(t)*r*0.68;
    const pts=[]; for(let q=0;q<7;q++){const a=q/7*2*Math.PI, rr=22+g.rnd(i*7+q)*20; pts.push(x+Math.cos(a)*rr,y+Math.sin(a)*rr);}
    g.poly(pts,M[i%5],{chk:1});
    if(i%3===0)g.circ(x+6,y+4,7+g.rnd(i)*6,'pond',{free:1});
    if(i%4===1)kBox(g,x-10,y-8,14,10,'stone',5,{roof:0});
  }
  kTrees(g,-500,-280,340,280,120,{r:5});
  const en=g.spot(330,30,80,60,300)||[330,30];
  g.rect(en[0],en[1],80,60,'dplaza'); kBox(g,en[0],en[1]-20,40,20,'stone',8,{key:1,free:1});
  kLot(g,en[0]+140,en[1]+30,140,120);
  const gt=g.at(34.1197,-118.2962);                          // Греческий театр
  g.circ(gt[0],gt[1],120,'park');
  g.arcb(gt[0],gt[1]+10,22,78,200,340,'stand',{H:6}); g.rect(gt[0],gt[1]+26,46,16,'stone',{H:12});
  kLot(g,gt[0]+120,gt[1]+60,90,50,{chk:0});
}};

/* Мега-Блоки ENNCOM: пять колоссов по 180×110 м и 450 м высотой со
   связками-мостами, внизу площадь; вокруг фавелы и ветхие башни-времянки. */
SITES.megablocks={r:900,k0:2.4,at:[34.1380,-118.2950],b(g){
  const B=[[0,0],[-300,-160],[300,-140],[-260,230],[280,250]];
  g.rect(0,40,560,460,'conc');
  B.forEach(([x,y],i)=>kTower(g,x,y,220,140,450,{m:'hmega',crown:'rdark',key:i===0}));
  for(const [x,y] of B.slice(1))g.line([0,0,x,y],'h3',10);   // мосты-связки
  kShacks(g,-850,-750,850,750,9000,{s:3,w:6,h:5});
  for(let i=0;i<40;i++){const x=(g.rnd(i+700)-0.5)*1500, y=(g.rnd(i+800)-0.5)*1300;
    if(Math.hypot(x,y)<420)continue; kTower(g,x,y,18,18,40+g.rnd(i)*40,{m:'ruin',crown:'rdark'});}
}};

/* Аллея славы: звёзды по тротуарам Голливудского бульвара (от Ла-Бреа
   до Гауэр) и Вайн-стрит; Китайский театр Граумана с двором отпечатков,
   «Долби» (бывший «Кодак») в торговом комплексе, «Эль-Капитан», «Рузвельт». */
SITES.walk={r:1500,a:0,k0:2.8,b(g){
  const hb=g.osm('secondary',0,0,-500,1800), vn=g.osm('secondary',...g.at(34.0995,-118.3266),-330,330);
  for(const L of [hb,vn])for(const s of [-1,1]){
    const o=[]; for(let i=0;i+1<L.length;i+=2){const j=Math.min(i+2,L.length-2), k_=Math.max(i-2,0);
      const dx=L[j]-L[k_], dy=L[j+1]-L[k_+1], d=Math.hypot(dx,dy)||1; o.push(L[i]-dy/d*s*13,L[i+1]+dx/d*s*13);}
    g.line(o,'stars',2.4,{lod:1,claim:6}); g.line(o,'rwhite',1.2,{dash:'1.2,4',lod:3});
  }
  const A=(la,lo)=>g.at(la,lo);
  const tc=A(34.10215,-118.34095), dl=A(34.10290,-118.34005), ec=A(34.10130,-118.33965), rv=A(34.10125,-118.34180);
  g.rect(tc[0],tc[1]+18,34,26,'dplaza',{free:1}); kBox(g,tc[0],tc[1]-10,46,34,'red',18,{key:1,roof:'gold'});
  kBox(g,dl[0],dl[1]-30,140,90,'com',24,{roof:0}); g.rect(dl[0],dl[1]-30,60,40,'neon',{free:1,lod:1});
  kBox(g,ec[0],ec[1]+14,30,22,'red',14,{roof:0}); kBox(g,rv[0],rv[1]+18,40,30,'stucco',40,{roof:0});
}};

/* Тай-таун: торговые дома-лавки вдоль Голливудского бульвара между
   Нормандией и Вестерн, рыночные ряды, храм с золотой крышей, у въезда —
   две статуи-хранительницы; по углам — метки границы Thai-Boyz. */
SITES.taitown={r:600,a:0,k0:2.8,at:[34.1017,-118.3045],b(g){
  const hb=g.osm('secondary',0,0,-450,450);
  for(let i=0;i+3<hb.length;i+=2){const dx=hb[i+2]-hb[i], dy=hb[i+3]-hb[i+1], L=Math.hypot(dx,dy), n=Math.floor(L/12);
    for(let q=0;q<n;q++){const t=(q+0.5)/n, x=hb[i]+dx*t, y=hb[i+1]+dy*t, nx=-dy/L, ny=dx/L, a=Math.atan2(dy,dx)/DEG;
      for(const s of [-1,1]){kBox(g,x+nx*s*32,y+ny*s*32,10,18,(q+i)%5?'tile':'gold',9,{r:a,roof:0});
        if((q+s)%3===0)g.rect(x+nx*s*21,y+ny*s*21,6,3,'c'+((q+i)%5),{r:a,lod:2,free:1});}}}
  const tp=g.spot(60,-120,60,50,250); if(tp){g.rect(tp[0],tp[1],60,50,'dplaza'); kBox(g,tp[0],tp[1],30,20,'gold',14,{key:1,roof:'rred'});}
  g.rect(-14,-26,4,4,'gold',{H:6,free:1}); g.rect(14,-26,4,4,'gold',{H:6,free:1});
  const e=hb.length; if(e>=4){for(const [x,y] of [[hb[0],hb[1]],[hb[e-2],hb[e-1]]])for(const s of [-1,1])g.rect(x,y+s*45,5,5,'rred',{H:3,free:1});}
}};

/* Ямы Ла-Брея и Миля Чудес: Хэнкок-парк с асфальтовым озером, музей ям,
   LACMA с «Городским светом» и новым корпусом над Уилширом, музей
   Петерсена и сфера Музея киноакадемии. */
SITES.labrea={r:600,a:0,k0:2.8,b(g){
  g.poly(llPoly(g,[[34.0652,-118.3537],[34.0652,-118.3612],[34.0624,-118.3612],[34.0624,-118.3537]]),'park');
  const A=(la,lo)=>g.at(la,lo);
  const lp=A(34.0632,-118.3557), pm=A(34.0640,-118.3549), bc=A(34.0641,-118.3586), ul=A(34.0628,-118.3590),
        gf=A(34.0640,-118.3602), pt=A(34.0622,-118.3612), am=A(34.0632,-118.3618);
  g.ell(lp[0],lp[1],42,24,'tar',{key:1}); g.ell(lp[0]+8,lp[1]-4,20,10,'sheen',{free:1});
  for(let i=0;i<3;i++)g.circ(lp[0]-20+i*16,lp[1]+2,2.5,'stone',{lod:2,free:1});     // мамонты
  kBox(g,pm[0],pm[1],60,60,'stone',10); g.rect(pm[0],pm[1],20,20,'glass',{free:1});
  kBox(g,bc[0],bc[1],60,50,'trav',22); kBox(g,bc[0]-70,bc[1],70,50,'white',14);
  for(let a=0;a<17;a++)for(let b=0;b<12;b++)g.circ(ul[0]-12+a*1.5,ul[1]-8+b*1.5,0.35,'light',{lod:3,free:1});
  g.poly([gf[0]-60,gf[1]-40, gf[0]+40,gf[1]-55, gf[0]+70,gf[1]+20, gf[0]+30,gf[1]+120, gf[0]-50,gf[1]+90],'hblack',{H:12,free:1});
  kBox(g,pt[0],pt[1],70,60,'red',18,{roof:0}); for(let i=0;i<4;i++)g.line([pt[0]-35,pt[1]-28+i*18,pt[0]+35,pt[1]-20+i*18],'rwhite',2,{lod:1});
  g.circ(am[0],am[1],22,'hglass',{H:30});
  kTrees(g,-320,-180,180,120,60,{r:5});
}};

/* Родео-драйв: три квартала бутиков от Уилшира до Малого Санта-Моники,
   пальмы вдоль улицы, мощёная Виа-Родео и отель «Беверли-Уилшир». */
SITES.rodeo={r:600,a:0,k0:2.8,b(g){
  const a=g.at(34.0672,-118.4007), b=g.at(34.0716,-118.4052);
  const dx=b[0]-a[0], dy=b[1]-a[1], L=Math.hypot(dx,dy), ang=Math.atan2(dy,dx)/DEG;
  g.push(); g.move(a[0],a[1],ang);
  g.rect(L/2,0,L,20,'road',{free:1,claim:1});
  let kk=true;
  for(let x=10;x<L;x+=24){for(const s of [-1,1]){if(kBox(g,x,s*30,20,28,x%3?'trav':'stucco',12,{roof:0,key:kk}))kk=false;
    g.circ(x,s*13,3,'palm',{lod:2,free:1});}}
  g.line([20,-50,60,-70,110,-60],'dplaza',8,{lod:1});        // Виа-Родео
  g.pop();
  const bw=g.at(34.0669,-118.4000); kBox(g,bw[0],bw[1]+10,70,50,'stucco',50,{});
}};

/* Старая мормонская церковь: белая часовня с шпилем, кладбище, дом
   собраний, белые флаги — родина Белой Бригады. */
SITES.mormon={r:300,k0:3,b(g){
  const b=kLotBlock(g,0,0,200,4,150); if(!b)return;
  const cx=(b[0]+b[2])/2, cy=(b[1]+b[3])/2, W=b[2]-b[0], H=b[3]-b[1];
  g.rect(cx,cy,W,H,'lawn');
  kBox(g,cx-W*0.2,cy,30,16,'white',10,{key:1,roof:0}); g.rect(cx-W*0.2-17,cy,7,7,'white',{H:30,free:1});
  for(let a=0;a<6;a++)for(let q=0;q<5;q++)g.rect(cx+W*0.08+a*7,cy-H*0.3+q*8,2,3,'stone',{lod:2,free:1});
  kBox(g,cx+W*0.25,cy+H*0.25,24,14,'stucco',6,{roof:0});
  for(let i=0;i<4;i++)g.rect(b[0]+8+i*12,b[1]+6,3,3,'rwhite',{H:8,free:1});
  kFence(g,[b[0],b[1],b[2],b[1],b[2],b[3],b[0],b[3]],{close:1,wall:1.5});
}};

/* Город Сан-Фернандо: обнесённый стеной двор караванов — фуры и
   бронированные трейлеры кочевников рядами, рыночные навесы, мастерские,
   мэрия; у северных дорог — ворота с вышками. */
SITES['sanfernando-city']={r:900,k0:2.6,b(g){
  const b=kLotBlock(g,0,-150,320,6,350)||[-150,-280,150,-20];
  const cx=(b[0]+b[2])/2, cy=(b[1]+b[3])/2, W=b[2]-b[0], H=b[3]-b[1];
  g.rect(cx,cy,W,H,'dirt');
  for(let r=0;r<Math.floor(H/22);r++)for(let q=0;q<Math.floor(W/30);q++)if(g.rnd(r*31+q)<0.8)
    g.rect(b[0]+15+q*30,b[1]+11+r*22,24,8,q%4?'wreck':'mil',{lod:1,free:1});
  kFence(g,[b[0],b[1],b[2],b[1],b[2],b[3],b[0],b[3]],{close:1,wall:4,towers:1,step:120,gaps:[2]});
  const m=g.spot(cx,cy+H/2+90,120,60,300); if(m){g.rect(m[0],m[1],120,60,'dplaza'); for(let q=0;q<12;q++)g.rect(m[0]-50+q*9,m[1],6,40,q%3?'tarp':'c3',{lod:1,free:1});}
  const ch=g.at(34.2828,-118.4394); kCourt(g,ch[0],ch[1],44,32,{m:'tile',key:1});
  kPack(g,-700,-600,700,600,60,{maxw:2,maxh:1,gap:16,skip:0.4},(x,y,w,h)=>kHall(g,x,y,w,h*0.7,{m:'ind',H:7,rib:8}));
}};

/* Калабасас и Хидден-Хиллз: стены вокруг богатых анклавов с воротами
   и будками охраны; внутри — особняки (их ставит застройка района). */
SITES.calabasas={r:2600,a:0,k0:2.2,at:[34.1665,-118.6600],b(g){
  const HH=llPoly(g,[[34.1795,-118.6730],[34.1802,-118.6520],[34.1700,-118.6440],[34.1600,-118.6480],[34.1585,-118.6610],[34.1622,-118.6745]]);
  const OK=llPoly(g,[[34.1490,-118.6620],[34.1495,-118.6440],[34.1395,-118.6420],[34.1380,-118.6600]]);
  for(const P_ of [HH,OK]){
    const n=P_.length>>1;
    for(let i=0;i<n;i++){const j=(i+1)%n, x0=P_[i*2], y0=P_[i*2+1], x1=P_[j*2], y1=P_[j*2+1], q=Math.ceil(Math.hypot(x1-x0,y1-y0)/24);
      let run=[];
      for(let s=0;s<=q;s++){const x=x0+(x1-x0)*s/q, y=y0+(y1-y0)*s/q;
        if(g.road(x,y)){if(run.length>=4)g.line(run,'wall',4,{lod:0,claim:10}); run=[];
          if(!g.road(x-(x1-x0)/q,y-(y1-y0)/q))kBox(g,x-(x1-x0)/q*2,y-(y1-y0)/q*2,12,9,'stone',6,{key:true,roof:0});}
        else run.push(x,y);}
      if(run.length>=4)g.line(run,'wall',4,{lod:0,claim:10});
    }
  }
}};

/* Гувер-стрит: улица, давшая имя Хуверам, — оранжевые метки банды по
   тротуарам, сгоревшие машины, стена памяти, баррикады у перекрёстков,
   винные лавки на углах. */
SITES.hooverst={r:2000,a:0,k0:2.6,b(g){
  const L=g.osm('secondary',0,0,-1500,1500);
  for(const s of [-1,1]){const o=[];
    for(let i=0;i+1<L.length;i+=2){const j=Math.min(i+2,L.length-2), k_=Math.max(i-2,0);
      const dx=L[j]-L[k_], dy=L[j+1]-L[k_+1], d=Math.hypot(dx,dy)||1; o.push(L[i]-dy/d*s*11,L[i+1]+dx/d*s*11);}
    g.line(o,'orngl',3,{lod:0,claim:26,key:s<0}); g.line(o,'rdark',2,{dash:'3,9',lod:2});}
  for(let i=0;i+3<L.length;i+=2){const dx=L[i+2]-L[i], dy=L[i+3]-L[i+1], d=Math.hypot(dx,dy), n=Math.floor(d/90);
    for(let q=0;q<n;q++){const t=(q+0.5)/n, x=L[i]+dx*t, y=L[i+1]+dy*t, nx=-dy/d, ny=dx/d, s=q%2?1:-1;
      if(q%3===0)g.rect(x+nx*s*24,y+ny*s*24,4.6,2,'wreck',{r:Math.atan2(dy,dx)/DEG+20,lod:2,chk:1});
      else if(q%3===1)kBox(g,x+nx*s*30,y+ny*s*30,14,12,'neony',5,{r:Math.atan2(dy,dx)/DEG,roof:0});}}
}};

/* ── опасные зоны ─────────────────────────────────────────────────── */
/* Ядро Свалки, бывший Ривер-Сити: каркас недостроенного экогорода —
   кольца террас и лучи-хребты — завален горами мусора; в центре — рынок
   банд, по склонам — костры. */
SITES.dumpcore={r:1100,a:0,k0:2.2,b(g){
  g.circ(0,0,900,'dump');
  g.circ(0,0,120,'dconc'); for(let a=0;a<6;a++)for(let q=0;q<6;q++)g.rect(-60+a*24,-60+q*24,10,8,'tarp',{lod:2,free:1});
  for(const R of [260,480,700]){const n=Math.floor(R/9);
    for(let i=0;i<n;i++){if(g.rnd(i+R)<0.35)continue; const t=i/n*2*Math.PI, x=Math.cos(t)*R, y=Math.sin(t)*R;
      g.rect(x,y,2*Math.PI*R/n-6,34,'ruin',{r:t/DEG+90,H:18,free:1});
      g.line([x,y,x+Math.cos(t)*20,y+Math.sin(t)*20],'rib',1,{lod:2});}}
  for(let i=0;i<6;i++){const t=i*60*DEG; g.line([Math.cos(t)*120,Math.sin(t)*120,Math.cos(t)*860,Math.sin(t)*860],'ruin',14);}
  for(let i=0;i<40;i++){const x=(g.rnd(i)-0.5)*1700, y=(g.rnd(i+90)-0.5)*1700; if(Math.hypot(x,y)>880)continue;
    g.ell(x,y,30+g.rnd(i+5)*70,20+g.rnd(i+8)*40,'mound',{r:g.rnd(i+3)*180,H:10,free:1});}
  for(let i=0;i<14;i++){const t=g.rnd(i+300)*2*Math.PI, r=150+g.rnd(i+400)*650; g.circ(Math.cos(t)*r,Math.sin(t)*r,4,'flare',{lod:1,free:1});}
  g.circ(0,0,10,'light',{key:1,free:1});
}};

/* Периметр карантина Чула-Висты: бетонная стена по сухопутной границе
   района-призрака (на юге её замыкает пограничная стена), вышки, на дорогах —
   блокпосты. */
SITES.quarantine={box:[34000,22000,[32.630,-117.000]],a:0,k0:1.2,at:[32.6699,-117.0813],b(g){
  const v=DORDER.indexOf('chula')+1, seg=[], blat=lo=>32.5343+(lo+117.1235)*(0.1841/2.404);
  const land=(cx,cy)=>cx>=0&&cy>=0&&cx<GNX&&cy<GNY&&!(FGRID[cy*GNX+cx]&128);
  for(let cy=0;cy<GNY;cy++)for(let cx=0;cx<GNX;cx++){
    if(GRID[cy*GNX+cx]!==v||!land(cx,cy))continue;
    const la=LAT0-(cy+0.5)*GC/K, lo=LON0+(cx+0.5)*GC/(KX*K);
    if(la<blat(lo)+0.004)continue;                          // южнее — уже стена на границе
    if(land(cx,cy-1)&&GRID[(cy-1)*GNX+cx]!==v)seg.push([cx,cy,cx+1,cy]);
    if(land(cx,cy+1)&&GRID[(cy+1)*GNX+cx]!==v)seg.push([cx,cy+1,cx+1,cy+1]);
    if(land(cx-1,cy)&&GRID[cy*GNX+cx-1]!==v)seg.push([cx,cy,cx,cy+1]);
    if(land(cx+1,cy)&&GRID[cy*GNX+cx+1]!==v)seg.push([cx+1,cy,cx+1,cy+1]);
  }
  /* сшиваем ступеньки растра в ломаные и сглаживаем */
  const key=(x,y)=>x*100000+y, adj=new Map();
  seg.forEach((s,i)=>{for(const k2 of [key(s[0],s[1]),key(s[2],s[3])]){const a=adj.get(k2); if(a)a.push(i); else adj.set(k2,[i]);}});
  const used=new Uint8Array(seg.length), lines=[];
  for(let i=0;i<seg.length;i++){if(used[i])continue; used[i]=1;
    const pts=[[seg[i][0],seg[i][1]],[seg[i][2],seg[i][3]]];
    for(const end of [1,0]){let cur=end?pts[pts.length-1]:pts[0];
      for(;;){const a=adj.get(key(cur[0],cur[1]))||[]; let nx=null;
        for(const j of a)if(!used[j]){used[j]=1; const s=seg[j]; nx=(s[0]===cur[0]&&s[1]===cur[1])?[s[2],s[3]]:[s[0],s[1]]; break;}
        if(!nx)break; if(end)pts.push(nx); else pts.unshift(nx); cur=nx;}}
    lines.push(pts);}
  let towers=0;
  for(const pts of lines){
    if(pts.length<6)continue;
    let p=pts.map(q=>{const X=q[0]*GC, Y=q[1]*GC; return g.at(LAT0-Y/K,LON0+X/(KX*K));});
    for(let it=0;it<3;it++){const o=[p[0]]; for(let i=0;i+1<p.length;i++){const a=p[i], b=p[i+1];
      o.push([a[0]*0.75+b[0]*0.25,a[1]*0.75+b[1]*0.25],[a[0]*0.25+b[0]*0.75,a[1]*0.25+b[1]*0.75]);} o.push(p[p.length-1]); p=o;}
    let run=[], acc=0;
    for(let i=0;i<p.length;i++){const [x,y]=p[i];
      if(i)acc+=Math.hypot(x-p[i-1][0],y-p[i-1][1]);
      if(g.road(x,y)){if(run.length>=4)g.line(run,'qwall',5,{lod:0,claim:30});
        if(run.length)kBox(g,x,y,30,20,'grey',8,{free:1,roof:'markY'});
        run=[]; continue;}
      run.push(x,y);
      if(acc>420){acc=0; g.rect(x,y,8,8,'grey',{H:16,free:1}); g.circ(x,y,1.8,'light',{lod:2,free:1}); towers++;}
    }
    if(run.length>=4)g.line(run,'qwall',5,{lod:0,claim:30});
  }
  kBox(g,0,0,40,26,'grey',10,{key:1,free:1,roof:'markY'});   // главный блокпост на I-805
}};

/* Стена на границе с Мексикой: две стены по настоящей линии границы
   (от океана до восточного края карты) с дорогой патрулей между ними,
   вышки через 500 м, гнёзда турелей, пункты пропуска Сан-Исидро и
   Отай-Меса. На западе стена уходит в море. */
SITES.border={box:[78000,9000,[32.566,-116.715]],a:0,k0:1.4,b(g){
  const blat=lo=>32.5343+(lo+117.1235)*(0.1841/2.404);
  const W=[], E=[];
  for(let lo=-117.1260;lo<=-116.30;lo+=0.004){const p=g.at(blat(lo),lo), q=g.at(blat(lo)+0.00045,lo); W.push(p[0],p[1]); E.push(q[0],q[1]);}
  g.line(W,'wall',6,{lod:0,claim:90,key:1}); g.line(E,'wall',4,{lod:0});
  const M=[]; for(let i=0;i<W.length;i+=2)M.push((W[i]+E[i])/2,(W[i+1]+E[i+1])/2);
  g.line(M,'road',8,{lod:1});
  let acc=0;
  for(let i=2;i<E.length;i+=2){acc+=Math.hypot(E[i]-E[i-2],E[i+1]-E[i-1]);
    if(acc>=500){acc=0; g.rect(E[i],E[i+1],9,9,'grey',{H:18,free:1}); g.circ(E[i],E[i+1],2,'light',{lod:2,free:1});
      if((i/2)%4===0){g.circ(E[i]+14,E[i+1]+14,6,'black',{H:4,free:1}); g.line([E[i]+14,E[i+1]+14,E[i]+14,E[i+1]+30],'rdark',1.5,{lod:2});}}}
  for(const [la,lo,w,h] of [[32.5440,-117.0297,320,160],[32.5520,-116.9385,280,140]]){   // Сан-Исидро, Отай-Меса
    const c=g.at(la,lo); g.rect(c[0],c[1],w,h,'apron',{free:1});
    for(let q=0;q<14;q++)g.line([c[0]-w/2+10+q*(w-20)/13,c[1]-h/2+10,c[0]-w/2+10+q*(w-20)/13,c[1]+h/2-10],'markY',0.8,{lod:2});
    g.rect(c[0],c[1],w*0.9,26,'roof',{free:1}); kBox(g,c[0]+w/2+30,c[1],40,60,'grey',12,{free:1});
  }
}};

/* Полевые клиники Чёрных Потрошителей: квартал брошенных домов, два
   залатанных брезентом, палатка сортировки, генератор, груда кузовов и
   яма, где жгут лишнее. */
SITES.ripperclinic={r:300,k0:3,b(g){
  const b=kLotBlock(g,0,0,180,4,180); if(!b)return;
  const cx=(b[0]+b[2])/2, cy=(b[1]+b[3])/2, W=b[2]-b[0], H=b[3]-b[1];
  g.rect(cx,cy,W,H,'waste');
  for(let q=0;q<Math.floor(W/16);q++)for(const s of [-1,1])
    kBox(g,b[0]+8+q*16,cy+s*H*0.28,11,9,(q+(s>0?1:0))%5===2?'tarp':'ruin',4,{roof:0,key:q===2&&s<0});
  g.rect(cx,cy,14,8,'rwhite',{H:3}); g.rect(cx+12,cy+6,4,3,'grey',{H:2});
  for(let i=0;i<6;i++)g.rect(cx-W*0.3+i*5,cy+4,4.5,2,'wreck',{r:i*30,lod:2});
  g.circ(cx+W*0.3,cy,5,'ash'); g.circ(cx+W*0.3,cy,2,'flare',{free:1,lod:1});
}};

/* Подпольный центр трансплантологии: брошенный медцентр на Зайон-авеню
   (настоящий Kaiser Zion), заколоченные крылья, пандус «скорых» уходит
   под землю, на крыше — треснувшая вертолётная площадка. */
SITES.transplant={r:400,k0:3,at:[32.7919,-117.0952],b(g){
  const p=g.spot(0,0,120,70,250)||[0,0];
  const [x,y]=p;
  kBox(g,x-40,y,22,70,'ruin',30,{key:1,roof:0}); kBox(g,x+40,y,22,70,'ruin',30,{roof:0}); g.rect(x,y,58,18,'ruin',{H:24});
  g.rect(x-40,y-20,14,10,'tarp',{free:1}); g.rect(x+40,y+22,12,8,'tarp',{free:1});
  kHeli(g,x+40,y-20,8); g.line([x+36,y-24,x+44,y-14],'rdark',0.8,{lod:3});
  g.rect(x,y+50,14,30,'black',{H:1}); g.circ(x,y+38,1.6,'rred',{lod:2,free:1});
  kLot(g,x,y-60,100,30,{fill:0.15});
}};

/* ── регистрация ──────────────────────────────────────────────────── */
ALLCORP.forEach(o=>siteReg(o,'corp'));
POIS.forEach(o=>siteReg(o,'poi'));

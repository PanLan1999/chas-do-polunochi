# -*- coding: utf-8 -*-
"""Застройка (v21, patch23.py): тип ткани по лору района, дома не на
трассах и не в море, внутри заводов и парков нет улиц, сетка идёт вдоль
настоящих проспектов, перерисовка быстрая."""
import os
from tharness import *

# назначение участков по районам — доля площади района (клетки растра)
SHARES = """()=>{
  const CAT={cbd:'центр',arco:'центр',tower:'центр',mid:'центр',
    estate:'богатые',villa:'богатые',campus:'наука',
    ind:'промзона',logi:'промзона',fab:'промзона',hangar:'промзона',refinery:'промзона',port:'промзона',pier:'промзона',
    agro:'промзона',farm:'промзона',base:'промзона',site:'промзона',oilrig:'промзона',aqua:'промзона',
    burb:'беднота',shanty:'беднота',ruin:'беднота',camp:'беднота',trailer:'беднота',waste:'беднота',garbage:'беднота',
    complex:'спальные',mega:'спальные',loop:'спальные',town:'спальные',dense:'спальные',
    park:'зелень',pontoon:'на воде'};
  const out={}, tot={};
  const idx=(t,g,step)=>{let i=Math.floor(t/step); if(t<g(i))i--; else if(t>=g(i+1))i++; return i;};
  for(let cy=0;cy<GNY;cy++)for(let cx=0;cx<GNX;cx++){
    const f=FGRID[cy*GNX+cx]&127; if(!f)continue;
    const F=FR[f], x=(cx+0.5)*GC, y=(cy+0.5)*GC;
    const u=x*F.ca+y*F.sa, v=-x*F.sa+y*F.ca;
    const i=idx(u,gcx,BLX), j=idx(v,gcy,BLY);
    const name=FABS[zoneUse(f,Math.floor(i/ZW),Math.floor(j/ZH))];
    const c=CAT[name]||'?', d=F.did;
    (out[d]||(out[d]={}))[c]=(out[d][c]||0)+1; tot[d]=(tot[d]||0)+1;
  }
  for(const d in out)for(const c in out[d])out[d][c]/=tot[d];
  return {sh:out,noprog:DORDER.filter(d=>!PROG[d])};
}"""

# что лор требует от района: доля категории не меньше (или не больше) порога
LORE = [
    ('downtown', 'центр', '>=', .75, 'небоскрёбы, деловой центр'),
    ('century', 'спальные', '>=', .40, 'бесчисленные многоэтажки'),
    ('belair', 'богатые+зелень', '>=', .95, 'особняки на холмах среди зелени'),
    ('brentwood', 'богатые', '>=', .70, 'богачи'),
    ('beverly', 'богатые', '>=', .55, 'дворцы знаменитостей'),
    ('santabarbara', 'богатые', '>=', .55, 'кондовое богатство'),
    ('wilmington', 'промзона', '>=', .80, 'ни жилых кварталов, ни школ'),
    ('wilmington', 'спальные', '<=', .02, 'ни жилых кварталов'),
    ('vista', 'промзона', '>=', .60, 'покрыта предприятиями'),
    ('inland', 'промзона', '>=', .50, 'бесконечные склады'),
    ('sfv', 'промзона', '>=', .40, 'сердце корпоративной логистики'),
    ('griffith', 'спальные', '>=', .45, 'социальное жильё, Мега-Блоки'),
    ('simi', 'спальные', '>=', .45, 'спальный анклав'),
    ('oceanside', 'спальные', '>=', .35, 'мегапроект жилья'),
    ('sandiego', 'беднота', '>=', .45, 'худшие трущобы'),
    ('chula', 'беднота', '>=', .80, 'город-призрак'),
    ('dump', 'беднота', '>=', .85, 'свалка'),
    ('eastla', 'беднота', '>=', .55, 'Бойл-Хайтс'),
    ('hollywood', 'беднота', '>=', .50, 'фавелы'),
    ('venice', 'на воде', '>=', .70, 'понтоны и сваи'),
]


@test('застройка района такая, как в лоре', 'застройка')
def t_lore_fabric(b):
    ctx, page, errs = open_map(b)
    r = page.evaluate(SHARES)
    ok(not r['noprog'], 'у районов нет программы застройки: %s' % r['noprog'])
    sh = r['sh']
    bad, rep = [], []
    for did, cat, op, thr, why in LORE:
        v = sum(sh.get(did, {}).get(c, 0) for c in cat.split('+'))
        good = v >= thr if op == '>=' else v <= thr
        if not good:
            bad.append('%s: %s %.0f%% (нужно %s %.0f%%, «%s»)' % (did, cat, v * 100, op, thr * 100, why))
        rep.append('%s %s %.0f%%' % (did, cat, v * 100))
    ok(not bad, '; '.join(bad))
    ok(not errs, '; '.join(errs[:3]))
    ctx.close()
    return '%d правил лора выполнены: %s' % (len(LORE), ', '.join(rep[:8]) + '…')


VIEW = """([la,lo,kk])=>{const a=P(la,lo),r=stage.getBoundingClientRect();
  k=kk;tx=r.width/2-a[0]*k;ty=r.height/2-a[1]*k;dragging=false;}"""

# здания против настоящих дорог: полоса полотна (без отступа), а не центр дома
ROADHIT = """()=>{
  CDBG=[]; drawBase(); const rec=CDBG; CDBG=null;
  const HW={motorway:0.16,primary:0.11,secondary:0.075};
  const C=2, idx=new Map();
  for(const nm in HW)for(const a of LAY[nm].xy)for(let i=2;i<a.length;i+=2){
    const s=[a[i-2],a[i-1],a[i],a[i+1],HW[nm]];
    const i0=Math.floor((Math.min(s[0],s[2])-0.3)/C), i1=Math.floor((Math.max(s[0],s[2])+0.3)/C);
    const j0=Math.floor((Math.min(s[1],s[3])-0.3)/C), j1=Math.floor((Math.max(s[1],s[3])+0.3)/C);
    if((i1-i0+1)*(j1-j0+1)>60)continue;
    for(let p=i0;p<=i1;p++)for(let q=j0;q<=j1;q++){const k_=p*100000+q; const c=idx.get(k_); if(c)c.push(s); else idx.set(k_,[s]);}
  }
  let n=0, hit=0, sea=0; const ex=[];
  for(const r of rec){
    const L=SL[r[8]].layer; if(L!==4&&L!==6)continue;
    n++;
    const cx=(r[0]+r[4])/2, cy=(r[1]+r[5])/2;
    if(r[10]&&(fcell(cx,cy)&128))sea++;
    const ux=r[2]-r[0], uy=r[3]-r[1], vx=r[6]-r[0], vy=r[7]-r[1];
    const lu=Math.hypot(ux,uy), lv=Math.hypot(vx,vy); if(lu<1e-6||lv<1e-6)continue;
    const c=ux/lu, s=uy/lu;
    const seen=new Set();
    for(let p=Math.floor((cx-lu-lv)/C);p<=Math.floor((cx+lu+lv)/C);p++)
      for(let q=Math.floor((cy-lu-lv)/C);q<=Math.floor((cy+lu+lv)/C);q++){
        const a=idx.get(p*100000+q); if(!a)continue;
        for(const g of a){
          if(seen.has(g))continue; seen.add(g);
          const ax=g[0]-cx, ay=g[1]-cy, bx=g[2]-cx, by=g[3]-cy;
          if(segBox(ax*c+ay*s,-ax*s+ay*c,bx*c+by*s,-bx*s+by*c,lu/2+g[4],lv/2+g[4])){
            hit++; if(ex.length<3)ex.push([cx.toFixed(1),cy.toFixed(1),SL[r[8]].name]); p=1e9; break;}
        }
        if(p>1e8)break;
      }
  }
  return {n,hit,sea,ex};
}"""

SPOTS = [('Даунтаун', 34.049, -118.255, 14), ('Юго-Восток', 33.88, -118.10, 12),
         ('Инланд', 34.05, -117.60, 12), ('Долина', 34.21, -118.45, 12),
         ('Уилмингтон', 33.78, -118.26, 16), ('Вест ЛА', 33.97, -118.38, 20)]


@test('дома не стоят на трассах и в море', 'застройка')
def t_no_build_on_roads(b):
    ctx, page, errs = open_map(b, vw=1280, vh=800)
    tot = 0
    out = []
    for nm, la, lo, kk in SPOTS:
        page.evaluate(VIEW, [la, lo, kk])
        r = page.evaluate(ROADHIT)
        ok(r['n'] > 300, '%s: построено всего %d зданий' % (nm, r['n']))
        ok(r['hit'] == 0, '%s: %d зданий на полотне дороги, например %s' % (nm, r['hit'], r['ex']))
        ok(r['sea'] == 0, '%s: %d зданий суши стоят в море' % (nm, r['sea']))
        tot += r['n']
        out.append('%s %d' % (nm, r['n']))
    ok(not errs, '; '.join(errs[:3]))
    ctx.close()
    return 'проверено %d зданий на шести видах (%s): ни одного на полотне трассы или проспекта, ни одного в море' % (
        tot, ', '.join(out))


NOSTREET = """()=>{
  let zones=0, bad=0; const kinds={};
  for(let f=1;f<FR.length;f++){
    const F=FR[f]; let x0=1e9,y0=1e9,x1=-1e9,y1=-1e9;
    for(let cy=0;cy<GNY;cy+=3)for(let cx=0;cx<GNX;cx+=3){
      if((FGRID[cy*GNX+cx]&127)!==f)continue;
      const x=cx*GC, y=cy*GC, u=x*F.ca+y*F.sa, v=-x*F.sa+y*F.ca;
      if(u<x0)x0=u; if(u>x1)x1=u; if(v<y0)y0=v; if(v>y1)y1=v;
    }
    if(x0>x1)continue;
    const I0=Math.floor(x0/(BLX*ZW)), I1=Math.floor(x1/(BLX*ZW)), J0=Math.floor(y0/(BLY*ZH)), J1=Math.floor(y1/(BLY*ZH));
    for(let q=0;q<40;q++){
      const I=I0+Math.floor(h1(f*977+q)*(I1-I0+1)), J=J0+Math.floor(h1(f*911+q*7)*(J1-J0+1));
      const z=zoneUse(f,I,J); if(FINE[z])continue;
      fw(F,(gcx(I*ZW)+gcx(I*ZW+ZW))/2,(gcy(J*ZH)+gcy(J*ZH+ZH))/2);
      if(frameAt(FP[0],FP[1])!==f)continue;
      zones++; kinds[FABS[z]]=(kinds[FABS[z]]||0)+1;
      const a=gcy(J*ZH)+0.05, b=gcy(J*ZH+ZH)-0.05;
      for(let i=I*ZW+1;i<I*ZW+ZW;i++){                 // внутренние линии участка
        if(i%AVX===0)continue;
        const iv=keepIv(f,i,true,false,a,b,1);
        for(let t=0;t<iv.length;t+=2)if(iv[t]<b-0.1&&iv[t+1]>a+0.1){bad++;break;}
      }
      const c=gcx(I*ZW)+0.05, d=gcx(I*ZW+ZW)-0.05;
      for(let j=J*ZH+1;j<J*ZH+ZH;j++){
        if(j%AVY===0)continue;
        const iv=keepIv(f,j,false,false,c,d,1);
        for(let t=0;t<iv.length;t+=2)if(iv[t]<d-0.1&&iv[t+1]>c+0.1){bad++;break;}
      }
    }
  }
  return {zones,bad,kinds};
}"""


@test('внутри заводов, комплексов и парков нет сквозных улиц', 'застройка')
def t_no_streets_inside(b):
    ctx, page, errs = open_map(b)
    r = page.evaluate(NOSTREET)
    ok(r['zones'] > 300, 'проверено всего %d участков' % r['zones'])
    ok(r['bad'] == 0, 'в %d случаях улица идёт сквозь цельный участок' % r['bad'])
    top = sorted(r['kinds'].items(), key=lambda kv: -kv[1])[:6]
    ok(not errs, '; '.join(errs[:3]))
    ctx.close()
    return '%d цельных участков без внутренних улиц (%s)' % (r['zones'], ', '.join('%s %d' % kv for kv in top))


ALIGN = """()=>{
  let on=0, all=0;
  for(const nm of ['primary','secondary'])for(const a of LAY[nm].xy)for(let i=2;i<a.length;i+=2){
    const x0=a[i-2],y0=a[i-1],x1=a[i],y1=a[i+1], L=Math.hypot(x1-x0,y1-y0); if(L<1e-6)continue;
    const f=frameAt((x0+x1)/2,(y0+y1)/2); if(!f)continue;
    let d=(Math.atan2(y1-y0,x1-x0)-FR[f].ang)*180/Math.PI;
    d=((d%90)+90)%90; d=Math.min(d,90-d);
    all+=L; if(d<=6)on+=L;
  }
  return on/all;
}"""


@test('сетка улиц идёт вдоль настоящих проспектов', 'застройка')
def t_grid_align(b):
    ctx, page, errs = open_map(b)
    v = page.evaluate(ALIGN)
    ok(v >= 0.5, 'вдоль сетки лежит лишь %.0f%% проспектов' % (v * 100))
    ok(not errs, '; '.join(errs[:3]))
    ctx.close()
    return 'вдоль процедурной сетки (±6°) идёт %.0f%% длины проспектов OSM (было 22%%)' % (v * 100)


TIMING = """()=>{const t=[];for(let i=0;i<3;i++){dragging=false;const t0=performance.now();drawBase();
  ctx.getImageData(0,0,1,1);t.push(performance.now()-t0);} t.sort((a,b)=>a-b); return t[1];}"""


@test('застройка перерисовывается быстро', 'застройка')
def t_city_speed(b):
    ctx, page, errs = open_map(b, vw=1440, vh=900)
    res = []
    for nm, la, lo, kk in [('Даунтаун', 34.05, -118.25, 9), ('Юго-Восток', 33.88, -118.10, 9),
                           ('Оушенсайд', 33.20, -117.33, 12), ('Сан-Диего', 32.75, -117.06, 12),
                           ('Бел Эйр', 34.10, -118.45, 16)]:
        page.evaluate(VIEW, [la, lo, kk])
        ms = page.evaluate(TIMING)
        res.append((nm, ms))
    worst = max(ms for _, ms in res)
    ok(worst < 700, 'перерисовка до %.0f мс' % worst)
    for nm, la, lo, kk, fn in [('центр', 34.049, -118.255, 20, '06-zastroyka-centr.png'),
                               ('промзона', 33.78, -118.26, 14, '07-zastroyka-neft.png'),
                               ('холмы', 34.095, -118.45, 20, '08-zastroyka-osobnyaki.png')]:
        page.evaluate(VIEW, [la, lo, kk])
        page.evaluate("apply()")
        page.wait_for_timeout(250)
        page.locator('#stage').screenshot(path=os.path.join(SHOTS, fn))
    ok(not errs, '; '.join(errs[:3]))
    ctx.close()
    return 'кадр с домами: %s (было 0,4–4,4 с)' % ', '.join('%s %.0f мс' % r for r in res)

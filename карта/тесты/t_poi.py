# -*- coding: utf-8 -*-
"""Точки на земле (v22, patch24.py): у каждой точки из лора — своя площадка,
она стоит на суше или на воде по смыслу, не на дорогах, не налезает на
соседей, метка стоит на ней, всё строится и рисуется быстро."""
import os
from tharness import *

# построить все площадки заново и собрать фигуры для проверок
BUILD = """()=>{
  SITEDBG=[];
  const t0=performance.now(), per={};
  for(const St of SITEL){const a=performance.now(); St.built=false; St.cl=[]; St.n=0; St.drop=0; St.nk=0; siteBuild(St); per[St.id]=performance.now()-a;}
  const ms=performance.now()-t0, rec=SITEDBG; SITEDBG=null;
  const want=ALLCORP.concat(POIS).filter(o=>o.k!=='off').map(o=>o.id);
  const nomat=[...new Set(rec.filter(r=>r[1]==='NOMAT').map(r=>r[0]+':'+r[2]))];
  const sites=SITEL.map(St=>({id:St.id,n:St.n,nk:St.nk,cl:St.cl.length,drop:St.drop}));
  window.__REC=rec;
  return {ms,per,want,sites,nrec:rec.length,nomat,missing:want.filter(id=>!SITEM[id])};
}"""

# фигуры площадок против настоящих дорог (полотно без отступа) и берега
CHECK = """()=>{
  const rec=window.__REC;
  const HW={motorway:0.16,primary:0.11,secondary:0.075};
  const C=2, idx=new Map();
  for(const nm in HW)for(const a of LAY[nm].xy)for(let i=2;i<a.length;i+=2){
    const s=[a[i-2],a[i-1],a[i],a[i+1],HW[nm]];
    const i0=Math.floor((Math.min(s[0],s[2])-0.3)/C), i1=Math.floor((Math.max(s[0],s[2])+0.3)/C);
    const j0=Math.floor((Math.min(s[1],s[3])-0.3)/C), j1=Math.floor((Math.max(s[1],s[3])+0.3)/C);
    if((i1-i0+1)*(j1-j0+1)>60)continue;
    for(let p=i0;p<=i1;p++)for(let q=j0;q<=j1;q++){const k_=p*100000+q; const c=idx.get(k_); if(c)c.push(s); else idx.set(k_,[s]);}
  }
  const pip=(L,x,y)=>{let c=false; const b=L.bb;
    for(let i=0,j=0;i<L.xy.length;i++,j+=4){if(x<b[j]||x>b[j+2]||y<b[j+1]||y>b[j+3])continue;
      const a=L.xy[i]; for(let m=0,n=a.length-2;m<a.length;n=m,m+=2){const xi=a[m],yi=a[m+1],xj=a[n],yj=a[n+1];
        if((yi>y)!==(yj>y)&&x<(xj-xi)*(y-yi)/(yj-yi)+xi)c=!c;}}
    return c;};
  const sea=(x,y)=>pip(LAY.ocean,x,y)&&!pip(LAY.isles,x,y);
  const segd=(px,py,ax,ay,bx,by)=>{const dx=bx-ax,dy=by-ay,l=dx*dx+dy*dy; let t=l?((px-ax)*dx+(py-ay)*dy)/l:0; t=t<0?0:t>1?1:t;
    return Math.hypot(ax+dx*t-px,ay+dy*t-py);};
  const inP=(p,x,y)=>{let c=false; for(let i=0,j=p.length-2;i<p.length;j=i,i+=2){const xi=p[i],yi=p[i+1],xj=p[j],yj=p[j+1];
    if((yi>y)!==(yj>y)&&x<(xj-xi)*(y-yi)/(yj-yi)+xi)c=!c;} return c;};
  let land=0, wet=0, hit=0, insea=0, dry=0; const ex=[], exs=[], exd=[];
  for(const r of rec){
    if(typeof r[1]!=='string'||r[1]==='DROP'||r[1]==='PACK')continue;
    const L=r[2], p=r[3], w=r[4];
    if(L!==4&&L!==6&&w!==2)continue;
    let cx=0,cy=0; for(let i=0;i<p.length;i+=2){cx+=p[i]; cy+=p[i+1];} cx/=p.length/2; cy/=p.length/2;
    if(w===2){wet++; if(!sea(cx,cy)){dry++; if(exd.length<4)exd.push(r[0]+':'+r[1]);} continue;}
    if(w!==1)continue;
    land++;
    if(sea(cx,cy)){insea++; if(exs.length<4)exs.push(r[0]+':'+r[1]);}
    let R=0; for(let i=0;i<p.length;i+=2)R=Math.max(R,Math.hypot(p[i]-cx,p[i+1]-cy));
    let bad=false;
    for(let a=Math.floor((cx-R)/C);a<=Math.floor((cx+R)/C)&&!bad;a++)for(let b=Math.floor((cy-R)/C);b<=Math.floor((cy+R)/C)&&!bad;b++){
      const segs=idx.get(a*100000+b); if(!segs)continue;
      for(const g of segs){
        if(inP(p,g[0],g[1])||inP(p,g[2],g[3])){bad=true; break;}
        let d=1e9; for(let i=0,j=p.length-2;i<p.length;j=i,i+=2){
          d=Math.min(d,segd(p[i],p[i+1],g[0],g[1],g[2],g[3]),segd(p[j],p[j+1],g[0],g[1],g[2],g[3]),
                     segd(g[0],g[1],p[i],p[i+1],p[j],p[j+1]),segd(g[2],g[3],p[i],p[i+1],p[j],p[j+1]));}
        if(d<g[4]){bad=true; break;}
      }
    }
    if(bad){hit++; if(ex.length<4)ex.push(r[0]+':'+r[1]+' '+cx.toFixed(1)+','+cy.toFixed(1));}
  }
  return {land,wet,hit,insea,dry,ex,exs,exd};
}"""

# соседи не налезают друг на друга; метка карточки стоит на своей площадке
OVERLAP = """()=>{
  const pairs=[], far=[];
  const cen=p=>{let x=0,y=0; for(let i=0;i<p.length;i+=2){x+=p[i]; y+=p[i+1];} return [x/(p.length/2),y/(p.length/2)];};
  for(let i=0;i<SITEL.length;i++)for(let j=i+1;j<SITEL.length;j++){
    const A=SITEL[i], B=SITEL[j], a=A.bb, b=B.bb;
    if(a[2]<b[0]||b[2]<a[0]||a[3]<b[1]||b[3]<a[1])continue;
    let n=0, tot=0;
    for(const p of B.cl){const c=cen(p); tot++; if(maskAt(A.mk,c[0],c[1])&8)n++;}
    for(const p of A.cl){const c=cen(p); tot++; if(maskAt(B.mk,c[0],c[1])&8)n++;}
    if(n>Math.max(2,tot*0.02))pairs.push(A.id+'×'+B.id+' '+n+'/'+tot);
  }
  const inP=(p,x,y)=>{let c=false; for(let i=0,j=p.length-2;i<p.length;j=i,i+=2){const xi=p[i],yi=p[i+1],xj=p[j],yj=p[j+1];
    if((yi>y)!==(yj>y)&&x<(xj-xi)*(y-yi)/(yj-yi)+xi)c=!c;} return c;};
  for(const o of ALLCORP.concat(POIS)){
    const St=SITEM[o.id]; if(!St)continue;
    const w=P(o.at[0],o.at[1]); let d=1e9;
    for(const p of St.cl){if(inP(p,w[0],w[1])){d=0; break;}
      for(let i=0;i<p.length;i+=2)d=Math.min(d,Math.hypot(p[i]-w[0],p[i+1]-w[1]));}
    if(d*111.32>300)far.push(o.id+' '+Math.round(d*111.32)+' м');
  }
  return {pairs,far};
}"""


@test('у каждой точки из лора — своя площадка', 'точки')
def t_sites_exist(b):
    ctx, page, errs = open_map(b)
    r = page.evaluate(BUILD)
    ok(not r['missing'], 'нет площадки у: %s' % ', '.join(r['missing']))
    ok(not r['nomat'], 'площадки ссылаются на несуществующие материалы: %s' % ', '.join(r['nomat']))
    empty = [s['id'] for s in r['sites'] if s['n'] < 3 or s['cl'] < 1]
    ok(not empty, 'площадка пустая или без занятого места: %s' % ', '.join(empty))
    nokey = [s['id'] for s in r['sites'] if s['nk'] < 1]
    ok(not nokey, 'у площадки не отмечено главное здание: %s' % ', '.join(nokey))
    ok(not errs, '; '.join(errs[:3]))
    slow = sorted(r['per'].items(), key=lambda kv: -kv[1])[:3]
    ctx.close()
    return '%d площадок на %d точек, %d фигур; все строятся за %.0f мс (дольше всех: %s)' % (
        len(r['sites']), len(r['want']), r['nrec'], r['ms'], ', '.join('%s %.0f' % kv for kv in slow))


@test('площадки стоят на суше или на воде по смыслу и не на дорогах', 'точки')
def t_sites_ground(b):
    ctx, page, errs = open_map(b)
    page.evaluate(BUILD)
    r = page.evaluate(CHECK)
    ok(r['land'] > 3000, 'проверено всего %d зданий' % r['land'])
    ok(r['hit'] == 0, '%d зданий площадок на полотне дороги: %s' % (r['hit'], '; '.join(r['ex'])))
    ok(r['insea'] == 0, '%d зданий суши стоят в море: %s' % (r['insea'], '; '.join(r['exs'])))
    ok(r['dry'] == 0, '%d фигур «на воде» стоят на суше: %s' % (r['dry'], '; '.join(r['exd'])))
    ok(not errs, '; '.join(errs[:3]))
    ctx.close()
    return 'проверено %d зданий на суше и %d фигур на воде: ни одного на полотне дороги, ни одного не на своём месте' % (
        r['land'], r['wet'])


@test('площадки не налезают друг на друга, метка — на своей площадке', 'точки')
def t_sites_overlap(b):
    ctx, page, errs = open_map(b)
    page.evaluate(BUILD)
    r = page.evaluate(OVERLAP)
    ok(not r['pairs'], 'площадки налезают друг на друга: %s' % '; '.join(r['pairs'][:6]))
    ok(not r['far'], 'метка стоит не на своей площадке: %s' % ', '.join(r['far']))
    ok(not errs, '; '.join(errs[:3]))
    ctx.close()
    return 'наложений нет, каждая метка стоит на своей площадке (не дальше 300 м от занятого ею места)'


TIMING = """()=>{const t=[];for(let i=0;i<3;i++){dragging=false;const t0=performance.now();drawBase();
  ctx.getImageData(0,0,1,1);t.push(performance.now()-t0);} t.sort((a,b)=>a-b); return t[1];}"""
VIEW = """([la,lo,kk])=>{const a=P(la,lo),r=stage.getBoundingClientRect();
  k=kk;tx=r.width/2-a[0]*k;ty=r.height/2-a[1]*k;dragging=false;}"""


@test('площадки не тормозят карту, клик открывает карточку', 'точки')
def t_sites_speed(b):
    ctx, page, errs = open_map(b, vw=1440, vh=900)
    res = []
    for nm, la, lo, kk in [('Онтэрио', 34.056, -117.601, 6), ('Уэнеми', 34.155, -119.205, 10),
                           ('Даунтаун', 34.052, -118.248, 20), ('Граница', 32.56, -116.95, 3),
                           ('Корона', 33.875, -117.565, 9)]:
        page.evaluate(VIEW, [la, lo, kk])
        page.evaluate("()=>{sitesEnsure(); for(const St of SITEL)if(!St.built&&k>=St.k0*0.7)siteBuild(St);}")
        res.append((nm, page.evaluate(TIMING)))
    worst = max(ms for _, ms in res)
    ok(worst < 700, 'кадр с площадками до %.0f мс' % worst)
    # клик по зданию площадки открывает её карточку
    page.evaluate(VIEW, [34.0780, -118.4742, 30])
    page.evaluate("()=>{sitesEnsure(); apply();}")
    page.wait_for_timeout(400)
    el = page.locator('.lm[data-id="getty"]')
    ok(el.count() == 1 and el.get_attribute('d'), 'у площадки Гетти нет контура для клика')
    cx, cy = w2c(page, *page.evaluate("P(34.0781,-118.4742)"))
    click_map(page, cx, cy)
    page.wait_for_timeout(300)
    ttl = page.evaluate("document.getElementById('dTitle').textContent")
    ok('Гетти' in ttl, 'клик по музею не открыл карточку Гетти (открыто: %s)' % ttl)
    page.click('#dClose')
    page.wait_for_timeout(200)
    for nm, la, lo, kk, fn in [('аэропорт', 34.056, -117.601, 7, '09-tochki-ontario.png'),
                               ('порт', 34.158, -119.207, 12, '10-tochki-ueneme.png'),
                               ('гетти', 34.0790, -118.4750, 26, '11-tochki-getty.png')]:
        page.evaluate(VIEW, [la, lo, kk])
        page.evaluate("()=>{sitesEnsure(); apply();}")
        page.wait_for_timeout(300)
        page.locator('#stage').screenshot(path=os.path.join(SHOTS, fn))
    ok(not errs, '; '.join(errs[:3]))
    ctx.close()
    return 'кадр: %s' % ', '.join('%s %.0f мс' % r for r in res)

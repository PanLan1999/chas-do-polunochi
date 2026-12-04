# -*- coding: utf-8 -*-
"""Тесты линейки: режим точек, клики мимо панели, качество маршрутов."""
import math
from tharness import *


def empty_spot(page, cx, cy):
    """Сдвигает точку клика, пока под ней не окажется пустая карта."""
    js = ("p=>{const e=document.elementFromPoint(p[0],p[1]);"
          "return e?(e.closest('.poi,.lm,.ruler,.party,.ctl,.legend')?'ui':'map'):'none';}")
    for dx in range(0, 100, 13):
        if page.evaluate(js, [cx + dx, cy]) != 'ui':
            return cx + dx, cy
    return cx, cy


def open_ruler(b, zoom=(1845, 850, 3.0)):
    ctx, page, errs = open_map(b)
    page.evaluate("z=>zoomToW(z[0],z[1],z[2])", list(zoom))
    page.wait_for_timeout(500)
    chip(page, 'ruler').click()
    page.wait_for_timeout(150)
    return ctx, page, errs


@test('линейка открывается, режим точек включается', 'линейка')
def t_ruler_open(b):
    ctx, page, errs = open_ruler(b)
    ok(page.locator('#ruler').is_visible(), 'панель линейки не появилась')
    ok(page.evaluate("RULER.arm") is True, 'линейка открылась, а точки ставить нельзя')
    btn=lambda: page.inner_text('#ruler .rl-arm').lower()   # в панели ПРОПИСНЫЕ
    ok('готово' in btn(), 'кнопка не предлагает закончить')
    ok(page.evaluate("stage.classList.contains('ruler-on')"), 'курсор не сменился')
    page.click('#ruler .rl-arm')
    page.wait_for_timeout(100)
    ok(page.evaluate("RULER.arm") is False, 'кнопка не выключает режим точек')
    ok('ставить' in btn(), 'кнопка не предлагает вернуться')
    page.click('#ruler .rl-arm')
    page.wait_for_timeout(100)
    ok(page.evaluate("RULER.arm") is True, 'режим не включается обратно')
    ok(not errs, '; '.join(errs[:3]))
    ctx.close()
    return 'линейка открывается сразу готовой к работе, кнопка переключает режим'


@test('две точки дают верное расстояние «напрямую»', 'линейка')
def t_ruler_line(b):
    ctx, page, errs = open_ruler(b)
    page.click('#ruler [data-m="line"]')
    page.wait_for_timeout(100)
    bx = stage_box(page)
    p1 = empty_spot(page, bx['x'] + bx['width'] * .45, bx['y'] + bx['height'] * .40)
    p2 = empty_spot(page, bx['x'] + bx['width'] * .70, bx['y'] + bx['height'] * .65)
    click_map(page, *p1)
    click_map(page, *p2)
    pts = page.evaluate("RULER.pts.map(p=>[p.x,p.y])")
    ok(len(pts) == 2, 'поставлено точек: %d вместо 2' % len(pts))
    got = page.evaluate("RULER.legs[0].len")
    want = math.hypot(pts[0][0] - pts[1][0], pts[0][1] - pts[1][1])
    ok(abs(got - want) < 0.05,
       'длина отрезка %.2f, а по координатам %.2f' % (got, want))
    total = page.inner_text('#ruler .rl-total b')
    ok('км' in total.lower(), 'итог без километров: ' + total)
    ctx.close()
    return 'отрезок %.2f км, панель показывает %s' % (want * KMU, total)


@test('клики по панели линейки не ставят точки', 'линейка')
def t_ruler_no_leak(b):
    """Тот самый баг: точки появлялись под окном линейки."""
    ctx, page, errs = open_ruler(b)
    bx = stage_box(page)
    click_map(page, *empty_spot(page, bx['x'] + bx['width'] * .5,
                                bx['y'] + bx['height'] * .45))
    base = page.evaluate("RULER.pts.length")
    ok(base == 1, 'первая точка не встала')
    for sel in ('#ruler [data-m="line"]', '#ruler [data-m="road"]',
                '#ruler .rl-hint', '#ruler .rl-top b'):
        page.click(sel, force=True)
        page.wait_for_timeout(120)
        n = page.evaluate("RULER.pts.length")
        ok(n == base, 'клик по %s добавил точку (%d вместо %d)' % (sel, n, base))
    page.click('#ruler [data-a="undo"]')
    page.wait_for_timeout(150)
    ok(page.evaluate("RULER.pts.length") == 0, '«Убрать точку» не сработала')
    ok(not errs, '; '.join(errs[:3]))
    ctx.close()
    return 'панель поглощает клики, точки не протекают'


@test('карту можно тянуть в режиме точек', 'линейка')
def t_ruler_pan(b):
    ctx, page, errs = open_ruler(b)
    bx = stage_box(page)
    sx, sy = bx['x'] + bx['width'] * .55, bx['y'] + bx['height'] * .5
    tx0 = view(page)[1]
    drag(page, sx, sy, sx - 180, sy - 60)
    tx1 = view(page)[1]
    ok(abs(tx1 - tx0) > 80, 'карта не сдвинулась в режиме точек (Δ=%.1f)' % (tx1 - tx0))
    ok(page.evaluate("RULER.pts.length") == 0, 'перетаскивание поставило точку')
    ok(page.evaluate("RULER.arm") is True, 'перетаскивание сбило режим точек')
    ctx.close()
    return 'сдвиг на %.0f px, точек не появилось' % abs(tx1 - tx0)


@test('«Готово» и Esc прекращают постановку', 'линейка')
def t_ruler_done(b):
    ctx, page, errs = open_ruler(b)
    bx = stage_box(page)
    click_map(page, *empty_spot(page, bx['x'] + bx['width'] * .5,
                                bx['y'] + bx['height'] * .45))
    page.click('#ruler .rl-arm')
    page.wait_for_timeout(120)
    ok(page.evaluate("RULER.arm") is False, 'кнопка «Готово» не выключила режим')
    n = page.evaluate("RULER.pts.length")
    click_map(page, *empty_spot(page, bx['x'] + bx['width'] * .62,
                                bx['y'] + bx['height'] * .60))
    ok(page.evaluate("RULER.pts.length") == n, 'точка встала после «Готово»')
    ok(n == 1, 'измеренное пропало после «Готово»')
    page.click('#ruler .rl-arm')
    page.wait_for_timeout(100)
    page.keyboard.press('Escape')
    page.wait_for_timeout(120)
    ok(page.evaluate("RULER.arm") is False, 'Esc не выключает режим точек')
    page.click('#ruler [data-a="clear"]')
    page.wait_for_timeout(150)
    ok(page.evaluate("RULER.pts.length") == 0, '«Очистить» не очистила')
    ok(not errs, '; '.join(errs[:3]))
    ctx.close()


ROUTE_ENDS = """()=>{
  if(!RG)RG=buildRouteGraph();
  const pl=[];
  for(const o of POIS.concat(ALLCORP)){          // только места у дорожной сети
    if(!o.at)continue;
    const p=P(o.at[0],o.at[1]);
    const e=nearestEdge(p[0],p[1]);
    if(e&&Math.hypot(e.px-p[0],e.py-p[1])<3) pl.push(p);
  }
  const rnd=(s=>()=>(s=s*16807%2147483647)/2147483647)(42);
  const app=[], over=[], rel=[]; let fail=0, n=0;
  for(let i=0;i<40;i++){
    const a=pl[Math.floor(rnd()*pl.length)], c=pl[Math.floor(rnd()*pl.length)];
    const d=Math.hypot(a[0]-c[0],a[1]-c[1]);
    if(d<20)continue;
    const r=routePath(a[0],a[1],c[0],c[1]);
    if(!r){fail++;continue;}
    n++;
    const L=r.pts.length;
    app.push(Math.hypot(r.pts[1][0]-a[0],r.pts[1][1]-a[1]));
    app.push(Math.hypot(r.pts[L-2][0]-c[0],r.pts[L-2][1]-c[1]));
    const ux=(c[0]-a[0])/d, uy=(c[1]-a[1])/d;
    let mx=0;
    for(const p of r.pts){
      const t=((p[0]-a[0])*ux+(p[1]-a[1])*uy)/d;
      if(t>1) mx=Math.max(mx,(t-1)*d);
      if(t<0) mx=Math.max(mx,-t*d);
    }
    over.push(mx); rel.push(mx/r.len);   // мерим объезд от длины пути
  }
  const med=a=>{a=a.slice().sort((x,y)=>x-y);return a[Math.floor(a.length/2)]||0;};
  return {n:n,fail:fail,appMed:med(app),appMax:Math.max.apply(null,app),
          ovMed:med(over),ovMax:Math.max.apply(null,over),
          ovRel:Math.max.apply(null,rel)};
}"""


@test('маршрут по улицам не проскакивает мимо точки', 'маршруты')
def t_route_ends(b):
    """Баг: маршрут уходил дальше поставленной точки. Мерим на 40 парах."""
    ctx, page, errs = open_map(b)
    res = page.evaluate(ROUTE_ENDS)
    ok(res['n'] >= 20, 'построено всего %d маршрутов' % res['n'])
    ok(res['fail'] == 0, 'не удалось построить %d маршрутов' % res['fail'])
    am, ax = res['appMed'] * KMU * 1000, res['appMax'] * KMU * 1000
    om, ox = res['ovMed'] * KMU * 1000, res['ovMax'] * KMU * 1000
    ok(am < 400, 'подход к дороге в среднем %.0f м — точка снимается грубо' % am)
    # объезд горного хребта законно выносит маршрут за широту точки,
    # поэтому меряем не «сколько метров», а долю от самого пути
    ok(res['ovRel'] < 0.25,
       'маршрут выходит за точку на %.0f%% собственной длины — это не объезд'
       % (res['ovRel'] * 100))
    ok(not errs, '; '.join(errs[:3]))
    ctx.close()
    return ('%d маршрутов, подход медиана %.0f м / макс %.0f м, '
            'объезд за точку медиана %.0f м / макс %.0f м (%.0f%% длины пути)'
            % (res['n'], am, ax, om, ox, res['ovRel'] * 100))


ROUTE_HW = """()=>{
  if(!RG)RG=buildRouteGraph();
  const seg=[];                     // полотно трассы, а не отдельные вершины:
  for(const nm of ['motorway','primary'])   // они стоят через километр
    for(const a of LAY[nm].xy)
      for(let i=2;i<a.length;i+=2) seg.push([a[i-2],a[i-1],a[i],a[i+1]]);
  const C=4.0, idx=new Map();
  for(const s of seg){
    const i0=Math.floor(Math.min(s[0],s[2])/C), i1=Math.floor(Math.max(s[0],s[2])/C);
    const j0=Math.floor(Math.min(s[1],s[3])/C), j1=Math.floor(Math.max(s[1],s[3])/C);
    for(let i=i0;i<=i1;i++)for(let j=j0;j<=j1;j++){
      const q=i+':'+j; let c=idx.get(q); if(!c){c=[]; idx.set(q,c);} c.push(s);
    }
  }
  const d2s=(x,y,s)=>{
    const dx=s[2]-s[0], dy=s[3]-s[1], L=dx*dx+dy*dy;
    let t=L?((x-s[0])*dx+(y-s[1])*dy)/L:0; t=t<0?0:t>1?1:t;
    return Math.hypot(x-(s[0]+dx*t),y-(s[1]+dy*t));
  };
  const dist=(x,y)=>{
    const i0=Math.floor(x/C), j0=Math.floor(y/C); let best=1e9;
    for(let i=i0-1;i<=i0+1;i++)for(let j=j0-1;j<=j0+1;j++){
      const c=idx.get(i+':'+j); if(!c)continue;
      for(const s of c){const d=d2s(x,y,s); if(d<best)best=d;}
    }
    return best;
  };
  const pl=[];
  for(const o of POIS.concat(ALLCORP)){
    if(!o.at)continue;
    const p=P(o.at[0],o.at[1]);
    const e=nearestEdge(p[0],p[1]);
    if(e&&Math.hypot(e.px-p[0],e.py-p[1])<3) pl.push(p);
  }
  const rnd=(s=>()=>(s=s*16807%2147483647)/2147483647)(7);
  const frac=[]; let n=0;
  for(let i=0;i<300&&n<12;i++){
    const a=pl[Math.floor(rnd()*pl.length)], c=pl[Math.floor(rnd()*pl.length)];
    const d=Math.hypot(a[0]-c[0],a[1]-c[1]);
    if(d<120)continue;                       // дальние пары: больше 13 км
    const r=routePath(a[0],a[1],c[0],c[1]); if(!r)continue;
    n++;
    let on=0,tot=0;
    for(let q=1;q<r.pts.length;q++){
      const p0=r.pts[q-1], p1=r.pts[q];
      const L=Math.hypot(p1[0]-p0[0],p1[1]-p0[1]); tot+=L;
      if(dist((p0[0]+p1[0])/2,(p0[1]+p1[1])/2)<0.3) on+=L;   // ближе 33 м
    }
    frac.push(on/tot);
  }
  const avg=frac.reduce((s,v)=>s+v,0)/(frac.length||1);
  return {n:n,avg:avg,min:Math.min.apply(null,frac),max:Math.max.apply(null,frac)};
}"""


@test('дальние маршруты идут по трассам', 'маршруты')
def t_route_highway(b):
    """Баг: линейка не замечала розовые трассы."""
    ctx, page, errs = open_map(b)
    res = page.evaluate(ROUTE_HW)
    ok(res['n'] >= 6, 'нашлось всего %d дальних пар' % res['n'])
    ok(res['avg'] > 0.6,
       'по трассам идёт лишь %.0f%% дальнего маршрута' % (res['avg'] * 100))
    ok(not errs, '; '.join(errs[:3]))
    ctx.close()
    return ('%d дальних маршрутов, по трассам в среднем %.0f%% пути '
            '(от %.0f%% до %.0f%%)'
            % (res['n'], res['avg'] * 100, res['min'] * 100, res['max'] * 100))


NO_STUBS = """()=>{
  const out={};
  for(const nm of ['motorway','primary','secondary']){
    const L=[];
    for(const a of LAY[nm].xy){
      let s=0;
      for(let i=2;i<a.length;i+=2) s+=Math.hypot(a[i]-a[i-2],a[i+1]-a[i-1]);
      L.push(s);
    }
    L.sort((x,y)=>x-y);
    out[nm]={n:L.length,min:L[0],med:L[Math.floor(L.length/2)],
             tiny:L.filter(v=>v<0.9).length};
  }
  return out;
}"""


@test('у трасс нет обрывков в никуда', 'маршруты')
def t_no_stubs(b):
    """Баг: рваные розовые линии — куски дорог, разрезанные на перекрёстках."""
    ctx, page, errs = open_map(b)
    res = page.evaluate(NO_STUBS)
    for nm in ('motorway', 'primary'):      # это и есть розовые линии
        ok(res[nm]['tiny'] == 0, 'у %s осталось %d обрывков короче 100 м'
           % (nm, res[nm]['tiny']))
    ok(res['secondary']['tiny'] <= 5,
       'у secondary %d обрывков короче 100 м' % res['secondary']['tiny'])
    ok(not errs, '; '.join(errs[:3]))
    ctx.close()
    return ', '.join('%s: %d цепочек, медиана %.1f км, короткая %.0f м'
                     % (nm, v['n'], v['med'] * KMU, v['min'] * 111.32)
                     for nm, v in res.items())


CONNECT = """()=>{
  if(!RG)RG=buildRouteGraph();
  const pl=[];
  for(const o of POIS.concat(ALLCORP)){          // только места у дорожной сети
    if(!o.at)continue;
    const p=P(o.at[0],o.at[1]);
    const e=nearestEdge(p[0],p[1]);
    if(e&&Math.hypot(e.px-p[0],e.py-p[1])<3) pl.push(p);
  }
  let n=0,fail=0; const ratio=[];
  const rnd=(s=>()=>(s=s*16807%2147483647)/2147483647)(99);
  for(let i=0;i<70;i++){
    const a=pl[Math.floor(rnd()*pl.length)], c=pl[Math.floor(rnd()*pl.length)];
    const d=Math.hypot(a[0]-c[0],a[1]-c[1]); if(d<10)continue;
    const r=routePath(a[0],a[1],c[0],c[1]); n++;
    if(!r){fail++;continue;}
    ratio.push(r.len/d);
  }
  ratio.sort((x,y)=>x-y);
  return {n:n,fail:fail,med:ratio[Math.floor(ratio.length/2)],
          max:ratio[ratio.length-1]};
}"""


@test('маршрут строится между любыми местами', 'маршруты')
def t_connectivity(b):
    ctx, page, errs = open_map(b)
    res = page.evaluate(CONNECT)
    ok(res['fail'] == 0, '%d из %d пар без пути' % (res['fail'], res['n']))
    ok(res['med'] < 1.6, 'маршрут длиннее прямой в %.2f раза — граф рвётся' % res['med'])
    ok(not errs, '; '.join(errs[:3]))
    ctx.close()
    return ('%d пар, все связаны; крюк относительно прямой: медиана %.2f×, худший %.2f×'
            % (res['n'], res['med'], res['max']))


@test('маршрут по улицам виден на карте', 'линейка')
def t_route_draw(b):
    ctx, page, errs = open_ruler(b, (1780, 900, 2.2))
    page.click('#ruler [data-m="road"]')
    page.wait_for_timeout(100)
    bx = stage_box(page)
    click_map(page, *empty_spot(page, bx['x'] + bx['width'] * .40,
                                bx['y'] + bx['height'] * .35))
    click_map(page, *empty_spot(page, bx['x'] + bx['width'] * .72,
                                bx['y'] + bx['height'] * .70))
    page.wait_for_timeout(400)
    leg = page.evaluate("RULER.legs[0]?{road:!!RULER.legs[0].road,fail:!!RULER.legs[0].fail,"
                        "n:RULER.legs[0].pts.length,len:RULER.legs[0].len}:null")
    ok(leg, 'отрезок не посчитан')
    ok(not leg['fail'], 'путь не найден между соседними точками города')
    ok(leg['road'] and leg['n'] > 4, 'маршрут не по улицам, а по прямой')
    page.screenshot(path=os.path.join(SHOTS, '02-lineyka-marshrut.png'))
    ok(not errs, '; '.join(errs[:3]))
    ctx.close()
    return 'путь из %d точек, %.1f км' % (leg['n'], leg['len'] * KMU)


OFFROAD = """()=>{
  if(!RG)RG=buildRouteGraph();
  const hub=P(34.05,-118.24), out=[];
  for(const o of POIS.concat(ALLCORP)){
    if(!o.at)continue;
    const p=P(o.at[0],o.at[1]);
    if(!routePath(p[0],p[1],hub[0],hub[1])) out.push(o.n);
  }
  return {total:POIS.concat(ALLCORP).filter(o=>o.at).length,off:out};
}"""


@test('места без дорог честно остаются без пути', 'маршруты')
def t_offroad(b):
    """Указатели на другие города стоят на кромке карты — дорог там нет."""
    ctx, page, errs = open_map(b)
    r = page.evaluate(OFFROAD)
    for nm in r['off']:
        ok(nm.startswith('→') or 'Мохаве' in nm or 'пустын' in nm.lower(),
           'до места «%s» нет пути, хотя оно в городе' % nm)
    ok(len(r['off']) <= 6, 'без пути осталось %d мест' % len(r['off']))
    ok(not errs, '; '.join(errs[:3]))
    ctx.close()
    return ('%d мест из %d вне дорожной сети: %s'
            % (len(r['off']), r['total'], ', '.join(r['off'])))

# -*- coding: utf-8 -*-
"""Разбор: какие места остаются без маршрута и почему."""
import json
from tharness import *
from playwright.sync_api import sync_playwright

JS = """()=>{
  if(!RG)RG=buildRouteGraph();
  const all=[];
  for(const o of POIS) if(o.at) all.push({id:o.id,n:o.n,t:'poi',p:P(o.at[0],o.at[1])});
  for(const o of ALLCORP) if(o.at) all.push({id:o.id,n:o.n,t:'corp',p:P(o.at[0],o.at[1])});
  const hub=P(34.05,-118.24);                 // центр Лос-Анджелеса
  const out=[];
  for(const o of all){
    const e=nearestEdge(o.p[0],o.p[1]);
    const r=routePath(o.p[0],o.p[1],hub[0],hub[1]);
    out.push({id:o.id,n:o.n,t:o.t,x:+o.p[0].toFixed(0),y:+o.p[1].toFixed(0),
              edge:!!e,
              near:e?+Math.hypot(e.px-o.p[0],e.py-o.p[1]).toFixed(2):-1,
              ok:!!r,
              det:r?+(r.len/Math.hypot(o.p[0]-hub[0],o.p[1]-hub[1])).toFixed(2):-1});
  }
  return out;
}"""

if __name__ == '__main__':
    srv = serve()
    with sync_playwright() as p:
        b = p.chromium.launch(channel='chrome', headless=True)
        ctx, page, errs = open_map(b)
        rows = page.evaluate(JS)
        b.close()
    srv.shutdown()
    bad = [r for r in rows if not r['ok']]
    far = [r for r in rows if r['ok'] and r['near'] > 3]
    print('всего мест с координатами: %d, без маршрута до центра: %d' % (len(rows), len(bad)))
    print('\nБЕЗ ПУТИ:')
    for r in sorted(bad, key=lambda r: r['x']):
        print('  %-9s %-34s x=%5d y=%5d  дорога рядом: %s  до дороги %.1f ед'
              % (r['t'], r['n'][:34], r['x'], r['y'],
                 'есть' if r['edge'] else 'НЕТ', r['near']))
    print('\nДАЛЕКО ОТ ДОРОГ (>3 ед ≈ 330 м), но путь есть:')
    for r in sorted(far, key=lambda r: -r['near'])[:12]:
        print('  %-34s до дороги %.1f ед (%.0f м), крюк %.2f×'
              % (r['n'][:34], r['near'], r['near'] * 111.32, r['det']))
    det = sorted(r['det'] for r in rows if r['ok'])
    print('\nкрюк относительно прямой: медиана %.2f, худший %.2f' % (det[len(det)//2], det[-1]))

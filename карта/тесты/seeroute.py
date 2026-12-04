# -*- coding: utf-8 -*-
"""Рисует конкретный маршрут линейкой и снимает картинку — глазами посмотреть."""
import sys, os
from tharness import *
from playwright.sync_api import sync_playwright

JS = """(names)=>{
  if(!RG)RG=buildRouteGraph();
  const find=n=>{
    for(const o of POIS.concat(ALLCORP))
      if(o.at&&o.n.indexOf(n)===0) return {n:o.n,p:P(o.at[0],o.at[1])};
    return null;
  };
  const a=find(names[0]), b=find(names[1]);
  if(!a||!b) return {err:'не найдено'};
  S.ruler=true; RULER.mode='road'; rulerClear();
  rulerAdd(a.p[0],a.p[1],a.n); rulerAdd(b.p[0],b.p[1],b.n);
  const st=document.getElementById('stage').getBoundingClientRect();
  const dx=Math.abs(a.p[0]-b.p[0])+40, dy=Math.abs(a.p[1]-b.p[1])+40;
  const nk=Math.min(st.width/dx, st.height/dy);
  zoomToW((a.p[0]+b.p[0])/2,(a.p[1]+b.p[1])/2,nk);
  const l=RULER.legs[0];
  return {a:a.n,b:b.n,straight:Math.hypot(a.p[0]-b.p[0],a.p[1]-b.p[1])*0.11132,
          len:l.len*0.11132, fail:l.fail};
}"""

if __name__ == '__main__':
    pair = (sys.argv[1], sys.argv[2]); out = sys.argv[3]
    srv = serve()
    with sync_playwright() as p:
        b = p.chromium.launch(channel='chrome', headless=True)
        ctx, page, errs = open_map(b, vw=1600, vh=1000)
        r = page.evaluate(JS, list(pair))
        page.wait_for_timeout(1200)
        page.screenshot(path=os.path.join(SHOTS, out))
        b.close()
    srv.shutdown()
    print(r)

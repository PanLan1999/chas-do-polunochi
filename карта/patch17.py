# -*- coding: utf-8 -*-
"""Маршрут наконец знает про шоссе.

Граф строился только из квартальной сетки: розовые трассы на карте были
картинкой, а не дорогой. Теперь в граф входят шоссе и проспекты из OSM,
и вес ребра — не длина, а время: по хайвею едешь быстрее, чем по улице,
но заезд на него стоит съезда, поэтому ради двух кварталов крюк не делается.
"""
import io

# ═══ 1. браузерная часть ════════════════════════════════════════
js = io.open('route_gen.js', encoding='utf-8').read()

ANCHOR = """  /* Проверяем связность и достраиваем перемычки."""
ROADS = """  /* ── настоящие трассы из OSM ─────────────────────────────────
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

""" + ANCHOR
assert ANCHOR in js
js = js.replace(ANCHOR, ROADS, 1)

# к шоссе не липнем: конец маршрута должен садиться на улицу, а не на хайвей
O1 = """            const d=(qx-x)*(qx-x)+(qy-y)*(qy-y);
            if(d<bd){bd=d; res={u,v,gm,seg:s,px:qx,py:qy};}"""
N1 = """            let d=(qx-x)*(qx-x)+(qy-y)*(qy-y);
            if(g.DID[u]==='@m'&&g.DID[v]==='@m')d*=9;   // на шоссе так просто не заедешь
            if(d<bd){bd=d; res={u,v,gm,seg:s,px:qx,py:qy};}"""
assert O1 in js
js = js.replace(O1, N1, 1)

# эвристика A* считает по самой быстрой дороге, иначе теряет короткий путь
O2 = "  const H2=(u)=>Math.hypot(g.X[u]-hx,g.Y[u]-hy);"
N2 = "  const H2=(u)=>Math.hypot(g.X[u]-hx,g.Y[u]-hy)/1.75;   // быстрее шоссе не бывает"
assert O2 in js
js = js.replace(O2, N2, 1)

io.open('route_gen.js', 'w', encoding='utf-8', newline='').write(js)
print('route_gen.js: шоссе и проспекты OSM вошли в граф')

# ═══ 2. то же самое в питоновской проверке ══════════════════════
p = io.open('route_audit.py', encoding='utf-8').read()

PA = """    uf = list(range(len(X)))"""
PROADS = '''    # ── настоящие трассы из OSM: те же веса, что в браузере ──
    RSPD = {'motorway': 1.75, 'primary': 1.20}
    RGAP = {'motorway': 18.0, 'primary': 4.0}
    rk, rH, rends, ramps = {}, {}, [], []

    def rnode(x, y, tag):
        key = (round(x * 10), round(y * 10))
        n = rk.get(key)
        if n is None:
            n = len(X); rk[key] = n
            X.append(x); Y.append(y); adj.append([]); DID.append(tag)
            rH.setdefault((math.floor(x), math.floor(y)), []).append(n)
        return n

    for nm, sp in RSPD.items():
        gap = RGAP[nm]; tag = '@' + nm[0]; hw = nm == 'motorway'
        for a in S.PL.get(nm, ()):
            if len(a) < 2: continue
            prev, px, py, acc = -1, 0.0, 0.0, gap
            for x, y in a:
                n = rnode(x, y, tag)
                if prev >= 0 and n != prev:
                    d = math.hypot(x - px, y - py)
                    adj[prev].append((n, d / sp)); adj[n].append((prev, d / sp))
                    acc += d
                if acc >= gap:
                    acc = 0.0; ramps.append((n, hw))
                prev, px, py = n, x, y
            rends.append(rnode(a[0][0], a[0][1], tag))
            rends.append(rnode(a[-1][0], a[-1][1], tag))
    for n in rends:                       # сшивка развязок, съеденных упрощением
        x, y = X[n], Y[n]
        best, bd = -1, 0.8
        for dx in (-1, 0, 1):
            for dy in (-1, 0, 1):
                for m in rH.get((math.floor(x) + dx, math.floor(y) + dy), ()):
                    if m == n or any(v == m for v, _ in adj[n]): continue
                    d = math.hypot(X[m] - x, Y[m] - y)
                    if d < bd: bd, best = d, m
        if best >= 0:
            adj[n].append((best, bd)); adj[best].append((n, bd))
    for n, hw in ramps:                   # съезды на квартальную сеть
        x, y = X[n], Y[n]
        best, bd = -1, 8.0
        cx, cy = int(x // CS), int(y // CS)
        for dx in range(-2, 3):
            for dy in range(-2, 3):
                for m in H.get((cx + dx, cy + dy), ()):
                    d = math.hypot(X[m] - x, Y[m] - y)
                    if d < bd: bd, best = d, m
        if best >= 0:
            w = bd * 1.4 + (0.5 if hw else 0.0)
            adj[n].append((best, w)); adj[best].append((n, w))
    for n in rk.values():
        H[(int(X[n] // CS), int(Y[n] // CS))].append(n)
    print('  узлов трасс OSM               :', len(rk))

    uf = list(range(len(X)))'''
assert PA in p
p = p.replace(PA, PROADS, 1)

# NI/NJ у дорожных узлов нет — списки должны совпадать по длине
P2 = """    return X, Y, DID, adj, edges, seams, H, CS, NI, NJ"""
N2P = """    while len(NI) < len(X):
        NI.append(0); NJ.append(0)
    return X, Y, DID, adj, edges, seams, H, CS, NI, NJ"""
assert P2 in p
p = p.replace(P2, N2P, 1)

# маршрут меряем по земле, а вес — по времени; заодно смотрим долю шоссе
OLDR = '''def route(a, b):
    s, t = nearest(*a), nearest(*b)
    if s < 0 or t < 0: return None
    dist = {s: 0.0}
    pq = [(0.0, s)]
    done = set()
    while pq:
        f, u = heapq.heappop(pq)
        if u in done: continue
        done.add(u)
        if u == t: break
        for v, w in adj[u]:
            nd = dist[u] + w
            if nd < dist.get(v, 1e18):
                dist[v] = nd
                heapq.heappush(pq, (nd + math.hypot(X[v] - X[t], Y[v] - Y[t]), v))
    if t not in done: return None
    return dist[t] + math.hypot(X[s] - a[0], Y[s] - a[1]) + math.hypot(X[t] - b[0], Y[t] - b[1])'''
NEWR = '''def route(a, b):
    """→ (длина по земле, длина по шоссе) или None."""
    s, t = nearest(*a), nearest(*b)
    if s < 0 or t < 0: return None
    dist = {s: 0.0}
    prev = {s: -1}
    pq = [(0.0, s)]
    done = set()
    while pq:
        f, u = heapq.heappop(pq)
        if u in done: continue
        done.add(u)
        if u == t: break
        for v, w in adj[u]:
            nd = dist[u] + w
            if nd < dist.get(v, 1e18):
                dist[v] = nd; prev[v] = u
                heapq.heappush(pq, (nd + math.hypot(X[v] - X[t], Y[v] - Y[t]) / 1.75, v))
    if t not in done: return None
    path = []
    v = t
    while v != -1:
        path.append(v); v = prev[v]
    path.reverse()
    geo = math.hypot(X[s] - a[0], Y[s] - a[1]) + math.hypot(X[t] - b[0], Y[t] - b[1])
    mw = 0.0
    for q in range(1, len(path)):
        u2, v2 = path[q - 1], path[q]
        d = math.hypot(X[v2] - X[u2], Y[v2] - Y[u2])
        geo += d
        if DID[u2] == '@m' and DID[v2] == '@m': mw += d
    return geo, mw'''
assert OLDR in p
p = p.replace(OLDR, NEWR, 1)

OLDP = """    r = route(pa, pb)
    if r is None:
        print('  %-22s → %-22s НЕТ ПУТИ (напрямую %.1f км)'
              % (na[:22], nb[:22], straight * 0.11132))
    else:
        print('  %-22s → %-22s напрямую %5.1f км, по улицам %5.1f км, крюк ×%.2f'
              % (na[:22], nb[:22], straight * 0.11132, r * 0.11132, r / max(straight, 1e-9)))"""
NEWP = """    r = route(pa, pb)
    if r is None:
        print('  %-22s → %-22s НЕТ ПУТИ (напрямую %.1f км)'
              % (na[:22], nb[:22], straight * 0.11132))
    else:
        geo, mw = r
        print('  %-22s → %-22s напрямую %5.1f, по дорогам %5.1f км, крюк ×%.2f, по шоссе %3.0f%%'
              % (na[:22], nb[:22], straight * 0.11132, geo * 0.11132,
                 geo / max(straight, 1e-9), 100.0 * mw / max(geo, 1e-9)))"""
assert OLDP in p
p = p.replace(OLDP, NEWP, 1)

io.open('route_audit.py', 'w', encoding='utf-8', newline='').write(p)
print('route_audit.py: та же дорожная сеть для проверки')

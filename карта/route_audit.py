# -*- coding: utf-8 -*-
"""Целостность уличной сети: строим тот же граф, что и линейка на карте,
и смотрим, всё ли связано и не разорван ли город на куски."""
import os
import math, re, io, collections
import sim_city as S

BLX, BLY, AVX, AVY = S.BLX, S.BLY, S.AVX, S.AVY
SX, SY = BLX * AVX, BLY * AVY


def frame_boxes():
    """Рамки кадров уличной сетки: у каждого кадра свой угол (frames.py)."""
    bb = {}
    for cy in range(S.GNY):
        row = S.FGRID[cy] & 127
        nz = row.nonzero()[0]
        if not len(nz): continue
        for cx in nz:
            did = 'f%d' % row[cx]
            x, y = cx * S.GC, cy * S.GC
            b = bb.get(did)
            if b is None: bb[did] = [x, y, x + S.GC, y + S.GC]
            else:
                b[0] = min(b[0], x); b[1] = min(b[1], y)
                b[2] = max(b[2], x + S.GC); b[3] = max(b[3], y + S.GC)
    return bb


def bridge_ok(x0, y0, x1, y1):
    ok = 0
    for s in range(1, 7):
        t = s / 7.0
        x, y = x0 + (x1 - x0) * t, y0 + (y1 - y0) * t
        if S.cellAt(x, y):
            ok += 1; continue
        l = S.roadsAt(x, y)
        if l and S.onRoad(l, x, y): ok += 1
    return ok >= 4


def build():
    X, Y, DID, NI, NJ = [], [], [], [], []
    key = {}
    for did, (x0, y0, x1, y1) in frame_boxes().items():
        F = S.FRM.get(did)
        if not F: continue
        fx0 = fy0 = 1e9; fx1 = fy1 = -1e9
        for x, y in ((x0, y0), (x1, y0), (x0, y1), (x1, y1)):
            u = x * F['ca'] + y * F['sa']; v = -x * F['sa'] + y * F['ca']
            fx0 = min(fx0, u); fx1 = max(fx1, u); fy0 = min(fy0, v); fy1 = max(fy1, v)
        pad = max(F['ax'], F['ay']) + SX
        j = math.floor((fy0 - pad) / SY) * AVY
        while S.gcy(j) <= fy1 + pad:
            i = math.floor((fx0 - pad) / SX) * AVX
            while S.gcx(i) <= fx1 + pad:
                wx, wy = S.fw(F, S.gcx(i), S.gcy(j))
                if S.frameAt(wx, wy) == F['n']:
                    key[(did, i, j)] = len(X)
                    X.append(wx); Y.append(wy); DID.append(did); NI.append(i); NJ.append(j)
                i += AVX
            j += AVY
    adj = [[] for _ in X]
    edges = 0
    for n in range(len(X)):
        did, i, j = DID[n], NI[n], NJ[n]
        F = S.FRM[did]
        for i2, j2 in ((i + AVX, j), (i, j + AVY)):
            b = key.get((did, i2, j2))
            if b is None: continue
            mx, my = S.fw(F, (S.gcx(i) + S.gcx(i2)) / 2, (S.gcy(j) + S.gcy(j2)) / 2)
            if S.frameAt(mx, my) != F['n']: continue
            w = math.hypot(X[b] - X[n], Y[b] - Y[n])
            adj[n].append((b, w)); adj[b].append((n, w)); edges += 1
    CS = 6.0
    H = collections.defaultdict(list)
    for n in range(len(X)):
        H[(int(X[n] // CS), int(Y[n] // CS))].append(n)
    seams = 0
    for n in range(len(X)):
        cx, cy = int(X[n] // CS), int(Y[n] // CS)
        for dx in (-1, 0, 1):
            for dy in (-1, 0, 1):
                for m in H.get((cx + dx, cy + dy), ()):
                    if m <= n or DID[m] == DID[n]: continue
                    d = math.hypot(X[m] - X[n], Y[m] - Y[n])
                    if d > 8: continue
                    if not S.cellAt((X[n] + X[m]) / 2, (Y[n] + Y[m]) / 2): continue
                    adj[n].append((m, d * 1.15)); adj[m].append((n, d * 1.15)); seams += 1
    # ── настоящие трассы из OSM: те же веса, что в браузере ──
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

    uf = list(range(len(X)))

    def find(a):
        while uf[a] != a:
            uf[a] = uf[uf[a]]; a = uf[a]
        return a

    def uni(a, b):
        a, b = find(a), find(b)
        if a == b: return False
        uf[a] = b; return True
    for n in range(len(X)):
        for v, _ in adj[n]: uni(n, v)
    cnt = collections.Counter(find(n) for n in range(len(X)))
    trunk = cnt.most_common(1)[0][0]
    cand = []
    for n in range(len(X)):
        if find(n) == trunk: continue
        cx, cy = int(X[n] // CS), int(Y[n] // CS)
        R = int(math.ceil(36.0 / CS))
        for dx in range(-R, R + 1):
            for dy in range(-R, R + 1):
                for m in H.get((cx + dx, cy + dy), ()):
                    if m == n or find(m) == find(n): continue
                    d = math.hypot(X[m] - X[n], Y[m] - Y[n])
                    if d <= 36.0: cand.append((d, n, m))
    cand.sort()
    bridges = 0
    for d, a, b in cand:
        if find(a) == find(b): continue
        if not bridge_ok(X[a], Y[a], X[b], Y[b]): continue
        adj[a].append((b, d * 1.3)); adj[b].append((a, d * 1.3))
        uni(a, b); bridges += 1
    print('  перемычек достроено           :', bridges)
    while len(NI) < len(X):
        NI.append(0); NJ.append(0)
    return X, Y, DID, adj, edges, seams, H, CS, NI, NJ


X, Y, DID, adj, edges, seams, H, CS, NI, NJ = build()
print('── целостность уличной сети ──')
print('  узлов (перекрёстки проспектов):', len(X))
print('  рёбер вдоль проспектов        :', edges)
print('  сшивок между кадрами сетки    :', seams)

seen = [0] * len(X)
comps = []
for s0 in range(len(X)):
    if seen[s0]: continue
    st = [s0]; seen[s0] = 1; c = []
    while st:
        u = st.pop(); c.append(u)
        for v, _ in adj[u]:
            if not seen[v]: seen[v] = 1; st.append(v)
    comps.append(c)
comps.sort(key=len, reverse=True)
print('  связных кусков                :', len(comps))
print('  крупнейший кусок              : %d узлов (%.1f%%)'
      % (len(comps[0]), 100.0 * len(comps[0]) / len(X)))
main = set(comps[0])
lost = collections.Counter()
for c in comps[1:]:
    for n in c: lost[S.FRM[DID[n]]['did'] if DID[n] in S.FRM else DID[n]] += 1
if lost:
    print('  отрезаны от основной сети:')
    tot = collections.Counter(S.FRM[d]['did'] if d in S.FRM else d for d in DID)
    for did, cnt in lost.most_common():
        print('     %-14s %3d из %3d узлов' % (did, cnt, tot[did]))
else:
    print('  вся сеть связна: из любой точки города есть путь в любую другую')

# ── пробные маршруты между реальными объектами ──────────────────
# в каталоге сборки лежит la2121.html, в репозитории — только собранный index.html
src = io.open('la2121.html' if os.path.exists('la2121.html') else 'index.html',
              encoding='utf-8-sig').read()
POI = {}
for m in re.finditer(r"\{id:'([^']+)',n:'((?:[^'\\]|\\.)*)',k:'\w+',at:\[(-?[\d.]+),(-?[\d.]+)\]", src):
    POI[m.group(1)] = (m.group(2), S.Pw(float(m.group(3)), float(m.group(4))))


def nearest(x, y):
    best, bd = -1, 1e18
    for r in range(0, 9):
        cx, cy = int(x // CS), int(y // CS)
        for dx in range(-r, r + 1):
            for dy in range(-r, r + 1):
                if r and max(abs(dx), abs(dy)) != r: continue
                for n in H.get((cx + dx, cy + dy), ()):
                    d = (X[n] - x) ** 2 + (Y[n] - y) ** 2
                    if d < bd: bd, best = d, n
        if best >= 0: break
    return best


import heapq


def route(a, b):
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
    return geo, mw


PAIRS = [('valhalla', 'oceanstation'), ('valhalla', 'drive'), ('runner', 'sanpedro'),
         ('valhalla', 'tar'), ('drive', 'ripperclinic'), ('valhalla', 'runner')]
print()
print('── пробные маршруты ──')
for a, b in PAIRS:
    if a not in POI or b not in POI:
        continue
    (na, pa), (nb, pb) = POI[a], POI[b]
    straight = math.hypot(pb[0] - pa[0], pb[1] - pa[1]) * S.KX * 0 + math.hypot(pb[0] - pa[0], pb[1] - pa[1])
    r = route(pa, pb)
    if r is None:
        print('  %-22s → %-22s НЕТ ПУТИ (напрямую %.1f км)'
              % (na[:22], nb[:22], straight * 0.11132))
    else:
        geo, mw = r
        print('  %-22s → %-22s напрямую %5.1f, по дорогам %5.1f км, крюк ×%.2f, по шоссе %3.0f%%'
              % (na[:22], nb[:22], straight * 0.11132, geo * 0.11132,
                 geo / max(straight, 1e-9), 100.0 * mw / max(geo, 1e-9)))

# -*- coding: utf-8 -*-
"""Проверка новой посадки маршрута на улицу — тот же алгоритм, что в браузере.

Меряем, насколько далеко от поставленной точки начинается сама трасса:
раньше это был ближайший перекрёсток проспектов (шаг около километра),
теперь — ближайшая улица."""
import math, random, heapq
import sim_city as S
import route_audit as R

X, Y, DID, adj, H, CS, NI, NJ = R.X, R.Y, R.DID, R.adj, R.H, R.CS, R.NI, R.NJ
AVX, AVY = S.AVX, S.AVY


def edge_geom(u, v):
    out = [(X[u], Y[u])]
    di, dj = NI[v] - NI[u], NJ[v] - NJ[u]
    avenue = DID[u] == DID[v] and ((abs(di) == AVX and dj == 0) or
                                   (abs(dj) == AVY and di == 0))
    if avenue:
        F = S.FRM[DID[u]]
        x0, y0 = S.gcx(NI[u]), S.gcy(NJ[u])
        x1, y1 = S.gcx(NI[v]), S.gcy(NJ[v])
        for s in range(1, 9):
            t = s / 8.0
            out.append(S.fw(F, x0 + (x1 - x0) * t, y0 + (y1 - y0) * t))
    else:
        out.append((X[v], Y[v]))
    return out


def nearest_edge(x, y):
    bd, res = 1e18, None
    for r in range(0, 9):
        cx, cy = int(x // CS), int(y // CS)
        for dx in range(-r, r + 1):
            for dy in range(-r, r + 1):
                if r and max(abs(dx), abs(dy)) != r: continue
                for u in H.get((cx + dx, cy + dy), ()):
                    for v, _w in adj[u]:
                        if v < u: continue
                        gm = edge_geom(u, v)
                        for s in range(1, len(gm)):
                            px, py = gm[s - 1]
                            ex, ey = gm[s][0] - px, gm[s][1] - py
                            dd = ex * ex + ey * ey
                            t = ((x - px) * ex + (y - py) * ey) / dd if dd else 0.0
                            t = 0.0 if t < 0 else (1.0 if t > 1 else t)
                            qx, qy = px + ex * t, py + ey * t
                            d = (qx - x) ** 2 + (qy - y) ** 2
                            if DID[u] == '@m' and DID[v] == '@m': d *= 9
                            if d < bd:
                                bd, res = d, (u, v, gm, s, qx, qy)
        if res and r >= 2: break
    return res


def nearest_node(x, y):
    best, bd = -1, 1e18
    for r in range(0, 9):
        cx, cy = int(x // CS), int(y // CS)
        for dx in range(-r, r + 1):
            for dy in range(-r, r + 1):
                if r and max(abs(dx), abs(dy)) != r: continue
                for n in H.get((cx + dx, cy + dy), ()):
                    d = (X[n] - x) ** 2 + (Y[n] - y) ** 2
                    if d < bd: bd, best = d, n
        if best >= 0 and r >= 1: break
    return best


random.seed(7)
pts = []
while len(pts) < 400:
    x = random.uniform(300, 2900)
    y = random.uniform(100, 2600)
    if S.cellAt(x, y): pts.append((x, y))

old, new = [], []
for x, y in pts:
    n = nearest_node(x, y)
    if n >= 0: old.append(math.hypot(X[n] - x, Y[n] - y) * 111.32)
    e = nearest_edge(x, y)
    if e: new.append(math.hypot(e[4] - x, e[5] - y) * 111.32)
old.sort(); new.sort()


def st(v):
    return 'медиана %4.0f м, худший %4.0f м' % (v[len(v) // 2], v[-1])


print()
print('── куда садится конец маршрута (400 случайных точек города) ──')
print('  было, до перекрёстка :', st(old))
print('  стало, до улицы      :', st(new))
print('  точек без улицы рядом:', len(pts) - len(new))

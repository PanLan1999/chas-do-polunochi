# -*- coding: utf-8 -*-
"""Кладём посчитанный маршрут поверх превью города: видно, идёт ли линия
по нарисованным улицам и не выезжает ли за поставленную точку."""
import math, heapq
from PIL import Image, ImageDraw
import sim_city as S
import test_route as T          # там же зеркало nearest_edge / edge_geom

X, Y, adj = T.X, T.Y, T.adj


def route(ax, ay, bx, by):
    ea, eb = T.nearest_edge(ax, ay), T.nearest_edge(bx, by)
    if not ea or not eb: return None
    (au, av, agm, aseg, apx, apy) = ea
    (bu, bv, bgm, bseg, bpx, bpy) = eb

    def side_len(gm, seg, px, py):
        to_u = sum(math.hypot(gm[q][0] - gm[q - 1][0], gm[q][1] - gm[q - 1][1])
                   for q in range(1, seg)) + math.hypot(px - gm[seg - 1][0], py - gm[seg - 1][1])
        to_v = sum(math.hypot(gm[q][0] - gm[q - 1][0], gm[q][1] - gm[q - 1][1])
                   for q in range(seg + 1, len(gm))) + math.hypot(px - gm[seg][0], py - gm[seg][1])
        return to_u, to_v

    a_tu, a_tv = side_len(agm, aseg, apx, apy)
    b_tu, b_tv = side_len(bgm, bseg, bpx, bpy)

    def cut_side(gm, seg, px, py, n, u):
        out = [(px, py)]
        if n == u:
            out += [gm[s] for s in range(seg - 1, -1, -1)]
        else:
            out += [gm[s] for s in range(seg, len(gm))]
        return out

    if (au, av) == (bu, bv):
        pts = [(ax, ay), (apx, apy)]
        if aseg < bseg: pts += [agm[s] for s in range(aseg, bseg)]
        else: pts += [agm[s] for s in range(aseg - 1, bseg - 1, -1)]
        pts += [(bpx, bpy), (bx, by)]
        return pts
    INF = float('inf')
    dist = {au: a_tu, av: a_tv}
    prev = {au: -1, av: -1}
    done = set()
    pq = [(a_tu + math.hypot(X[au] - bpx, Y[au] - bpy), au),
          (a_tv + math.hypot(X[av] - bpx, Y[av] - bpy), av)]
    heapq.heapify(pq)
    while pq:
        _f, u = heapq.heappop(pq)
        if u in done: continue
        done.add(u)
        if bu in done and bv in done: break
        for v, w in adj[u]:
            nd = dist[u] + w
            if nd < dist.get(v, INF):
                dist[v] = nd; prev[v] = u
                heapq.heappush(pq, (nd + math.hypot(X[v] - bpx, Y[v] - bpy), v))
    cu = dist.get(bu, INF) + b_tu
    cv = dist.get(bv, INF) + b_tv
    if cu == INF and cv == INF: return None
    end = bu if cu <= cv else bv
    back = []
    v = end
    while v != -1:
        back.append(v); v = prev[v]
    back.reverse()
    pts = [(ax, ay)] + cut_side(agm, aseg, apx, apy, back[0], au)
    for q in range(1, len(back)):
        gm = T.edge_geom(back[q - 1], back[q])
        pts += gm[1:]
    tail = cut_side(bgm, bseg, bpx, bpy, end, bu)
    pts += tail[-2::-1]
    pts.append((bx, by))
    return pts


def shot(lat, lon, k, W, H, out, dlat, dlon):
    base = out.replace('.png', '_base.png')
    S.render(lat, lon, k, W, H, base)
    wx0, wy0 = S.Pw(lat, lon)
    tx, ty = W / 2 - wx0 * k, H / 2 - wy0 * k
    scr = lambda p: (p[0] * k + tx, p[1] * k + ty)
    a = S.Pw(lat + dlat, lon - dlon)
    b = S.Pw(lat - dlat, lon + dlon)
    r = route(a[0], a[1], b[0], b[1])
    im = Image.open(base).convert('RGB')
    d = ImageDraw.Draw(im)
    for nm, col, wd in (('primary', (146, 67, 201), 3), ('motorway', (255, 47, 160), 7)):
        for p in S.PL.get(nm, ()):
            q = [scr(t) for t in p]
            if len(q) > 1 and any(-200 < a < W + 200 and -200 < b < H + 200 for a, b in q):
                d.line(q, fill=col, width=wd, joint='curve')
    if r:
        q = [scr(p) for p in r]
        d.line(q, fill=(4, 2, 12), width=7, joint='curve')
        d.line(q, fill=(34, 211, 238), width=3, joint='curve')
        L = sum(math.hypot(r[i + 1][0] - r[i][0], r[i + 1][1] - r[i][1])
                for i in range(len(r) - 1)) * 0.11132
        st = math.hypot(b[0] - a[0], b[1] - a[1]) * 0.11132
        print('  %s: напрямую %.2f км, по улицам %.2f км, точек в линии %d'
              % (out, st, L, len(r)))
    for p, c in ((a, (255, 176, 32)), (b, (255, 176, 32))):
        s = scr(p)
        d.ellipse([s[0] - 7, s[1] - 7, s[0] + 7, s[1] + 7], outline=c, width=3)
    im.save(out)


print('── маршрут поверх города ──')
shot(34.030, -118.330, 5.0, 900, 900, 'route_hw.png', 0.075, 0.110)

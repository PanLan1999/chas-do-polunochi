# -*- coding: utf-8 -*-
"""Растровая нарезка → контуры районов, якоря подписей и растр городской ткани."""
import io, json, math
import numpy as np
from scipy import ndimage
from shapely.geometry import Polygon
import build_city as B

lab = np.load('lab.npy')
city = np.load('city.npy')
NY, NX = lab.shape
CELL = B.CELL
names = list(B.SEEDS)

# убрать «соль»: одиночные ошмётки меньше 12 ячеек
cc, n = ndimage.label(city)
if n:
    sizes = np.bincount(cc.ravel())
    small = np.isin(cc, np.nonzero(sizes < 12)[0]) & city
    city[small] = False
    lab[small] = -1
print('ячеек города после чистки:', int(city.sum()), flush=True)


def rings(mask):
    """Границы растровой области → замкнутые кольца в мировых координатах."""
    m = np.zeros((NY + 2, NX + 2), bool)
    m[1:-1, 1:-1] = mask
    edges = {}

    def add(p, q):
        edges.setdefault(p, []).append(q)

    ys, xs = np.nonzero(m[1:-1, 1:-1])
    for r, c in zip(ys.tolist(), xs.tolist()):
        R, C = r + 1, c + 1
        if not m[R - 1, C]: add((c + 1, r), (c, r))
        if not m[R + 1, C]: add((c, r + 1), (c + 1, r + 1))
        if not m[R, C - 1]: add((c, r), (c, r + 1))
        if not m[R, C + 1]: add((c + 1, r + 1), (c + 1, r))

    out = []
    while edges:
        start = next(iter(edges))
        loop = [start]
        cur = start
        while True:
            nb = edges.get(cur)
            if not nb:
                break
            nxt = nb.pop()
            if not nb:
                del edges[cur]
            loop.append(nxt)
            cur = nxt
            if cur == start:
                break
        if len(loop) > 8:
            out.append([(x * CELL, y * CELL) for x, y in loop])
    return out


def simplify(ring, tol=1.5):
    p = Polygon(ring)
    if not p.is_valid:
        p = p.buffer(0)
        if p.geom_type == 'MultiPolygon':
            p = max(p.geoms, key=lambda g: g.area)
        if p.is_empty:
            return None
    q = p.simplify(tol, preserve_topology=False)
    if q.is_empty or q.geom_type != 'Polygon':
        return None
    return list(q.exterior.coords)


def enc(pts):
    out, px, py = [], 0, 0
    for x, y in pts:
        ix, iy = int(round(x * 10)), int(round(y * 10))
        for d in (ix - px, iy - py):
            v = (d << 1) if d >= 0 else (~(d << 1))
            while v >= 0x20:
                out.append(chr((0x20 | (v & 0x1f)) + 63))
                v >>= 5
            out.append(chr(v + 63))
        px, py = ix, iy
    return ''.join(out)


# ── контуры и якоря подписей ───────────────────────────────────
SHAPES, ANCHORS, AREAS = {}, {}, {}
for i, nm in enumerate(names):
    mask = lab == i
    if not mask.any():
        continue
    rr = []
    for ring in rings(mask):
        s = simplify(ring)
        if s and Polygon(s).area > 12:
            rr.append(s)
    rr.sort(key=lambda r: Polygon(r).area, reverse=True)
    SHAPES[nm] = [enc(r) for r in rr[:14]]
    # якорь — самая «глубокая» точка района: подпись гарантированно внутри
    d = ndimage.distance_transform_edt(mask)
    yi, xi = np.unravel_index(int(np.argmax(d)), d.shape)
    ANCHORS[nm] = [round(xi * CELL, 1), round(yi * CELL, 1)]
    AREAS[nm] = round(float(mask.sum()) * (CELL * 111 / 1000) ** 2)
    print('  %-13s колец %d  точек %d  %d км2' % (
        nm, len(rr), sum(len(r) for r in rr), AREAS[nm]), flush=True)

# ── растр городской ткани, RLE построчно ───────────────────────
flat = np.where(city, lab + 1, 0).astype(np.uint8).ravel()   # 0 = не город
chg = np.nonzero(np.diff(flat))[0] + 1
starts = np.concatenate(([0], chg))
lens = np.diff(np.concatenate((starts, [flat.size])))
vals = flat[starts]
print('прогонов RLE:', len(vals), flush=True)


def encrle(vals, lens):
    out = []
    for v, L in zip(vals.tolist(), lens.tolist()):
        for d in (v, L):
            x = d
            while x >= 0x20:
                out.append(chr((0x20 | (x & 0x1f)) + 63))
                x >>= 5
            out.append(chr(x + 63))
    return ''.join(out)


rle = encrle(vals, lens)
print('RLE, КБ:', len(rle) // 1024, flush=True)

js = ['/* Городская ткань 2121: нарезка районов и растр застройки. */',
      'const CITYGRID={cell:%g,nx:%d,ny:%d,rle:%s};' % (
          CELL, NX, NY, json.dumps(rle, ensure_ascii=True)),
      'const SHAPES=%s;' % json.dumps(SHAPES, ensure_ascii=True, separators=(',', ':')),
      'const ANCHOR=%s;' % json.dumps(ANCHORS, ensure_ascii=False, separators=(',', ':')),
      'const DAREA=%s;' % json.dumps(AREAS, ensure_ascii=False, separators=(',', ':')),
      'const DORDER=%s;' % json.dumps(names, ensure_ascii=False, separators=(',', ':'))]
io.open('city_data.js', 'w', encoding='utf-8', newline='').write('\n'.join(js))
import os
print('city_data.js:', os.path.getsize('city_data.js') // 1024, 'КБ')

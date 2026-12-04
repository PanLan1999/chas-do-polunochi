# -*- coding: utf-8 -*-
"""Сборка векторной подложки: OSM → компактные полилинии в мировых координатах карты."""
import json, os, glob, math, sys

LON0, LAT0, K, KX = -120.45, 34.90, 1000.0, 0.835
PRE = 10.0          # 0.1 мировой единицы ≈ 11 м


def P(lat, lon):
    return ((lon - LON0) * KX * K, (LAT0 - lat) * K)


def load(prefix):
    """Все элементы слоя из тайлов, без дублей по id."""
    seen, out = set(), []
    for fn in sorted(glob.glob(os.path.join('osm', prefix + '*.json'))):
        try:
            d = json.load(open(fn, encoding='utf-8'))
        except Exception as e:
            print('  !! битый', fn, e)
            continue
        for el in d.get('elements', []):
            if el.get('type') != 'way' or 'geometry' not in el:
                continue
            if el['id'] in seen:
                continue
            seen.add(el['id'])
            out.append(el)
    return out


def rdp(pts, eps):
    """Дуглас–Пейкер, итеративный."""
    n = len(pts)
    if n < 3:
        return pts
    keep = [False] * n
    keep[0] = keep[n - 1] = True
    stack = [(0, n - 1)]
    e2 = eps * eps
    while stack:
        i, j = stack.pop()
        if j <= i + 1:
            continue
        ax, ay = pts[i]
        bx, by = pts[j]
        dx, dy = bx - ax, by - ay
        dd = dx * dx + dy * dy
        best, bi = -1.0, -1
        for m in range(i + 1, j):
            px, py = pts[m]
            if dd == 0:
                t = 0.0
            else:
                t = ((px - ax) * dx + (py - ay) * dy) / dd
                t = 0.0 if t < 0 else (1.0 if t > 1 else t)
            qx, qy = ax + t * dx, ay + t * dy
            d2 = (px - qx) ** 2 + (py - qy) ** 2
            if d2 > best:
                best, bi = d2, m
        if best > e2:
            keep[bi] = True
            stack.append((i, bi))
            stack.append((bi, j))
    return [pts[m] for m in range(n) if keep[m]]


def enc2(pts):
    out = []
    px = py = 0
    for x, y in pts:
        ix, iy = int(round(x * PRE)), int(round(y * PRE))
        for d in (ix - px, iy - py):
            v = (d << 1) if d >= 0 else (~(d << 1))
            while v >= 0x20:
                out.append(chr((0x20 | (v & 0x1f)) + 63))
                v >>= 5
            out.append(chr(v + 63))
        px, py = ix, iy
    return ''.join(out)


def pack(ways, eps, minlen=0.0, closed=False, minarea=0.0):
    """→ (список bbox-целых, список кодов)"""
    bbs, pls = [], []
    for g in ways:
        pts = [P(p['lat'], p['lon']) for p in g]
        if len(pts) < 2:
            continue
        if closed:
            if pts[0] != pts[-1]:
                pts.append(pts[0])
            a = 0.0
            for i in range(len(pts) - 1):
                a += pts[i][0] * pts[i + 1][1] - pts[i + 1][0] * pts[i][1]
            if abs(a) / 2.0 < minarea:
                continue
        else:
            L = sum(math.hypot(pts[i + 1][0] - pts[i][0], pts[i + 1][1] - pts[i][1])
                    for i in range(len(pts) - 1))
            if L < minlen:
                continue
        pts = rdp(pts, eps)
        if len(pts) < (3 if closed else 2):
            continue
        xs = [p[0] for p in pts]
        ys = [p[1] for p in pts]
        bbs += [int(min(xs)), int(min(ys)), int(math.ceil(max(xs))), int(math.ceil(max(ys)))]
        pls.append(enc2(pts))
    return bbs, pls


def chain(ways):
    """Сшивка дорожных вей в непрерывные линии по общим узлам.

    В отличие от берега, дороги в OSM направлены как попало, поэтому
    кусок присоединяется любым концом и при нужде разворачивается."""
    segs = [[(round(q['lat'], 7), round(q['lon'], 7)) for q in w['geometry']]
            for w in ways if len(w.get('geometry', [])) > 1]
    ends = {}
    for i, sg in enumerate(segs):
        ends.setdefault(sg[0], []).append(i)
        ends.setdefault(sg[-1], []).append(i)
    used = [False] * len(segs)
    out = []
    for i in range(len(segs)):
        if used[i]:
            continue
        used[i] = True
        ch = list(segs[i])
        for tail in (True, False):           # растём сначала вперёд, потом назад
            while True:
                key = ch[-1] if tail else ch[0]
                nxt = None
                for j in ends.get(key, ()):
                    if not used[j]:
                        nxt = j
                        break
                if nxt is None:
                    break
                used[nxt] = True
                sg = segs[nxt]
                if tail:
                    ch.extend(sg[1:] if sg[0] == key else sg[-2::-1])
                else:
                    ch[0:0] = sg[:-1] if sg[-1] == key else sg[:0:-1]
        out.append([{'lat': a, 'lon': b} for a, b in ch])
    return out


def stitch(ways):
    """Сшивка береговых линий OSM по совпадающим концам.

    Сначала находим настоящие начала цепочек (звено, в чей первый узел
    никто не упирается концом), иначе длинная линия рвётся в месте,
    с которого случайно начался обход."""
    segs = [[(round(q['lat'], 7), round(q['lon'], 7)) for q in w['geometry']]
            for w in ways if len(w.get('geometry', [])) > 1]
    by_start = {}
    ends = set()
    for i, seg in enumerate(segs):
        by_start.setdefault(seg[0], []).append(i)
        ends.add(seg[-1])
    used = [False] * len(segs)

    def walk(i):
        used[i] = True
        ch = list(segs[i])
        while True:
            nxt = None
            for j in by_start.get(ch[-1], []):
                if not used[j]:
                    nxt = j
                    break
            if nxt is None:
                break
            used[nxt] = True
            ch.extend(segs[nxt][1:])
            if ch[-1] == ch[0]:
                break
        return ch

    chains = []
    for i, seg in enumerate(segs):          # сначала истинные начала
        if not used[i] and seg[0] not in ends:
            chains.append(walk(i))
    for i in range(len(segs)):               # затем замкнутые кольца и остатки
        if not used[i]:
            chains.append(walk(i))
    chains.sort(key=len, reverse=True)
    return chains


# ═══════════════════════════════════════════════════════════════
OUT = {}
report = []

print('берег…', flush=True)
cw = load('coastline')
chains = stitch(cw)
print('  вей:', len(cw), 'цепочек:', len(chains), 'длиннейшая:', len(chains[0]) if chains else 0)
islands, main = [], None
for ch in chains:
    if len(ch) < 12:
        continue
    if ch[0] == ch[-1]:
        islands.append(ch)
    elif main is None:
        main = ch
mainland = [{'lat': a, 'lon': b} for a, b in main] if main else []
OUT['coastMain'] = pack([mainland], 0.25) if mainland else ([], [])
OUT['isles'] = pack([[{'lat': a, 'lon': b} for a, b in ch] for ch in islands],
                    0.4, closed=True, minarea=6.0)
report.append(('берег', len(OUT['coastMain'][1]), 'острова', len(OUT['isles'][1])))

# полигон океана: берег + обход по западной кромке карты
if mainland:
    pts = [P(p['lat'], p['lon']) for p in mainland]
    pts = rdp(pts, 0.25)
    xw, yn, ys = -500.0, -500.0, 3000.0
    ocean = pts + [(xw, pts[-1][1]), (xw, ys), (xw, yn), (xw, pts[0][1])]
    OUT['ocean'] = ([0, 0, 0, 0], [enc2(ocean)])
else:
    OUT['ocean'] = ([], [])

for name, prefix, eps, kw in [
    ('water',     'water',     0.8, dict(closed=True, minarea=25.0)),
    ('green',     'green',     1.2, dict(closed=True, minarea=90.0)),
    ('urban',     'urban',     1.0, dict(closed=True, minarea=30.0)),
    ('motorway',  'motorway',  0.35, dict(minlen=2.0)),
    ('primary',   'primary',   0.5, dict(minlen=2.5)),
    ('secondary', 'secondary', 0.8, dict(minlen=3.0)),
]:
    ways = load(prefix)
    if not ways:
        print(name, '— нет данных', flush=True)
        OUT[name] = ([], [])
        continue
    if name in ('motorway', 'primary', 'secondary'):
        geoms = chain(ways)                  # порог длины — уже к цепочке целиком
        print(' ', name, 'вей', len(ways), '→ цепочек', len(geoms), flush=True)
    else:
        geoms = [w['geometry'] for w in ways]
    OUT[name] = pack(geoms, eps, **kw)
    report.append((name, 'вей', len(ways), '→', len(OUT[name][1])))
    print(' ', name, len(ways), '→', len(OUT[name][1]), flush=True)

# щиты хайвеев из тегов OSM
shields = {}
for w in load('motorway'):
    ref = (w.get('tags') or {}).get('ref', '')
    ref = ref.split(';')[0].strip()
    if not ref or len(ref) > 7:
        continue
    g = w['geometry']
    mid = g[len(g) // 2]
    x, y = P(mid['lat'], mid['lon'])
    key = ref
    shields.setdefault(key, []).append((x, y))
SH = []
for ref, pts in shields.items():
    pts.sort(key=lambda t: t[1])
    step = max(1, len(pts) // 4)
    for i in range(0, len(pts), step):
        SH.append([ref, round(pts[i][0], 1), round(pts[i][1], 1)])
print('щитов:', len(SH))

js = ['/* Подложка: OpenStreetMap contributors, ODbL. Упрощено и перепроецировано. */',
      'const BASE={']
for k2, (bb, pl) in OUT.items():
    js.append('%s:{p:%s},' % (k2,          # bbox страница считает сама
                              json.dumps(pl, separators=(',', ':'), ensure_ascii=True)))
js.append('};')
js.append('const SHIELDS=%s;' % json.dumps(SH, separators=(',', ':'), ensure_ascii=False))
open('base_data.js', 'w', encoding='utf-8').write('\n'.join(js))
print('base_data.js', os.path.getsize('base_data.js') // 1024, 'КБ')
for r in report:
    print('  ', *r)

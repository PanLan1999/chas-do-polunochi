# -*- coding: utf-8 -*-
"""Кадры уличной сетки: где и под каким углом идут улицы.

Раньше у каждого района был один угол сетки, подобранный на глаз, и
процедурные улицы шли поперёк настоящих проспектов из OpenStreetMap:
в пределах ±6° от сетки лежало лишь 22 % их длины. Здесь угол берётся
из самих дорог: поле направлений primary и secondary сглаживается,
район делится на куски с единым направлением (кадры), и угол кадра
подбирается так, чтобы вдоль него шло как можно больше настоящих дорог.

    python frames.py index.html     # печатает, сколько дорог легло на сетку

Модуль импортирует patch23.py: compute(page) → (js, stats).
"""
import io, re, json, math, sys
import numpy as np
from PIL import Image, ImageDraw
from scipy import ndimage

SMOOTH = 5          # сглаживание поля направлений, клеток (≈1,4 км)
MINF = 70           # кадр не меньше 70 клеток ≈ 5,4 км²
TOL = 6.0           # «дорога легла на сетку» — расхождение не больше 6°
PEAK_SHARE = 0.14   # второе и третье направление — если на них ≥14 % дорог
# В холмах дороги идут по рельефу, и сетка там гнётся, как прежде
HILLY = {'belair', 'brentwood', 'malibu', 'nwla'}


def _dec(t):
    pts, i, x, y = [], 0, 0, 0
    while i < len(t):
        for c in range(2):
            sh, r = 0, 0
            while True:
                b = ord(t[i]) - 63
                i += 1
                r |= (b & 0x1f) << sh
                sh += 5
                if b < 0x20:
                    break
            d = ~(r >> 1) if (r & 1) else (r >> 1)
            if c == 0:
                x += d
            else:
                y += d
        pts.append((x / 10.0, y / 10.0))
    return pts


def _layer(s, name):
    a = s.index('\n' + name + ':{p:[') + len(name) + 5
    b = s.index(']}', a)
    while s[b + 2] not in ',\n':
        b = s.index(']}', b + 1)
    return [_dec(t) for t in json.loads(s[a:b + 1])]


def _grid(s):
    a = s.index('const CITYGRID={')
    m = re.match(r'const CITYGRID=\{cell:([\d.]+),nx:(\d+),ny:(\d+),rle:', s[a:a + 200])
    gc, nx, ny = float(m.group(1)), int(m.group(2)), int(m.group(3))
    q0 = a + m.end()
    rle = json.loads(s[q0:s.index('"};', q0) + 1])
    g = np.zeros(nx * ny, np.int32)
    i = p = 0

    def rd():
        nonlocal i
        sh = r = 0
        while True:
            b = ord(rle[i]) - 63
            i += 1
            r |= (b & 0x1f) << sh
            sh += 5
            if b < 0x20:
                return r
    while i < len(rle):
        v = rd()
        L = rd()
        if v:
            g[p:p + L] = v
        p += L
    return gc, nx, ny, g.reshape(ny, nx)


def _h1(i):
    M = 0xFFFFFFFF

    def imul(a, b):
        r = (a * b) & M
        return r - 0x100000000 if r >= 0x80000000 else r
    h = imul(int(i) ^ 0x9e3779b9, 2246822507) & M
    h = imul(h ^ (h >> 13), 3266489909) & M
    return ((h ^ (h >> 16)) & M) / 4294967296.0


def _adiff(a, b):
    d = (a - b) % 90.0
    return np.minimum(d, 90.0 - d)


def _rle(flat):
    chg = np.nonzero(np.diff(flat))[0] + 1
    starts = np.concatenate(([0], chg))
    lens = np.diff(np.concatenate((starts, [flat.size])))
    out = []
    for v, L in zip(flat[starts].tolist(), lens.tolist()):
        for d in (v, L):
            x = d
            while x >= 0x20:
                out.append(chr((0x20 | (x & 0x1f)) + 63))
                x >>= 5
            out.append(chr(x + 63))
    return ''.join(out)


def compute(s):
    GC, NX, NY, GRID = _grid(s)
    DORDER = json.loads(re.search(r'const DORDER=(\[.*?\]);', s, re.S).group(1))
    roads = _layer(s, 'primary') + _layer(s, 'secondary')

    # отрезки дорог внутри города: клетка, длина, угол по модулю 90°
    segs = []
    C4 = np.zeros((NY, NX))
    S4 = np.zeros((NY, NX))
    W = np.zeros((NY, NX))
    for pl in roads:
        for (x0, y0), (x1, y1) in zip(pl, pl[1:]):
            L = math.hypot(x1 - x0, y1 - y0)
            if L < 1e-6:
                continue
            th = math.atan2(y1 - y0, x1 - x0)
            n = max(1, int(L / 0.5))
            for q in range(n):
                t = (q + 0.5) / n
                cx = int((x0 + (x1 - x0) * t) / GC)
                cy = int((y0 + (y1 - y0) * t) / GC)
                if 0 <= cx < NX and 0 <= cy < NY:
                    w = L / n
                    C4[cy, cx] += w * math.cos(4 * th)
                    S4[cy, cx] += w * math.sin(4 * th)
                    W[cy, cx] += w
            cx = int(((x0 + x1) / 2) / GC)
            cy = int(((y0 + y1) / 2) / GC)
            if 0 <= cx < NX and 0 <= cy < NY and GRID[cy, cx]:
                segs.append((cx, cy, L, math.degrees(th) % 90))
    segs = np.array(segs)
    SX, SY = segs[:, 0].astype(int), segs[:, 1].astype(int)
    SL, SA = segs[:, 2], segs[:, 3]
    c = ndimage.gaussian_filter(C4, SMOOTH)
    s_ = ndimage.gaussian_filter(S4, SMOOTH)
    w = ndimage.gaussian_filter(W, SMOOTH)
    TH = (np.degrees(np.arctan2(s_, c)) / 4.0) % 90.0
    COH = np.hypot(c, s_) / (w + 1e-9)
    strong = (COH > 0.30) & (w > 0.04)

    FR = np.zeros((NY, NX), np.int32)
    frames = []                       # [district, угол°, доля дорог на сетке]
    stats = {}
    for n, did in enumerate(DORDER):
        m = GRID == n + 1
        if not m.any():
            continue
        sel = GRID[SY, SX] == n + 1
        h = np.zeros(90)
        np.add.at(h, SA[sel].astype(int) % 90, SL[sel])
        hs = np.array([h[[(i + d) % 90 for d in range(-3, 4)]].sum() for i in range(90)])
        tot = h.sum()
        pk = []
        hs2 = hs.copy()
        while len(pk) < 3 and tot > 0:
            i = int(np.argmax(hs2))
            if pk and hs2[i] < PEAK_SHARE * tot:
                break
            pk.append(i)
            for d in range(-12, 13):
                hs2[(i + d) % 90] = 0
        if not pk:
            pk = [0]
        lab = np.full((NY, NX), -1, np.int32)
        best = np.argmin(np.stack([_adiff(TH, p) for p in pk]), axis=0)
        lab[m] = np.where(strong[m], best[m], 0)
        for _ in range(3):                         # сглаживание модой 5×5
            votes = np.stack([ndimage.uniform_filter((lab == q).astype(float), 5)
                              for q in range(len(pk))])
            lab = np.where(m, np.argmax(votes, axis=0), -1)
        for _ in range(4):                         # мелкие куски — соседям
            changed = False
            for q in range(len(pk)):
                cc, k_ = ndimage.label(lab == q)
                if not k_:
                    continue
                sz = ndimage.sum(np.ones_like(cc), cc, range(1, k_ + 1))
                for ci, szz in enumerate(sz, 1):
                    if szz >= MINF:
                        continue
                    part = cc == ci
                    ring = ndimage.binary_dilation(part, iterations=2) & m & ~part
                    vals = lab[ring]
                    vals = vals[(vals != q) & (vals >= 0)]
                    if len(vals):
                        lab[part] = np.bincount(vals).argmax()
                        changed = True
            if not changed:
                break
        al = 0.0
        for q in range(len(pk)):
            cc, k_ = ndimage.label(lab == q)
            for ci in range(1, k_ + 1):
                part = cc == ci
                f = len(frames) + 1
                FR[part] = f
                ss = FR[SY, SX] == f
                if SL[ss].sum() > 5:
                    cand = np.arange(0, 90, 0.5)
                    sc = np.array([(SL[ss] * (_adiff(SA[ss], a) <= TOL)).sum() for a in cand])
                    ang = float(cand[int(np.argmax(sc))])
                    share = float(sc.max() / SL[ss].sum())
                    al += sc.max()
                else:
                    ang, share = float(pk[q]), 0.0
                frames.append([did, ang, share])
        stats[did] = al / max(1e-9, SL[sel].sum())

    # прежняя сетка — для сравнения в отчёте
    core = dict(re.findall(r"(\w+):([\d.]+)", re.search(r'const core=\{(.*?)\};', s, re.S).group(1))) \
        if 'const core={' in s else {}
    old = {}
    for n, did in enumerate(DORDER):
        a = float(core[did]) if did in core else 0.505 + (_h1(n * 7919 + 13) - 0.5) * 0.95
        old[did] = math.degrees(a) % 90
    fa_old = np.array([old[DORDER[v - 1]] for v in GRID[SY, SX]])
    fa_new = np.array([frames[f - 1][1] for f in FR[SY, SX]])
    stats['_old'] = float((SL * (_adiff(SA, fa_old) <= TOL)).sum() / SL.sum())
    stats['_new'] = float((SL * (_adiff(SA, fa_new) <= TOL)).sum() / SL.sum())

    # море и зелень OSM — флаги той же клетки: кадр + 128·море + 256·зелень
    def rast(polys):
        im = Image.new('1', (NX, NY), 0)
        d = ImageDraw.Draw(im)
        for pl in polys:
            if len(pl) >= 3:
                d.polygon([(x / GC, y / GC) for x, y in pl], fill=1)
        return np.array(im, dtype=bool)
    sea = rast(_layer(s, 'ocean')) & ~rast(_layer(s, 'isles'))
    green = rast(_layer(s, 'green'))
    # море помечено и за городом: по нему порт находит свою сторону воды
    val = FR + np.where(sea, 128, 0) + np.where((FR > 0) & green, 256, 0)
    rle = _rle(val.ravel().astype(np.int64))

    rows = []
    for f, (did, ang, share) in enumerate(frames, 1):
        curvy = did in HILLY or share < 0.35
        a = math.radians(ang)
        if curvy:     # те же формулы изгиба, что были у района целиком
            ax = 0.34 + _h1(f * 13 + 1) * 0.40
            ay = 0.28 + _h1(f * 13 + 4) * 0.34
        else:
            ax = ay = 0
        rows.append('["%s",%.4f,%.3f,%.4f,%.3f,%.3f,%.4f,%.3f]' % (
            did, a, ax, 6.2832 / (24 + _h1(f * 13 + 2) * 36), _h1(f * 13 + 3) * 6.2832,
            ay, 6.2832 / (28 + _h1(f * 13 + 5) * 40), _h1(f * 13 + 6) * 6.2832))
    js = ('/* Кадры уличной сетки (frames.py): угол по настоящим дорогам OSM.\n'
          '   В растре: номер кадра + 128, если клетка в море, + 256, если в зелени OSM. */\n'
          'const FRAMEGRID={rle:%s};\n'
          'const FRAMES=[%s];\n') % (json.dumps(rle, ensure_ascii=True), ',\n '.join(rows))
    stats['_frames'] = len(frames)
    stats['_sea'] = int((sea & (FR > 0)).sum())
    stats['_green'] = int((green & (FR > 0)).sum())
    return js, stats


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    src = io.open(sys.argv[1] if len(sys.argv) > 1 else 'index.html', encoding='utf-8-sig').read()
    js, st = compute(src)
    print('кадров: %d, JS: %d КБ' % (st['_frames'], len(js) // 1024))
    print('дорог вдоль сетки (±%g°): было %.0f %%, стало %.0f %%' % (TOL, 100 * st['_old'], 100 * st['_new']))
    for k, v in st.items():
        if not k.startswith('_'):
            print('  %-13s %3.0f %%' % (k, 100 * v))

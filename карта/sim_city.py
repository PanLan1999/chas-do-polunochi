# -*- coding: utf-8 -*-
"""Повтор JS-генератора города на Python — предпросмотр до публикации.
Хэш, уличная сетка, углы районов и расстановка домов повторяют city_gen.js."""
import io, re, json, math
import numpy as np
from PIL import Image, ImageDraw

M32 = 0xFFFFFFFF


def imul(a, b):
    r = (a * b) & M32
    return r - 0x100000000 if r >= 0x80000000 else r


def mk(bx, by):
    s = (imul(bx, 73856093) ^ imul(by, 19349663)) & M32

    def r(i):
        h = (s ^ imul(int(i), 83492791)) & M32
        h = imul(h ^ (h >> 15), 2246822507) & M32
        h = imul(h ^ (h >> 13), 3266489909) & M32
        return ((h ^ (h >> 16)) & M32) / 4294967296.0
    return r


def h1(i):
    h = imul(int(i) ^ 0x9e3779b9, 2246822507) & M32
    h = imul(h ^ (h >> 13), 3266489909) & M32
    return ((h ^ (h >> 16)) & M32) / 4294967296.0


def strhash(s):
    h = 2166136261
    for ch in s:
        h = imul(h ^ ord(ch), 16777619) & M32
    return h & M32


def rgen(seed):
    def r(i):
        h = (seed ^ imul(int(i), 83492791)) & M32
        h = imul(h ^ (h >> 15), 2246822507) & M32
        h = imul(h ^ (h >> 13), 3266489909) & M32
        return ((h ^ (h >> 16)) & M32) / 4294967296.0
    return r


src = io.open('la2121.html', encoding='utf-8').read()

REC = {}
for m in re.finditer(r"^ ?([a-z]+):\s*(\[\[[^\n]*?\]\]),?\s*$",
                     src[src.index('const REC={'):src.index('const RECDEF')], re.M):
    raw = re.sub(r'(?<=[,\[])\.', '0.', m.group(2).replace("'", '"'))
    REC[m.group(1)] = json.loads(raw)
RECDEF = [['dense', .40], ['open', .30], ['ind', .18], ['mid', .12]]
DORDER = json.loads(re.search(r'const DORDER=(\[.*?\]);', src, re.S).group(1))
URB = {a: (b, c) for a, b, c in
       re.findall(r"([a-z]+):\['(#[0-9a-f]{6})','(#[0-9a-f]{6})'\]",
                  src[src.index('const URB={'):src.index('/* Из чего состоит')])}
URBDEF = ('#443578', '#8a72cc')

CH = {}
for m in re.finditer(r"^ ([a-z]+):\s*\{(.*?)\},?\s*$",
                     src[src.index('const CH={'):src.index('const CHDEF')], re.M):
    body = re.sub(r'(\w+):', r'"\1":', m.group(2)).replace("'", '"')
    body = re.sub(r'(?<=[:,\[ ])\.(\d)', r'0.\1', body)
    CH[m.group(1)] = json.loads('{' + body + '}')
CHDEF = CH['dense']
ANG = 0.505; CA = math.cos(ANG); SA = math.sin(ANG)
ART = 12.0; BLX, BLY = 2.35, 1.12; SWL, SWA = .09, .24; AVX, AVY = 4, 8
LON0, LAT0, K, KX = -120.45, 34.90, 1000.0, .835

CORE = json.loads(re.sub(r'(\w+):', r'"\1":',
                  re.search(r'const core=\{(.*?)\};', src, re.S).group(1)
                  .replace('\n', ' ')).join(['{', '}']))
CURVY = set(re.findall(r"'([a-z]+)'",
            re.search(r'const curvy=new Set\(\[(.*?)\]\);', src, re.S).group(1)))
FRM = {}
for n, did in enumerate(DORDER):
    a_ = CORE[did] if did in CORE else 0.505 + (h1(n * 7919 + 13) - .5) * .95
    cv = did in CURVY
    FRM[did] = dict(ang=a_, ca=math.cos(a_), sa=math.sin(a_),
                    ax=(.34 + h1(n * 13 + 1) * .40) if cv else 0,
                    wx=6.2832 / (24 + h1(n * 13 + 2) * 36), px=h1(n * 13 + 3) * 6.2832,
                    ay=(.28 + h1(n * 13 + 4) * .34) if cv else 0,
                    wy=6.2832 / (28 + h1(n * 13 + 5) * 40), py=h1(n * 13 + 6) * 6.2832)
FRMDEF = dict(ang=ANG, ca=CA, sa=SA, ax=0, wx=1, px=0, ay=0, wy=1, py=0)


def fw(F, x, y):
    px = x + F['ax'] * math.sin(y * F['wx'] + F['px']) if F['ax'] else x
    py = y + F['ay'] * math.sin(x * F['wy'] + F['py']) if F['ay'] else y
    return (px * F['ca'] - py * F['sa'], px * F['sa'] + py * F['ca'])


def gcx(i):
    return i * BLX + (h1(i) - .5) * BLX * .30


def gcy(j):
    return j * BLY + (h1(j + 9871) - .5) * BLY * .30


print('рецептов:', len(REC), ' типов ткани:', len(CH), ' кадров:', len(FRM))

mh = re.search(r"const CITYGRID=\{cell:([\d.]+),nx:(\d+),ny:(\d+),rle:", src)
GC, GNX, GNY = float(mh.group(1)), int(mh.group(2)), int(mh.group(3))
rle, _ = json.JSONDecoder().raw_decode(src, mh.end())
GRID = np.zeros(GNX * GNY, np.uint8)
_i = _p = 0
while _i < len(rle):
    def rd():
        global _i
        sh = r = 0
        while True:
            b = ord(rle[_i]) - 63; _i += 1
            r |= (b & 0x1f) << sh; sh += 5
            if b < 0x20: return r
    v = rd(); L = rd()
    if v: GRID[_p:_p + L] = v
    _p += L
GRID = GRID.reshape(GNY, GNX)


def cellAt(wx, wy):
    cx, cy = int(wx / GC), int(wy / GC)
    if cx < 0 or cy < 0 or cx >= GNX or cy >= GNY: return 0
    return int(GRID[cy, cx])


# ── магистрали OSM ───────────────────────────────────────────────
def decode_poly(t):
    out = []; i = 0; x = 0; y = 0
    while i < len(t):
        for c in range(2):
            sh = r = 0
            while True:
                b = ord(t[i]) - 63; i += 1
                r |= (b & 0x1f) << sh; sh += 5
                if b < 0x20: break
            d = ~(r >> 1) if (r & 1) else (r >> 1)
            if c == 0: x += d
            else: y += d
        out.append((x / 10.0, y / 10.0))
    return out


RC = 4.0
RIDX = {}
PL = {}                      # ломаные дорог целиком — для проверки маршрутов
for nm, w in (('motorway', .50), ('primary', .30), ('secondary', .19)):
    m = re.search(nm + r':\{p:', src)
    if not m: continue
    arr, _ = json.JSONDecoder().raw_decode(src, m.end())
    PL[nm] = []
    for enc in arr:
        pts = decode_poly(enc)
        PL[nm].append(pts)
        for i in range(len(pts) - 1):
            x0, y0 = pts[i]; x1, y1 = pts[i + 1]
            rec = (x0, y0, x1, y1, w)
            p = w + .4
            cx0 = int(math.floor((min(x0, x1) - p) / RC)); cx1 = int(math.floor((max(x0, x1) + p) / RC))
            cy0 = int(math.floor((min(y0, y1) - p) / RC)); cy1 = int(math.floor((max(y0, y1) + p) / RC))
            if (cx1 - cx0 + 1) * (cy1 - cy0 + 1) > 40: continue
            for cx in range(cx0, cx1 + 1):
                for cy in range(cy0, cy1 + 1):
                    RIDX.setdefault(cx * 100000 + cy, []).append(rec)
print('отрезков дорог в индексе:', sum(len(v) for v in RIDX.values()))


def roadsAt(x, y):
    return RIDX.get(int(math.floor(x / RC)) * 100000 + int(math.floor(y / RC)))


def onRoad(lst, x, y):
    if not lst: return False
    for s in lst:
        dx = s[2] - s[0]; dy = s[3] - s[1]; L = dx * dx + dy * dy
        t = ((x - s[0]) * dx + (y - s[1]) * dy) / L if L else 0
        t = 0 if t < 0 else 1 if t > 1 else t
        px = s[0] + dx * t - x; py = s[1] + dy * t - y
        if px * px + py * py < s[4] * s[4]: return True
    return False


def Pw(lat, lon):
    return ((lon - LON0) * KX * K, (LAT0 - lat) * K)


def pick(rec, h):
    a = 0.0
    for c, w in rec:
        a += w
        if h < a: return c
    return rec[0][0]


def quadpts(cx, cy, w, h, a=0.0):
    if not a:
        return [(cx - w / 2, cy - h / 2), (cx + w / 2, cy - h / 2),
                (cx + w / 2, cy + h / 2), (cx - w / 2, cy + h / 2)]
    c, s = math.cos(a), math.sin(a)
    ax, ay = c * w / 2, s * w / 2
    bx, by = -s * h / 2, c * h / 2
    return [(cx - ax - bx, cy - ay - by), (cx + ax - bx, cy + ay - by),
            (cx + ax + bx, cy + ay + by), (cx - ax + bx, cy - ay + by)]


# ── нарезка квартала ─────────────────────────────────────────────
def lots(ln, lo, hi, gap, H, s):
    out = []; p = 0.0; i = 0
    while p < ln - 1e-6 and i < 90:
        w = lo + H(s + i) * (hi - lo)
        if ln - p - w < lo * .8: w = ln - p
        if w - gap > .025: out.append((p + w / 2, w - gap))
        p += w; i += 1
    return out


LMIN = DMIN = 0.0


def row(x, y, w, h, horiz, c, H, s, em):
    ln = w if horiz else h
    dep = h if horiz else w
    if ln < c['lot'][0] * .6 or dep < .03: return
    for i, (o, l) in enumerate(lots(ln, max(c['lot'][0], LMIN),
                                    max(c['lot'][1], LMIN * 1.7), c['gap'], H, s)):
        i2 = i * 2
        if H(s + 511 + i2) < c['skip']: continue
        d = dep * (.70 + H(s + 733 + i2) * .30)
        if d < DMIN: d = min(dep, DMIN)
        tall = H(s + 907 + i2) < c['roof']
        jag = (H(s + 1097 + i2) - .5) * c['jag'] if c.get('jag') else 0
        if horiz: em(x + o, y + d / 2, l, d, tall, jag)
        else:     em(x + d / 2, y + o, d, l, tall, jag)


def fillBlk(x, y, w, h, c, H, s, em, d=None):
    dd = max(d or c['dep'], DMIN)
    n = max(1, round(h / (dd * 1.75)))
    rh = h / n
    for j in range(n):
        row(x, y + j * rh, w, rh * .84, 1, c, H, s + 101 * j + 13, em)


def perim(x, y, w, h, c, H, s, em):
    d = min(c['dep'] * (.8 + H(s + 3) * .45), min(w, h) * .5)
    if min(w, h) < d * 2.5 or H(s + 5) < .16:
        fillBlk(x, y, w, h, c, H, s, em, d); return
    row(x, y, w, d, 1, c, H, s + 17, em)
    row(x, y + h - d, w, d, 1, c, H, s + 37, em)
    row(x, y + d, d, h - 2 * d, 0, c, H, s + 57, em)
    row(x + w - d, y + d, d, h - 2 * d, 0, c, H, s + 77, em)


def slab(x, y, w, h, c, H, s, em):
    C = [x, y, w, h]
    lim = max(c['lot'][1], LMIN * 2) * 1.05
    for p in range(2):
        n = len(C)
        for q in range(0, n, 4):
            cx, cy, cw, ch = C[q], C[q + 1], C[q + 2], C[q + 3]
            if max(cw, ch) < lim or H(s + p * 29 + q * 7) < .22: continue
            f = .34 + H(s + p * 31 + q * 11) * .32
            if cw >= ch:
                C[q + 2] = cw * f; C += [cx + cw * f, cy, cw * (1 - f), ch]
            else:
                C[q + 3] = ch * f; C += [cx, cy + ch * f, cw, ch * (1 - f)]
    for q in range(0, len(C), 4):
        if H(s + 701 + q) < c['skip']: continue
        ins = c['gap'] * (.4 + H(s + 811 + q) * 1.4)
        bw = C[q + 2] - ins * 2; bh = C[q + 3] - ins * 2
        if bw < .1 or bh < .1: continue
        em(C[q] + C[q + 2] / 2, C[q + 1] + C[q + 3] / 2, bw, bh, H(s + 907 + q) < c['roof'], 0)


def shed(x, y, w, h, c, H, s, em):
    aw = w >= h
    ln = w if aw else h
    dep = h if aw else w
    n = max(1, round(dep / (max(c['dep'], DMIN) * 1.6)))
    t = dep / n
    for j in range(n):
        ll = c['lot'][0] + H(s + j * 29 + 1) * (c['lot'][1] - c['lot'][0])
        cnt = max(1, round(ln / ll))
        seg = ln / cnt
        for i in range(cnt):
            if H(s + j * 29 + i * 7 + 3) < c['skip']: continue
            bl = max(.1, seg - c['gap'])
            bd = t * (.58 + H(s + j * 29 + i * 7 + 5) * .26)
            tall = H(s + j * 29 + i * 7 + 9) < c['roof']
            if aw: em(x + seg * (i + .5), y + t * (j + .5), bl, bd, tall, 0)
            else:  em(x + t * (j + .5), y + seg * (i + .5), bd, bl, tall, 0)


def villa(x, y, w, h, c, H, s, em):
    step = max(c['lot'][1], LMIN * 1.4) + c['gap']
    nx = max(1, round(w / step)); ny = max(1, round(h / step))
    cw = w / nx; chh = h / ny
    for j in range(ny):
        for i in range(nx):
            q = s + j * 131 + i * 17
            if H(q) < c['skip']: continue
            bw = min(cw * .72, max(c['lot'][0], LMIN) + H(q + 1) * (c['lot'][1] - c['lot'][0]))
            bh = min(chh * .72, bw * (.62 + H(q + 2) * .66))
            em(x + cw * (i + .5) + (H(q + 3) - .5) * cw * .22,
               y + chh * (j + .5) + (H(q + 4) - .5) * chh * .22,
               bw, bh, H(q + 5) < c['roof'], 0)


def stripBlk(x, y, w, h, c, H, s, em):
    aw = w >= h
    across = h if aw else w
    n = max(1, round(across / (max(c['dep'], DMIN) * 1.7)))
    st = across / n
    for j in range(n):
        if H(s + j * 23) < c['skip']: continue
        bd = st * (.60 + H(s + j * 23 + 2) * .24)
        tall = H(s + j * 23 + 4) < c['roof']
        if aw: em(x + w / 2, y + st * (j + .5), w * .97, bd, tall, 0)
        else:  em(x + st * (j + .5), y + h / 2, bd, h * .97, tall, 0)


# ── здания из лора ───────────────────────────────────────────────
LMK = {'hq': (3.4, 2.8, 'tower', '#22d3ee'), 'plant': (5.2, 3.4, 'shed', '#22d3ee'),
       'lab': (2.6, 2.2, 'campus', '#22d3ee'), 'edu': (4.0, 3.2, 'campus', '#22d3ee'),
       'pmc': (3.4, 2.6, 'compound', '#ff7a7a'), 'police': (2.0, 1.7, 'compound', '#60a5fa'),
       'clinic': (1.7, 1.4, 'campus', '#ffb020'), 'venue': (.8, .6, 'single', '#f0abfc'),
       'landmark': (1.6, 1.3, 'single', '#ffb020'), 'port': (7.0, 3.0, 'quay', '#ffb020')}


def lmParts(t, W, Hh, r):
    P = []

    def add(k, x, y, w, h):
        if w > .04 and h > .04: P.append((k, x, y, w, h))
    if t == 'tower':
        add('p', 0, 0, W, Hh)
        tw = W * (.34 + r(1) * .16); th = Hh * (.36 + r(2) * .18)
        ox = (r(3) - .5) * W * .22; oy = (r(4) - .5) * Hh * .2
        add('b', ox, oy, tw, th); add('r', ox, oy, tw * .5, th * .5)
        add('b', -W * .30, Hh * (.22 + r(5) * .1), W * .30, Hh * .28)
        add('b', W * (.26 + r(6) * .08), -Hh * .24, W * .26, Hh * .36)
        if r(7) > .45: add('b', -W * .28, -Hh * .28, W * .22, Hh * .22)
    elif t == 'campus':
        add('p', 0, 0, W, Hh)
        nx = 2 + int(r(1) * 2)
        for j in range(2):
            for i in range(nx):
                q = 10 + j * 7 + i * 3
                if r(q) < .18: continue
                cw = W / nx; ch = Hh / 2
                add('b', -W / 2 + cw * (i + .5), -Hh / 2 + ch * (j + .5),
                    cw * (.62 + r(q + 1) * .2), ch * (.55 + r(q + 2) * .22))
                if r(q + 3) > .7:
                    add('r', -W / 2 + cw * (i + .5), -Hh / 2 + ch * (j + .5), cw * .28, ch * .26)
    elif t == 'compound':
        add('p', 0, 0, W, Hh)
        add('b', -W * .22, -Hh * .20, W * .42, Hh * .40)
        add('b', W * .24, -Hh * .24, W * .34, Hh * .28)
        add('b', W * .10, Hh * .28, W * .56, Hh * .22)
        if r(2) > .4: add('b', -W * .32, Hh * .30, W * .22, Hh * .20)
    elif t == 'shed':
        add('p', 0, 0, W, Hh)
        n = 3 + int(r(1) * 2)
        for j in range(n):
            if r(20 + j) < .12: continue
            t2 = Hh / n
            add('b', (r(30 + j) - .5) * W * .10, -Hh / 2 + t2 * (j + .5),
                W * (.72 + r(40 + j) * .2), t2 * .62)
    elif t == 'quay':
        add('p', 0, 0, W, Hh)
        for j in range(3):
            add('b', (r(50 + j) - .5) * W * .1, -Hh / 2 + Hh / 3 * (j + .5),
                W * (.8 + r(60 + j) * .16), Hh / 3 * .34)
        add('b', -W * .36, 0, W * .16, Hh * .5)
    else:
        add('b', 0, 0, W, Hh)
        if r(1) > .5: add('b', W * .62, Hh * .16, W * .4, Hh * .6)
        if r(2) > .82: add('r', 0, 0, W * .5, Hh * .5)
    return P


LMS = []
for m in re.finditer(r"\{id:'([^']+)',n:'(?:[^'\\]|\\.)*',k:'(\w+)',at:\[(-?[\d.]+),(-?[\d.]+)\]", src):
    kind = m.group(2)
    if kind not in LMK: continue
    spec = LMK[kind]
    wx, wy = Pw(float(m.group(3)), float(m.group(4)))
    r = rgen(strhash(m.group(1)))
    W = spec[0] * (.85 + r(90) * .3); Hh = spec[1] * (.85 + r(91) * .3)
    v = cellAt(wx, wy)
    base = FRM.get(DORDER[v - 1], FRMDEF)['ang'] if v else ANG
    LMS.append(dict(X=wx, Y=wy, ang=base + (r(92) - .5) * .10, c=spec[3],
                    parts=lmParts(spec[2], W, Hh, r), r=max(W, Hh) * .62))
print('зданий из лора:', len(LMS))


def lmNear(x, y, pad=0.0):
    for L in LMS:
        dx = x - L['X']; dy = y - L['Y']; r = L['r'] + pad
        if dx * dx + dy * dy < r * r: return True
    return False


OSm = re.search(r"const OCEANSTATION=\{at:\[(-?[\d.]+),(-?[\d.]+)\],r:([\d.]+)\}", src)
OSW = Pw(float(OSm.group(1)), float(OSm.group(2)))
OSR = float(OSm.group(3)) * 1.2

hexc = lambda s: tuple(int(s[i:i + 2], 16) for i in (1, 3, 5))
shade = lambda s, f: tuple(min(255, int(v * f)) for v in hexc(s))


def render(lat, lon, k, W_px, H_px, out):
    global LMIN, DMIN
    wx0, wy0 = Pw(lat, lon)
    tx = W_px / 2 - wx0 * k; ty = H_px / 2 - wy0 * k
    vx0, vy0 = -tx / k, -ty / k
    vx1, vy1 = (W_px - tx) / k, (H_px - ty) / k
    cor = [(x * CA + y * SA, -x * SA + y * CA) for x, y in
           [(vx0, vy0), (vx1, vy0), (vx0, vy1), (vx1, vy1)]]
    lx0 = min(c[0] for c in cor); lx1 = max(c[0] for c in cor)
    ly0 = min(c[1] for c in cor); ly1 = max(c[1] for c in cor)
    detail = ART * k >= 104
    budget = [58000 if detail else 36000]
    LMIN = 2.8 / k; DMIN = 2.4 / k
    mz = max(1, round(30 / (BLX * k)))

    im = Image.new('RGB', (W_px, H_px), (11, 8, 22))
    d = ImageDraw.Draw(im)
    scr = lambda p: (p[0] * k + tx, p[1] * k + ty)

    ground, walls, darks, lights, roofs = {}, {}, {}, {}, {}
    fields, mounds, parks = [], [], []
    seen = set()

    for SY in range(math.floor(ly0 / ART), math.ceil(ly1 / ART) + 1):
        for SX in range(math.floor(lx0 / ART), math.ceil(lx1 / ART) + 1):
            if budget[0] <= 0: break
            X, Y = SX * ART, SY * ART
            ccx, ccy = X + ART / 2, Y + ART / 2
            wcx = ccx * CA - ccy * SA; wcy = ccx * SA + ccy * CA
            sv = cellAt(wcx, wcy)
            for q in range(4):
                if sv: break
                ax = ccx + (.3 if q & 1 else -.3) * ART
                ay = ccy + (.3 if q & 2 else -.3) * ART
                sv = cellAt(ax * CA - ay * SA, ax * SA + ay * CA)
            if not sv: continue
            did0 = DORDER[sv - 1]
            seen.add(did0)
            H = mk(SX, SY)
            chr_ = pick(REC.get(did0, RECDEF), H(0))
            c = CH.get(chr_, CHDEF)

            if chr_ == 'park':
                ground.setdefault(did0 + '|0', []).append(quadpts(wcx, wcy, ART, ART, ANG))
                pts = []
                for a in range(10):
                    th = a / 10 * 6.28319; q = ART * (.40 + H(70 + a) * .10)
                    fx = ccx + math.cos(th) * q * (1 + H(80 + a) * .2)
                    fy = ccy + math.sin(th) * q * (1 + H(90 + a) * .2)
                    pts.append((fx * CA - fy * SA, fx * SA + fy * CA))
                parks.append(pts); continue
            if chr_ == 'garbage':
                fields.append(quadpts(wcx, wcy, ART, ART, ANG))
                for i in range(2 + int(H(3) * 4)):
                    mx = X + H(10 + i * 3) * ART; my = Y + H(11 + i * 3) * ART
                    rr = ART * (.10 + H(12 + i * 3) * .16)
                    pts = []
                    for a in range(9):
                        th = a / 9 * 6.28319; q = rr * (.5 + H(60 + i * 11 + a) * .8)
                        fx = mx + math.cos(th) * q; fy = my + math.sin(th) * q
                        pts.append((fx * CA - fy * SA, fx * SA + fy * CA))
                    mounds.append(pts)
                budget[0] -= 6
                if H(2) > .86:
                    px = X + ART * .18 + H(4) * ART * .5
                    py = Y + ART * .18 + H(5) * ART * .5
                    sw, sh = ART * .24, ART * .2
                    gx, gy = px + sw / 2, py + sh / 2
                    ground.setdefault(did0 + '|0', []).append(
                        quadpts(gx * CA - gy * SA, gx * SA + gy * CA, sw, sh, ANG))
                    if detail:
                        W = walls.setdefault(did0, [])

                        def emh(cx, cy, w, h, t, j):
                            W.append(quadpts(cx * CA - cy * SA, cx * SA + cy * CA, w, h, ANG + j))
                            budget[0] -= 1
                        fillBlk(px, py, sw, sh, CH['shanty'], H, 900, emh, CH['shanty']['dep'])
                continue

            F = FRM.get(did0, FRMDEF)
            ca, sa = F['ca'], F['sa']
            fx0 = fy0 = 1e9; fx1 = fy1 = -1e9
            for q in range(4):
                ax = X + (ART if q & 1 else 0); ay = Y + (ART if q & 2 else 0)
                px = ax * CA - ay * SA; py = ax * SA + ay * CA
                u = px * ca + py * sa; v2 = -px * sa + py * ca
                fx0 = min(fx0, u); fx1 = max(fx1, u)
                fy0 = min(fy0, v2); fy1 = max(fy1, v2)
            pad = max(F['ax'], F['ay'])
            i0 = math.floor((fx0 - pad) / BLX) - 1; i1 = math.ceil((fx1 + pad) / BLX) + 1
            j0 = math.floor((fy0 - pad) / BLY) - 1; j1 = math.ceil((fy1 + pad) / BLY) + 1
            i0 -= i0 % mz; j0 -= j0 % mz

            for j in range(j0, j1 + 1, mz):
                for i in range(i0, i1 + 1, mz):
                    if budget[0] <= 0: break
                    x0 = gcx(i); x1 = gcx(i + mz); y0 = gcy(j); y1 = gcy(j + mz)
                    fcx = (x0 + x1) / 2; fcy = (y0 + y1) / 2
                    bwx, bwy = fw(F, fcx, fcy)
                    if (math.floor((bwx * CA + bwy * SA) / ART) != SX or
                            math.floor((-bwx * SA + bwy * CA) / ART) != SY): continue
                    v = cellAt(bwx, bwy)
                    if not v: continue
                    if DORDER[v - 1] != did0: continue
                    if (bwx - OSW[0]) ** 2 + (bwy - OSW[1]) ** 2 < OSR * OSR: continue
                    did = did0
                    bw = x1 - x0 - SWL; bh = y1 - y0 - SWL
                    if bw < .06 or bh < .06: continue
                    ground.setdefault(did + '|' + str(int(c['gb'])), []).append(
                        [fw(F, x0 + SWL / 2, y0 + SWL / 2), fw(F, x1 - SWL / 2, y0 + SWL / 2),
                         fw(F, x1 - SWL / 2, y1 - SWL / 2), fw(F, x0 + SWL / 2, y1 - SWL / 2)])
                    budget[0] -= 1
                    if not detail: continue
                    if lmNear(bwx, bwy, 1.4): continue
                    rl = roadsAt(bwx, bwy)
                    W = walls.setdefault(did, []); D = darks.setdefault(did, [])
                    Li = lights.setdefault(did, []); R = roofs.setdefault(did, [])
                    s0 = j * 67 + i * 13

                    def em(cx, cy, w, h, tall, jag, W=W, D=D, Li=Li, R=R, H=H,
                           F=F, ang=F['ang'], rl=rl):
                        if budget[0] <= 0 or w < .03 or h < .03: return
                        ex, ey = fw(F, cx, cy)
                        if rl and onRoad(rl, ex, ey): return
                        tn = H(cx * 31 + cy * 17 + 7)
                        tgt = D if tn < .28 else (Li if tn > .88 else W)
                        tgt.append(quadpts(ex, ey, w, h, ang + jag))
                        budget[0] -= 1
                        if tall:
                            R.append(quadpts(ex, ey, w * .46, h * .46, ang + jag))
                            if H(cx * 53 + cy * 29) < .4:
                                R.append(quadpts(ex, ey, w * .22, h * .22, ang + jag))
                    bx = x0 + SWL / 2; by = y0 + SWL / 2
                    bch = H(s0 * 7 + 5)
                    if bch < .06: continue
                    if bch < .12 and c['mode'] not in ('villa', 'slab'):
                        ins = max(.03, min(bw, bh) * .09)
                        em(bx + bw / 2, by + bh / 2, bw - ins * 2, bh - ins * 2,
                           H(s0 + 9) < .34, 0)
                        continue
                    md = c['mode']
                    if md == 'slab':    slab(bx, by, bw, bh, c, H, s0, em)
                    elif md == 'shed':  shed(bx, by, bw, bh, c, H, s0, em)
                    elif md == 'villa': villa(bx, by, bw, bh, c, H, s0, em)
                    elif md == 'strip': stripBlk(bx, by, bw, bh, c, H, s0, em)
                    elif md == 'fill':  fillBlk(bx, by, bw, bh, c, H, s0, em, c['dep'])
                    else:               perim(bx, by, bw, bh, c, H, s0, em)

    strs, avns = [], []
    for did in seen:
        F = FRM.get(did)
        if not F: continue
        fx0 = fy0 = 1e9; fx1 = fy1 = -1e9
        for x, y in [(vx0, vy0), (vx1, vy0), (vx0, vy1), (vx1, vy1)]:
            u = x * F['ca'] + y * F['sa']; v2 = -x * F['sa'] + y * F['ca']
            fx0 = min(fx0, u); fx1 = max(fx1, u); fy0 = min(fy0, v2); fy1 = max(fy1, v2)
        pd = max(F['ax'], F['ay']) + BLX
        fx0 -= pd; fx1 += pd; fy0 -= pd; fy1 += pd
        sx = BLX * mz; sy = BLY * mz
        stX = sy * .5 if (F['ax'] or F['ay']) else sy
        stY = sx * .5 if (F['ax'] or F['ay']) else sx
        minL = max(1.6, sy * 1.2)

        def lineRun(tgt, fixed, vert, a0, a1, st, did=did, F=F, minL=minL):
            at = (lambda t: fw(F, fixed, t)) if vert else (lambda t: fw(F, t, fixed))

            def good(t):
                p = at(t); v = cellAt(p[0], p[1])
                return bool(v) and DORDER[v - 1] == did
            pts = []; ok = []; ts = []
            t = a0
            while t <= a1:
                p = at(t); pts.append(p); ts.append(t)
                v = cellAt(p[0], p[1])
                ok.append(1 if (v and DORDER[v - 1] == did) else 0)
                t += st
            n = len(ok)
            for i2 in range(1, n - 1):
                if ok[i2] or not ok[i2 - 1]: continue
                for g in range(1, 3):
                    if i2 + g < n and ok[i2 + g]:
                        for q in range(g): ok[i2 + q] = 1
                        break
            i2 = 0
            while i2 < n:
                if not ok[i2]:
                    i2 += 1; continue
                j2 = i2
                while j2 + 1 < n and ok[j2 + 1]: j2 += 1
                t0 = ts[i2]; t1 = ts[j2]
                if i2 > 0:
                    aa, bb = ts[i2], ts[i2 - 1]
                    for _ in range(3):
                        m = (aa + bb) / 2
                        if good(m): aa = m
                        else: bb = m
                    t0 = aa
                if j2 < n - 1:
                    aa, bb = ts[j2], ts[j2 + 1]
                    for _ in range(3):
                        m = (aa + bb) / 2
                        if good(m): aa = m
                        else: bb = m
                    t1 = aa
                if t1 - t0 >= minL:
                    tgt.append([at(t0)] + pts[i2:j2 + 1] + [at(t1)])
                i2 = j2 + 1
        i = math.floor(fx0 / BLX); i -= i % mz
        while gcx(i) <= fx1:
            lineRun(avns if i % (AVX * mz) == 0 else strs, gcx(i), True, fy0, fy1, stX)
            i += mz
        j = math.floor(fy0 / BLY); j -= j % mz
        while gcy(j) <= fy1:
            lineRun(avns if j % (AVY * mz) == 0 else strs, gcy(j), False, fx0, fx1, stY)
            j += mz

    for q in fields: d.polygon([scr(p) for p in q], fill=(20, 16, 7))
    for q in mounds: d.polygon([scr(p) for p in q], fill=(58, 49, 32))
    GB = [.36, .46, .58]
    for gk, lst in ground.items():
        did, gb = gk.split('|')
        col = shade(URB.get(did, URBDEF)[0], GB[int(gb)])
        for q in lst: d.polygon([scr(p) for p in q], fill=col)
    for q in parks: d.polygon([scr(p) for p in q], fill=(15, 26, 18))
    for q in strs:
        d.line([scr(p) for p in q], fill=(60, 46, 82), width=max(1, int(SWL * k)))
    for q in avns:
        d.line([scr(p) for p in q], fill=(104, 68, 142), width=max(1, int(SWA * k)))
    for did, lst in walls.items():
        col = hexc(URB.get(did, URBDEF)[0])
        for q in lst: d.polygon([scr(p) for p in q], fill=col)
    for did, lst in darks.items():
        col = shade(URB.get(did, URBDEF)[0], .74)
        for q in lst: d.polygon([scr(p) for p in q], fill=col)
    for did, lst in lights.items():
        col = shade(URB.get(did, URBDEF)[0], 1.32)
        for q2 in lst: d.polygon([scr(p) for p in q2], fill=col)
    for did, lst in roofs.items():
        base = hexc(URB.get(did, URBDEF)[0]); hi = hexc(URB.get(did, URBDEF)[1])
        col = tuple(int(base[i] * .6 + hi[i] * .4) for i in range(3))
        for q in lst: d.polygon([scr(p) for p in q], fill=col)
    if k >= 3.2:
        for L in LMS:
            if not (vx0 - 8 < L['X'] < vx1 + 8 and vy0 - 8 < L['Y'] < vy1 + 8): continue
            cr, sr = math.cos(L['ang']), math.sin(L['ang'])
            for kd, dx, dy, w, h in L['parts']:
                cx = L['X'] + dx * cr - dy * sr; cy = L['Y'] + dx * sr + dy * cr
                pts = [scr(p) for p in quadpts(cx, cy, w, h, L['ang'])]
                if kd == 'p': d.polygon(pts, fill=shade(L['c'], .26))
                elif kd == 'r': d.polygon(pts, fill=shade(L['c'], .85))
                else: d.polygon(pts, fill=shade(L['c'], .42), outline=hexc(L['c']))
    im.save(out)
    print(out, 'домов:',
          sum(len(v) for v in walls.values()) + sum(len(v) for v in darks.values()),
          'кварталов:', sum(len(v) for v in ground.values()))


if __name__ == '__main__':
    render(34.050, -118.245, 22.0, 900, 600, 'sim_downtown.png')
    render(34.020, -118.290, 12.0, 900, 600, 'sim_mid.png')
    render(33.700, -117.180, 14.0, 900, 600, 'sim_dump.png')
    render(33.080, -117.470, 10.0, 900, 600, 'sim_ocean.png')
    render(34.050, -118.245, 6.0, 900, 600, 'sim_la_wide.png')

# -*- coding: utf-8 -*-
"""Каркас городской ткани на Python и предпросмотр застройки.

Здесь — то, что нужно route_audit.py, чтобы построить тот же граф улиц,
что и линейка на карте: растр районов, кадры уличной сетки (frames.py),
номера улиц, изгиб кадра, индекс магистралей OSM. Хэши повторяют
city_gen.js бит в бит.

Сама застройка на Python больше не повторяется: тридцать генераторов
пришлось бы держать в двух копиях. Предпросмотр снимает настоящую
страницу в Chrome (Playwright, как браузерные тесты):

    python sim_city.py          # sim_*.png — пять видов
"""
import os, io, re, json, math, sys

M32 = 0xFFFFFFFF


def imul(a, b):
    r = (a * b) & M32
    return r - 0x100000000 if r >= 0x80000000 else r


def h1(i):
    h = imul(int(i) ^ 0x9e3779b9, 2246822507) & M32
    h = imul(h ^ (h >> 13), 3266489909) & M32
    return ((h ^ (h >> 16)) & M32) / 4294967296.0


# в каталоге сборки лежит la2121.html, в репозитории — только собранный index.html
PAGE = 'la2121.html' if os.path.exists('la2121.html') else 'index.html'
src = io.open(PAGE, encoding='utf-8-sig').read()

DORDER = json.loads(re.search(r'const DORDER=(\[.*?\]);', src, re.S).group(1))
ANG = 0.505
BLX, BLY, SWL, SWA, AVX, AVY = 2.35, 1.12, .09, .20, 4, 8
LON0, LAT0, K, KX = -120.45, 34.90, 1000.0, .835


def Pw(lat, lon):
    return ((lon - LON0) * KX * K, (LAT0 - lat) * K)


def gcx(i):
    return i * BLX + (h1(i) - .5) * BLX * .30


def gcy(j):
    return j * BLY + (h1(j + 9871) - .5) * BLY * .30


def _rle(text, n):
    import numpy as np
    out = np.zeros(n, np.int32)
    i = p = 0
    while i < len(text):
        vals = []
        for _ in range(2):
            sh = r = 0
            while True:
                b = ord(text[i]) - 63
                i += 1
                r |= (b & 0x1f) << sh
                sh += 5
                if b < 0x20:
                    break
            vals.append(r)
        v, L = vals
        if v:
            out[p:p + L] = v
        p += L
    return out


mh = re.search(r"const CITYGRID=\{cell:([\d.]+),nx:(\d+),ny:(\d+),rle:", src)
GC, GNX, GNY = float(mh.group(1)), int(mh.group(2)), int(mh.group(3))
rle, _ = json.JSONDecoder().raw_decode(src, mh.end())
GRID = _rle(rle, GNX * GNY).reshape(GNY, GNX)

# кадры уличной сетки: угол по настоящим дорогам (frames.py)
mf = re.search(r"const FRAMEGRID=\{rle:", src)
frle, _ = json.JSONDecoder().raw_decode(src, mf.end())
FGRID = _rle(frle, GNX * GNY).reshape(GNY, GNX)
FRAMES, _ = json.JSONDecoder().raw_decode(src, src.index('const FRAMES=') + len('const FRAMES='))
FRM = {}
for n, r in enumerate(FRAMES, 1):
    FRM['f%d' % n] = dict(n=n, did=r[0], ang=r[1], ca=math.cos(r[1]), sa=math.sin(r[1]),
                          ax=r[2], wx=r[3], px=r[4], ay=r[5], wy=r[6], py=r[7])


def fw(F, x, y):
    px = x + F['ax'] * math.sin(y * F['wx'] + F['px']) if F['ax'] else x
    py = y + F['ay'] * math.sin(x * F['wy'] + F['py']) if F['ay'] else y
    return (px * F['ca'] - py * F['sa'], px * F['sa'] + py * F['ca'])


def cellAt(wx, wy):
    cx, cy = int(math.floor(wx / GC)), int(math.floor(wy / GC))
    if cx < 0 or cy < 0 or cx >= GNX or cy >= GNY: return 0
    return int(GRID[cy, cx])


def frameAt(wx, wy):
    """Номер кадра в точке (0 — не город)."""
    cx, cy = int(math.floor(wx / GC)), int(math.floor(wy / GC))
    if cx < 0 or cy < 0 or cx >= GNX or cy >= GNY: return 0
    return int(FGRID[cy, cx]) & 127


print('кадров сетки:', len(FRM))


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
    m = re.search('\n' + nm + r':\{p:', src)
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


# ── предпросмотр: снимок настоящей страницы ──────────────────────
def render(views):
    """views: [(широта, долгота, масштаб, ширина, высота, файл)]."""
    sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), 'тесты'))
    import tharness as T
    from playwright.sync_api import sync_playwright
    srv = T.serve()
    try:
        with sync_playwright() as p:
            b = p.chromium.launch(channel='chrome', headless=True)
            for lat, lon, k, w, h, out in views:
                ctx, page, errs = T.open_map(b, vw=w, vh=h,
                                             url='http://127.0.0.1:%d/%s' % (T.PORT, PAGE))
                page.add_style_tag(content='#ov,#map,.ctl,.legend,#hint,.railtab,.tip{display:none!important}')
                page.evaluate("()=>{try{railDesk(false,false)}catch(e){}}")   # указатель свернуть
                page.wait_for_timeout(400)
                page.evaluate("""([la,lo,kk])=>{const a=P(la,lo),r=stage.getBoundingClientRect();
                    k=kk;tx=r.width/2-a[0]*k;ty=r.height/2-a[1]*k;dragging=false;apply();}""", [lat, lon, k])
                page.wait_for_timeout(500)
                bx = page.locator('#stage').bounding_box()
                page.screenshot(path=out, clip=bx)
                print(out, ' '.join(errs) or '')
                ctx.close()
            b.close()
    finally:
        srv.shutdown()


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    render([(34.050, -118.250, 22.0, 900, 600, 'sim_downtown.png'),
            (34.020, -118.290, 12.0, 900, 600, 'sim_mid.png'),
            (33.700, -117.180, 14.0, 900, 600, 'sim_dump.png'),
            (33.080, -117.470, 10.0, 900, 600, 'sim_ocean.png'),
            (34.050, -118.245, 6.0, 900, 600, 'sim_la_wide.png')])

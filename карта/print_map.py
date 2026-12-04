# -*- coding: utf-8 -*-
"""Печатная карта: районы, шоссе, вода, пустоши — и ничего лишнего.

Никакого растра: всё рисуется вектором прямо в PDF, поэтому лист можно
печатать хоть А4, хоть А0 — линии останутся резкими. Источник данных тот
же, что и у интерактивной карты: собранная страница.

Два листа: весь Большой Лос-Анджелес и отдельно плотное ядро, где на
общем плане названия не помещаются. Две версии: светлая для бумаги и
тёмная для экрана или плаката."""
import io, json, re, math, os
import pymupdf

SRC = 'index.html'                  # собранная страница; в каталоге сборки — site_index.html
if not os.path.exists(SRC) and os.path.exists('site_index.html'): SRC = 'site_index.html'
OUT = {'svetlaya': 'Час до Полуночи — карта (печать).pdf',
       'temnaya': 'Час до Полуночи — карта (тёмная).pdf',
       'bandy-temnaya': 'Час до Полуночи — карта банд (тёмная).pdf'}
MM = 72 / 25.4                      # миллиметр в пунктах PDF
KMU = 0.11132                       # мировая единица в километрах
LON0, LAT0, K, KX = -120.45, 34.90, 1000.0, 0.835
FN = {'reg': 'C:/Windows/Fonts/arialn.ttf', 'bold': 'C:/Windows/Fonts/arialnb.ttf',
      'ui': 'C:/Windows/Fonts/arial.ttf', 'uib': 'C:/Windows/Fonts/arialbd.ttf'}
FONT = {k: pymupdf.Font(fontfile=v) for k, v in FN.items()}


def P(lat, lon):
    return ((lon - LON0) * KX * K, (LAT0 - lat) * K)


# ── разбор данных собранной страницы ─────────────────────────────
src = io.open(SRC, encoding='utf-8-sig').read()


def decode(t):
    out = []; i = x = y = 0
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


def jobj(name):
    m = re.search(r'const ' + name + r'=', src)
    return json.JSONDecoder().raw_decode(src, m.end())[0]


LAY = {}
m = re.search(r'const BASE=\{', src)
pos = m.end() - 1
base = {}
i = pos + 1
while True:                                   # BASE разбираем по слоям: он огромный
    mm = re.compile(r'\s*(\w+):\{p:').match(src, i)
    if not mm: break
    arr, i = json.JSONDecoder().raw_decode(src, mm.end())
    base[mm.group(1)] = [decode(e) for e in arr]
    i = src.index('}', i) + 1
    if src[i] == ',': i += 1
LAY = base
SHAPES = {k: [decode(e) for e in v] for k, v in jobj('SHAPES').items()}
ANCHOR = jobj('ANCHOR')
DAREA = jobj('DAREA')
def jsarr(name):                              # массив строк в JS-кавычках
    m = re.search(r'const ' + name + r'=\[(.*?)\];', src, re.S)
    return re.findall(r"'([^']*)'", m.group(1))


def jsat(name):                               # {at:[lat,lon],r:N}
    m = re.search(r'const ' + name + r'=\{at:\[(-?[\d.]+),(-?[\d.]+)\],r:([\d.]+)\}', src)
    return {'at': (float(m.group(1)), float(m.group(2))), 'r': float(m.group(3))}


DHEX = jsarr('DHEX')
DNAME = jsarr('DNAME')
WASTE = [P(a, b) for a, b in json.JSONDecoder().raw_decode(
    src, re.search(r'const WASTELAND=', src).end())[0]]
NUKE = jsat('NUKE')
OST = jsat('OCEANSTATION')
DIST = [{'id': a, 'n': b, 'en': c, 'd': int(d)}
        for a, b, c, d in re.findall(r"\{id:'([a-z]+)',n:'([^']+)',en:'([^']*)',d:(\d),", src)]
print('районов %d · слоёв подложки %d · контуров %d' % (len(DIST), len(LAY), len(SHAPES)))

# ── банды и их территории ────────────────────────────────────────
def rgb(h):
    return tuple(int(h[i:i + 2], 16) / 255.0 for i in (1, 3, 5))


_g = src[src.index('const GANGS='):src.index('const NOMADS=')]
GANGS = []
_heads = list(re.finditer(r"\{id:'([a-z0-9_-]+)',n:'([^']*)'", _g))
for k, m in enumerate(_heads):                 # запись — от её id до следующего id:
    e = _g[m.start():_heads[k + 1].start() if k + 1 < len(_heads) else len(_g)]
    def fld(name, default=''):                 # поля могут стоять на разных строках
        mm = re.search(name + r":'([^']*)'", e)
        return mm.group(1) if mm else default
    def lst(name):
        mm = re.search(name + r':\[([^\]]*)\]', e)
        return [t.strip().strip("'") for t in mm.group(1).split(',') if t.strip()] if mm else []
    grp, col, terr, spots = fld('grp'), fld('col'), lst('terr'), lst('spots')
    if not grp or not col: continue
    if terr or spots:                          # банда без района и без точки на карте не видна
        GANGS.append({'id': m.group(1), 'n': m.group(2), 'alt': fld('alt'), 'grp': grp,
                      'col': rgb(col), 'terr': terr, 'spots': spots})
GGRP = dict(re.findall(r"(\w+):'([^']+)'",
                       re.search(r'const GGROUPS=\{(.*?)\};', src, re.S).group(1)))
GORD = ['lat', 'afr', 'asi', 'wht', 'net', 'wst']
DGANG = {}                                     # район → банды, порядок как на экране
for g in GANGS:
    for t in g['terr']:
        DGANG.setdefault(t, []).append(g)
_p = src[src.index('const POIS='):]
_p = _p[:_p.index('\nconst ', 10)]
POI = {a: {'n': b, 'k': c, 'at': (float(d), float(e))} for a, b, c, d, e in re.findall(
    r"\{id:'([a-z0-9_-]+)',n:'([^']*)',k:'(\w+)',at:\[(-?[\d.]+),(-?[\d.]+)\]", _p)}
SPOTS = [(g, POI[sid]) for g in GANGS for sid in g['spots'] if sid in POI]
print('банд на карте %d · с территорией %d · районов под ними %d · спорных %d · точек банд %d'
      % (len(GANGS), sum(1 for g in GANGS if g['terr']), len(DGANG),
         sum(1 for v in DGANG.values() if len(v) > 1), len(SPOTS)))

# ── палитры ──────────────────────────────────────────────────────
LIGHT = dict(
    paper=(0.976, 0.969, 0.949), sea=(0.851, 0.890, 0.910), isle=(0.94, 0.93, 0.90),
    green=(0.878, 0.906, 0.847), urban=(0.925, 0.910, 0.882), waste=(0.933, 0.902, 0.827),
    water=(0.780, 0.843, 0.882), coast=(0.353, 0.451, 0.510),
    mway=(0.780, 0.259, 0.196), prim=(0.686, 0.502, 0.239), sec=(0.741, 0.706, 0.639),
    ink=(0.106, 0.098, 0.118), dim=(0.400, 0.388, 0.424), line=(0.588, 0.565, 0.545),
    halo=(0.976, 0.969, 0.949), crater=(0.647, 0.216, 0.216),
    dfill=[(0, 0, 0), (0.408, 0.647, 0.706), (0.451, 0.494, 0.741), (0.596, 0.451, 0.702),
           (0.769, 0.416, 0.639), (0.788, 0.361, 0.435)], dop=0.30)
DARK = dict(
    paper=(0.043, 0.027, 0.082), sea=(0.016, 0.012, 0.055), isle=(0.078, 0.063, 0.141),
    green=(0.063, 0.110, 0.106), urban=(0.106, 0.086, 0.192), waste=(0.071, 0.051, 0.031),
    water=(0.039, 0.090, 0.188), coast=(0.588, 0.804, 0.922),
    mway=(1.0, 0.184, 0.627), prim=(0.573, 0.263, 0.788), sec=(0.294, 0.196, 0.447),
    ink=(0.925, 0.925, 0.965), dim=(0.639, 0.612, 0.706), line=(0.353, 0.310, 0.463),
    halo=(0.043, 0.027, 0.082), crater=(0.639, 0.902, 0.208),
    dfill=[(0, 0, 0), (0.133, 0.827, 0.933), (0.388, 0.400, 0.945), (0.659, 0.333, 0.969),
           (0.914, 0.208, 0.722), (1.0, 0.176, 0.435)], dop=0.34)


class Sheet:
    """Один лист: пересчёт мира в страницу и рисование."""

    def __init__(self, doc, w, h, box, pal, side=14 * MM, top=26 * MM, bottom=36 * MM):
        self.page = doc.new_page(width=w, height=h)
        self.pal = pal
        self.W, self.H = w, h
        for tag, path in FN.items():
            self.page.insert_font(fontname=tag, fontfile=path)
        x0, y0, x1, y1 = box
        self.side, self.top, self.bot = side, top, bottom
        rw, rh = w - 2 * side, h - top - bottom
        self.k = min(rw / (x1 - x0), rh / (y1 - y0))
        self.tx = side + (rw - (x1 - x0) * self.k) / 2 - x0 * self.k
        self.ty = top + (rh - (y1 - y0) * self.k) / 2 - y0 * self.k
        self.frame = pymupdf.Rect(side, top, w - side, h - bottom)
        self.box = box
        self.sh = self.page.new_shape()
        self.taken = []
        self.page.draw_rect(pymupdf.Rect(0, 0, w, h), color=None, fill=pal['paper'])

    def pt(self, p):
        return pymupdf.Point(p[0] * self.k + self.tx, p[1] * self.k + self.ty)

    def visible(self, pts, pad=40):
        x0, y0, x1, y1 = self.box
        for x, y in pts:
            if x0 - pad <= x <= x1 + pad and y0 - pad <= y <= y1 + pad: return True
        return False

    def polys(self, items, fill=None, color=None, width=0.4, op=1.0, close=True):
        n = 0
        for pts in items:
            if len(pts) < 2 or not self.visible(pts): continue
            self.sh.draw_polyline([self.pt(p) for p in pts]); n += 1
        if n:
            self.sh.finish(color=color, fill=fill, width=width, closePath=close,
                           fill_opacity=op, stroke_opacity=op, lineJoin=1)

    def lines(self, items, color, width, op=1.0):
        self.polys(items, fill=None, color=color, width=width, op=op, close=False)

    def text(self, p, s, size=7, font='reg', col=None, halo=True, center=True, up=False):
        if up: s = s.upper()
        col = col or self.pal['ink']
        w = FONT[font].text_length(s, size)
        x = p[0] - w / 2 if center else p[0]
        pos = pymupdf.Point(x, p[1])
        if halo:
            self.page.insert_text(pos, s, fontsize=size, fontname=font,
                                  render_mode=1, color=self.pal['halo'],
                                  border_width=max(0.7, size * 0.10))
        self.page.insert_text(pos, s, fontsize=size, fontname=font, color=col)
        return w

    def free(self, x, y, w, h):
        r = pymupdf.Rect(x - 2.5, y - 2.5, x + w + 2.5, y + h + 2.5)
        for q in self.taken:
            if r.intersects(q): return False
        return True

    def hold(self, x, y, w, h):
        self.taken.append(pymupdf.Rect(x - 2.5, y - 2.5, x + w + 2.5, y + h + 2.5))

    def done(self):
        self.sh.commit()
        f, p = self.frame, self.pal['paper']
        for r in (pymupdf.Rect(0, 0, self.W, f.y0), pymupdf.Rect(0, f.y1, self.W, self.H),
                  pymupdf.Rect(0, 0, f.x0, self.H), pymupdf.Rect(f.x1, 0, self.W, self.H)):
            self.page.draw_rect(r, color=None, fill=p)
        self.page.draw_rect(f, color=self.pal['line'], fill=None, width=0.8)
        self.sh = self.page.new_shape()        # дальше рисуем поверх полей

    def chips(self, cx, y, cols, cs):
        """Полоска цветных квадратов: кто претендует на район."""
        gap = cs * 0.34
        w = len(cols) * cs + (len(cols) - 1) * gap
        x = cx - w / 2
        for c in cols:
            self.sh.draw_rect(pymupdf.Rect(x, y, x + cs, y + cs))
            self.sh.finish(color=self.pal['paper'], fill=c, width=0.35,
                           fill_opacity=1, stroke_opacity=0.9)
            x += cs + gap
        return w

    def inside_pt(self, q):
        return (self.frame.x0 + 6 <= q.x <= self.frame.x1 - 6 and
                self.frame.y0 + 6 <= q.y <= self.frame.y1 - 6)

    def inside(self, p):
        q = self.pt(p)
        return self.frame.x0 + 4 <= q.x <= self.frame.x1 - 4 and                self.frame.y0 + 4 <= q.y <= self.frame.y1 - 4


def label_district(sh, d, size, cols=None):
    """Имя района у якоря, под ним — фишки банд. Не влезло — вернём False."""
    a = ANCHOR.get(d['id'])
    if not a or not sh.inside(a): return None
    p = sh.pt(a)
    name = d['n'].upper()
    w = FONT['bold'].text_length(name, size)
    h = size * 1.15
    cs = size * 0.66                           # сторона фишки
    cw = ch = 0
    if cols:
        cw = len(cols) * cs + (len(cols) - 1) * cs * 0.34
        ch = cs + size * 0.42
    bw = max(w, cw)
    for dx, dy in ((0, 0), (0, -size * 1.6), (0, size * 1.6), (0, -size * 3.0),
                   (bw * 0.6, 0), (-bw * 0.6, 0), (0, size * 3.0)):
        x, y = p.x - bw / 2 + dx, p.y + dy
        if x < sh.frame.x0 + 2 or x + bw > sh.frame.x1 - 2: continue
        if y - h < sh.frame.y0 + 2 or y + ch > sh.frame.y1 - 2: continue
        if not sh.free(x, y - h, bw, h + ch): continue
        sh.text((x + bw / 2, y), name, size=size, font='bold', up=False)
        if cols:
            sh.chips(x + bw / 2, y + size * 0.34, cols, cs)
        sh.hold(x, y - h, bw, h + ch)
        return True
    return False


def draw_sheet(doc, box, pal, title, sub, size_names, want_secondary, index_title,
               mode='danger'):
    ratio = (box[3] - box[1]) / (box[2] - box[0])
    if ratio > 1.05:
        w, h = 420 * MM, 594 * MM                      # A2 книжная
    else:
        w, h = 594 * MM, 420 * MM                      # A2 альбомная
    # легенде банд нужна вся нижняя полоса: столбец на группу, строка на банду
    GROWS = max(sum(1 for g in GANGS if g['grp'] == k) for k in GORD)
    GSTEP = 3.4 * MM                                   # шаг строки в легенде банд
    LEG_H = 6 * MM + GROWS * GSTEP                     # заголовок группы + строки
    bottom = (LEG_H + 18 * MM) if mode == 'gangs' else 36 * MM
    s = Sheet(doc, w, h, box, pal, bottom=bottom)

    s.polys(LAY.get('ocean', []), fill=pal['sea'], color=None)
    s.polys(LAY.get('isles', []), fill=pal['isle'], color=None)
    s.polys([WASTE], fill=pal['waste'], color=None, op=0.85)
    s.polys(LAY.get('urban', []), fill=pal['urban'], color=None, op=0.9)
    s.polys(LAY.get('green', []), fill=pal['green'], color=None, op=0.9)
    s.polys(LAY.get('water', []), fill=pal['water'], color=None)

    def dcol(d):
        """Цвет района: по угрозе или по первой банде — как на экране."""
        if mode != 'gangs':
            return pal['dfill'][d['d']], pal['dop'], 0.95
        gs = DGANG.get(d['id'])
        if gs: return gs[0]['col'], 0.26, 0.95
        return pal['line'], 0.08, 0.5          # ничей район

    for d in DIST:                                     # заливка районов
        sp = SHAPES.get(d['id'])
        if not sp: continue
        c, op, _ = dcol(d)
        s.polys(sp, fill=c, color=None, op=op)
    for d in DIST:                                     # контуры поверх заливок
        sp = SHAPES.get(d['id'])
        if not sp: continue
        c, _, sop = dcol(d)
        s.polys(sp, fill=None, color=c, width=0.9, op=sop)

    if want_secondary:
        s.lines(LAY.get('secondary', []), pal['sec'], 0.28, op=0.75)
    s.lines(LAY.get('primary', []), pal['prim'], 0.55, op=0.9)
    s.lines(LAY.get('motorway', []), pal['mway'], 1.5)
    s.lines(LAY.get('coastMain', []), pal['coast'], 0.7)

    c = P(*NUKE['at']); r = NUKE['r'] * s.k
    s.sh.draw_circle(s.pt(c), r)
    s.sh.finish(color=pal['crater'], width=0.8, dashes='[4 3] 0', fill=None, stroke_opacity=.9)
    c2 = P(*OST['at'])
    if s.visible([c2]):
        s.sh.draw_circle(s.pt(c2), max(2.5, OST['r'] * s.k))
        s.sh.finish(color=pal['coast'], width=0.8, fill=None)
    s.done()

    # ── подписи ──────────────────────────────────────────────────
    nc = s.pt(P(*NUKE['at']))
    s.text((nc.x, nc.y + 3), 'ВОРОНКА · 2088', size=6.5, font='bold', col=pal['crater'])
    s.hold(nc.x - 30, nc.y - 6, 60, 12)
    if s.visible([c2]):
        oc = s.pt(c2)
        s.text((oc.x, oc.y - max(4, OST['r'] * s.k) - 3), 'ОУШЕН-СТЕЙШЕН',
               size=6, font='bold', col=pal['coast'])

    numbered = []
    here = []                                          # чьи фишки попали на лист
    dots = []                                          # свои точки банд: клуб, порт, улица
    if mode == 'gangs':
        for g, q in SPOTS:
            wp = P(*q['at'])
            if not s.inside(wp): continue
            c = s.pt(wp)
            s.sh.draw_circle(c, 2.4)
            s.sh.finish(color=pal['paper'], fill=g['col'], width=0.6, fill_opacity=1)
            s.hold(c.x - 2.4, c.y - 2.4, 4.8, 4.8)     # подписи районов точку обойдут
            dots.append((g, q, c, s.taken[-1]))
            if g not in here: here.append(g)          # так в легенду попадает и банда без района
    order = sorted(DIST, key=lambda d: -(DAREA.get(d['id']) or 0))
    for d in order:
        gs = DGANG.get(d['id'], []) if mode == 'gangs' else []
        r = label_district(s, d, size_names, [g['col'] for g in gs] or None)
        if r is False:
            numbered.append(d)
        if r is not None:
            for g in gs:
                if g not in here: here.append(g)
    spiral = [(0, 0)]
    for rr in (9, 14, 20, 26):                         # ищем свободное место кругом
        for ang in range(0, 360, 45):
            spiral.append((rr * math.cos(math.radians(ang)),
                           rr * math.sin(math.radians(ang))))
    marks = []
    for i, d in enumerate(numbered, 1):
        a = ANCHOR.get(d['id'])
        if not a: continue
        p0 = s.pt(a)
        p = p0                                         # кружок не должен прожигать
        for dx, dy in spiral:                          # дырку в чужой подписи
            q = pymupdf.Point(p0.x + dx, p0.y + dy)
            if not s.inside_pt(q): continue
            if s.free(q.x - 4.2, q.y - 4.2, 8.4, 8.4):
                p = q
                break
        s.sh.draw_circle(p, 4.2)
        s.sh.finish(color=pal['ink'], fill=pal['paper'], width=0.5, fill_opacity=.92)
        s.hold(p.x - 4.2, p.y - 4.2, 8.4, 8.4)
        marks.append((i, p))
        gs = DGANG.get(d['id'], []) if mode == 'gangs' else []
        if gs:                                         # номеру фишки тоже нужны
            cs = size_names * 0.66
            cw = len(gs) * cs + (len(gs) - 1) * cs * 0.34
            cy0 = p.y + 5.0
            if s.free(p.x - cw / 2, cy0, cw, cs):      # но не поверх чужой подписи
                s.chips(p.x, cy0, [g['col'] for g in gs], cs)
                s.hold(p.x - cw / 2, cy0, cw, cs)
    s.sh.commit()                                      # фигуры ложатся раньше цифр,
    for i, p in marks:                                 # иначе заливка съест номер
        s.text((p.x, p.y + 2.1), str(i), size=6, font='uib')
    for g, q, c, own in dots:                          # имя точки — где есть место
        nm = q['n'].split(' · ')[0]
        sz = 5.8
        tw, th = FONT['reg'].text_length(nm, sz), sz * 1.1
        s.taken.remove(own)                            # свою точку подпись не считает помехой
        for x, y in ((c.x + 3.6, c.y + sz * 0.38), (c.x - 3.6 - tw, c.y + sz * 0.38),
                     (c.x - tw / 2, c.y + 3.4 + sz), (c.x - tw / 2, c.y - 3.8),
                     (c.x + 3.0, c.y + 3.0 + sz), (c.x - 3.0 - tw, c.y + 3.0 + sz),
                     (c.x + 3.0, c.y - 3.2), (c.x - 3.0 - tw, c.y - 3.2)):
            if x < s.frame.x0 + 2 or x + tw > s.frame.x1 - 2: continue
            if y - th < s.frame.y0 + 2 or y > s.frame.y1 - 2: continue
            if not s.free(x, y - th, tw, th): continue
            s.text((x, y), nm, size=sz, center=False)
            s.hold(x, y - th, tw, th)
            break
        else:
            print('  %s: точке «%s» не нашлось места для подписи' % (title, nm))
        s.taken.append(own)

    # ── шапка ────────────────────────────────────────────────────
    x0 = 16 * MM
    s.page.insert_text(pymupdf.Point(x0, 15 * MM), title, fontsize=19,
                       fontname='uib', color=pal['ink'])
    s.page.insert_text(pymupdf.Point(x0, 21 * MM), sub, fontsize=8.5,
                       fontname='reg', color=pal['dim'])

    # ── легенда ──────────────────────────────────────────────────
    ly = s.H - bottom + 4 * MM
    sh = s.page.new_shape()
    if mode == 'gangs':
        s.page.insert_text(pymupdf.Point(x0, ly), 'КТО ДЕРЖИТ РАЙОН', fontsize=7,
                           fontname='uib', color=pal['dim'])

        def legend_name(g):
            """Имя как на экране и русское рядом, если оно есть и не повторяет имя."""
            alt = (g['alt'] or '').split(' · ')[0].strip()
            return g['n'], (alt if alt and alt.lower() != g['n'].lower() else '')

        cx = x0
        for gk in [k for k in GORD if any(g['grp'] == k for g in here)]:
            gy = ly + 6 * MM
            s.page.insert_text(pymupdf.Point(cx, gy), GGRP.get(gk, gk).upper(),
                               fontsize=6.2, fontname='uib', color=pal['dim'])
            colw = FONT['uib'].text_length(GGRP.get(gk, gk).upper(), 6.2)
            for g in [g for g in here if g['grp'] == gk]:
                gy += GSTEP
                if g['terr']:                          # квадрат — держит район
                    sh.draw_rect(pymupdf.Rect(cx, gy - 2.1 * MM, cx + 3 * MM, gy + 0.4 * MM))
                else:                                  # кружок — только своя точка
                    sh.draw_circle(pymupdf.Point(cx + 1.5 * MM, gy - 0.85 * MM), 1.25 * MM)
                sh.finish(color=pal['paper'], fill=g['col'], width=0.35)
                nm, alt = legend_name(g)
                tx = cx + 4.2 * MM
                s.page.insert_text(pymupdf.Point(tx, gy), nm,
                                   fontsize=6.6, fontname='reg', color=pal['ink'])
                tw = FONT['reg'].text_length(nm, 6.6)
                if alt:
                    s.page.insert_text(pymupdf.Point(tx + tw + 1.2 * MM, gy), alt,
                                       fontsize=6.0, fontname='reg', color=pal['dim'])
                    tw += 1.2 * MM + FONT['reg'].text_length(alt, 6.0)
                colw = max(colw, 4.2 * MM + tw)
            cx += colw + 7 * MM                        # столбец шириной в своё самое длинное имя
        kx, ky, step = cx + 4 * MM, ly + 6 * MM, 6 * MM
        if kx + 118 * MM > s.W - 66 * MM:              # справа ещё линейка масштаба и север
            print('  ! легенда банд не влезает в ширину листа: %d мм' % (kx / MM))
    else:
        s.page.insert_text(pymupdf.Point(x0, ly), 'УРОВЕНЬ УГРОЗЫ', fontsize=7,
                           fontname='uib', color=pal['dim'])
        for i in range(1, 6):
            bx = x0 + (i - 1) * 30 * MM
            sh.draw_rect(pymupdf.Rect(bx, ly + 2, bx + 7 * MM, ly + 2 + 3 * MM))
            sh.finish(color=pal['dfill'][i], fill=pal['dfill'][i], width=0.5,
                      fill_opacity=pal['dop'] * 2)
            s.page.insert_text(pymupdf.Point(bx + 8 * MM, ly + 4.6 * MM * 0.72 + 2),
                               '%d · %s' % (i, DNAME[i]), fontsize=6.6, fontname='reg',
                               color=pal['ink'])
        kx, ky, step = x0, ly + 9 * MM, 0

    keys = [('шоссе и трассы', pal['mway'], 1.5), ('проспекты', pal['prim'], 0.8),
            ('береговая линия', pal['coast'], 0.8)]
    if want_secondary: keys.append(('улицы', pal['sec'], 0.45))
    for i, (nm, col, wd) in enumerate(keys):
        bx = kx + i * 30 * MM
        sh.draw_line(pymupdf.Point(bx, ky), pymupdf.Point(bx + 6 * MM, ky))
        sh.finish(color=col, width=wd)
        s.page.insert_text(pymupdf.Point(bx + 7 * MM, ky + 2), nm, fontsize=6.6,
                           fontname='reg', color=pal['ink'])
    for i, (nm, col) in enumerate((('пустоши', pal['waste']), ('застройка', pal['urban']),
                                   ('зелень и парки', pal['green']), ('вода', pal['water']))):
        bx = kx + (0 if step else len(keys)) * 30 * MM + i * 30 * MM
        by = ky + step
        sh.draw_rect(pymupdf.Rect(bx, by - 2.2 * MM, bx + 6 * MM, by + 0.8 * MM))
        sh.finish(color=pal['line'], fill=col, width=0.3)
        s.page.insert_text(pymupdf.Point(bx + 7 * MM, by + 2), nm, fontsize=6.6,
                           fontname='reg', color=pal['ink'])
    if mode == 'gangs':
        s.page.insert_text(pymupdf.Point(kx, ky + 2 * step + 1 * MM),
                           'Квадратики у названия района — все банды, которые на него '
                           'претендуют. Заливка — по первой из них. Точка в цвете банды — '
                           'её собственное место: клуб, порт, улица.',
                           fontsize=6.2, fontname='reg', color=pal['dim'])

    # масштабная линейка
    km_pt = s.k / KMU                                   # пунктов в километре
    nice = 10
    for cand in (5, 10, 20, 25, 50, 100):
        if cand * km_pt <= 46 * MM: nice = cand
    sx, sy = s.W - 16 * MM - nice * km_pt, ly
    sh.draw_line(pymupdf.Point(sx, sy), pymupdf.Point(sx + nice * km_pt, sy))
    sh.draw_line(pymupdf.Point(sx, sy - 1.4 * MM), pymupdf.Point(sx, sy + 1.4 * MM))
    sh.draw_line(pymupdf.Point(sx + nice * km_pt, sy - 1.4 * MM),
                 pymupdf.Point(sx + nice * km_pt, sy + 1.4 * MM))
    sh.finish(color=pal['ink'], width=0.8)
    s.page.insert_text(pymupdf.Point(sx + nice * km_pt / 2 - 10, sy + 4.4 * MM),
                       '%d км' % nice, fontsize=7, fontname='uib', color=pal['ink'])
    # север
    nx, ny = s.W - 16 * MM - 4 * MM, ly + 8 * MM
    sh.draw_polyline([pymupdf.Point(nx, ny + 6 * MM), pymupdf.Point(nx, ny),
                      pymupdf.Point(nx - 1.6 * MM, ny + 2 * MM)])
    sh.draw_polyline([pymupdf.Point(nx, ny), pymupdf.Point(nx + 1.6 * MM, ny + 2 * MM)])
    sh.finish(color=pal['ink'], width=0.9, closePath=False)
    s.page.insert_text(pymupdf.Point(nx - 1.6, ny - 1.5 * MM), 'С', fontsize=7,
                       fontname='uib', color=pal['ink'])
    sh.commit()

    # индекс ненадписанных районов
    iy = s.H - 9.5 * MM if mode == 'gangs' else ly + 17 * MM
    cy = s.H - 5 * MM if mode == 'gangs' else ly + 22 * MM
    if numbered:
        def item(i, d):
            gs = DGANG.get(d['id'], []) if mode == 'gangs' else []
            return '%d %s%s' % (i, d['n'],
                                ' — ' + ', '.join(g['n'] for g in gs) if gs else '')
        line = index_title + ': ' + ' · '.join(item(i, d)
                                               for i, d in enumerate(numbered, 1))
        s.page.insert_text(pymupdf.Point(x0, iy), line, fontsize=6.6,
                           fontname='reg', color=pal['ink'])
    what = ('Границы районов и принадлежность бандам' if mode == 'gangs'
            else 'Границы районов и уровень угрозы 1–5')
    s.page.insert_text(pymupdf.Point(x0, cy),
                       'Подложка © участники OpenStreetMap, ODbL — упрощена и перепроецирована. '
                       + what + ' — материал карты, а не канон сеттинга. '
                       'Проекция равнопромежуточная цилиндрическая, 1 ед = 111 м.',
                       fontsize=6, fontname='reg', color=pal['dim'])
    return len(numbered)


def bbox_of(ids, pad):
    x0 = y0 = 1e9; x1 = y1 = -1e9
    for i in ids:
        for pts in SHAPES.get(i, []):
            for x, y in pts:
                x0 = min(x0, x); x1 = max(x1, x); y0 = min(y0, y); y1 = max(y1, y)
    return (x0 - pad, y0 - pad, x1 + pad, y1 + pad)


ALL = bbox_of([d['id'] for d in DIST], 40)
CORE = ['downtown', 'wilshire', 'hollywood', 'griffith', 'beverly', 'belair', 'westwood',
        'century', 'brentwood', 'westla', 'santamonica', 'venice', 'marina', 'eastla',
        'sela', 'sfv', 'pasadena', 'nela', 'wilmington']
COREBOX = bbox_of(CORE, 12)

for tag, pal, mode in (('svetlaya', LIGHT, 'danger'), ('temnaya', DARK, 'danger'),
                       ('bandy-temnaya', DARK, 'gangs')):
    doc = pymupdf.open()
    gang = mode == 'gangs'
    n1 = draw_sheet(doc, ALL, pal, 'ЧАС ДО ПОЛУНОЧИ',
                    'Большой Лос-Анджелес, 2121 · ' +
                    ('районы под бандами' if gang else 'районы, шоссе и берег') +
                    ' · лист 1 из 2', 8.2, False, 'РАЙОНЫ ПОД НОМЕРАМИ', mode)
    n2 = draw_sheet(doc, COREBOX, pal, 'ЯДРО МЕГАПОЛИСА',
                    'От Малибу до Восточного ЛА · ' +
                    ('кто держит район' if gang else 'районы, шоссе и улицы') +
                    ' · лист 2 из 2', 9.0, True, 'РАЙОНЫ ПОД НОМЕРАМИ', mode)
    doc.set_metadata({'title': 'Час до Полуночи — ' +
                      ('банды Большого Лос-Анджелеса 2121' if gang
                       else 'Большой Лос-Анджелес 2121'),
                      'subject': 'Печатная карта сеттинга', 'creator': 'Hour Before Midnight map'})
    out = OUT[tag]
    doc.save(out, deflate=True, garbage=4)
    print('%s · %d КБ · номерами на листах: %d и %d'
          % (out, os.path.getsize(out) // 1024, n1, n2))

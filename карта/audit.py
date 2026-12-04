# -*- coding: utf-8 -*-
"""Статическая проверка собранной страницы: браузера в среде нет, поэтому
ищем то, что ломается наверняка — опечатки в id, повторные объявления,
незакрытые теги, ссылки на несуществующие классы и данные."""
import io, re, sys
from html.parser import HTMLParser

src = io.open(sys.argv[1] if len(sys.argv) > 1 else 'la2121.html', encoding='utf-8-sig').read()
bad = []
warn = []

# ── разделяем разметку и скрипт ──────────────────────────────────
mk_a = src.index('</style>') + 8
mk_b = src.index('<script>', mk_a)
# у сайта (index.html) после стилей закрывается head и открывается body —
# это не ошибка вложенности, а граница страницы
markup = re.sub(r'</head>\s*<body>', '', src[mk_a:mk_b], count=1)
css = src[:mk_a]
js = src[mk_b:]

# ── 1. id, к которым обращается скрипт, должны существовать ──────
ids = set(re.findall(r'\bid="([^"]+)"', markup))
ids |= set(re.findall(r'id=\\?"([\w-]+)\\?"', js))     # элементы, которые скрипт создаёт сам
for m in re.finditer(r"getElementById\('([^']+)'\)", js):
    if m.group(1) not in ids:
        bad.append('нет элемента с id=' + m.group(1))

# ── 2. классы из querySelector должны быть в разметке или в CSS ──
cls_markup = set()
for m in re.finditer(r'class="([^"]+)"', markup):
    cls_markup.update(m.group(1).split())
cls_js = set(re.findall(r"class=\\?[\"']([a-z][\w -]*)", js))
cls_js |= set(re.findall(r"className='([a-z][\w ]*)'", js))
cls_js |= set(re.findall(r"classList\.(?:add|toggle|remove)\('([\w-]+)'", js))
for _c in list(cls_js):
    cls_js.update(_c.split())
for m in re.finditer(r"querySelector(?:All)?\('([^']+)'\)", js):
    sel = m.group(1)
    for c in re.findall(r'\.([\w-]+)', sel):
        if c not in cls_markup and c not in cls_js:
            bad.append('селектор .%s ни в разметке, ни в шаблонах скрипта' % c)

# ── 3. повторные объявления верхнего уровня — гарантированный сбой ──
decl = {}
for m in re.finditer(r'^(?:const|let|var|function)\s+([A-Za-z_$][\w$]*)', js, re.M):
    decl[m.group(1)] = decl.get(m.group(1), 0) + 1
dups = [k for k, v in decl.items() if v > 1]
if dups:
    bad.append('объявлено дважды: ' + ', '.join(sorted(dups)))

# ── 4. вложенность тегов разметки ────────────────────────────────
VOID = {'br', 'img', 'input', 'link', 'meta', 'hr', 'source', 'path', 'rect', 'circle', 'use'}


class P(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.stack = []
        self.err = []

    def handle_starttag(self, tag, attrs):
        if tag not in VOID:
            self.stack.append((tag, self.getpos()[0]))

    def handle_startendtag(self, tag, attrs):
        pass

    def handle_endtag(self, tag):
        if tag in VOID:
            return
        if not self.stack:
            self.err.append('лишний </%s> в строке %d' % (tag, self.getpos()[0]))
            return
        if self.stack[-1][0] != tag:
            self.err.append('</%s> в строке %d, а открыт <%s> из строки %d'
                            % (tag, self.getpos()[0], self.stack[-1][0], self.stack[-1][1]))
            return
        self.stack.pop()


p = P(); p.feed(markup)
bad += p.err
if p.stack:
    bad.append('не закрыты: ' + ', '.join('<%s> строка %d' % t for t in p.stack))

# ── 5. data-атрибуты, которые читает скрипт ──────────────────────
ds = set(re.findall(r'dataset\.(\w+)', js))
attrs = set()
for m in re.finditer(r'data-([\w-]+)=', src):
    a = m.group(1)
    attrs.add(re.sub(r'-(\w)', lambda x: x.group(1).upper(), a))
for d in ds:
    if d not in attrs:
        bad.append('читается dataset.%s, но такого data-атрибута нигде нет' % d)

# ── 6. картинки и иконки на месте ───────────────────────────────
for what, pat in (('иконка вкладки', r'<link rel="icon" href="data:image/png;base64,'),
                  ('иконка для домашнего экрана', r'<link rel="apple-touch-icon" href="data:image/png;base64,'),
                  ('обложка на заставке', r'class="intro-cover"[^>]*src="data:image/jpeg;base64,')):
    if not re.search(pat, src, re.S):
        bad.append('нет: ' + what)

# ── 7. мобильная вёрстка ────────────────────────────────────────
for what, pat in (('медиазапрос под телефоны', r'@media \(max-width:900px\)'),
                  ('безопасные зоны выреза', r'env\(safe-area-inset'),
                  ('крупный шрифт поиска против зума iOS', r'\.search input\{font-size:16px\}'),
                  ('лицензия OSM видна на телефоне', r'\.legend \.attr\{margin:0;padding:0;border:0')):
    if not re.search(pat, src):
        bad.append('нет: ' + what)
if re.search(r'@media \(max-width:900px\)\{[^}]*\.legend\{display:none\}', src, re.S):
    bad.append('на телефоне спрятана лицензия OSM')

# ── 8. связность данных ─────────────────────────────────────────
def arr(name):
    i = src.index('const %s=[' % name)
    return src[i:src.index('\n];', i)]

D = set(re.findall(r"\{id:'([^']+)'", arr('DISTRICTS')))
G = set(re.findall(r"\{id:'([^']+)'", arr('GANGS')))
Q = set(re.findall(r"\{id:'([^']+)'", arr('POIS')))
C = set(re.findall(r"\{id:'([^']+)'", arr('CORPS'))) | set(re.findall(r"\{id:'([^']+)'", arr('POLICE')))
for m in re.finditer(r"terr:\[([^\]]*)\]", src):
    for t in re.findall(r"'([^']+)'", m.group(1)):
        if t not in D: bad.append('банда держит несуществующий район ' + t)
for m in re.finditer(r"spots:\[([^\]]*)\]", src):
    for t in re.findall(r"'([^']+)'", m.group(1)):
        if t not in Q: bad.append('банда владеет несуществующим местом ' + t)
for m in re.finditer(r"dist:'([^']+)'", arr('CORPS') + arr('POLICE') + arr('POIS')):
    if m.group(1) not in D: bad.append('объект приписан к несуществующему району ' + m.group(1))

# ── 9. дубли id внутри одного списка ────────────────────────────
for nm, s in (('районов', D), ('банд', G), ('мест', Q), ('корпораций', C)):
    pass
for nm in ('DISTRICTS', 'GANGS', 'POIS', 'CORPS'):
    got = re.findall(r"\{id:'([^']+)'", arr(nm))
    if len(got) != len(set(got)):
        seen, d = set(), set()
        for g in got:
            (d if g in seen else seen).add(g)
        bad.append('повторяющиеся id в %s: %s' % (nm, ', '.join(sorted(d))))

# ── 10. каждый район должен быть нарисован ──────────────────────
shapes = set(re.findall(r'"([a-z]+)":\[', src[src.index('const SHAPES={'):src.index('const ANCHOR')]))
anchors = set(re.findall(r'"([a-z]+)":\[', src[src.index('const ANCHOR'):src.index('const DAREA')]))
for d in sorted(D):
    if d not in anchors: warn.append('у района %s нет якоря подписи' % d)
for d in sorted(D):
    if d not in shapes: warn.append('у района %s нет контура на карте' % d)

# ── 11. цифры на заставке и в превью ссылки совпадают с данными ─
#      (в v19 превью обещало 36 банд и 40 мест, когда их было 45 и 44)
NOM = set(re.findall(r"\{id:'([^']+)'", arr('NOMADS')))
CORP = set(re.findall(r"\{id:'([^']+)'", arr('CORPS')))
WANT = ((r'(\d+)\s+район', len(D), 'районов'), (r'(\d+)\s+банд', len(G), 'банд'),
        (r'(\d+)\s+корпорац', len(CORP), 'корпораций'), (r'(\d+)\s+мест', len(Q), 'мест'),
        (r'(\d+)\s+плем', len(NOM), 'племён'))
texts = []
m = re.search(r'<meta property="og:description" content="([^"]*)"', src)
if m: texts.append(('превью ссылки', m.group(1)))
m = re.search(r'<p class="lede">(.*?)</p>', src, re.S)
if m: texts.append(('заставка', re.sub(r'<[^>]+>', '', m.group(1))))
for where, t in texts:
    for pat, n, what in WANT:
        for got in re.findall(pat, t):
            if int(got) != n:
                bad.append('%s: %s %s, а в данных %d' % (where, got, what, n))

# ── 12. значок места стоит в своей координате ────────────────────
#      кнопка с подписью, центрованная через translate(-50%), уводила
#      значок влево на полширины надписи — до 8 км на зуме 1,6
tr = re.findall(r'\n\.poi\{[^}]*transform:translate\(([^,)]*)', css)
if tr and tr[-1].strip().startswith('-50%'):
    bad.append('значок места центруется вместе с подписью и стоит не в своей точке')


# ── 13. точка объекта лежит в контуре своего района ──────────────
def decode_poly(t):
    out, i, x, y = [], 0, 0, 0
    while i < len(t):
        for c in range(2):
            sh = r = 0
            while True:
                b = ord(t[i]) - 63
                i += 1
                r |= (b & 0x1f) << sh
                sh += 5
                if b < 0x20:
                    break
            d = ~(r >> 1) if r & 1 else r >> 1
            if c == 0: x += d
            else: y += d
        out.append((x / 10, y / 10))
    return out


def inside(px, py, rings):
    hit = False
    for a in rings:
        j = len(a) - 1
        for i in range(len(a)):
            (xi, yi), (xj, yj) = a[i], a[j]
            if (yi > py) != (yj > py) and px < (xj - xi) * (py - yi) / (yj - yi) + xi:
                hit = not hit
            j = i
    return hit


import json
_sh = src[src.index('const SHAPES=') + len('const SHAPES='):]
RINGS = {k: [decode_poly(p) for p in v] for k, v in json.loads(_sh[:_sh.index('\n')].rstrip(';')).items()}
LON0, LAT0, KK, KX = map(float, re.search(
    r'const LON0=(-?[\d.]+), LAT0=(-?[\d.]+), K=(-?[\d.]+), KX=(-?[\d.]+);', src).groups())
off_shape = []
for name in ('CORPS', 'POLICE', 'POIS'):
    for rec in re.split(r'\n(?=\{id:)', arr(name)):
        m = re.match(r"\{id:'([^']+)',n:'((?:[^'\\]|\\.)*)'", rec)
        at = re.search(r'at:\[(-?[\d.]+),(-?[\d.]+)\]', rec)
        di = re.search(r"dist:'([^']+)'", rec)
        if not (m and at and di) or di.group(1) not in RINGS:
            continue
        x = (float(at.group(2)) - LON0) * KX * KK
        y = (LAT0 - float(at.group(1))) * KK
        if inside(x, y, RINGS[di.group(1)]):
            continue
        real = [d for d, r in RINGS.items() if inside(x, y, r)]
        where = 'в контуре «%s»' % real[0] if real else 'вне всех контуров (вода, край застройки)'
        off_shape.append('%s (%s): приписан к «%s», а стоит %s%s' % (
            m.group(1), m.group(2), di.group(1), where, '' if 'draft:' in rec else ' — без пометки'))
for o in off_shape:
    warn.append('точка вне своего района: ' + o)

# ── 14. застройка: у района есть программа, типы ткани существуют, ─
#      кадры уличной сетки покрывают ровно город (v21, frames.py)
if 'const PROG={' in src:
    prog = src[src.index('const PROG={'):src.index('const PVAR=')]
    fab = src[src.index('const FAB={'):src.index('const FABS=')]
    fabs = set(re.findall(r'\b([a-z]+):\{g:', fab))
    pids = set(re.findall(r'^ ([a-z]+):\{land:', prog, re.M))
    for d in sorted(D):
        if d not in pids:
            bad.append('у района %s нет программы застройки (PROG)' % d)
    for t in sorted(set(re.findall(r"([a-z]+):\d+", ' '.join(re.findall(r"'([a-z: \d]+)'", prog))))):
        if t not in fabs:
            bad.append('в программе застройки тип «%s», которого нет среди типов ткани' % t)
    nfr = len(re.findall(r'\["[a-z]+",', src[src.index('const FRAMES=['):src.index('];', src.index('const FRAMES=['))]))
    if not 0 < nfr < 128:
        bad.append('кадров сетки %d — растр держит не больше 127' % nfr)
    try:
        import numpy as np

        def rle(t, n):
            out = np.zeros(n, np.int32)
            i = p = 0
            while i < len(t):
                vv = []
                for _ in range(2):
                    sh = r = 0
                    while True:
                        b = ord(t[i]) - 63
                        i += 1
                        r |= (b & 0x1f) << sh
                        sh += 5
                        if b < 0x20:
                            break
                    vv.append(r)
                if vv[0]:
                    out[p:p + vv[1]] = vv[0]
                p += vv[1]
            return out
        mg = re.search(r'const CITYGRID=\{cell:[\d.]+,nx:(\d+),ny:(\d+),rle:', src)
        n = int(mg.group(1)) * int(mg.group(2))
        grid = rle(json.JSONDecoder().raw_decode(src, mg.end())[0], n)
        mf = re.search(r'const FRAMEGRID=\{rle:', src)
        fr = rle(json.JSONDecoder().raw_decode(src, mf.end())[0], n) & 127
        miss = int(((grid > 0) != (fr > 0)).sum())
        if miss:
            bad.append('кадры сетки не совпадают с городом в %d клетках' % miss)
        if fr.max() > nfr:
            bad.append('в растре кадр %d, а в таблице их %d' % (fr.max(), nfr))
    except ImportError:
        warn.append('numpy не установлен — растр кадров не сверен')

# ── 15. у каждой точки из лора — своя площадка на земле (v22, poi_sites.js) ─
if 'const SITES={}' in src:
    have = {x or y for x, y in re.findall(r"\nSITES(?:\.([a-z0-9]+)|\['([a-z0-9-]+)'\])=", src)}
    for name in ('CORPS', 'POLICE', 'POIS'):
        for rec in re.split(r'\n(?=\{id:)', arr(name)):
            m = re.match(r"\{id:'([^']+)'", rec)
            kk = re.search(r",k:'(\w+)'", rec)
            if not m or (kk and kk.group(1) == 'off'):
                continue
            if m.group(1) not in have:
                bad.append('у точки %s нет площадки на земле (SITES в poi_sites.js)' % m.group(1))
    for sid in sorted(have - Q - C):
        bad.append('площадка %s не принадлежит ни одной точке из лора' % sid)

print('── проверка страницы ──')
print('  размер          : %.2f МБ' % (len(src.encode('utf-8')) / 1048576))
print('  id в разметке   :', len(ids))
print('  районов/банд    : %d / %d' % (len(D), len(G)))
print('  мест/корпораций : %d / %d' % (len(Q), len(C)))
print()
if bad:
    print('ОШИБКИ:')
    for b in dict.fromkeys(bad): print('  ✗', b)
else:
    print('  ошибок не найдено')
if warn:
    print('замечания:')
    for w in dict.fromkeys(warn): print('  ·', w)

# -*- coding: utf-8 -*-
"""Выгрузка географической подложки Южной Калифорнии из OpenStreetMap (Overpass API).
Данные ODbL (c) OpenStreetMap contributors."""
import json, os, time, urllib.request, urllib.parse, sys

OUT = 'osm'
os.makedirs(OUT, exist_ok=True)

# Охват: Санта-Инес / Санта-Барбара на севере → Чула-Виста на юге, пустоши на востоке
S, W, N, E = 32.45, -120.35, 34.85, -116.30

ENDPOINTS = ['https://overpass-api.de/api/interpreter',
             'https://overpass.kumi.systems/api/interpreter']


def q(query, name, tries=4):
    fn = os.path.join(OUT, name + '.json')
    if os.path.exists(fn) and os.path.getsize(fn) > 200:
        print('  кэш', name, os.path.getsize(fn) // 1024, 'КБ', flush=True)
        return fn
    for i in range(tries):
        ep = ENDPOINTS[i % len(ENDPOINTS)]
        try:
            data = urllib.parse.urlencode({'data': query}).encode()
            req = urllib.request.Request(ep, data=data,
                                         headers={'User-Agent': 'chas-do-polunochi-map/1.0'})
            with urllib.request.urlopen(req, timeout=300) as r:
                b = r.read()
            if len(b) < 200 or b[:1] not in (b'{', b'['):
                raise ValueError('короткий ответ: ' + b[:120].decode('utf-8', 'replace'))
            open(fn, 'wb').write(b)
            print('  ok  ', name, len(b) // 1024, 'КБ', flush=True)
            return fn
        except Exception as e:
            print('  ошибка', name, 'попытка', i + 1, repr(e)[:150], flush=True)
            time.sleep(12 + i * 15)
    print('  ПРОВАЛ', name, flush=True)
    return None


def bbox(s, w, n, e):
    return '%.4f,%.4f,%.4f,%.4f' % (s, w, n, e)


def tiles(rows, cols):
    out = []
    for r in range(rows):
        for c in range(cols):
            out.append((S + (N - S) * r / rows, W + (E - W) * c / cols,
                        S + (N - S) * (r + 1) / rows, W + (E - W) * (c + 1) / cols))
    return out


B = bbox(S, W, N, E)
JOBS = []

# 1. Береговая линия и крупная вода — одним куском
JOBS.append(('coastline',
             '[out:json][timeout:280];way["natural"="coastline"](%s);out geom;' % B, 1, 1))
JOBS.append(('water',
             '[out:json][timeout:280];(way["natural"="water"](%s);'
             'way["waterway"="riverbank"](%s););out geom;' % (B, B), 2, 2))

# 2. Хайвеи
JOBS.append(('motorway',
             '[out:json][timeout:280];way["highway"~"^(motorway|trunk)$"](%s);out geom;' % B, 1, 2))

# 3. Магистрали и артерии
JOBS.append(('primary',
             '[out:json][timeout:280];way["highway"="primary"](%s);out geom;' % B, 2, 3))
JOBS.append(('secondary',
             '[out:json][timeout:280];way["highway"~"^(secondary|tertiary)$"](%s);out geom;' % B, 4, 5))

# 4. Городская ткань и зелень
JOBS.append(('urban',
             '[out:json][timeout:280];way["landuse"~"^(residential|industrial|commercial|retail)$"](%s);out geom;' % B, 3, 4))
JOBS.append(('green',
             '[out:json][timeout:280];(way["natural"~"^(wood|scrub)$"](%s);'
             'way["landuse"="forest"](%s);way["leisure"="park"](%s););out geom;' % (B, B, B), 3, 4))

for name, tmpl, rows, cols in JOBS:
    print(name, '(%dx%d)' % (rows, cols), flush=True)
    if rows == 1 and cols == 1:
        q(tmpl, name)
    else:
        for i, (s, w, n, e) in enumerate(tiles(rows, cols)):
            sub = tmpl.replace(B, bbox(s, w, n, e))
            q(sub, '%s_%02d' % (name, i))
            time.sleep(3)
    time.sleep(4)

print('ГОТОВО', flush=True)

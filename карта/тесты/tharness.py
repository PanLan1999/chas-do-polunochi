# -*- coding: utf-8 -*-
"""Каркас браузерных тестов карты: сервер, запуск Chrome, помощники."""
import sys, os, io, threading, functools, traceback, http.server, socketserver
sys.stdout.reconfigure(encoding='utf-8')

ROOT = r"d:\Час_до_Полуночи\карта"
FILE = "Hour before Midnight.html"
PORT = 8731
URL  = "http://127.0.0.1:%d/%s" % (PORT, FILE.replace(' ', '%20'))
SHOTS = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'shots')
os.makedirs(SHOTS, exist_ok=True)

class Quiet(http.server.SimpleHTTPRequestHandler):
    def __init__(self, *a, **kw):
        super().__init__(*a, directory=ROOT, **kw)
    def log_message(self, *a): pass

class Pool(socketserver.ThreadingMixIn, http.server.HTTPServer):
    daemon_threads = True          # страница в мегабайт грузится не в один поток


def serve():
    socketserver.TCPServer.allow_reuse_address = True
    srv = Pool(("127.0.0.1", PORT), Quiet)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv

# ── регистрация тестов ────────────────────────────────────────────
TESTS = []
def test(name, group=''):
    def deco(fn):
        TESTS.append((name, group, fn)); return fn
    return deco

class Fail(AssertionError): pass
def ok(cond, msg):
    if not cond: raise Fail(msg)

# ── страница ──────────────────────────────────────────────────────
def open_map(browser, hash='', vw=1440, vh=900, ctx=None, url=None, intro=True):
    """Открывает карту, ждёт загрузку, гасит заставку. Возвращает (ctx,page,errs)."""
    if ctx is None:
        ctx = browser.new_context(viewport={'width': vw, 'height': vh},
                                  device_scale_factor=1)
    page = ctx.new_page()
    errs = []
    page.on('pageerror', lambda e: errs.append('pageerror: ' + str(e)))
    def con(m):
        if m.type == 'error': errs.append('console.error: ' + m.text)
    page.on('console', con)
    # Google Fonts изредка отвечают по 30 с и обрываются (так было и с v21):
    # карта от них не зависит, поэтому ждём разбор страницы, а полную
    # загрузку со шрифтами — не дольше 10 с
    page.goto((url or URL) + hash, wait_until='domcontentloaded')
    try:
        page.wait_for_load_state('load', timeout=10000)
    except Exception:
        pass
    page.wait_for_selector('#boot.gone', timeout=30000)
    if intro and page.locator('#intro').is_visible():   # со второго раза её нет
        page.click('#introGo')
        page.wait_for_timeout(60)
    return ctx, page, errs

def view(page):
    return page.evaluate('[k,tx,ty]')

def stage_box(page):
    return page.locator('#stage').bounding_box()

def w2c(page, wx, wy):
    """мировые координаты → координаты клика в окне"""
    b = stage_box(page); k, tx, ty = view(page)
    return b['x'] + wx * k + tx, b['y'] + wy * k + ty

def c2w(page, cx, cy):
    b = stage_box(page); k, tx, ty = view(page)
    return (cx - b['x'] - tx) / k, (cy - b['y'] - ty) / k

def click_map(page, cx, cy):
    page.mouse.move(cx, cy); page.mouse.down(); page.mouse.up()
    page.wait_for_timeout(120)

def drag(page, x0, y0, x1, y1, steps=12):
    page.mouse.move(x0, y0); page.mouse.down()
    page.mouse.move(x1, y1, steps=steps)
    page.mouse.up(); page.wait_for_timeout(120)

def chip(page, layer_id):
    return page.locator('#layers .chip[data-l="%s"]' % layer_id)

KMU = 0.11132

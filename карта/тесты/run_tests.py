# -*- coding: utf-8 -*-
"""Прогон браузерных тестов карты. python run_tests.py [подстрока]"""
import sys, time, io, os, traceback
from tharness import TESTS, Fail, serve, SHOTS
import t_core, t_ruler, t_party, t_misc, t_ux, t_city, t_poi    # noqa: F401  — регистрируют тесты
from playwright.sync_api import sync_playwright

ARGS = [a for a in sys.argv[1:] if not a.startswith('-')]
HEAD = '--head' in sys.argv


def main():
    srv = serve()
    rows, t_all = [], time.time()
    with sync_playwright() as p:
        b = p.chromium.launch(channel='chrome', headless=not HEAD, args=[
            '--allow-file-access-from-files', '--force-color-profile=srgb',
            '--disable-lcd-text'])
        for name, group, fn in TESTS:
            if ARGS and not any(a.lower() in (name + group).lower() for a in ARGS):
                continue
            t0 = time.time()
            try:
                note = fn(b) or ''
                res = 'ok'
            except Fail as e:
                res, note = 'ПРОВАЛ', str(e)
            except Exception as e:
                res, note = 'ОШИБКА', '%s: %s' % (type(e).__name__, str(e).split('\n')[0][:220])
                if '-v' in sys.argv:
                    traceback.print_exc()
            for c in list(b.contexts):
                try: c.close()
                except Exception: pass
            dt = time.time() - t0
            rows.append((res, group, name, note, dt))
            mark = {'ok': '  ok  ', 'ПРОВАЛ': 'ПРОВАЛ', 'ОШИБКА': 'ОШИБКА'}[res]
            print('[%s] %-10s %-46s %5.1fс %s' % (mark, group, name[:46], dt,
                                                  ('— ' + note) if note else ''))
            sys.stdout.flush()
        b.close()
    srv.shutdown()

    bad = [r for r in rows if r[0] != 'ok']
    print('\n%s' % ('─' * 78))
    print('всего %d, прошло %d, провалено %d, за %.0f с'
          % (len(rows), len(rows) - len(bad), len(bad), time.time() - t_all))
    if bad:
        print('\nНе прошли:')
        for r in bad:
            print('  · %s — %s' % (r[2], r[3]))

    with io.open(os.path.join(os.path.dirname(os.path.abspath(__file__)),
                              'otchet-testov.md'), 'w', encoding='utf-8') as f:
        f.write('# Браузерные тесты карты\n\n')
        f.write('Chrome, прогон %s. Всего %d, провалено %d.\n\n'
                % (time.strftime('%d.%m.%Y %H:%M'), len(rows), len(bad)))
        cur = None
        for res, group, name, note, dt in rows:
            if group != cur:
                f.write('\n## %s\n\n' % group); cur = group
            f.write('- %s **%s** — %s\n'
                    % ('✓' if res == 'ok' else '✗', name, note or ('прошёл' if res == 'ok' else '')))
        f.write('\nСнимки экрана: `%s`\n' % SHOTS)
    return 1 if bad else 0


if __name__ == '__main__':
    sys.exit(main())

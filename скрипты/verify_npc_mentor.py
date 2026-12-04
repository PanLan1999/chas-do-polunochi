#!/usr/bin/env python3
"""Проверка готовых листов настоящим JS-движком GMentor в изолированном Chromium.

Запросы /chars/ подменены локальными XML. Сетевые записи блокируются.
Ни аккаунт пользователя, ни существующие персонажи не затрагиваются.
"""
from pathlib import Path
from datetime import date
import urllib.request, urllib.parse, re, json, hashlib
from playwright.sync_api import sync_playwright

ROOT=Path(__file__).resolve().parent.parent
PACK=ROOT/'персонажи/npc-2026-11'
CACHE=ROOT/'build/npc-mentor-reference'
CACHE.mkdir(parents=True,exist_ok=True)
ORIGIN='https://gmentor.ru'
EXAMPLE='f0d0483688d4bbed3a5ababe5b55eaf4'

def fetch(url):
    rel=urllib.parse.urlparse(url).path.strip('/') or 'index'
    p=CACHE/rel
    if p.exists(): return p.read_bytes()
    b=urllib.request.urlopen(url,timeout=30).read()
    p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(b);return b

def main():
    pagehtml=fetch(ORIGIN+'/'+EXAMPLE).decode('utf-8')
    # Скачаем только публичные статические скрипты, указанные самой страницей.
    for src in re.findall(r'<script[^>]*src=[\"\']([^\"\']+)',pagehtml):
        url=urllib.parse.urljoin(ORIGIN+'/',src)
        if urllib.parse.urlparse(url).netloc=='gmentor.ru':fetch(url)
    current={'xml':None};blocked=[];errors=[]
    def route(r):
        request=r.request;u=urllib.parse.urlparse(request.url)
        if request.method not in ('GET','HEAD'):
            blocked.append(request.method+' '+u.path);r.abort();return
        if u.netloc!='gmentor.ru':r.abort();return
        if u.path.startswith('/chars/'):
            r.fulfill(status=200,content_type='text/plain;charset=utf-8',body=current['xml']);return
        # Любые серверные обработчики, кроме начальной публичной страницы,
        # отключены. Разрешены только чтение ресурсов страницы и JS/CSS/fonts.
        if u.path not in ('/'+EXAMPLE,'/') and not re.search(r'\.(?:js|css|woff2?|ttf|png|jpg|svg|gif|ico|less)$',u.path):
            r.fulfill(status=200,body='');return
        try:
            if u.path in ('/'+EXAMPLE,'/'):b=pagehtml.encode()
            else:
                cached=CACHE/u.path.strip('/')
                if not cached.exists():r.abort();return
                b=cached.read_bytes()
            typ='application/javascript' if u.path.endswith('.js') else 'text/css' if u.path.endswith('.css') else 'text/html' if u.path in ('/'+EXAMPLE,'/') else 'application/octet-stream'
            r.fulfill(status=200,content_type=typ,body=b)
        except Exception:r.abort()
    output=[]
    with sync_playwright() as p:
        browser=p.chromium.launch(headless=True,channel='msedge')
        context=browser.new_context(viewport={'width':1440,'height':1100})
        context.route('**/*',route)
        for f in sorted((PACK/'mentor').glob('*.gmentor.xml')):
            current['xml']=f.read_text(encoding='utf-8');errors.clear()
            page=context.new_page();page.on('pageerror',lambda err: errors.append(str(err)))
            page.goto(ORIGIN+'/'+EXAMPLE,wait_until='domcontentloaded',timeout=60000)
            page.wait_for_timeout(1500)
            state=page.evaluate('''() => ({title: document.title,
                name: document.querySelector('character profile name')?.textContent,
                total: document.querySelector('character total_points')?.textContent,
                left: [...document.querySelectorAll('left_points')].map(x=>x.textContent),
                text: document.body.innerText.slice(0,18000),
                skills:[...document.querySelectorAll('character skill')].map(x=>({name:x.querySelector(':scope > name')?.textContent,spec:x.querySelector(':scope > specialization')?.textContent,level:x.querySelector(':scope > gc-level')?.textContent,point:x.querySelector(':scope > points')?.textContent})),
                dodge: document.querySelector('damages dodge val')?.textContent,
                quirks: document.querySelector('spend_points_quirks')?.textContent,
                disads: document.querySelector('spend_points_disadv')?.textContent,
                weapons:[...document.querySelectorAll('character ranged_weapon,character melee_weapon')].map(x=>({name:x.parentElement.querySelector('description,name')?.textContent,level:x.querySelector(':scope > gc-level')?.textContent,damage:x.querySelector('damage')?.textContent})),
                attributes: ['st_result','dx_result','iq_result','ht_result','will_result','perception_result','speed_result','move_result'].map(n=>[n,typeof gm==='function'?gm(n).text():null])})''')
            state['boosted_speed']=page.evaluate('''() => {
                const traits=$('advantage_container[data-id="boosted-reflexes"] advantage');
                if (!traits.length) return null;
                traits.removeAttr('stopped');calcCharacter();const result=gm('speed_result').text();
                traits.attr('stopped','yes');calcCharacter();return result;
            }''')
            assert state['name'] and state['left']==['0'],state
            assert not errors,errors
            state['sha256']=hashlib.sha256(f.read_bytes()).hexdigest()
            state['file']=f.name;state['errors']=list(errors);output.append(state)
            page.screenshot(path=str(CACHE/(f.stem+'.png')),full_page=True)
            (CACHE/(f.stem+'.dom.html')).write_text(page.content(),encoding='utf-8')
            print(f.name, state['name'], 'budget', state['total'],'left',state['left'],'errors',errors[:3],flush=True)
            page.close()
        browser.close()
    (CACHE/'runtime-results.json').write_text(json.dumps({'results':output,'blocked_writes':blocked},ensure_ascii=False,indent=2),encoding='utf-8')
    compact=[{k:v for k,v in row.items() if k not in ('text','title')} for row in output]
    (PACK/'verification.json').write_text(json.dumps({'method':'Изолированный Chromium, публичный JS GMentor; /chars/ подменён локальными XML, сетевые записи блокированы','date':date.today().isoformat(),'results':compact},ensure_ascii=False,indent=2),encoding='utf-8')

if __name__=='__main__':main()

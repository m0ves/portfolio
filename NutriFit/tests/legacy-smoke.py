#!/usr/bin/env python3
"""Reproducible Chromium /portfolio/ regression audit for the five legacy demos.

Install Playwright + Chromium locally; optionally supply a local axe-core 4.x script.
No external origins are allowed and no real contacts or transactions are used.
All evidence is written to --out (outside the portfolio by default).
"""
import argparse
import functools
import json
from pathlib import Path
import tempfile
import threading
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlsplit
from playwright.sync_api import sync_playwright, expect

ROOT=Path(__file__).resolve().parents[2]
SITES=['steel-fox','graffiti','pretzel-bakery','chelphoto','NutriFit']
PARSER=argparse.ArgumentParser(description=__doc__)
PARSER.add_argument('--root',type=Path,default=ROOT,help='Serve another checkout (e.g. pinned baseline)')
PARSER.add_argument('--measure-only',action='store_true',help='Observe legacy layout/requests without strict assertions or submitting forms')
PARSER.add_argument('--browser',help='Path to Chromium executable (otherwise Playwright install)')
PARSER.add_argument('--axe',type=Path,help='Optional local axe.min.js')
PARSER.add_argument('--out',type=Path,default=Path(tempfile.gettempdir())/'legacy-browser-audit')
PARSER.add_argument('--skip-screenshots',action='store_true')
PARSER.add_argument('--site',choices=SITES,action='append',help='Limit to one or more demos')
PARSER.add_argument('--interactions-only',action='store_true',help='Skip layout sweep for debugging')
A=PARSER.parse_args()
ROOT=A.root.resolve()
A.out.mkdir(parents=True,exist_ok=True)
class Handler(SimpleHTTPRequestHandler):
    def log_message(self,*a): pass
    def translate_path(self,path):
        url=urlsplit(path)
        if not url.path.startswith('/portfolio/'):return str(ROOT/'404')
        return super().translate_path('/'+url.path[len('/portfolio/'):])
server=ThreadingHTTPServer(('127.0.0.1',0),functools.partial(Handler,directory=str(ROOT)))
threading.Thread(target=server.serve_forever,daemon=True).start()
base=f'http://127.0.0.1:{server.server_port}/portfolio/'
flags=['--no-sandbox','--disable-dev-shm-usage']
if A.browser:flags+=['--no-zygote']
results=[]

def runaxe(page):
    if not A.axe:return None
    if not page.evaluate('typeof axe!=="undefined"'):page.add_script_tag(path=str(A.axe))
    data=page.evaluate('async()=>await axe.run()')
    return [{'id':v['id'],'impact':v['impact'],'nodes':len(v['nodes']),'selectors':[n['target'] for n in v['nodes'][:8]]} for v in data['violations']]

def screenshots(page,name):
    if not A.skip_screenshots:page.screenshot(path=str(A.out/f'{name}.png'),animations='disabled',timeout=15000)

def fresh(b,width,height,site):
    ctx=b.new_context(viewport={'width':width,'height':height},reduced_motion='reduce',is_mobile=width<500,has_touch=width<500)
    fail={'external':[],'errors':[],'httpErrors':[],'nonGet':[]}
    def route(r):
        if not r.request.url.startswith(base):fail['external'].append(r.request.url);r.abort()
        elif r.request.method not in ('GET','HEAD'):fail['nonGet'].append(r.request.method+' '+r.request.url);r.abort()
        else:r.continue_()
    ctx.route('**/*',route)
    page=ctx.new_page();page.set_default_timeout(6000)
    page.on('pageerror',lambda e:fail['errors'].append(str(e)))
    page.on('response',lambda r:fail['httpErrors'].append(f'{r.status} {r.url}') if r.status>=400 else None)
    page.goto(base+site+'/',wait_until='load',timeout=20000);page.wait_for_timeout(300)
    return ctx,page,fail

def cold_metrics(p):
    return p.evaluate('''()=>({width:document.documentElement.clientWidth,scrollWidth:document.documentElement.scrollWidth,localBytes:performance.getEntriesByType('resource').filter(e=>e.name.startsWith(location.origin)).reduce((sum,e)=>sum+(e.transferSize||0),0),imageBytes:performance.getEntriesByType('resource').filter(e=>e.initiatorType==='img').reduce((sum,e)=>sum+(e.decodedBodySize||0),0),brokenComplete:[...document.images].filter(e=>e.complete&&!e.naturalWidth).map(e=>e.getAttribute('src')),placeholderLinks:[...document.querySelectorAll('a[href="#"]')].length,invalidAnchors:[...document.querySelectorAll('a[href^="#"]')].map(a=>a.getAttribute('href')).filter(x=>x!=='#'&&!document.getElementById(x.slice(1))),currentWebPSources:[...new Set([...document.images].filter(e=>e.complete&&e.naturalWidth&&e.currentSrc.endsWith('.webp')).map(e=>e.currentSrc.split('/portfolio/')[1]))],cssWebPUrls:performance.getEntriesByType('resource').filter(e=>e.initiatorType==='css'&&e.name.endsWith('.webp')).map(e=>e.name.split('/portfolio/')[1])})''')

def all_images(p):
    return p.evaluate('''async()=>{const imgs=[...document.images];imgs.forEach(e=>e.loading='eager');await Promise.all(imgs.map(e=>e.decode().catch(()=>{})));return imgs.filter(e=>!e.naturalWidth).map(e=>e.getAttribute('src'))}''')

def a11y_assert(violations):
    if violations is not None:assert not [v for v in violations if v['impact'] in ('critical','serious')],violations

def approx_total(locator,expected):
    expect(locator).to_have_text(expected,ignore_case=False)

def test_steel(p):
    toggle=p.locator('.navbar-toggler');toggle.click();expect(toggle).to_have_attribute('aria-expanded','true')
    p.locator('#navbarNav a[href="#trainers"]').click();expect(toggle).to_have_attribute('aria-expanded','false')
    expect(p.locator('.gallery-dots button[aria-pressed=true]')).to_have_count(1)
    for _ in range(10):
        if p.locator('.next-btn').is_disabled():break
        p.locator('.next-btn').click();p.wait_for_timeout(70)
    expect(p.locator('.next-btn')).to_be_disabled();expect(p.locator('.prev-btn')).to_be_enabled()
    first=p.locator('.gallery-dots button').first;first.focus();first.press('Enter');expect(p.locator('.prev-btn')).to_be_disabled()
    p.locator('#sfName').fill('Демо');p.locator('#sfPhone').fill('123');p.locator('#sfDirection').select_option(label='ММА')
    p.locator('#contactForm button[type=submit]').click();assert not p.locator('#sfPhone').evaluate('(e)=>e.validity.valid')
    p.locator('#sfPhone').fill('0000000000');p.locator('#contactForm button[type=submit]').click()
    expect(p.locator('#sfStatus')).to_contain_text('не отправлена');expect(p.locator('#sfPhone')).to_have_value('')
    return ['mobile collapse','carousel keyboard endpoints','reject short phone','honest local form']

def test_graffiti(p):
    toggle=p.locator('#menuToggle');toggle.click();expect(toggle).to_have_attribute('aria-expanded','true');p.keyboard.press('Escape');expect(toggle).to_have_attribute('aria-expanded','false');expect(toggle).to_be_focused()
    toggle.click();p.locator('#navLinks a[href="#schedule"]').click();expect(toggle).to_have_attribute('aria-expanded','false');assert p.locator('#schedule').count()==1
    p.locator('.select-ticket[data-ticket=group]').click();expect(p.locator('#gfQty')).to_have_value('5');expect(p.locator('#gfTotal')).to_contain_text('2\u00a0000')
    p.locator('#gfQty').fill('4');expect(p.locator('#gfTotal')).to_have_text('—');assert not p.locator('#gfQty').evaluate('(e)=>e.validity.valid')
    p.locator('#gfQty').fill('6');expect(p.locator('#gfTotal')).to_contain_text('2\u00a0400')
    p.locator('#gfName').fill('Демо');p.locator('#gfEmail').fill('test@example.invalid');p.locator('#ticketForm button[type=submit]').click();expect(p.locator('#gfStatus')).to_contain_text('данные не отправлены')
    thumb=p.locator('.masonry-item').nth(2);thumb.click();expect(p.locator('#galleryDialog')).to_be_visible();assert p.locator('#galleryFull').get_attribute('src')==thumb.locator('img').get_attribute('src')
    screenshots(p,'graffiti_dialog');violations=runaxe(p);a11y_assert(violations)
    p.keyboard.press('Escape');expect(p.locator('#galleryDialog')).not_to_be_visible();expect(thumb).to_be_focused()
    return ['mobile menu keyboard','real schedule anchor','group minimum / total / local form','gallery dialog / Escape / focus'],{'gallery':violations}

def test_bakery(p):
    p.locator('.category-btn[data-category=dessert]').click();expect(p.locator('.product-card:visible')).to_have_count(1)
    p.locator('.product-card:visible .btn-add').click();expect(p.locator('.cart-counter')).to_have_text('1')
    p.locator('.category-btn[data-category=all]').click();expect(p.locator('.product-card:visible')).to_have_count(4)
    p.locator('.btn-add[data-product-id=bread-1]').click()
    p.locator('.hero-section button[data-bs-target="#orderModal"]').click();m=p.locator('#orderModal');expect(m).to_be_visible();expect(p.locator('#orderTotal')).to_have_text('570 ₽')
    p.locator('button[data-cart-action=plus][data-id="bread-1"]').click();expect(p.locator('#orderTotal')).to_have_text('820 ₽')
    p.locator('button[data-cart-action=minus][data-id="bread-1"]').click();expect(p.locator('#orderTotal')).to_have_text('570 ₽')
    p.locator('#checkOrder').click();expect(p.locator('#orderStatus')).to_contain_text('Реальный заказ не оформлен')
    screenshots(p,'pretzel_cart');violations=runaxe(p);a11y_assert(violations)
    p.keyboard.press('Escape');expect(m).not_to_be_visible();p.reload(wait_until='load');expect(p.locator('.cart-counter')).to_have_text('2')
    key='m0ves-pretzel-demo-v1';p.evaluate('(k)=>localStorage.setItem(k,"{malformed")',key);p.reload(wait_until='load');expect(p.locator('.cart-counter')).not_to_be_visible()
    p.evaluate('''(k)=>localStorage.setItem(k,JSON.stringify([{id:'bread-1',quantity:2,price:1},{id:'missing',quantity:999}]))''',key);p.reload(wait_until='load');expect(p.locator('.cart-counter')).to_have_text('2')
    p.locator('button[data-bs-target="#fullMenuModal"]').click();fm=p.locator('#fullMenuModal');expect(fm).to_be_visible();expect(fm.locator('tbody tr')).to_have_count(4)
    fm.locator('button[data-product-id="bread-2"]').click();p.locator('#menuToCart').click();expect(m).to_be_visible();expect(p.locator('#orderTotal')).to_have_text('690 ₽')
    p.locator('#clearCart').click();expect(p.locator('#cartEmpty')).to_be_visible();expect(p.locator('#cartEmpty button')).to_be_focused();p.keyboard.press('Escape');expect(m).not_to_be_visible()
    p.locator('#pbName').fill('Демо');p.locator('#pbQuestion').fill('Тест');p.locator('#contactForm button[type=submit]').click();expect(p.locator('#pbStatus')).to_contain_text('не отправлено')
    assert p.evaluate('(k)=>JSON.parse(localStorage.getItem(k)).length',key)==0
    return ['category filtering','single cart totals / quantity / honest preview','reload persistence','corrupted storage recovery / canonical price','full menu -> cart / keyboard focus','local form'],{'cart':violations}

def test_photo(p):
    swiper=p.locator('.gallery-swiper');expect(swiper.locator('.swiper-slide-active')).to_have_count(1)
    active=swiper.locator('.swiper-slide-active').inner_text();p.locator('.swiper-button-next').click();expect(swiper.locator('.swiper-slide-active')).not_to_have_text(active)
    thumb=p.locator('.photo-thumb').nth(2);thumb.click();m=p.locator('#imageModal3');expect(m).to_be_visible();assert thumb.locator('img').get_attribute('src')==m.locator('img').get_attribute('src');p.keyboard.press('Escape');expect(m).not_to_be_visible();expect(thumb).to_be_focused()
    p.locator('button[data-package=premium]').click();form=p.locator('#contactModal');expect(form).to_be_visible();expect(p.locator('#package')).to_have_value('premium')
    p.locator('#name').fill('<img src=x onerror=window.bad=1>');p.locator('#phone').fill('0000000000');p.locator('#email').fill('not-email');p.locator('#photoSubmit').click();assert not p.locator('#email').evaluate('(e)=>e.validity.valid')
    p.locator('#email').fill('test@example.invalid');p.locator('#photoSubmit').click();expect(p.locator('#photoStatus')).to_contain_text('не отправлено');assert p.evaluate('window.bad===undefined && !document.querySelector("img[src=x]")')
    screenshots(p,'chelphoto_form');violations=runaxe(p);a11y_assert(violations)
    p.keyboard.press('Escape');expect(form).not_to_be_visible()
    return ['manual carousel','matching gallery modal / Escape / focus','package preselected','validation and inert XSS payload / no submission'],{'contact':violations}

def test_nutri(p):
    p.locator('.hero a[href="#screenshots"]').click();assert p.evaluate('location.hash')=='#screenshots';expect(p.locator('#screenshots')).to_be_in_viewport();assert p.evaluate('document.documentElement.scrollWidth<=document.documentElement.clientWidth')
    return ['CTA to actual screenshots','responsive content']

with sync_playwright() as pw:
    launch={'headless':True,'args':flags}
    if A.browser:launch['executable_path']=A.browser
    b=pw.chromium.launch(**launch)
    for width,height in ([] if A.interactions_only else [(1440,900),(768,1024),(390,844),(320,740)]):
        for site in (A.site or SITES):
            record={'kind':'layout','site':site,'width':width}
            ctx=None
            try:
                ctx,p,fail=fresh(b,width,height,site)
                record['cold']=cold_metrics(p)
                if A.measure_only:
                    # No clicks, forms or forced lazy loads against an unknown baseline.
                    try:screenshots(p,f'{site}_{width}');record['axe']=runaxe(p)
                    except Exception as observed:record['observation']=str(observed)
                    record['pass']=True
                else:
                    assert record['cold']['width']==record['cold']['scrollWidth'],record['cold'];assert not record['cold']['placeholderLinks'] and not record['cold']['invalidAnchors'],record['cold']
                    screenshots(p,f'{site}_{width}');record['axe']=runaxe(p);a11y_assert(record['axe'])
                    p.keyboard.press('Tab');expect(p.locator('.skip-legacy')).to_be_focused();p.keyboard.press('Enter');expect(p.locator('#main-content')).to_be_focused();record['keyboardSkip']=True
                    record['brokenImages']=all_images(p);assert not record['brokenImages'],record['brokenImages'];assert not any(fail.values()),fail
                record['pass']=True
            except Exception as e:record['pass']=False;record['exception']=str(e)
            finally:
                if ctx:ctx.close();record.update(fail)
                results.append(record);print('LAYOUT',site,width,record['pass'],record.get('exception',''),flush=True)
    for site,callback in ([] if A.measure_only else zip(SITES,[test_steel,test_graffiti,test_bakery,test_photo,test_nutri])):
        if A.site and site not in A.site:continue
        record={'kind':'interaction','site':site,'width':390};ctx=None
        try:
            ctx,p,fail=fresh(b,390,844,site)
            returned=callback(p)
            if isinstance(returned,tuple):record['scenarios'],record['axe']=returned
            else:record['scenarios']=returned
            assert not any(fail.values()),fail
            record['pass']=True
        except Exception as e:record['pass']=False;record['exception']=str(e)
        finally:
            if ctx:ctx.close();record.update(fail)
            results.append(record);print('INTERACTION',site,record['pass'],record.get('exception',''),flush=True)
    if not A.interactions_only and not A.measure_only:
        for site in [s for s in (A.site or SITES) if s!='NutriFit']:
            record={'kind':'no-javascript','site':site,'width':390}
            ctx=b.new_context(viewport={'width':390,'height':844},java_script_enabled=False)
            blocked=[]
            ctx.route('**/*',lambda r:r.continue_() if r.request.url.startswith(base) and r.request.method=='GET' else (blocked.append(r.request.url),r.abort()))
            try:
                p=ctx.new_page();p.goto(base+site+'/',wait_until='load');expect(p.locator('.demo-noscript')).to_be_visible();expect(p.locator('main h1')).to_be_visible()
                buttons=p.locator('form button[type=submit],button[type=submit][form]');assert buttons.count()>=1
                for item in buttons.all():expect(item).to_be_disabled()
                assert not blocked,blocked
                record['pass']=True
            except Exception as e:record['pass']=False;record['exception']=str(e)
            finally:ctx.close();results.append(record);print('NO-JS',site,record['pass'],record.get('exception',''),flush=True)
    b.close()
server.shutdown()
output={'mode':'measurement' if A.measure_only else 'regression','browser':'Chromium','externalOrigins':'blocked','accessibility':'axe-core local file' if A.axe else 'not run','results':results,'passed':sum(x['pass'] for x in results),'total':len(results)}
(A.out/'regression.json').write_text(json.dumps(output,ensure_ascii=False,indent=2)+'\n')
print(f"{output['passed']}/{output['total']} "+("observations captured" if A.measure_only else "checks passed"))
raise SystemExit(0 if output['passed']==output['total'] else 1)

#!/usr/bin/env python3
"""Real Chromium QA of the customer-facing entry point. No external resources."""
from pathlib import Path
from http.server import SimpleHTTPRequestHandler,ThreadingHTTPServer
import argparse, csv, functools, io, json, os, tempfile, threading, time
from urllib.parse import urlsplit
from playwright.sync_api import sync_playwright

ROOT=Path(__file__).resolve().parents[1]
parser=argparse.ArgumentParser()
parser.add_argument('--browser',default=os.getenv('CHROMIUM_EXECUTABLE'))
parser.add_argument('--out',type=Path,default=Path(tempfile.gettempdir())/'ops-browser-qa')
args=parser.parse_args()
out=args.out.resolve();out.mkdir(parents=True,exist_ok=True)
class Handler(SimpleHTTPRequestHandler):
    def log_message(self,*a): pass
    def translate_path(self,path):
        u=urlsplit(path).path
        prefix='/portfolio/web/operations-studio/'
        return super().translate_path('/'+u[len(prefix):]) if u.startswith(prefix) else str(ROOT/'_missing_')
s=ThreadingHTTPServer(('127.0.0.1',0),functools.partial(Handler,directory=str(ROOT)))
threading.Thread(target=s.serve_forever,daemon=True).start()
url=f'http://127.0.0.1:{s.server_port}/portfolio/web/operations-studio/'
origin=f'http://127.0.0.1:{s.server_port}'
checks=[];metrics=[];issues=[]
def check(name,condition,detail=None):
    checks.append({'name':name,'ok':bool(condition),**({'detail':detail} if detail is not None else {})})
    if not condition: raise AssertionError(name+(': '+str(detail) if detail else ''))
def observe(page,label):
    page.on('pageerror',lambda e: issues.append({'viewport':label,'error':str(e)}))
    page.on('console',lambda msg: issues.append({'viewport':label,'console':msg.text}) if msg.type=='error' else None)
    page.on('response',lambda r: issues.append({'viewport':label,'http':r.status,'url':r.url.replace(origin,'LOCAL')}) if r.status>=400 else None)
    page.on('request',lambda r: issues.append({'viewport':label,'external_request':r.url}) if not r.url.startswith(origin) and not r.url.startswith(('blob:','data:')) else None)
def layout(page,name):
    x=page.evaluate("""()=>({width:document.documentElement.clientWidth,scrollWidth:document.documentElement.scrollWidth})""")
    check(name+' no page overflow',x['scrollWidth']<=x['width']+1,x)
def dialog_layout(page,sel,name):
    x=page.locator(sel).evaluate("""e=>({width:e.clientWidth,scrollWidth:e.scrollWidth})""")
    check(name+' no dialog overflow',x['scrollWidth']<=x['width']+1,x)
def count(page,selector,n,name):check(name,page.locator(selector).count()==n,page.locator(selector).count())
def active_text(page,selector,contains,name):check(name,contains in page.locator(selector).inner_text(),page.locator(selector).inner_text())
def open_order(page,id):page.locator(f'[data-open="{id}"]').click();page.locator('#order-form').wait_for()
def close_order(page):page.locator('#order-dialog .drawer-head button').click();page.locator('#order-dialog').wait_for(state='hidden')
def stage(page,s):page.locator(f'#order-dialog [data-transition="{s}"]').click()
def snapshot(page,name):page.screenshot(path=str(out/name),animations='disabled')
def metrics_of(page,w):
    return {'viewport':w,**page.evaluate("""()=>({resourceBytes:performance.getEntriesByType('resource').filter(e=>e.name.startsWith(location.origin)).reduce((a,e)=>a+e.transferSize,0),resources:performance.getEntriesByType('resource').filter(e=>e.name.startsWith(location.origin)).length,documentBytes:performance.getEntriesByType('navigation')[0].transferSize,dclMs:Math.round(performance.getEntriesByType('navigation')[0].domContentLoadedEventEnd)})""")}
flags=['--no-sandbox','--no-zygote','--disable-dev-shm-usage']
try:
    with sync_playwright() as pw:
        browser=pw.chromium.launch(executable_path=args.browser,headless=True,args=flags)
        ctx=browser.new_context(viewport={'width':1440,'height':900},locale='ru-RU',timezone_id='UTC',accept_downloads=True,reduced_motion='reduce')
        p=ctx.new_page();observe(p,'desktop workflow')
        response=p.goto(url);p.locator('.order-card').first.wait_for();p.evaluate('document.fonts.ready')
        check('entry point responds HTTP 200',response.status==200)
        layout(p,'desktop initial');count(p,'.order-card',15,'15 source orders')
        active_text(p,'#metrics .metric--lead','11','open count 11');active_text(p,'#metrics .metric--lead','27%','completion fraction 27%')
        active_text(p,'[data-metric="late"] .metric-number','2','late count 2')
        active_text(p,'[data-metric="blocked"] .metric-number','3','blocked count 3')
        metrics.append(metrics_of(p,1440));snapshot(p,'board-1440.png')
        p.keyboard.press('/');check('slash shortcut focuses search',p.locator('#search').evaluate('e=>e===document.activeElement'))
        p.locator('#search').fill('op-1042');count(p,'.order-card',1,'search by order ID')
        p.locator('#search').fill('');p.locator('#owner-filter').select_option('mk');p.locator('#priority-filter').select_option('high');count(p,'.order-card',2,'combined owner+priority filters')
        p.locator('#reset-filters').click();count(p,'.order-card',15,'reset filters restores all')
        p.locator('[data-metric="blocked"]').click();count(p,'.order-card',3,'blocked metric applies real filter')
        open_order(p,'OP-1042');check('blocked stage disabled',p.locator('[data-transition="active"]').is_disabled());active_text(p,'#order-dialog .reason:visible','OP-1033','dependency explanation visible')
        snapshot(p,'drawer-1440.png');close_order(p)
        check('dialog restores keyboard focus to order',p.locator('[data-open="OP-1042"]').evaluate('e=>e===document.activeElement'))
        p.locator('#reset-filters').click()
        open_order(p,'OP-1033');stage(p,'done');active_text(p,'#order-dialog .import-status','Готово','prerequisite completes');close_order(p)
        count(p,'[data-lane="done"] [data-order="OP-1033"]',1,'prerequisite moved to done lane')
        active_text(p,'[data-open="OP-1042"] .card-link','Связи готовы','dependent visually unblocked')
        open_order(p,'OP-1042');check('dependent becomes startable',p.locator('[data-transition="active"]').is_enabled());stage(p,'active');close_order(p)
        count(p,'[data-lane="active"] [data-order="OP-1042"]',1,'dependent starts')
        open_order(p,'OP-1033');check('reopening prerequisite prevented',p.locator('[data-transition="review"]').is_disabled());active_text(p,'#order-dialog .reason:visible','Зависимый заказ','reverse dependency explained');close_order(p)
        open_order(p,'OP-1042');stage(p,'queued');close_order(p)
        open_order(p,'OP-1033');stage(p,'review');close_order(p)
        active_text(p,'[data-open="OP-1042"] .card-link','Ждёт OP-1033','reverse path re-blocks')
        # Native pointer DnD, not direct mutation.
        p.locator('[data-order="OP-1045"]').drag_to(p.locator('[data-lane="active"] .column-head'))
        count(p,'[data-lane="active"] [data-order="OP-1045"]',1,'actual pointer drag/drop moves adjacent')
        p.locator('[data-order="OP-1045"]').drag_to(p.locator('[data-lane="done"] .column-head'))
        count(p,'[data-lane="active"] [data-order="OP-1045"]',1,'actual pointer drag cannot skip status')
        p.locator('#new-order').click();p.locator('#order-form [name=title]').fill('Тестовый комплект')
        p.locator('#order-form [name=client]').fill('Синтетический клиент')
        p.locator('#order-form [name=estimate]').fill('7');p.locator('#order-form [name=due]').fill('2026-12-29')
        p.locator('#order-form [name=owner]').select_option('mk');p.locator('#order-form button[type=submit]').click()
        count(p,'[data-lane="queued"] [data-order="OP-1048"]',1,'new order saved in planned lane')
        count(p,'.order-card',16,'board reflects creation')
        open_order(p,'OP-1048');p.locator('#order-form [name=title]').fill('Комплект / новая версия')
        check('dirty form blocks transition',p.locator('[data-transition="active"]').is_disabled())
        p.locator('#order-form button[type=submit]').click();active_text(p,'#order-dialog .import-status','Заказ сохранён','edited order saved')
        p.locator('#order-form [name=title]').fill('Не сохранять');p.keyboard.press('Escape')
        check('Escape prompts before losing unsaved edit',p.locator('#confirm-dialog').is_visible())
        p.locator('#confirm-dialog [data-close=confirm-dialog]').last.click()
        check('cancel keeps dirty form',p.locator('#order-form [name=title]').input_value()=='Не сохранять')
        p.keyboard.press('Escape');p.locator('#confirm-accept').click()
        check('confirmed discard closes order',not p.locator('#order-dialog').is_visible())
        active_text(p,'[data-open="OP-1048"] .card-title','Комплект / новая версия','saved title retained')
        # Set valid dependency, then try cycle through real UI.
        open_order(p,'OP-1048');p.locator('#order-form [name=dependency][value="OP-1042"]').check();p.locator('#order-form button[type=submit]').click();close_order(p)
        open_order(p,'OP-1042');p.locator('#order-form [name=dependency][value="OP-1048"]').check();p.locator('#order-form button[type=submit]').click();active_text(p,'#form-error','Циклическая','UI rejects indirect cycle')
        p.locator('#order-form [name=dependency][value="OP-1048"]').uncheck();p.locator('#order-form button[type=submit]').click();close_order(p)
        p.locator('.navigation [data-view="registry"]').click();count(p,'tbody tr',16,'registry agrees with board')
        layout(p,'registry desktop');snapshot(p,'registry-1440.png')
        p.locator('.navigation [data-view="analytics"]').click();check('analytics view rendered',p.locator('#analytics-view').is_visible());active_text(p,'.donut-inner','25%','analytics reflects 4/16 done');layout(p,'analytics desktop');snapshot(p,'analytics-1440.png')
        p.reload();check('deep view preserved via hash',p.locator('#analytics-view').is_visible());active_text(p,'.donut-inner','25%','local storage survived reload')
        p.locator('#data-top').click();check('data modal visible',p.locator('#data-dialog').is_visible())
        with p.expect_download() as download:
            p.locator('#export-json').click()
        jpath=out/'export.json';download.value.save_as(str(jpath));raw=json.loads(jpath.read_text())
        check('JSON actual download contains edited records',len(raw['orders'])==16 and any(o['id']=='OP-1048' and o['title']=='Комплект / новая версия' for o in raw['orders']))
        with p.expect_download() as download:
            p.locator('#export-csv').click()
        cpath=out/'export.csv';download.value.save_as(str(cpath));rows=list(csv.reader(io.StringIO(cpath.read_text(encoding='utf-8-sig')),delimiter=';'))
        check('CSV actual download contains 16 records',len(rows)==17 and rows[0][0]=='Номер')
        p.locator('#import-file').set_input_files({'name':'broken.json','mimeType':'application/json','buffer':b'{broken'})
        p.locator('#import-preview .error').wait_for();check('invalid JSON never offers replacing data',not p.locator('#import-confirm').is_visible())
        raw['orders'][-1]['title']='<img src=nope onerror=window.bad=1>'
        p.locator('#import-file').set_input_files({'name':'copy.json','mimeType':'application/json','buffer':json.dumps(raw,ensure_ascii=False).encode()})
        p.locator('#import-confirm').wait_for();active_text(p,'#import-preview','16 заказов','valid preview shows count')
        p.locator('#import-confirm').click();check('replacement requires confirmation',p.locator('#confirm-dialog').is_visible())
        p.locator('#confirm-dialog [data-close=confirm-dialog]').last.click()
        check('cancel import keeps workspace',p.locator('#analytics-view').is_visible())
        p.locator('#import-confirm').click();p.locator('#confirm-accept').click();p.locator('#data-dialog').wait_for(state='hidden')
        active_text(p,'[data-open="OP-1048"] .card-title','<img src=nope','imported HTML is literal text')
        check('no malicious image node or script execution',p.locator('.card-title img').count()==0 and p.evaluate('window.bad===undefined'))
        p.reload();active_text(p,'[data-open="OP-1048"] .card-title','<img src=nope','imported copy persisted')
        open_order(p,'OP-1048');p.locator('#delete-order').click();p.locator('#confirm-accept').click();count(p,'[data-open="OP-1048"]',0,'leaf delete succeeds')
        p.locator('#data-top').click();p.locator('#reset-demo').click();p.locator('#confirm-dialog [data-close=confirm-dialog]').last.click()
        check('reset cancel keeps modal and current state',p.locator('#data-dialog').is_visible())
        p.locator('#reset-demo').click();p.locator('#confirm-accept').click();count(p,'.order-card',15,'reset restores exact fixture')
        check('demo label remains after reset',p.locator('.demo-label').is_visible())
        ctx.close()
        for w,h in [(320,740),(390,844),(768,1024),(1024,768),(1280,832)]:
            ctx=browser.new_context(viewport={'width':w,'height':h},locale='ru-RU',timezone_id='UTC',is_mobile=w<500,has_touch=w<500,accept_downloads=True,reduced_motion='reduce')
            p=ctx.new_page();observe(p,f'{w}px')
            p.goto(url);p.locator('.order-card').first.wait_for();p.evaluate('document.fonts.ready')
            layout(p,f'board {w}px');count(p,'.order-card',15,f'board {w}px initial count');metrics.append(metrics_of(p,w));snapshot(p,f'board-{w}.png')
            if w<=580:
                check(f'compact filter group {w}px',not p.locator('#filter-options').is_visible())
                p.locator('#mobile-filters').click();check(f'filter drawer is discoverable {w}px',p.locator('#filter-options').is_visible())
                p.locator('#urgency-filter').select_option('late');count(p,'.order-card',2,f'mobile filter action {w}px')
                p.locator('#reset-filters').click();p.locator('#mobile-filters').click()
            open_order(p,'OP-1042');dialog_layout(p,'#order-dialog',f'order drawer {w}px');check(f'blocked transition visible {w}px',p.locator('[data-transition="active"]').is_disabled());snapshot(p,f'drawer-{w}.png');close_order(p)
            p.locator('.navigation [data-view="registry"]').click();layout(p,f'registry {w}px');count(p,'tbody tr',15,f'registry {w}px count')
            p.locator('.navigation [data-view="analytics"]').click();layout(p,f'analytics {w}px');snapshot(p,f'analytics-{w}.png')
            if w<=840:check(f'data control labelled {w}px',p.locator('.data-top-label').is_visible())
            p.locator('#data-top').click();check(f'data modal {w}px visible',p.locator('#data-dialog').is_visible());dialog_layout(p,'#data-dialog',f'data modal {w}px');snapshot(p,f'data-{w}.png')
            p.locator('#data-dialog [data-close=data-dialog]').click()
            if w==390:
                p.locator('.navigation [data-view="board"]').tap()
                p.locator('[data-open="OP-1033"]').tap();p.locator('[data-transition="done"]').tap();close_order(p)
                active_text(p,'[data-open="OP-1042"] .card-link','Связи готовы','touch completion unblocks dependent')
                p.locator('[data-open="OP-1042"]').tap();p.locator('[data-transition="active"]').tap();close_order(p)
                count(p,'[data-lane="active"] [data-order="OP-1042"]',1,'touch dependent starts')
                p.locator('#data-top').tap()
                with p.expect_download() as touch_download:
                    p.locator('#export-json').tap()
                touch_file=out/'touch-export.json';touch_download.value.save_as(str(touch_file))
                touch_state=json.loads(touch_file.read_text())
                check('touch JSON export preserves dependent status',next(o for o in touch_state['orders'] if o['id']=='OP-1042')['status']=='active')
                p.locator('#data-dialog [data-close=data-dialog]').tap()
            ctx.close()
        check('no page errors, console errors, failed or external requests',not issues,issues)
        browser.close()
except Exception as e:
    issues.append({'test_exception':str(e)})
    raise
finally:
    s.shutdown()
    report={'engine':'Real headless Chromium; local HTTP /portfolio/ project prefix; software/headless desktop environment, simulated viewports not a physical device; uncompressed HTTP transfer size (network timings local only).','passed':sum(c['ok'] for c in checks),'total':len(checks),'checks':checks,'metrics':metrics,'issues':issues}
    (out/'browser-report.json').write_text(json.dumps(report,ensure_ascii=False,indent=2))
    print(json.dumps({k:v for k,v in report.items() if k!='checks'},ensure_ascii=False,indent=2))

#!/usr/bin/env python3
"""Independent regression and realistic boundary tests for the published entry point."""
from pathlib import Path
from http.server import SimpleHTTPRequestHandler,ThreadingHTTPServer
import argparse,functools,json,os,tempfile,threading,time
from urllib.parse import urlsplit
from playwright.sync_api import sync_playwright
ROOT=Path(__file__).resolve().parents[3]
parser=argparse.ArgumentParser()
parser.add_argument('--browser',default=os.getenv('CHROMIUM_EXECUTABLE'))
parser.add_argument('--out',type=Path,default=Path(tempfile.gettempdir())/'ops-audit-qa')
args=parser.parse_args();out=args.out.resolve();out.mkdir(parents=True,exist_ok=True)
class Handler(SimpleHTTPRequestHandler):
    def log_message(self,*a):pass
    def translate_path(self,path):
        u=urlsplit(path).path
        prefix='/portfolio/'
        return super().translate_path('/'+u[len(prefix):]) if u.startswith(prefix) else str(ROOT/'_missing_')
s=ThreadingHTTPServer(('127.0.0.1',0),functools.partial(Handler,directory=str(ROOT)));threading.Thread(target=s.serve_forever,daemon=True).start()
url=f'http://127.0.0.1:{s.server_port}/portfolio/web/operations-studio/'
origin=f'http://127.0.0.1:{s.server_port}'
checks=[];issues=[];metrics={}
def check(name,condition,detail=None):
    checks.append({'name':name,'ok':bool(condition),**({'detail':detail} if detail is not None else {})})
    print('PASS' if condition else 'FAIL',name,detail if detail is not None else '',flush=True)
    assert condition,name+str(detail)
def monitor(page,label):
    page.on('pageerror',lambda e:issues.append({'label':label,'error':str(e)}))
    page.on('console',lambda msg:issues.append({'label':label,'console':msg.text}) if msg.type=='error' else None)
    page.on('response',lambda r:issues.append({'label':label,'http':r.status,'url':r.url.replace(origin,'LOCAL')}) if r.status>=400 else None)
    page.on('request',lambda r:issues.append({'label':label,'external_request':r.url}) if not r.url.startswith(origin) and not r.url.startswith(('blob:','data:')) else None)
def new_order(p,title,client='Синтетический клиент',due='2027-12-21'):
    p.locator('#new-order').click();p.locator('[name=title]').fill(title);p.locator('[name=client]').fill(client);p.locator('[name=due]').fill(due);p.locator('#order-form button[type=submit]').click();p.locator('#order-dialog').wait_for(state='hidden')
def open_order(p,id):p.locator(f'[data-open="{id}"]').click();p.locator('#order-form').wait_for()
def close_order(p):p.locator('#order-dialog .drawer-head button').click();p.locator('#order-dialog').wait_for(state='hidden')
def export(p,name):
    p.locator('#data-top').click()
    with p.expect_download() as e:p.locator('#export-json').click()
    path=out/name;e.value.save_as(str(path));p.locator('#data-dialog [data-close=data-dialog]').click();return json.loads(path.read_text())
def snapshot(p,id):return p.evaluate("id=>JSON.parse(localStorage.getItem('orbital-ops-v1')).orders.find(o=>o.id===id)",id)
def layout(p,sel=None):
    if sel:return p.locator(sel).evaluate('e=>[e.scrollWidth,e.clientWidth]')
    return p.evaluate('()=>[document.documentElement.scrollWidth,innerWidth]')
def context(b,width,height,**kwargs):return b.new_context(viewport={'width':width,'height':height},reduced_motion='reduce',accept_downloads=True,**kwargs)
def title(p):return p.locator('#page-title').inner_text()
def read_export(p,file='export.json'):
    p.locator('#data-top').click()
    with p.expect_download() as e:p.locator('#export-json').click()
    path=out/file;e.value.save_as(str(path));p.locator('#data-dialog [data-close=data-dialog]').click()
    return json.loads(path.read_text()),path.stat().st_size
try:
 with sync_playwright() as pw:
    b=pw.chromium.launch(executable_path=args.browser,headless=True,args=['--no-sandbox','--no-zygote','--disable-dev-shm-usage'])
    c=context(b,1440,900);p=c.new_page();monitor(p,'navigation')
    for bad in ['constructor','__proto__','toString']:
        p.goto(url+'#'+bad);p.locator('.order-card').first.wait_for()
        check('malformed hash '+bad+' routes to canonical board',title(p)=='Диспетчерская' and p.locator('.nav-btn[aria-current=page]').count()==1 and p.evaluate('location.hash')=='#board')
    p.goto(url+'#board');p.locator('.navigation [data-view=registry]').click();p.locator('.navigation [data-view=analytics]').click()
    p.go_back();p.wait_for_function("document.querySelector('#page-title').textContent==='Реестр заказов'")
    check('browser back restores registry state',p.locator('tbody tr').count()==15)
    p.go_forward();p.wait_for_function("document.querySelector('#page-title').textContent==='Аналитика'")
    check('browser forward restores analytics state',p.locator('#analytics-view').is_visible())
    p.locator('.navigation [data-view=board]').click();new_order(p,'Первый заказ')
    p.locator('[data-open=OP-1048]').wait_for();d=p.locator('[data-open=OP-1048] .card-date')
    check('cross-year due date includes 2027 visible and in title','2027' in d.inner_text() and '2027' in d.get_attribute('title'))
    q=c.new_page();monitor(q,'second tab');q.goto(url);open_order(q,'OP-1048');q.locator('[name=title]').fill('Из другой вкладки');q.locator('#order-form button[type=submit]').click();close_order(q)
    p.locator('#storage-warning').wait_for()
    check('storage event is visible before a stale write','Другая вкладка' in p.locator('#storage-warning').inner_text())
    open_order(p,'OP-1048');p.locator('[name=client]').fill('Клиент из первой вкладки');p.locator('#order-form button[type=submit]').click()
    check('drawer warns that stale update is in memory','в памяти' in p.locator('#order-dialog .import-status').inner_text() and 'Другая вкладка' in p.locator('#order-dialog [data-storage-message]').inner_text())
    saved=snapshot(p,'OP-1048')
    check('newer persisted copy not overwritten',saved['title']=='Из другой вкладки' and saved['client']=='Синтетический клиент')
    close_order(p)
    local,_=read_export(p,'conflicting-local.json')
    o=next(x for x in local['orders'] if x['id']=='OP-1048')
    check('conflicting in-memory copy still downloadable',o['title']=='Первый заказ' and o['client']=='Клиент из первой вкладки')
    p.locator('#storage-warning [data-load-saved]').click();p.locator('#confirm-dialog [data-close=confirm-dialog]').last.click()
    check('cancel recovery leaves conflicting workspace intact','Первый заказ' in p.locator('[data-open=OP-1048]').inner_text())
    p.locator('#storage-warning [data-load-saved]').click();p.locator('#confirm-accept').click()
    check('explicit recovery loads latest saved data and clears warning','Из другой вкладки' in p.locator('[data-open=OP-1048]').inner_text() and not p.locator('#storage-warning').is_visible())
    open_order(p,'OP-1048');p.locator('#delete-order').click();p.locator('#confirm-accept').click();p.locator('#order-dialog').wait_for(state='hidden')
    new_order(p,'После удаления')
    check('deleted order number not reused',p.locator('[data-open=OP-1049]').count()==1 and p.locator('[data-open=OP-1048]').count()==0)
    c.close()
    # Long permitted input at 320px and 200%-equivalent viewport.
    for width,height,scale in [(320,740,1),(390,844,1),(720,450,2),(768,1024,1),(1440,900,1)]:
        c=context(b,width,height,device_scale_factor=scale,is_mobile=width<500,has_touch=width<500);p=c.new_page();monitor(p,f'long {width} dpr={scale}');p.goto(url)
        new_order(p,'Ж'*100,'Ж'*70)
        open_order(p,'OP-1048')
        d=layout(p,'#order-dialog');check(f'100/70-character unbroken input dialog {width}',d[0]<=d[1]+1,d)
        check(f'current stage explicit for assistive tech {width}',p.locator('.stepper [aria-current=step]').count()==1)
        if width==320:p.screenshot(path=str(out/'ops-long-320.png'),animations='disabled')
        # Find one dependency by search then hide it; checked value must survive.
        p.locator('#dep-search').fill('OP-1042')
        check(f'dependency filter matches and preserves clean form focus {width}',p.locator('.dep-option:visible').count()==1 and p.locator('#dep-search').evaluate('e=>e===document.activeElement') and p.locator('[data-transition=active]').is_enabled())
        p.locator('.dep-option:visible input').check()
        p.locator('#dep-search').fill('OP-1033')
        check(f'checked hidden dependency still counted {width}',p.locator('#dep-count').inner_text()=='1 / 40 выбрано')
        p.locator('#order-form button[type=submit]').click();close_order(p)
        check(f'filtered checked dependency persisted {width}',snapshot(p,'OP-1048')['dependencies']==['OP-1042'])
        for view in ['board','registry','analytics']:
            p.locator('.navigation [data-view='+view+']').click()
            d=layout(p);check(f'long input {view} no page overflow {width} DPR{scale}',d[0]<=d[1]+1,d)
        c.close()
    # Import valid maximum-length multibyte data, actual file control and reload.
    c=context(b,1440,900);p=c.new_page();monitor(p,'max dataset');p.goto(url)
    raw={'version':1,'referenceDate':'2026-12-21','orders':[{'id':'OP-'+str(10000+i),'title':'漢'*100,'client':'漢'*70,'description':'漢'*1500,'department':'Производство','owner':'mk','due':'2027-12-21','estimate':40,'priority':'normal','status':'queued','dependencies':['OP-'+str(10000+i-j-1) for j in range(min(i,40))]} for i in range(200)],'events':[]}
    payload=json.dumps(raw,ensure_ascii=False,indent=2).encode()
    check('maximum multilingual snapshot exceeds old 1MiB gate but fits new 2MiB gate',1024*1024<len(payload)<2*1024*1024,len(payload))
    p.locator('#data-top').click();p.locator('#import-file').set_input_files({'name':'max.json','mimeType':'application/json','buffer':payload})
    p.locator('#import-confirm').wait_for();p.locator('#import-confirm').click();p.locator('#confirm-accept').click();p.locator('#data-dialog').wait_for(state='hidden')
    check('max valid file imported through actual chooser',p.locator('.order-card').count()==200)
    check('new-order control explains limit before input',p.locator('#new-order').is_disabled() and 'Лимит' in p.locator('#new-order').inner_text())
    p.reload();p.locator('.order-card').first.wait_for()
    check('maximum multibyte copy survives real reload',p.locator('.order-card').count()==200 and not p.locator('#storage-warning').is_visible())
    metrics['max_dataset']={'orders':200,'bytes_after_reload':p.evaluate("new TextEncoder().encode(localStorage.getItem('orbital-ops-v1')).length"),'dcl_ms':p.evaluate("performance.getEntriesByType('navigation')[0].domContentLoadedEventEnd")}
    t=time.perf_counter();p.locator('#search').fill('OP-10199');p.wait_for_function("document.querySelectorAll('.order-card').length===1")
    metrics['max_dataset']['search_automation_ms']=round((time.perf_counter()-t)*1000,1)
    check('max dataset search filters unambiguously',p.locator('[data-open=OP-10199]').count()==1)
    open_order(p,'OP-10199')
    p.locator('#dep-search').fill('OP-10000')
    p.locator('.dep-option:visible input').click()
    check('41st dependency rejected by real control',p.locator('#dep-count').inner_text()=='40 / 40 выбрано' and not p.locator('.dep-option:visible input').is_checked() and p.locator('#form-error').is_visible())
    p.locator('#dep-search').fill('OP-10198')
    p.locator('.dep-option:visible input').uncheck()
    check('valid subsequent dependency edit clears error',not p.locator('#form-error').is_visible() and p.locator('#dep-count').inner_text()=='39 / 40 выбрано')
    # Discard this stress edit so maximum export stays identical.
    p.keyboard.press('Escape');p.locator('#confirm-accept').click();p.locator('#order-dialog').wait_for(state='hidden')
    p.locator('#search').fill('');p.locator('.navigation [data-view=registry]').click()
    check('max 200-row registry rendered',p.locator('tbody tr').count()==200)
    exp,n=read_export(p,'maximum-export.json');check('actual max JSON export preserves all string and graph data',exp['orders']==raw['orders'] and n<=2*1024*1024,n)
    c.close()
    c=context(b,390,844);p=c.new_page();monitor(p,'no storage')
    p.add_init_script("Object.defineProperty(window,'localStorage',{get(){throw new DOMException('Denied','SecurityError')}})")
    p.goto(url);new_order(p,'Временный заказ')
    check('denied local storage warns and memory remains usable',p.locator('#storage-warning').is_visible() and p.locator('[data-open=OP-1048]').count()==1)
    exp,_=read_export(p,'memory-only.json');check('memory-only copy actually downloadable',any(o['title']=='Временный заказ' for o in exp['orders']))
    c.close()
    check('no uncaught page/console/HTTP/external errors',not issues,issues);b.close()
except Exception as e:
 issues.append({'exception':str(e)});raise
finally:
 s.shutdown()
 report={'engine':'Chromium local project-prefix, emulated viewports and DPR (720 CSS px/DPR 2 is 1440 physical at 200% equivalent, not native browser zoom).','passed':sum(x['ok'] for x in checks),'total':len(checks),'checks':checks,'metrics':metrics,'issues':issues}
 (out/'audit-browser.json').write_text(json.dumps(report,ensure_ascii=False,indent=2));print(json.dumps({k:v for k,v in report.items() if k!='checks'},ensure_ascii=False,indent=2))

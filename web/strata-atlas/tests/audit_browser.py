#!/usr/bin/env python3
"""Independent regression for real cutaway and schematic interaction."""
from pathlib import Path
from http.server import SimpleHTTPRequestHandler,ThreadingHTTPServer
import argparse,functools,hashlib,json,os,tempfile,threading,time
from urllib.parse import urlsplit,parse_qs
from playwright.sync_api import sync_playwright
ROOT=Path(__file__).resolve().parents[3]
parser=argparse.ArgumentParser()
parser.add_argument('--browser',default=os.getenv('CHROMIUM_EXECUTABLE'))
parser.add_argument('--out',type=Path,default=Path(tempfile.gettempdir())/'strata-audit-qa')
args=parser.parse_args();out=args.out.resolve();out.mkdir(parents=True,exist_ok=True)
class Handler(SimpleHTTPRequestHandler):
    def log_message(self,*a):pass
    def translate_path(self,path):
        u=urlsplit(path).path
        prefix='/portfolio/'
        return super().translate_path('/'+u[len(prefix):]) if u.startswith(prefix) else str(ROOT/'_missing_')
s=ThreadingHTTPServer(('127.0.0.1',0),functools.partial(Handler,directory=str(ROOT)));threading.Thread(target=s.serve_forever,daemon=True).start()
url=f'http://127.0.0.1:{s.server_port}/portfolio/web/strata-atlas/'
origin=f'http://127.0.0.1:{s.server_port}';checks=[];issues=[];metrics={}
def check(name,condition,detail=None):
    checks.append({'name':name,'ok':bool(condition),**({'detail':detail} if detail is not None else {})})
    print('PASS' if condition else 'FAIL',name,detail if detail is not None else '',flush=True)
    assert condition,name+str(detail)
def monitor(page,label,webgl_fail=False):
    page.on('pageerror',lambda e:issues.append({'label':label,'error':str(e)}))
    page.on('console',lambda msg:issues.append({'label':label,'console':msg.text}) if msg.type=='error' and not (webgl_fail and ('WebGL' in msg.text or 'webgl' in msg.text)) else None)
    page.on('response',lambda r:issues.append({'label':label,'http':r.status,'url':r.url.replace(origin,'LOCAL')}) if r.status>=400 else None)
    page.on('request',lambda r:issues.append({'label':label,'external_request':r.url}) if not r.url.startswith(origin) and not r.url.startswith(('blob:','data:')) else None)
def ready(p):
    p.locator('#stage').scroll_into_view_if_needed();p.wait_for_function("document.querySelector('#stage').dataset.ready==='true'",timeout=25000)
def data(p):return p.locator('#stage').evaluate('e=>({...e.dataset})')
def scene(p,l,r,m):
    p.wait_for_function("([l,r,m])=>{const s=document.querySelector('#stage').dataset;return s.level===l&&s.room===r&&s.mode===m}",arg=[l,r,m])
def frame(p):return hashlib.sha256(p.locator('#stage').screenshot(animations='disabled')).hexdigest()
def select(p,id,room='living'):
    p.locator(f'button[data-level={id}]').click();p.locator(f'button[data-room={room}]').click()
def overflow(p):return p.evaluate('()=>[document.documentElement.scrollWidth,innerWidth]')
def context(b,w,h,**kw):return b.new_context(viewport={'width':w,'height':h},reduced_motion='reduce',accept_downloads=True,**kw)
fail_webgl="""const orig=HTMLCanvasElement.prototype.getContext;HTMLCanvasElement.prototype.getContext=function(t,...a){if(t==='webgl'||t==='webgl2'||t==='experimental-webgl')return null;return orig.call(this,t,...a)}"""
try:
 with sync_playwright() as pw:
    b=pw.chromium.launch(executable_path=args.browser,headless=True,args=['--no-sandbox','--no-zygote','--disable-dev-shm-usage','--use-gl=angle','--use-angle=swiftshader','--enable-unsafe-swiftshader','--in-process-gpu'])
    c=context(b,1440,900);c.grant_permissions(['clipboard-read','clipboard-write'],origin=origin)
    p=c.new_page();monitor(p,'deep link')
    q='?level=sky&room=bedroom2&mode=floor&bedrooms=2&source=audit#explorer'
    p.goto(url+q);ready(p);scene(p,'sky','bedroom2','floor')
    check('deep URL restores real WebGL room, floor and filter',p.locator('[data-card]').count()==2 and p.locator('button[data-room=bedroom2]').get_attribute('aria-pressed')=='true')
    p.reload();ready(p);scene(p,'sky','bedroom2','floor')
    check('reload retains exact room not default Garden',p.locator('#unit-title').inner_text()=='03 / Sky' and 'Спальня 2' in p.locator('#room-detail').inner_text())
    p.locator('#add-current').click();check('local selection not serialized in link','selection' not in parse_qs(urlsplit(p.url).query))
    p.locator('#share-view').click()
    p.wait_for_function("document.querySelector('#share-view').textContent.includes('Скопировано')",timeout=5000)
    shared=p.evaluate('navigator.clipboard.readText()');parts=urlsplit(shared);qs=parse_qs(parts.query)
    check('real clipboard share link retains view and original query, anchors explorer',parts.fragment=='explorer' and qs.get('level')==['sky'] and qs.get('room')==['bedroom2'] and qs.get('source')==['audit'])
    old=frame(p);prev=int(data(p)['frames']);p.locator('#rotate-left').click()
    p.wait_for_function("n=>Number(document.querySelector('#stage').dataset.frames)>n",arg=prev)
    check('discrete rotate button changes actual rendered frame',frame(p)!=old)
    p.locator('#stage').focus();old=frame(p);p.keyboard.press('ArrowRight')
    p.wait_for_timeout(180);check('keyboard remains alternative for rotation',frame(p)!=old)
    # Force genuine context-loss event when extension available; not synthetic DOM status only.
    has=p.evaluate("""()=>{const c=document.querySelector('#canvas-host canvas'),gl=c.getContext('webgl2'),ext=gl?.getExtension('WEBGL_lose_context');if(!ext)return false;ext.loseContext();return true}""")
    check('software WebGL exposes genuine context-loss extension',has)
    p.wait_for_function("document.querySelector('#stage').classList.contains('fallback')")
    check('context loss removes canvas and exposes coherent 2D plan with focus',p.locator('canvas').count()==0 and p.locator('#plan-fallback svg').is_visible() and p.locator('#toggle-3d').evaluate('e=>e===document.activeElement'))
    p.locator('#plan-fallback [data-plan-room=kitchen]').click()
    check('direct 2D room click selects canonical room',p.locator('button[data-room=kitchen]').get_attribute('aria-pressed')=='true' and 'room=kitchen' in p.url)
    p.locator('#toggle-3d').click();ready(p);scene(p,'sky','kitchen','floor')
    check('retry after actual context loss has one fresh canvas',p.locator('canvas').count()==1)
    for i in range(3):
        p.locator('#toggle-3d').click();check('manual 2D no canvas / rotation controls '+str(i),p.locator('canvas').count()==0 and not p.locator('#rotate-actions').is_visible())
        p.locator('#toggle-3d').click();ready(p);scene(p,'sky','kitchen','floor')
        check('3D recreation one canvas '+str(i),p.locator('canvas').count()==1)
    p.wait_for_timeout(250);idle=int(data(p)['frames']);p.wait_for_timeout(500);check('no continuous render loop after repeated toggle',int(data(p)['frames'])==idle)
    p.screenshot(path=str(out/'desktop-sky-view.png'),animations='disabled');c.close()
    # Sequential cross-tab selection must not discard other tab's change.
    c=context(b,1440,900);p=c.new_page();monitor(p,'selection tab A');p.goto(url);p.locator('#add-current').click()
    q=c.new_page();monitor(q,'selection tab B');q.goto(url);select(q,'sky');q.locator('#add-current').click()
    p.wait_for_function("document.querySelector('#selection-count').textContent==='2'")
    select(p,'canopy');p.locator('#add-current').click()
    q.wait_for_function("document.querySelector('#selection-count').textContent==='3'")
    check('sequential edits across tabs retain all 3 residences',p.evaluate("JSON.parse(localStorage.getItem('strata-atlas.selection.v1'))")==['garden','sky','canopy'])
    q.locator('[data-remove=sky]').click();p.wait_for_function("document.querySelector('#selection-count').textContent==='2'")
    check('removal synchronizes to other tab',p.locator('[data-remove=sky]').count()==0)
    with p.expect_download() as e:p.locator('#download').click()
    f=out/'brief.txt';e.value.save_as(str(f));text=f.read_text()
    check('actual shared brief excludes removed Sky and contains updated selection','Garden' in text and 'Canopy' in text and 'Sky' not in text)
    c.close()
    # Actual no-WebGL / mobile, pointer plan, and two storage-denial paths.
    for width,height,scale,touch in [(320,740,1,True),(390,844,1,True),(720,450,2,False),(768,1024,1,False)]:
        c=context(b,width,height,device_scale_factor=scale,is_mobile=touch,has_touch=touch)
        p=c.new_page();monitor(p,f'fallback {width}',True)
        p.add_init_script(fail_webgl+";Object.defineProperty(navigator,'clipboard',{value:{writeText(){return Promise.reject(new Error('blocked'))}}})")
        p.goto(url+'?level=sky&mode=floor');p.locator('#stage').scroll_into_view_if_needed();p.wait_for_function("document.querySelector('#stage').dataset.error")
        room=p.locator('#plan-fallback [data-plan-room=bath]')
        if touch:room.tap()
        else:room.click()
        check(f'direct schematic selection at {width}px/DPR{scale}',p.locator('button[data-room=bath]').get_attribute('aria-pressed')=='true')
        d=overflow(p);check(f'fallback plan no overflow {width}px/DPR{scale}',d[0]<=d[1]+1,d)
        p.locator('#share-view').click();p.locator('#share-url').wait_for()
        check(f'clipboard denied exposes selectable link {width}',p.locator('#share-url').input_value().endswith('#explorer') and p.locator('#share-url').evaluate('e=>e===document.activeElement'))
        p.locator('#add-current').click()
        with p.expect_download() as e:p.locator('#download').click()
        f=out/f'brief-{width}.txt';e.value.save_as(str(f));check(f'fallback downloads selected Sky {width}', 'Sky' in f.read_text())
        if width==320:p.locator('#explorer').screenshot(path=str(out/'mobile-plan-320.png'),animations='disabled')
        c.close()
    for failure in ["Object.defineProperty(window,'localStorage',{get(){throw new DOMException('Denied','SecurityError')}})", "Storage.prototype.setItem=function(){throw new DOMException('Quota','QuotaExceededError')}"]:
        c=context(b,390,844,is_mobile=True,has_touch=True);p=c.new_page();monitor(p,'memory-only',True)
        p.add_init_script(fail_webgl+';'+failure);p.goto(url)
        p.locator('#add-current').click();select(p,'sky');p.locator('#add-current').click()
        check('storage denial clearly warns and retains both in-memory selections '+('read' if 'get()' in failure else 'write'),p.locator('#selection-count').inner_text()=='2' and p.locator('#selection-status').is_visible())
        with p.expect_download() as e:p.locator('#download').click()
        f=out/('memory-read.txt' if 'get()' in failure else 'memory-write.txt');e.value.save_as(str(f))
        check('memory-only brief downloadable after two selections','Garden' in f.read_text() and 'Sky' in f.read_text())
        c.close()
    # Legacy browser without ResizeObserver: real renderer listens to window resize.
    c=context(b,768,1024);p=c.new_page();monitor(p,'legacy observer fallback')
    p.add_init_script("delete window.IntersectionObserver;delete window.ResizeObserver")
    p.goto(url);ready(p);before=p.locator('canvas').evaluate('c=>[c.width,c.height]');p.set_viewport_size({'width':390,'height':844});p.wait_for_timeout(500);after=p.locator('canvas').evaluate('c=>[c.width,c.height]')
    check('no observer APIs: real canvas resizes on window resize',before!=after,{'before':before,'after':after})
    c.close()
    # Small viewport above fold verifies expensive 3D modules are not requested before nearing stage.
    c=context(b,320,480,is_mobile=True,has_touch=True);p=c.new_page();monitor(p,'lazy loading')
    p.goto(url,wait_until='load');p.wait_for_timeout(120)
    lazy=p.evaluate("()=>({scene:performance.getEntriesByType('resource').some(r=>r.name.endsWith('/scene.mjs')),top:document.querySelector('#stage').getBoundingClientRect().top,height:innerHeight})")
    check('small viewport initially above 3D threshold and no module fetched',lazy['top']>lazy['height']+180 and not lazy['scene'],lazy)
    ready(p);metrics['lazy_activation_ms']=float(data(p)['loadMs'])
    check('scroll activates actual 3D',p.locator('canvas').count()==1 and int(data(p)['triangles'])>10000)
    c.close()
    check('no uncaught page/HTTP/external errors; forced WebGL creation failure expected',not issues,issues);b.close()
except Exception as e:
 issues.append({'exception':str(e)});raise
finally:
 s.shutdown()
 report={'engine':'Local Chromium / SwiftShader, project-prefix; emulated viewport and DPR (720 CSS px/DPR 2 is 1440 physical at 200% equivalent, not native browser zoom).','passed':sum(x['ok'] for x in checks),'total':len(checks),'checks':checks,'metrics':metrics,'issues':issues}
 (out/'audit-browser.json').write_text(json.dumps(report,ensure_ascii=False,indent=2));print(json.dumps({k:v for k,v in report.items() if k!='checks'},ensure_ascii=False,indent=2))

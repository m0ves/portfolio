"""Reproducible browser regression for both CAD showcase viewers.

Run in a checkout with Python Playwright and a Chromium executable. Optional
local axe-core 4.x script extends the test; no third-party calls or browser
dependencies are downloaded. The output folder is explicitly supplied.
"""
from pathlib import Path
from http.server import SimpleHTTPRequestHandler,ThreadingHTTPServer
import argparse,functools,threading,json,time,hashlib
from urllib.parse import urlsplit
from playwright.sync_api import sync_playwright
ROOT=Path(__file__).resolve().parents[3]
parser=argparse.ArgumentParser()
parser.add_argument("--browser",required=True)
parser.add_argument("--out",type=Path,required=True)
parser.add_argument("--case",choices=("parametric-enclosure","parametric-workshop"),help="single-case rerun")
parser.add_argument("--axe",type=Path,help="local axe-core minified script")
args=parser.parse_args();OUT=args.out.resolve();OUT.mkdir(parents=True,exist_ok=True)
FLAGS=['--no-sandbox','--no-zygote','--disable-dev-shm-usage','--use-gl=angle','--use-angle=swiftshader','--enable-unsafe-swiftshader','--ignore-gpu-blocklist']
class Handler(SimpleHTTPRequestHandler):
    def log_message(self,*a):pass
    def translate_path(self,path):
        p=urlsplit(path).path
        if not p.startswith('/portfolio/'):return str(ROOT/'__not_found__')
        return super().translate_path('/'+p[len('/portfolio/'):])
server=ThreadingHTTPServer(('127.0.0.1',0),functools.partial(Handler,directory=str(ROOT)))
threading.Thread(target=server.serve_forever,daemon=True).start()
BASE=f'http://127.0.0.1:{server.server_port}/portfolio/'
report={'passed':True,'environment':'Local HTTP project prefix; software Chromium WebGL; widths emulate viewport reflow, not physical devices or actual 200% browser zoom','axe_executed':bool(args.axe),'cases':{}}
def check(rec,name,condition,detail=None):
    rec.append({'name':name,'pass':bool(condition),'detail':detail})
    assert condition,name
def scan(page,rec,label):
    if not args.axe:return
    page.add_script_tag(path=str(args.axe))
    data=page.evaluate("async ()=>{const r=await axe.run(document,{runOnly:{type:'tag',values:['wcag2a','wcag2aa','wcag21a','wcag21aa']}});return r.violations.map(v=>({id:v.id,impact:v.impact,nodes:v.nodes.map(n=>({target:n.target,summary:n.failureSummary}))}))}")
    check(rec,label+' axe WCAG A/AA automatic scan',data==[],data)
def screenshot_hash(locator):return hashlib.sha256(locator.screenshot()).hexdigest()
try:
 with sync_playwright() as pw:
  for case,keys,dl,viewport,poster,zipname in (
    ('parametric-enclosure',['compact','service','wide'],'#download-step','#viewport','#model-image','benchcase-source.zip'),
    ('parametric-workshop',['drawer38','service50','bench44'],'#step-link','#canvas-host','#poster','gridform-source.zip')):
   if args.case and args.case!=case: continue
   bc=case.endswith('enclosure');default=keys[-1]
   ready="()=>document.querySelector('#viewport').dataset.state==='ready'" if bc else "()=>document.querySelector('#stage-status').textContent==='Геометрия CAD / 3D'"
   fallback="()=>document.querySelector('#viewport').dataset.state==='fallback'" if bc else "()=>document.querySelector('#view-help').textContent.includes('недоступно')"
   url=BASE+'engineering/'+case+'/'
   rec=[];report['cases'][case]=rec
   browser=pw.chromium.launch(executable_path=args.browser,headless=True,args=FLAGS)
   for width in (320,390,720,1440):
    page=browser.new_page(viewport={'width':width,'height':900},is_mobile=width<500,has_touch=width<500,accept_downloads=True,reduced_motion='reduce')
    errors=[];requests=[];bad=[]
    page.on('pageerror',lambda e: errors.append(str(e)))
    page.on('request',lambda r:requests.append(r.url))
    page.on('response',lambda r:bad.append([r.status,r.url]) if r.status>=400 else None)
    page.goto(url,wait_until='networkidle')
    check(rec,f'{width}px no initial GLB request',not any(x.endswith('.glb') for x in requests))
    check(rec,f'{width}px photo width',page.evaluate('document.documentElement.scrollWidth===document.documentElement.clientWidth'))
    scan(page,rec,f'{width}px photo')
    for key in keys:
     page.locator(f'[data-case="{key}"]').focus();page.keyboard.press('Enter')
     href=page.locator(dl).get_attribute('href')
     check(rec,f'{width}px select {key}',key in href and page.locator(f'[data-case="{key}"]').get_attribute('aria-pressed')=='true')
     with page.expect_download() as downloaded:page.locator(dl).click()
     check(rec,f'{width}px {key} STEP exact bytes',Path(downloaded.value.path()).read_bytes()==(ROOT/'engineering'/case/href).read_bytes())
    # Shareable URL follows chosen variant and survives reload.
    page.locator(f'[data-case="{keys[0]}"]').click();page.reload(wait_until='networkidle')
    check(rec,f'{width}px deep link reload',keys[0] in page.locator(dl).get_attribute('href') and ('variant='+keys[0]) in page.url)
    page.locator('#toggle-3d').click();page.wait_for_function(ready,timeout=20000)
    check(rec,f'{width}px actual 3D canvas and live WebGL',page.locator('canvas').count()==1 and not page.locator('canvas').evaluate("c=>c.getContext('webgl2').isContextLost()"))
    check(rec,f'{width}px 3D width',page.evaluate('document.documentElement.scrollWidth===document.documentElement.clientWidth'))
    scan(page,rec,f'{width}px 3D')
    canvas=page.locator('canvas');canvas.scroll_into_view_if_needed();canvas.screenshot(path=str(OUT/f'{case}-{width}-assembled.png'))
    # Compare actual rendered pixels, not labels, after keyboard orbit.
    original=screenshot_hash(canvas);page.locator(viewport if bc else 'canvas').focus();page.keyboard.press('ArrowRight');page.wait_for_timeout(200)
    check(rec,f'{width}px keyboard orbit changes canvas pixels',screenshot_hash(canvas)!=original)
    page.locator('#explode').focus();page.keyboard.press('End');page.wait_for_timeout(200)
    check(rec,f'{width}px explode reached 100%',page.locator('#explode').input_value()=='100')
    page.locator(viewport).screenshot(path=str(OUT/f'{case}-{width}-exploded.png'))
    if width==1440:
     href=page.locator(f'a[href="{zipname}"]').first.get_attribute('href')
     r=page.request.get(url+href)
     check(rec,'source ZIP is byte-identical download',r.status==200 and r.body()==(ROOT/'engineering'/case/zipname).read_bytes())
     # Force actual context loss, verify retry does not reuse lost renderer.
     page.evaluate("()=>{const c=document.querySelector('canvas'), gl=c.getContext('webgl2');gl.getExtension('WEBGL_lose_context').loseContext();}")
     loss="()=>document.querySelector('#viewport').dataset.state==='fallback'" if bc else "()=>document.querySelector('#view-help').textContent.includes('Контекст WebGL потерян')"
     page.wait_for_function(loss)
     check(rec,'context lost releases canvas and restores poster',page.locator('canvas').count()==0 and page.locator(poster).is_visible())
     page.locator('#toggle-3d').click();page.wait_for_function(ready,timeout=20000)
     check(rec,'context retry new working context',not page.locator('canvas').evaluate("c=>c.getContext('webgl2').isContextLost()"))
     # Simulate the documented persisted pagehide event, not an actual BFCache traversal.
     page.evaluate("()=>dispatchEvent(new PageTransitionEvent('pagehide',{persisted:true}))")
     check(rec,'persisted pagehide fixtures restore usable static view',page.locator('canvas').count()==0 and page.locator(poster).is_visible() and page.locator('#toggle-3d').get_attribute('aria-expanded')=='false')
    else:
     page.locator('#toggle-3d').click()
     check(rec,f'{width}px ordinary close releases canvas',page.locator('canvas').count()==0 and page.locator(poster).is_visible())
    check(rec,f'{width}px no unexpected JS/HTTP errors',not errors and not bad,[errors,bad])
    page.close()
   # Deterministic delayed response: cancellation while GLB request is pending.
   page=browser.new_page(viewport={'width':1000,'height':850});pending=[]
   page.route('**/assembly.glb',lambda route:pending.append(route))
   page.goto(url,wait_until='networkidle');page.locator('#toggle-3d').click()
   for _ in range(50):
    if pending:break
    page.wait_for_timeout(100)
   check(rec,'delayed GLB request actually observed',bool(pending))
   page.locator('#toggle-3d').click()
   check(rec,'cancel during real pending load restores poster',page.locator(poster).is_visible() and page.locator('canvas').count()==0 and page.locator('#toggle-3d').get_attribute('aria-expanded')=='false')
   for route in pending:route.abort()
   page.close()
   # Older pending GLB response must not supersede a newer ready variant.
   page=browser.new_page(viewport={'width':1000,'height':850});pending=[]
   page.route('**/'+default+'/assembly.glb',lambda route:pending.append(route))
   page.goto(url,wait_until='networkidle');page.locator('#toggle-3d').click()
   for _ in range(50):
    if pending:break
    page.wait_for_timeout(100)
   check(rec,'first variant request held for race test',bool(pending))
   page.locator(f'[data-case="{keys[0]}"]').click();page.wait_for_function(ready,timeout=20000)
   check(rec,'new variant visible while old request hangs',keys[0] in page.locator(dl).get_attribute('href'))
   for route in pending: route.abort()
   page.wait_for_timeout(500)
   check(rec,'old request failure did not replace ready variant',page.locator('canvas').is_visible() and keys[0] in page.locator(dl).get_attribute('href'))
   page.close()
   # No timeout is shortened for the test: real 12s UI deadline.
   page=browser.new_page(viewport={'width':1000,'height':850});pending=[]
   page.route('**/assembly.glb',lambda route:pending.append(route))
   page.goto(url,wait_until='networkidle');start=time.monotonic();page.locator('#toggle-3d').click()
   page.wait_for_function("()=>document.body.innerText.includes('3D не загрузилась за 12 секунд')",timeout=18000)
   elapsed=round(time.monotonic()-start,3)
   check(rec,'12-second live request deadline restores poster',bool(pending) and elapsed>=11 and page.locator(poster).is_visible() and page.locator('canvas').count()==0,elapsed)
   for route in pending:route.abort()
   page.close();browser.close()
   browser=pw.chromium.launch(executable_path=args.browser,headless=True,args=FLAGS+['--disable-webgl','--disable-webgl2'])
   page=browser.new_page(viewport={'width':390,'height':844},is_mobile=True,has_touch=True);page.goto(url,wait_until='networkidle')
   page.locator('#toggle-3d').click();page.wait_for_function(fallback,timeout=18000)
   check(rec,'WebGL disabled graceful fallback',page.locator(poster).is_visible() and page.locator('canvas').count()==0 and page.locator(dl).get_attribute('href').endswith('.step'))
   page.close();browser.close()
   print(case,len(rec),'assertions PASS',flush=True)
except Exception as error:
 report['passed']=False;report['failure']=str(error);raise
finally:
 report['assertions']=sum(len(x) for x in report['cases'].values())
 (OUT/'audit-viewers.json').write_text(json.dumps(report,indent=2,ensure_ascii=False)+'\n')
 server.shutdown()

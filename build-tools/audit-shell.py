#!/usr/bin/env python3
"""Measure the public portfolio shell at a local GitHub Pages prefix.
Optional axe-core 4.10.3 is injected from a separately installed test dependency.
No external requests permitted; the metrics describe localhost + Chrome emulation only.
"""
import argparse, functools, json, os, threading, time
from http.server import SimpleHTTPRequestHandler,ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit
from playwright.sync_api import sync_playwright
ROOT=Path(__file__).resolve().parents[1]
P=argparse.ArgumentParser()
P.add_argument('--root',type=Path,default=ROOT)
P.add_argument('--out',type=Path,required=True)
P.add_argument('--browser',default=os.getenv('CHROMIUM_EXECUTABLE','/tmp/chromium'))
P.add_argument('--axe',type=Path)
P.add_argument('--throttle',action='store_true')
P.add_argument('--sample-only',action='store_true')
args=P.parse_args()
args.out.mkdir(parents=True,exist_ok=True)
class Prefix(SimpleHTTPRequestHandler):
 def log_message(self,*a):pass
 def translate_path(self,path):
  p=urlsplit(path).path
  return super().translate_path('/'+p[len('/portfolio/'):]) if p.startswith('/portfolio/') else str(args.root/'__not_found__')
server=ThreadingHTTPServer(('127.0.0.1',0),functools.partial(Prefix,directory=str(args.root.resolve())))
threading.Thread(target=server.serve_forever,daemon=True).start()
base=f'http://127.0.0.1:{server.server_port}/portfolio/'
flags=['--no-sandbox','--no-zygote','--disable-dev-shm-usage','--use-gl=angle','--use-angle=swiftshader','--enable-unsafe-swiftshader','--in-process-gpu','--ignore-gpu-blocklist']
paths=[('home',''),('web','web/'),('engineering','engineering/')]
probes=[]
perf=[]
def axe(page):
 if not args.axe:return []
 page.add_script_tag(path=str(args.axe.resolve()))
 result=page.evaluate("""async()=>await axe.run(document,{runOnly:{type:'tag',values:['wcag2a','wcag2aa','wcag21a','wcag21aa','best-practice']}})""")
 return [{'id':v['id'],'impact':v['impact'],'description':v['description'],'nodes':[{'target':n['target'],'summary':n['failureSummary']} for n in v['nodes']]} for v in result['violations']]
def observe(ctx):
 ctx.add_init_script("""(() => {
 window.__audit={lcp:0,cls:0,longtask:0,entries:[]};
 for(const [type,fn] of [
 ['largest-contentful-paint',e=>{window.__audit.lcp=e.startTime;window.__audit.lcpElement=e.element?.tagName||''}],
 ['layout-shift',e=>{if(!e.hadRecentInput)window.__audit.cls+=e.value}],
 ['longtask',e=>{window.__audit.longtask+=e.duration}]
 ]){try{new PerformanceObserver(l=>l.getEntries().forEach(fn)).observe({type,buffered:true})}catch{}}
 })()""")
def details(page):
 return page.evaluate("""() => {
 const nav=performance.getEntriesByType('navigation')[0];const res=performance.getEntriesByType('resource').filter(e=>e.name.startsWith(location.origin));
 return {width:document.documentElement.clientWidth,scrollWidth:document.documentElement.scrollWidth,
 heading:document.querySelector('h1')?.innerText,dcl:nav?.domContentLoadedEventEnd,
 html:nav?.transferSize,resourceBytes:res.reduce((n,e)=>n+e.transferSize,0),
 fcp:performance.getEntriesByName('first-contentful-paint')[0]?.startTime||0,
 lcp:window.__audit.lcp,lcpElement:window.__audit.lcpElement||'',cls:window.__audit.cls,longtask:window.__audit.longtask,
 resources:res.map(e=>({path:new URL(e.name).pathname.replace('/portfolio/',''),bytes:e.transferSize,initiator:e.initiatorType})),
 external:performance.getEntriesByType('resource').filter(e=>!e.name.startsWith(location.origin)&&e.name.startsWith('http')).map(e=>e.name),
 overflow:[...document.querySelectorAll('body *')].filter(e=>e.getBoundingClientRect().right>document.documentElement.clientWidth+2&&e.getBoundingClientRect().width>0).slice(0,12).map(e=>[e.tagName,e.id,e.className?.baseVal??e.className]),
 } }""")
with sync_playwright() as pw:
 browser=pw.chromium.launch(executable_path=args.browser,headless=True,args=flags)
 for width,height in [(320,740),(390,844),(768,1024),(1440,900),(1920,1080)]:
  if args.sample_only and width not in (390,1440):continue
  for name,path in paths:
   ctx=browser.new_context(viewport={'width':width,'height':height},device_scale_factor=2 if width<500 else 1,is_mobile=width<500,has_touch=width<500,reduced_motion='reduce')
   ctx.route('**/*',lambda route:route.continue_() if route.request.url.startswith(base) or route.request.url.startswith(('data:','blob:','about:')) else route.abort())
   observe(ctx); page=ctx.new_page(); errors=[]; broken=[]
   page.on('pageerror',lambda e: errors.append(str(e)))
   page.on('response', lambda r: broken.append(str(r.status)+' '+r.url) if r.url.startswith(base) and r.status>=400 else None)
   try:
    page.goto(base+path,wait_until='domcontentloaded',timeout=20000);page.wait_for_timeout(900)
    metrics=details(page)
    violations=axe(page) if width in (390,1440) else []
    page.screenshot(path=str(args.out/f'{name}-{width}.png'),animations='disabled',timeout=15000)
    dialogs={}
    if args.axe and width==390:
     if name=='home':
      page.locator('#global-menu-open').click();dialogs['menu']=axe(page);page.locator('#global-menu .global-close').click()
      page.locator('#contact-brief').click();dialogs['brief']=axe(page);page.locator('#global-brief .global-close').click()
     elif name=='web':
      page.locator('#web-case-brief').click();dialogs['brief']=axe(page);page.locator('#global-brief .global-close').click()
     elif name=='engineering':
      page.locator('[data-dialog="e-proof"]').click();dialogs['proof']=axe(page);page.locator('[data-close="e-proof"]').click()
    probes.append({'page':name,'width':width,'metrics':metrics,'axe':violations,'dialogs':dialogs,'errors':errors,'broken':broken})
   except Exception as e:
    probes.append({'page':name,'width':width,'error':str(e),'errors':errors,'broken':broken})
   finally:ctx.close()
 if args.throttle:
  for name,path in paths:
   ctx=browser.new_context(viewport={'width':390,'height':844},device_scale_factor=2,is_mobile=True,has_touch=True,reduced_motion='reduce');observe(ctx)
   ctx.route('**/*',lambda route:route.continue_() if route.request.url.startswith(base) or route.request.url.startswith(('data:','blob:','about:')) else route.abort())
   p=ctx.new_page();session=ctx.new_cdp_session(p)
   session.send('Network.enable');session.send('Network.setCacheDisabled',{'cacheDisabled':True})
   session.send('Network.emulateNetworkConditions',{'offline':False,'latency':150,'downloadThroughput':200000,'uploadThroughput':80000,'connectionType':'cellular3g'})
   session.send('Emulation.setCPUThrottlingRate',{'rate':4})
   try:
    p.goto(base+path,wait_until='domcontentloaded',timeout=45000);p.wait_for_timeout(5500)
    perf.append({'page':name,'metrics':details(p),'condition':'150 ms latency, 200 kB/s downstream, 4x CPU, 5.5s settle'})
   except Exception as e:perf.append({'page':name,'error':str(e)})
   finally:ctx.close()
 browser.close()
server.shutdown()
report={'engine':'Headless Chromium, ANGLE SwiftShader, project-prefix local HTTP','probes':probes,'throttled':perf}
(args.out/'shell.json').write_text(json.dumps(report,ensure_ascii=False,indent=2))
for v in probes:
 m=v.get('metrics',{});print(v['page'],v['width'],'width',m.get('scrollWidth'),'bytes',m.get('resourceBytes'),'axe',[(i['id'],len(i['nodes'])) for i in v.get('axe',[])],'error',v.get('error',v.get('errors')),'broken',v.get('broken'))
for v in perf:print('throttle',v['page'],{k:v.get('metrics',{}).get(k) for k in ['dcl','fcp','lcp','cls','resourceBytes','longtask']})

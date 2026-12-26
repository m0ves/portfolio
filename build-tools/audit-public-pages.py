#!/usr/bin/env python3
"""Cold smoke for every public HTML entry point at 320, 390, 1440 pixels.
No external requests are permitted. Archive findings are recorded separately.
Optional test-only axe-core is injected from a caller-supplied path.
"""
from pathlib import Path
from http.server import ThreadingHTTPServer,SimpleHTTPRequestHandler
from urllib.parse import urlsplit
from playwright.sync_api import sync_playwright
import argparse,functools,threading,json,os
root=Path(__file__).resolve().parents[1]
arg=argparse.ArgumentParser()
arg.add_argument('--browser',default=os.getenv('CHROMIUM_EXECUTABLE','/tmp/chromium'))
arg.add_argument('--axe',type=Path)
arg.add_argument('--out',type=Path,required=True)
arg.add_argument('--strict',action='store_true')
args=arg.parse_args();args.out.mkdir(parents=True,exist_ok=True)
class Prefix(SimpleHTTPRequestHandler):
 def log_message(self,*a):pass
 def translate_path(self,path):
  p=urlsplit(path).path
  return super().translate_path('/'+p[len('/portfolio/'):]) if p.startswith('/portfolio/') else str(root/'__not_found__')
server=ThreadingHTTPServer(('127.0.0.1',0),functools.partial(Prefix,directory=str(root)))
threading.Thread(target=server.serve_forever,daemon=True).start()
base=f'http://127.0.0.1:{server.server_port}/portfolio/'
flags=['--no-sandbox','--no-zygote','--disable-dev-shm-usage','--use-gl=angle','--use-angle=swiftshader','--enable-unsafe-swiftshader','--in-process-gpu','--ignore-gpu-blocklist']
paths=[]
for p in root.rglob('index.html'):
 rel=p.relative_to(root)
 if not set(rel.parts).intersection({'.git','vendor','node_modules','tests','verification','__pycache__'}):
  folder=rel.parent.as_posix();paths.append('' if folder=='.' else folder+'/')
results=[]
with sync_playwright() as pw:
 browser=pw.chromium.launch(executable_path=args.browser,headless=True,args=flags)
 for width,height in [(320,740),(390,844),(1440,900)]:
  for path in sorted(paths):
   archive=path.startswith('web/experiments/')
   ctx=browser.new_context(viewport={'width':width,'height':height},reduced_motion='reduce',is_mobile=width<500,has_touch=width<500,device_scale_factor=2 if width<500 else 1)
   errors=[];failed=[];blocked=[];warnings=[];responses=[]
   def guard(route):
    url=route.request.url
    if url.startswith(base) or url.startswith(('blob:','data:','about:')):route.continue_()
    else:blocked.append(url);route.abort()
   ctx.route('**/*',guard);page=ctx.new_page()
   page.on('pageerror',lambda e: errors.append(str(e)))
   page.on('console',lambda e: warnings.append(e.text[:400]) if e.type in ['error','warning'] else None)
   def on_response(r):
    if r.url.startswith(base):
     if r.status>=400:failed.append({'status':r.status,'path':urlsplit(r.url).path})
     size=r.headers.get('content-length')
     if size and size.isdigit():responses.append(int(size))
   page.on('response',on_response)
   row={'path':path,'viewport':width,'archive':archive}
   try:
    r=page.goto(base+path,wait_until='domcontentloaded',timeout=20000);page.wait_for_timeout(850)
    row.update(status=r.status if r else None)
    observed=page.evaluate("""()=>({width:document.documentElement.clientWidth,scrollWidth:document.documentElement.scrollWidth,
      h1:document.querySelector('h1')?.innerText||'',visible:document.body.innerText.trim().length,
      title:document.title,declaredLang:document.documentElement.lang,
      images:[...document.images].filter(e=>e.complete&&!e.naturalWidth&&e.currentSrc&&!e.hidden).map(e=>e.currentSrc).slice(0,20)})""")
    row['dom']=observed
    if args.axe and width==390:
     page.add_script_tag(path=str(args.axe.resolve()))
     axe=page.evaluate("""async()=>await axe.run(document,{runOnly:{type:'tag',values:['wcag2a','wcag2aa','wcag21a','wcag21aa','best-practice']}})""")
     row['axe']=[{'id':v['id'],'impact':v['impact'],'nodes':[n['target'] for n in v['nodes']]}for v in axe['violations']]
    row['ok']=bool(r and r.status==200 and observed['scrollWidth']<=observed['width']+2 and observed['visible']>25 and not observed['images'] and not errors and not failed and not blocked)
    if not row['ok']:
     filename=(path.rstrip('/').replace('/','_') or 'home')+'-'+str(width)+'.png'
     try:page.screenshot(path=str(args.out/filename),animations='disabled',timeout=10000)
     except Exception as e:row['screenshot_error']=str(e)
   except Exception as e:row.update(ok=False,error=str(e))
   finally:
    row.update(page_errors=errors,local_failed=failed,external_blocked=blocked,console=warnings,initial_response_content_bytes=sum(responses))
    results.append(row);ctx.close()
    print(path,width,'PASS' if row['ok'] else 'FAIL',len(row.get('axe',[])),flush=True)
 browser.close()
server.shutdown()
active=[r for r in results if not r['archive']];archives=[r for r in results if r['archive']]
report={'engine':'Chromium software GPU, local project prefix, external requests blocked, viewport emulation','pages':len(paths),'total':len(results),'passed':sum(r['ok'] for r in results),'active_total':len(active),'active_passed':sum(r['ok'] for r in active),'archive_total':len(archives),'archive_passed':sum(r['ok'] for r in archives),'axe_states':sum('axe' in r for r in results),'axe_violating_states':sum(bool(r.get('axe')) for r in results),'results':results}
(args.out/'pages.json').write_text(json.dumps(report,ensure_ascii=False,indent=2))
print({k:v for k,v in report.items() if k!='results'})
raise SystemExit(1 if args.strict and (report['passed']!=report['total'] or report['axe_violating_states']) else 0)

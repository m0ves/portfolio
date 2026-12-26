#!/usr/bin/env python3
"""Verify version maps resolve real browser module requests, including lazy WebGL."""
from pathlib import Path
from http.server import ThreadingHTTPServer,SimpleHTTPRequestHandler
from urllib.parse import urlsplit
from playwright.sync_api import sync_playwright
import functools,threading,os,argparse,json
root=Path(__file__).resolve().parents[1]
P=argparse.ArgumentParser();P.add_argument('--browser',default=os.getenv('CHROMIUM_EXECUTABLE','/tmp/chromium'));P.add_argument('--out',type=Path,required=True);args=P.parse_args()
served=[];served_lock=threading.Lock()
class Prefix(SimpleHTTPRequestHandler):
 def do_GET(self):
  with served_lock:served.append(self.path)
  super().do_GET()
 def log_message(self,*a):pass
 def translate_path(self,path):
  p=urlsplit(path).path
  return super().translate_path('/'+p[len('/portfolio/'):]) if p.startswith('/portfolio/') else str(root/'__not_found__')
server=ThreadingHTTPServer(('127.0.0.1',0),functools.partial(Prefix,directory=str(root)));threading.Thread(target=server.serve_forever,daemon=True).start()
base=f'http://127.0.0.1:{server.server_port}/portfolio/'
cases=[
 ('web/operations-studio/',None),
 ('web/forma-configurator/','#enable-3d'),
 ('web/lighting-lab/','#activate-3d'),
 ('web/strata-atlas/','#toggle-3d'),
 ('engineering/parametric-enclosure/','#toggle-3d'),
 ('engineering/parametric-workshop/','#toggle-3d'),
 ('engineering/parametric-fixture/','#activate'),
 ('engineering/parametric-retail/','#toggle-3d'),
]
rows=[]
with sync_playwright() as pw:
 b=pw.chromium.launch(executable_path=args.browser,headless=True,args=['--no-sandbox','--no-zygote','--disable-dev-shm-usage','--use-gl=angle','--use-angle=swiftshader','--enable-unsafe-swiftshader','--in-process-gpu'])
 for path,button in cases:
  p=b.new_page(viewport={'width':1440,'height':900},reduced_motion='reduce')
  requests=[];errors=[];http=[];warnings=[]
  with served_lock:request_start=len(served)
  p.on('request',lambda r:requests.append(r.url));p.on('pageerror',lambda e:errors.append(str(e)))
  p.on('response',lambda r:http.append(r.status) if r.url.startswith(base) and r.status>=400 else None)
  p.on('console',lambda e:warnings.append(e.text) if e.type in ('warning','error') else None)
  try:
   p.goto(base+path,wait_until='domcontentloaded',timeout=20000)
   p.wait_for_timeout(600)
   mmap=p.evaluate("""()=>{const m=JSON.parse(document.querySelector('script[type=importmap]').textContent).imports;return Object.fromEntries(Object.entries(m).filter(([k,v])=>v.includes('?v=')).map(([k,v])=>[new URL(k,location.href).href,new URL(v,location.href).href]))}""")
   gl=False
   if button:
    active="""()=>Array.from(document.querySelectorAll('canvas')).some(c=>{const r=c.getBoundingClientRect();return r.width>0&&r.height>0&&c.getAttribute('data-engine')?.includes('three.js')&&getComputedStyle(c).visibility!=='hidden'&&getComputedStyle(c).display!=='none'&&c.getContext('webgl2')&&!c.getContext('webgl2').isContextLost()})"""
    if not p.evaluate(active):
     p.locator(button).click(timeout=15000)
    p.wait_for_function(active,timeout=20000);gl=True
   else:
    p.wait_for_function("document.body.innerText.includes('Поток заказов')",timeout=10000)
   matched=[url for url in requests if url in mmap.values()]
   stale=[url for url in requests if url in mmap]
   # A modulepreload can fetch dependencies before request callbacks report them.
   with served_lock:server_paths=served[request_start:]
   stale_server=[v for v in server_paths if v in {urlsplit(k).path for k in mmap}]
   relevant_warnings=[v for v in warnings if 'import map rule' in v or 'PCFSoftShadowMap' in v or 'Mismatch between texture' in v]
   row={'path':path,'ok':bool(matched and not stale and not stale_server and not errors and not http and not relevant_warnings and (gl or not button)),'mapped_requests':len(matched),'stale_requests':stale,'stale_server_requests':stale_server,'webgl':gl,'errors':errors,'http':http,'relevant_warnings':relevant_warnings}
  except Exception as e:row={'path':path,'ok':False,'exception':str(e),'errors':errors,'http':http}
  print(row,flush=True);rows.append(row);p.close()
 b.close()
server.shutdown()
report={'passed':sum(v['ok'] for v in rows),'total':len(rows),'results':rows,'limitations':'Software Chromium, local HTTP, no physical GPU'}
args.out.parent.mkdir(parents=True,exist_ok=True);args.out.write_text(json.dumps(report,ensure_ascii=False,indent=2));raise SystemExit(0 if report['passed']==report['total'] else 1)

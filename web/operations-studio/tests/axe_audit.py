#!/usr/bin/env python3
from pathlib import Path
import argparse,functools,threading,http.server,json,os,tempfile
from playwright.sync_api import sync_playwright
ROOT=Path(__file__).resolve().parents[3]
parser=argparse.ArgumentParser(description='Optional independent axe-core audit of ORBITAL OPS and STRATA ATLAS (no runtime dependency)')
parser.add_argument('--browser',default=os.getenv('CHROMIUM_EXECUTABLE'))
parser.add_argument('--axe',type=Path,required=True,help='Path to separately installed axe-core/axe.min.js (tested with 4.10.3)')
parser.add_argument('--out',type=Path,default=Path(tempfile.gettempdir())/'ops-strata-a11y')
args=parser.parse_args();AXE=args.axe.resolve();OUT=args.out.resolve();OUT.mkdir(parents=True,exist_ok=True)
class Handler(http.server.SimpleHTTPRequestHandler):
 def translate_path(self,path):
  from urllib.parse import urlsplit
  u=urlsplit(path).path
  return super().translate_path('/'+u.removeprefix('/portfolio/')) if u.startswith('/portfolio/') else str(ROOT/'_missing_')
 def log_message(self,*a):pass
s=http.server.ThreadingHTTPServer(('127.0.0.1',0),functools.partial(Handler,directory=str(ROOT)));threading.Thread(target=s.serve_forever,daemon=True).start()
base=f'http://127.0.0.1:{s.server_port}/portfolio/web/'
report=[]
def scan(p,label):
 p.add_script_tag(path=str(AXE))
 r=p.evaluate("""async()=>await axe.run({runOnly:{type:'tag',values:['wcag2a','wcag2aa','wcag21a','wcag21aa','wcag22aa','best-practice']}})""")
 result={'label':label,'passes':len(r['passes']),'violations':[{'id':v['id'],'impact':v['impact'],'help':v['help'],'nodes':[{'target':n['target'],'summary':n['failureSummary'],'html':n['html'][:240]} for n in v['nodes']]}for v in r['violations']],'incomplete':[{'id':v['id'],'count':len(v['nodes'])} for v in r['incomplete']]}
 report.append(result);print(label,[(v['id'],len(v['nodes']))for v in result['violations']],flush=True)
with sync_playwright() as pw:
 b=pw.chromium.launch(executable_path=args.browser,headless=True,args=['--no-sandbox','--no-zygote','--disable-dev-shm-usage','--use-gl=angle','--use-angle=swiftshader','--enable-unsafe-swiftshader','--in-process-gpu'])
 for width,height in [(1440,900),(320,740),(768,1024),(390,844)]:
  c=b.new_context(viewport={'width':width,'height':height},reduced_motion='reduce')
  p=c.new_page();p.goto(base+'operations-studio/');p.locator('.order-card').first.wait_for();p.evaluate('document.fonts.ready')
  scan(p,f'ops board {width}')
  if width in (320,1440):
   p.locator('[data-open=OP-1042]').click();scan(p,f'ops order dialog {width}');p.locator('#order-dialog [data-close=order-dialog]').first.click()
   p.locator('.navigation [data-view=registry]').click();scan(p,f'ops registry {width}')
   p.locator('.navigation [data-view=analytics]').click();scan(p,f'ops analytics {width}')
  p.close()
  p=c.new_page();p.goto(base+'strata-atlas/');p.locator('#stage').scroll_into_view_if_needed();p.wait_for_function("document.querySelector('#stage').dataset.ready==='true'",timeout=20000);p.evaluate('document.fonts.ready')
  scan(p,f'strata 3D {width}')
  if width in (320,1440):
   p.locator('#toggle-3d').click();p.locator('[data-level=sky]').click();p.locator('#add-current').click();scan(p,f'strata plan {width}')
  c.close()
 b.close()
s.shutdown();(OUT/'axe.json').write_text(json.dumps(report,ensure_ascii=False,indent=2))
raise SystemExit(1 if any(x['violations'] for x in report) else 0)

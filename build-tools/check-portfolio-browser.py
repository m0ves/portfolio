#!/usr/bin/env python3
from pathlib import Path
from http.server import SimpleHTTPRequestHandler,ThreadingHTTPServer
import argparse,json,threading,functools,os,tempfile
from urllib.parse import urlsplit
from playwright.sync_api import sync_playwright
ROOT=Path(__file__).resolve().parents[1]
parser=argparse.ArgumentParser(description='Browser smoke for the portfolio under its GitHub Pages project prefix')
parser.add_argument('--out',type=Path,default=Path(tempfile.gettempdir())/'portfolio-cases-qa')
parser.add_argument('--browser',default=os.getenv('CHROMIUM_EXECUTABLE'))
args=parser.parse_args()
REPORT=args.out.resolve()
REPORT.mkdir(parents=True,exist_ok=True)
class Quiet(SimpleHTTPRequestHandler):
    def log_message(self,*a): pass
    def translate_path(self,path):
        url=urlsplit(path)
        if not url.path.startswith('/portfolio/'):
            return str(ROOT/'__not_found__')
        return super().translate_path('/'+url.path[len('/portfolio/'):])
server=ThreadingHTTPServer(('127.0.0.1',0),functools.partial(Quiet,directory=str(ROOT)))
threading.Thread(target=server.serve_forever,daemon=True).start()
base=f'http://127.0.0.1:{server.server_port}/portfolio/'
paths=['','web/','engineering/','web/forma-configurator/','web/strata-atlas/','engineering/parametric-enclosure/','engineering/parametric-workshop/']
results=[]
flags=['--no-sandbox','--no-zygote','--disable-dev-shm-usage','--use-gl=angle','--use-angle=swiftshader','--enable-unsafe-swiftshader','--in-process-gpu','--ignore-gpu-blocklist']
with sync_playwright() as pw:
    browser=pw.chromium.launch(executable_path=args.browser,headless=True,args=flags)
    for width,height in [(1440,900),(390,844)]:
        ctx=browser.new_context(viewport={'width':width,'height':height},reduced_motion='reduce',is_mobile=width<500,has_touch=width<500)
        for path in paths:
            page=ctx.new_page()
            errors=[]; failed=[]
            page.on('pageerror',lambda e: errors.append(str(e)))
            page.on('response', lambda res: failed.append(f'{res.status} {res.url}') if res.status>=400 and res.url.startswith(base) else None)
            label=(path.rstrip('/').replace('/','_') or 'home')+'_'+str(width)
            try:
                resp=page.goto(base+path,wait_until='domcontentloaded',timeout=20000)
                page.wait_for_timeout(1200)
                data=page.evaluate("""() => ({width:document.documentElement.clientWidth,scrollWidth:document.documentElement.scrollWidth,heading:document.querySelector('h1')?.innerText,title:document.title,resources:performance.getEntriesByType('resource').filter(e=>e.name.startsWith(location.origin)).reduce((sum,e)=>sum+(e.transferSize||0),0),dcl:performance.getEntriesByType('navigation')[0]?.domContentLoadedEventEnd,visible:document.body.innerText.trim().length})""")
                assert resp and resp.status==200, str(resp.status if resp else 'no response')
                assert data['scrollWidth']<=data['width']+2, f"overflow {data['scrollWidth']}>{data['width']}"
                assert data['heading'] and data['visible']>50
                if path in ('web/',):
                    for key in ('forma','strata'):
                        page.locator(f'[data-project="{key}"]').click(timeout=5000)
                        page.wait_for_timeout(1000)
                        assert key in page.locator('#project-frame').get_attribute('src')
                        assert page.locator('#project-open').get_attribute('href').endswith('/')
                    page.locator('[data-device="mobile"]').click()
                    assert page.locator('#browser-window').get_attribute('data-device')=='mobile'
                if path=='engineering/':
                    assert page.locator('a[href="parametric-enclosure/"]').count()==1
                    assert page.locator('a[href="parametric-workshop/"]').count()==1
                page.screenshot(path=str(REPORT/(label+'.png')),animations='disabled',timeout=10000)
                results.append({'path':path,'viewport':width,'ok':not errors and not failed,'errors':errors,'failed':failed,'metrics':data})
            except Exception as e:
                results.append({'path':path,'viewport':width,'ok':False,'exception':str(e),'errors':errors,'failed':failed})
            finally:page.close()
        ctx.close()
    browser.close()
server.shutdown()
report={'engine':'Headless Chromium / ANGLE SwiftShader; local HTTP project-prefix; warm-cache resource timings; no physical GPU or device test','results':results,'passed':sum(x['ok'] for x in results),'total':len(results)}
(REPORT/'browser.json').write_text(json.dumps(report,ensure_ascii=False,indent=2))
print(json.dumps(report,ensure_ascii=False,indent=2))
raise SystemExit(0 if all(x['ok'] for x in results) else 1)

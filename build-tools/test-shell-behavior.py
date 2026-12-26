#!/usr/bin/env python3
"""Actual Chromium integration regressions for shell, communication brief, and tank viewer.
No external communications. Fixture files are never uploaded.
"""
from pathlib import Path
from http.server import ThreadingHTTPServer,SimpleHTTPRequestHandler
from urllib.parse import urlsplit
from playwright.sync_api import sync_playwright
import argparse,functools,threading,json,os
root=Path(__file__).resolve().parents[1]
arg=argparse.ArgumentParser()
arg.add_argument('--browser',default=os.getenv('CHROMIUM_EXECUTABLE','/tmp/chromium'))
arg.add_argument('--out',type=Path,required=True)
args=arg.parse_args();args.out.parent.mkdir(parents=True,exist_ok=True)
class Prefix(SimpleHTTPRequestHandler):
 def log_message(self,*a):pass
 def translate_path(self,path):
  p=urlsplit(path).path
  return super().translate_path('/'+p[len('/portfolio/'):]) if p.startswith('/portfolio/') else str(root/'__not_found__')
server=ThreadingHTTPServer(('127.0.0.1',0),functools.partial(Prefix,directory=str(root)))
threading.Thread(target=server.serve_forever,daemon=True).start()
base=f'http://127.0.0.1:{server.server_port}/portfolio/'
flags=['--no-sandbox','--no-zygote','--disable-dev-shm-usage','--use-gl=angle','--use-angle=swiftshader','--enable-unsafe-swiftshader','--in-process-gpu','--ignore-gpu-blocklist']
checks=[];issues=[]
def check(name,value,detail=None):
 checks.append({'name':name,'ok':bool(value),'detail':detail})
 if not value:print('FAIL',name,detail,flush=True)
def route_guard(route):
 if route.request.url.startswith(base) or route.request.url.startswith(('data:','blob:','about:')):route.continue_()
 else:route.abort()
def expect_text(page,selector,text,timeout=10000):
 try:page.wait_for_function("(x)=>document.querySelector(x[0])?.textContent.includes(x[1])",arg=[selector,text],timeout=timeout);return True
 except Exception:return False
with sync_playwright() as pw:
 browser=pw.chromium.launch(executable_path=args.browser,headless=True,args=flags)
 def context(w=1440,h=900,**kw):
  c=browser.new_context(viewport={'width':w,'height':h},reduced_motion='reduce',**kw);c.route('**/*',route_guard);return c
 # Home action path incl downloaded brief; no real send.
 c=context(390,844,is_mobile=True,has_touch=True,device_scale_factor=2);p=c.new_page();p.on('pageerror',lambda e:issues.append(str(e)))
 p.goto(base,wait_until='domcontentloaded')
 p.locator('#tab-engineering').click();p.locator('[data-cad-variant="wide"]').click()
 check('home engineering wide link',p.locator('#service-work-link').get_attribute('href')=='engineering/?variant=wide')
 p.locator('#contact-brief').click()
 check('selected direction brief',p.locator('[name=direction]').input_value()=='Инженерный инструмент')
 p.locator('[name=task]').fill('Проверочный запрос: не отправлять')
 with p.expect_download() as downloaded:p.locator('#brief-download').click()
 check('download brief exact local contents','Проверочный запрос: не отправлять' in downloaded.value.path().read_text(encoding='utf-8'))
 p.locator('#global-brief .global-close').click()
 check('dialog restores focus',p.locator('#contact-brief').evaluate('el=>el===document.activeElement'))
 p.locator('#tab-engineering').focus();p.keyboard.press('End')
 check('tab keyboard navigation',p.locator('#tab-automation').get_attribute('aria-selected')=='true')
 p.locator('#flow-task').select_option('cad')
 with p.expect_download() as downloaded:p.locator('#flow-download').click()
 flow=json.loads(downloaded.value.path().read_text());check('automation example honest no send',flow['sent'] is False and 'генератора' in flow['next_step'])
 p.locator('#global-menu-open').click()
 p.locator('.menu-brief-link').click()
 check('mobile menu opens brief without nested dialog',p.locator('#global-menu').evaluate('el=>!el.open') and p.locator('#global-brief').evaluate('el=>el.open'))
 p.locator('#global-brief .global-close').click()
 check('menu brief restores original focus',p.locator('#global-menu-open').evaluate('el=>el===document.activeElement'))
 p.locator('#tab-visual').click();p.locator('#service-image').scroll_into_view_if_needed()
 p.wait_for_function("document.querySelector('#service-image').complete&&document.querySelector('#service-image').naturalWidth>0")
 check('responsive image source camera', 'camera-studio-' in p.locator('#service-image').evaluate('el=>el.currentSrc'))
 p.locator('#tab-web').click()
 check('image source clears stale srcset',p.locator('#service-image').get_attribute('srcset') is None)
 c.close()
 # Gallery direct filter, real error handling, history, resizing.
 c=context(390,844,is_mobile=True,has_touch=True);p=c.new_page();frames=[]
 p.on('request',lambda r:frames.append(r.url) if r.is_navigation_request() and r.frame!=p.main_frame else None)
 p.on('pageerror',lambda e:issues.append(str(e)))
 p.goto(base+'web/?category=apps',wait_until='domcontentloaded')
 check('direct category correct',expect_text(p,'#project-name','ORBITAL OPS'))
 p.wait_for_timeout(500)
 check('direct category no unrelated FORMA navigation',not any('/forma-configurator/' in v for v in frames),frames)
 check('mobile auto default',p.locator('#browser-window').get_attribute('data-device')=='mobile')
 p.locator('[data-filter=all]').click();p.locator('[data-project=forma]').click();p.locator('[data-project=strata]').click()
 check('selection strata',expect_text(p,'#project-name','STRATA'))
 p.evaluate('history.back()')
 check('history back returns FORMA',expect_text(p,'#project-name','FORMA',4000),p.url)
 p.evaluate('history.forward()')
 check('history forward returns STRATA',expect_text(p,'#project-name','STRATA',4000),p.url)
 p.route('**/web/lighting-lab/',lambda r:r.fulfill(status=404,content_type='text/html',body='<html><title>Error response</title><h1>404</h1></html>'))
 p.locator('[data-project=lumen]').click()
 check('404 is not live',expect_text(p,'#load-status','недоступен',5000),p.locator('#load-status').inner_text())
 check('404 retry available',p.locator('#preview-retry').is_visible())
 p.unroute('**/web/lighting-lab/')
 p.locator('#preview-retry').click()
 check('retry obtains real page',expect_text(p,'#load-status','Живой предпросмотр',10000),p.locator('#load-status').inner_text())
 check('retry hides failure control',p.locator('#preview-retry').is_hidden())
 p.locator('#web-case-brief').click()
 check('case-specific brief','web/lighting-lab/' in p.locator('#brief-text').input_value())
 check('case reference visible on mobile',p.locator('#brief-reference-row').is_visible() and p.locator('#brief-reference-label').inner_text()=='LUMEN')
 p.locator('#brief-reference-clear').click()
 check('clear case removes only reference', 'web/lighting-lab/' not in p.locator('#brief-text').input_value() and p.locator('#brief-reference-row').is_hidden())

 p.locator('#global-brief .global-close').click()
 p.locator('#project-brief').click()
 check('footer case brief matches current project','web/lighting-lab/' in p.locator('#brief-text').input_value())
 p.locator('#global-brief .global-close').click()
 c.close()
 c=context();p=c.new_page()
 p.goto(base+'web/?project=ops',wait_until='domcontentloaded')
 check('desktop auto default',p.locator('#browser-window').get_attribute('data-device')=='desktop')
 p.set_viewport_size({'width':390,'height':844});p.wait_for_timeout(150)
 check('auto responds to resize',p.locator('#browser-window').get_attribute('data-device')=='mobile')
 p.locator('button[data-device=desktop]').click();p.set_viewport_size({'width':1440,'height':900});p.set_viewport_size({'width':390,'height':844});p.wait_for_timeout(200)
 check('explicit mode persists resize',p.locator('#browser-window').get_attribute('data-device')=='desktop')
 c.close()
 # Tank initial, loaded GLB, complete input, both files and rapid changes.
 c=context();p=c.new_page();requests=[]
 p.on('request',lambda r:requests.append(r.url));p.on('pageerror',lambda e:issues.append(str(e)))
 p.goto(base+'engineering/',wait_until='domcontentloaded');p.wait_for_timeout(700)
 check('tank starts with poster without engine or GLB',not any(('model-viewer.min.js' in x or x.endswith('.glb')) for x in requests),requests)
 check('tank initial toggle accessible',p.locator('#e-render-toggle').get_attribute('aria-expanded')=='false')
 p.wait_for_function("document.querySelector('#e-code').textContent.startsWith('{')")
 expected=json.loads((root/'engineering/parametric-tank-generator/examples/tall.json').read_text())
 check('full actual tall JSON',json.loads(p.locator('#e-code').inner_text())==expected)
 p.locator('[data-code=wide]').click();p.wait_for_function("document.querySelector('#e-code-status').textContent.includes('wide.json')")
 expected=json.loads((root/'engineering/parametric-tank-generator/examples/wide.json').read_text())
 check('full actual wide JSON',json.loads(p.locator('#e-code').inner_text())==expected)
 check('independent JSON tab',p.locator('[data-variant=tall]').get_attribute('aria-pressed')=='true')
 p.locator('[data-variant=wide]').click();p.wait_for_timeout(100)
 with p.expect_download() as d:p.locator('#e-step').click()
 check('wide STEP bytes',d.value.path().read_bytes()==(root/'engineering/parametric-tank-generator/examples/step/wide.step').read_bytes())
 p.locator('#e-render-toggle').click()
 try:p.wait_for_function("document.querySelector('#e-art').classList.contains('is-3d')",timeout=20000);live=True
 except Exception:live=False
 check('actual 3D load wide',live,p.locator('#e-model-message').inner_text())
 if live:
  check('loaded wide GLB',p.locator('#e-model').evaluate("e=>e.loaded&&e.src.endsWith('wide.glb')"))
  check('explode enabled',p.locator('#e-explode').is_enabled())
  p.locator('#e-explode').fill('80')
  p.wait_for_timeout(200)
  check('animation position',p.locator('#e-model').evaluate("e=>Number.isFinite(e.currentTime)&&e.currentTime>0"))
  p.locator('[data-variant=tall]').click();p.locator('[data-variant=wide]').click();p.locator('[data-variant=tall]').click()
  try:p.wait_for_function("document.querySelector('#e-art').classList.contains('is-3d')&&document.querySelector('#e-model').src.endsWith('tall.glb')&&document.querySelector('#e-model').loaded",timeout=20000);fast=True
  except Exception:fast=False
  check('rapid variant switch last model wins',fast,p.locator('#e-model-message').inner_text())
  p.locator('#e-render-toggle').click()
  check('poster toggle clears model source',p.locator('#e-model').get_attribute('src') in (None,''),p.locator('#e-model').get_attribute('src'))
  check('poster toggle state',p.locator('#e-render-toggle').get_attribute('aria-expanded')=='false')
  p.locator('#e-render-toggle').click()
  try:p.wait_for_function("document.querySelector('#e-art').classList.contains('is-3d')",timeout=20000);reopened=True
  except Exception:reopened=False
  check('open again after poster',reopened,p.locator('#e-model-message').inner_text())
 c.close()
 # No WebGL fallback (engine must not be imported).
 c=context(390,844,is_mobile=True,has_touch=True);c.add_init_script("""(()=>{const o=HTMLCanvasElement.prototype.getContext;HTMLCanvasElement.prototype.getContext=function(t,...a){return t==='webgl'||t==='webgl2'||t==='experimental-webgl'?null:o.call(this,t,...a)}})()""")
 p=c.new_page();req=[];p.on('request',lambda r:req.append(r.url));p.goto(base+'engineering/',wait_until='domcontentloaded')
 p.locator('#e-render-toggle').click()
 check('no WebGL honest visible message',expect_text(p,'#e-model-message','WebGL недоступен'))
 check('no WebGL no engine request',not any('model-viewer.min.js' in x for x in req),req)
 check('fallback keeps STEP and poster',p.locator('#e-step').is_visible() and p.locator('#e-poster').is_visible())
 c.close()
 # Simulated failed first module then retry (cache-busting failed specifier).
 c=context();p=c.new_page();p.route('**/model-viewer.min.js',lambda r:r.abort())
 p.goto(base+'engineering/',wait_until='domcontentloaded');p.locator('#e-render-toggle').click()
 check('module failure shows fallback',expect_text(p,'#e-model-message','не удалось',8000))
 p.unroute('**/model-viewer.min.js')
 p.locator('#e-render-toggle').click()
 try:p.wait_for_function("document.querySelector('#e-art').classList.contains('is-3d')",timeout=20000);retry=True
 except Exception:retry=False
 check('failed import can retry',retry,p.locator('#e-model-message').inner_text())
 c.close();browser.close()
server.shutdown()
check('no uncaught page JS errors',not issues,issues)
report={'passed':sum(v['ok'] for v in checks),'total':len(checks),'checks':checks,'limitations':'Chromium software GPU and viewport emulation; no physical phone, no Telegram send, no CAD physical test.'}
args.out.write_text(json.dumps(report,ensure_ascii=False,indent=2));print(json.dumps(report,ensure_ascii=False,indent=2))
raise SystemExit(0 if report['passed']==report['total'] else 1)

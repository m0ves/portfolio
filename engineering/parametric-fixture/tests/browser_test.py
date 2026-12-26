"""Playwright actual UI checks, including software WebGL and graceful fallback.
Run python tests/browser_test.py --vendor-root /path/to/portfolio/assets/vendor --browser /tmp/chromium
"""
from pathlib import Path
from http.server import SimpleHTTPRequestHandler,ThreadingHTTPServer
import argparse,functools,threading,os,tempfile,json,time
from playwright.sync_api import sync_playwright
from PIL import Image,ImageStat,ImageChops
root=Path(__file__).resolve().parents[1]
ap=argparse.ArgumentParser();ap.add_argument("--vendor-root",type=Path,required=True);ap.add_argument("--browser",default=os.getenv("CHROMIUM_EXECUTABLE","/tmp/chromium"));ap.add_argument("--proof-dir",type=Path,default=Path(tempfile.mkdtemp(prefix="align-browser-")));args=ap.parse_args()
args.proof_dir.mkdir(exist_ok=True,parents=True)
checks=[];metrics={};errors=[];failures=[];external=[]
def check(name,condition,detail=None):
 checks.append({"name":name,"passed":bool(condition),"detail":detail})
 if not condition:raise AssertionError(name+":"+str(detail))
class Quiet(SimpleHTTPRequestHandler):
 def log_message(self,*a):pass
FLAGS=['--no-sandbox','--no-zygote','--disable-dev-shm-usage','--use-gl=angle','--use-angle=swiftshader','--enable-unsafe-swiftshader','--in-process-gpu','--ignore-gpu-blocklist']
with tempfile.TemporaryDirectory() as td:
 tmp=Path(td);base=tmp/"portfolio";(base/"engineering").mkdir(parents=True);(base/"assets").mkdir()
 (base/"engineering"/"parametric-fixture").symlink_to(root,target_is_directory=True)
 (base/"assets"/"vendor").symlink_to(args.vendor_root.resolve(),target_is_directory=True)
 server=ThreadingHTTPServer(("127.0.0.1",0),functools.partial(Quiet,directory=str(tmp)));threading.Thread(target=server.serve_forever,daemon=True).start()
 url=f"http://127.0.0.1:{server.server_port}/portfolio/engineering/parametric-fixture/"
 origin=f"http://127.0.0.1:{server.server_port}"
 with sync_playwright() as pw:
  browser=pw.chromium.launch(executable_path=args.browser,headless=True,args=FLAGS)
  def watch(page):
   page.on('pageerror',lambda e:errors.append(str(e)))
   page.on('response', lambda res:failures.append(str(res.status)+' '+res.url) if res.status>=400 and res.url.startswith(origin) else None)
   page.on('request',lambda r:external.append(r.url) if r.url.startswith(('http://','https://')) and not r.url.startswith(origin) else None)
  c=browser.new_context(viewport={'width':1440,'height':930},accept_downloads=True,reduced_motion='reduce')
  p=c.new_page();watch(p)
  resp=p.goto(url,wait_until='networkidle');check("Desktop HTTP 200",resp.status==200)
  p.screenshot(path=str(args.proof_dir/"desktop.png"),animations='disabled')
  info=p.evaluate("""()=>({w:document.documentElement.clientWidth,sw:document.documentElement.scrollWidth,bytes:performance.getEntriesByType('resource').reduce((n,r)=>n+(r.transferSize||0),0),dcl:performance.getEntriesByType('navigation')[0].domContentLoadedEventEnd,model:performance.getEntriesByType('resource').some(r=>r.name.endsWith('.glb'))})""")
  metrics['desktop_initial']=info;check('Desktop no overflow',info['sw']<=info['w']+1);check('Lazy initial GLB',not info['model'])
  check('Initial state A360',p.locator('#base-dim').inner_text()=='360 × 260 × 14')
  for key,expected in [('compact','280 × 200 × 12'),('wide','460 × 320 × 16'),('studio','360 × 260 × 14')]:
   p.locator(f'[data-case="{key}"]').click()
   check(key+' dimensions',p.locator('#base-dim').inner_text()==expected)
   check(key+' real STEP link',p.locator('#step').get_attribute('href')==f'examples/{key}/assembly.step')
   check(key+' selected button',p.locator(f'[data-case="{key}"]').get_attribute('aria-pressed')=='true')
  start=time.monotonic();p.locator('#activate').click();p.wait_for_function("document.querySelector('#view-status').textContent.includes('3D / 42')",timeout=30000)
  metrics['software_3d_activate_ms']=round((time.monotonic()-start)*1000,1)
  check('3D canvas visible',p.locator('#canvas-host canvas').is_visible());check('42 named model parts loaded',p.locator('#view-status').inner_text()=='3D / 42 тел')
  canvas=p.locator('#canvas-host canvas');p.locator('#viewer').scroll_into_view_if_needed();p.wait_for_timeout(200)
  paths=[args.proof_dir/x for x in ('3d-closed.png','3d-exploded.png','3d-release.png')]
  canvas.screenshot(path=str(paths[0]))
  def visual_distinct(a,b):
   x=Image.open(a).convert('RGB');y=Image.open(b).convert('RGB');return sum(ImageStat.Stat(ImageChops.difference(x,y)).mean)/3
  check('Actual 3D image has variation',max(ImageStat.Stat(Image.open(paths[0]).convert('RGB')).stddev)>10)
  p.locator('#explode').fill("100");p.wait_for_timeout(180);canvas.screenshot(path=str(paths[1]));check('Exploded value',p.locator('#explode-value').inner_text()=="100%")
  check('Exploded visible changes',visual_distinct(paths[0],paths[1])>2)
  p.locator('#release').fill("8");p.wait_for_timeout(180);canvas.screenshot(path=str(paths[2]))
  check('Release resets explosion',p.locator('#explode').input_value()=="0")
  check('Distinct release render',visual_distinct(paths[0],paths[2])>.25)
  p.locator('#top').click();check('Top camera still renders',canvas.is_visible());p.locator('#iso').click()
  p.locator('[data-case="wide"]').click();p.wait_for_function("document.querySelector('#view-status').textContent.includes('3D / 42')",timeout=30000);check('Variant retains 3D',canvas.is_visible())
  p.locator('#restore').click();check('Restore latest inputs',p.locator('[name=base_width_mm]').input_value()=="460")
  p.locator('[name=base_width_mm]').fill("250");p.locator('[name=work_width_mm]').fill("350");p.locator('#config-form button[type=submit]').click()
  check('Invalid geometry form detected',p.locator('[name=base_width_mm]').get_attribute('aria-invalid')=='true')
  p.locator('#restore').click();p.locator('[name=work_width_mm]').fill("255")
  with p.expect_download() as dl:p.locator('#config-form button[type=submit]').click()
  meta=json.loads(Path(dl.value.path()).read_text());check('JSON real download',meta['work_width_mm']==255 and meta['base_width_mm']==460)
  with p.expect_download() as dl:p.locator('#step').click()
  check('STEP bytes exact',Path(dl.value.path()).read_bytes()==(root/'examples/wide/assembly.step').read_bytes())
  p.locator('[data-case="studio"]').click();p.wait_for_function("document.querySelector('#view-status').textContent.includes('3D / 42')",timeout=30000)
  p.locator('.lab').screenshot(path=str(args.proof_dir/"lab.png"))
  c.close()
  for width,height in [(390,844),(320,740)]:
   c=browser.new_context(viewport={'width':width,'height':height},is_mobile=True,has_touch=True,reduced_motion='reduce')
   p=c.new_page();watch(p);p.goto(url,wait_until='networkidle')
   ov=p.evaluate("({w:document.documentElement.clientWidth,sw:document.documentElement.scrollWidth})");check(str(width)+' no overflow',ov['sw']<=ov['w']+1)
   p.screenshot(path=str(args.proof_dir/f'mobile-{width}.png'))
   p.locator('[data-case="compact"]').click();check(str(width)+' touch select',p.locator('#base-dim').inner_text()=='280 × 200 × 12')
   check(str(width)+' accessible GLB control',p.locator('#activate').is_visible());c.close()
  c=browser.new_context(viewport={'width':390,'height':844});p=c.new_page();watch(p)
  p.add_init_script("""const old=HTMLCanvasElement.prototype.getContext;HTMLCanvasElement.prototype.getContext=function(t,...a){return t==='webgl'||t==='webgl2'||t==='experimental-webgl'?null:old.call(this,t,...a)}""")
  p.goto(url,wait_until='networkidle');p.locator('#activate').click();p.wait_for_function("document.querySelector('#viewer-note').textContent.includes('Не удалось')",timeout=15000)
  check('No-WebGL fallback visible poster',p.locator('#poster').is_visible());check('No-WebGL STEP usable',p.locator('#step').is_visible());p.screenshot(path=str(args.proof_dir/'fallback.png'));c.close()
  check('No page JS errors',not errors,errors);check('No local HTTP errors',not failures,failures);check('No external network',not external,external)
  browser.close()
 server.shutdown()
report={"engine":"Chromium/ANGLE SwiftShader, local HTTP project prefix; no physical phone/GPU","passed":sum(c['passed'] for c in checks),"total":len(checks),"checks":checks,"metrics":metrics}
(root/'verification/browser-results.json').write_text(json.dumps(report,ensure_ascii=False,indent=2));print(json.dumps(report,ensure_ascii=False,indent=2))

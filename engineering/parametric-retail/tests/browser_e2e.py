#!/usr/bin/env python3
"""Actual Chromium on localhost at the GitHub project prefix, not a physical phone."""
from http.server import SimpleHTTPRequestHandler,ThreadingHTTPServer
import functools,hashlib,json,os,tempfile,threading,sys,time
from pathlib import Path
from urllib.parse import urlsplit,unquote
from playwright.sync_api import sync_playwright
ROOT=Path(__file__).resolve().parents[1]
OUT=Path(os.environ["TESSERA_BROWSER_OUT"]) if "TESSERA_BROWSER_OUT" in os.environ else Path(tempfile.mkdtemp(prefix="tessera-browser-"));OUT.mkdir(parents=True,exist_ok=True)
SHARED=Path(os.environ.get("TESSERA_PORTFOLIO_REPO",str(ROOT.parents[1])))
prefix="/portfolio/engineering/parametric-retail/"
class Handler(SimpleHTTPRequestHandler):
 def log_message(self,*a):pass
 def translate_path(self,path):
  p=unquote(urlsplit(path).path)
  if p.startswith(prefix):return str(ROOT/p[len(prefix):])
  if p.startswith("/portfolio/"):return str(SHARED/p[len("/portfolio/"):])
  return str(ROOT/"nonexistent")
server=ThreadingHTTPServer(("127.0.0.1",0),Handler)
threading.Thread(target=server.serve_forever,daemon=True).start()
url=f"http://127.0.0.1:{server.server_port}"+prefix
flags=["--no-sandbox","--no-zygote","--disable-dev-shm-usage","--use-gl=angle","--use-angle=swiftshader","--enable-unsafe-swiftshader","--in-process-gpu","--ignore-gpu-blocklist"]
checks=[];metrics={}
def check(name,condition,detail=None):
 checks.append({"name":name,"pass":bool(condition),"detail":detail})
 if not condition:raise AssertionError(name+": "+str(detail))
def text_of(p,s):return p.locator(s).inner_text()
def snap(p,name,full=False):p.screenshot(path=str(OUT/(name+".png")),full_page=full,animations="disabled")
def errors(p):
 err=[];http=[]
 p.on("pageerror",lambda e:err.append(str(e)))
 p.on("response",lambda r:http.append([r.status,r.url]) if r.status>=400 and r.url.startswith("http://127.0.0.1") else None)
 return err,http
def await_3d(p,count):
 p.wait_for_function("(n)=>document.querySelector('#canvas-host').dataset.parts===String(n)&&!document.querySelector('#tools').hidden",arg=count,timeout=30000)
 check("3D named body count "+str(count),p.locator("#canvas-host").get_attribute("data-parts")==str(count))
 check("actual draw calls "+str(count),int(p.locator("#canvas-host").get_attribute("data-draw-calls") or 0)>0)
def layout(p,label):
 a=p.evaluate("()=>[document.documentElement.clientWidth,document.documentElement.scrollWidth]")
 check(label+" no overflow",a[1]<=a[0]+1,a)
def image_ready(p):
 p.locator("#poster").scroll_into_view_if_needed();p.wait_for_function("document.querySelector('#poster').complete&&document.querySelector('#poster').naturalWidth>0")
try:
 with sync_playwright() as pw:
  browser=pw.chromium.launch(executable_path=os.environ.get("CHROMIUM_EXECUTABLE","/tmp/chromium"),headless=True,args=flags)
  c=browser.new_context(viewport={"width":1440,"height":900},accept_downloads=True,reduced_motion="reduce");p=c.new_page();err,http=errors(p)
  response=p.goto(url,wait_until="domcontentloaded");check("desktop status",response.status==200)
  p.evaluate("document.fonts.ready");image_ready(p);p.evaluate("window.scrollTo(0,0)");p.wait_for_timeout(250)
  layout(p,"desktop")
  check("default exact model",text_of(p,"#case-name")=="Atelier" and text_of(p,"#bodies")=="120 / 44")
  check("accessible catalog",p.locator(".case[aria-pressed=true]").count()==1)
  resources=p.evaluate("()=>performance.getEntriesByType('resource').map(e=>({url:e.name,size:e.transferSize}))")
  check("no GLB STEP or viewer on initial load",not any(".glb" in x["url"] or ".step" in x["url"] or "/three/" in x["url"] for x in resources))
  metrics["cold_initial_bytes"]=sum(x["size"] for x in resources)
  metrics["cold_initial_dcl_ms"]=p.evaluate("performance.getEntriesByType('navigation')[0].domContentLoadedEventEnd")
  snap(p,"desktop")
  check("source ZIP link",p.locator('a.source').get_attribute('href')=='tessera-source.zip')
  # Assets loaded on explicit request; real WebGL rendering, category filtering.
  start=time.monotonic();p.locator("#toggle-3d").click();await_3d(p,120);metrics["software_webgl_activation_ms"]=round((time.monotonic()-start)*1000,1)
  check("triangle count",p.locator("#canvas-host").get_attribute("data-model-triangles")=="81896")
  check("canvas visible",p.locator("#canvas-host canvas").is_visible());p.evaluate("window.scrollTo(0,0)");snap(p,"desktop-3d")
  p.locator('[data-view="front"]').click()
  canvas=p.locator("#canvas-host canvas");canvas.scroll_into_view_if_needed();box=canvas.bounding_box();picked=False
  for x in [.34,.35,.36,.37,.38,.39,.40,.41,.42,.43,.44,.45,.48,.5,.55,.60,.63,.64,.65,.66]:
   canvas.click(position={"x":box["width"]*x,"y":box["height"]*.50})
   if text_of(p,"#picked")!="T–01 / сборка":picked=True;break
  check("actual canvas ray selects CAD part",picked,text_of(p,"#picked"))
  p.locator('[data-view="iso"]').click()
  p.locator("#explode").evaluate("el=>{el.value='70';el.dispatchEvent(new Event('input',{bubbles:true}))}")
  check("explode slider applies actual node transforms",p.locator("#canvas-host").get_attribute("data-explode")=="0.7" and p.locator("#explode-value").inner_text()=="70%")
  p.locator('[data-view="front"]').click();check("front orientation selected",p.locator('[data-view="front"]').get_attribute("aria-pressed")=="true")
  p.locator('[data-view="back"]').click();check("rear orientation selected",p.locator('[data-view="back"]').get_attribute("aria-pressed")=="true")
  p.locator("#group").select_option("deck");check("shelf filter applied",p.locator("#canvas-host").get_attribute("data-visible-parts")=="4")
  p.locator("#group").select_option("fastener");check("fastener filter applied",p.locator("#canvas-host").get_attribute("data-visible-parts")=="88")
  p.locator("#group").select_option("all");check("full assembly restored",p.locator("#canvas-host").get_attribute("data-visible-parts")=="120")
  p.locator('[data-view="iso"]').click();snap(p,"desktop-exploded")
  p.locator('[data-case="compact"]').click();await_3d(p,101);check("compact exact metadata",text_of(p,"#bodies")=="101 / 36" and p.locator("#step-link").get_attribute("href")=="examples/compact/assembly.step")
  p.locator('[data-case="gallery"]').click();await_3d(p,139);check("gallery exact metadata",text_of(p,"#bodies")=="139 / 52" and p.locator("#parts-link").get_attribute("href")=="examples/gallery/parts.zip")
  check("GLB only on inspect",not p.evaluate("()=>performance.getEntriesByType('resource').some(e=>e.name.endsWith('.step'))"))
  p.locator("#toggle-3d").click();check("3D disposed and poster restored",p.locator("#poster").is_visible() and p.locator("#canvas-host canvas").count()==0)
  image_ready(p);check("gallery render loaded",p.locator("#poster").evaluate("e=>[1120,1344].includes(e.naturalWidth)"))
  # Direct user-triggered download integrity, not a fetch attached to 3D.
  with p.expect_download(timeout=30000) as ev:p.locator("#step-link").click()
  d=ev.value
  with tempfile.TemporaryDirectory() as td:
   f=Path(td)/"test.step";d.save_as(f);expected=ROOT/"examples/gallery/assembly.step"
   check("STEP download byte identity",hashlib.sha256(f.read_bytes()).digest()==hashlib.sha256(expected.read_bytes()).digest())
  # Non-catalog parameters matching independent Python source acceptance.
  for sid,val in [('width','777'),('depth','413'),('height','1298'),('hole-pitch','72'),('slots','1, 5, 10')]:p.locator('#'+sid).fill(val)
  p.locator("#finish").select_option("pearl");check("valid custom editor",not p.locator("#export-config").is_disabled() and "362" in text_of(p,"#form-message"))
  check("dimension diagram drawn",p.locator("#blueprint rect").count()>=8 and "851" in text_of(p,"#sketch-caption"))
  p.locator("#slots").fill("1,2");check("invalid spacing blocks export",p.locator("#export-config").is_disabled())
  p.locator("#slots").fill("1, 5, 10");p.locator("#height").fill("99");check("invalid envelope blocks export",p.locator("#export-config").is_disabled())
  p.locator("#height").fill("1298");check("repaired parameters unlock export",not p.locator("#export-config").is_disabled())
  p.locator('[data-slot="5"]').click();check("slot toggle updates input",p.locator("#slots").input_value()=="1, 10")
  p.locator('[data-slot="5"]').click();check("slot toggle restored",p.locator("#slots").input_value()=="1, 5, 10")
  with p.expect_download() as ev:p.locator("#export-config").click()
  d=ev.value
  with tempfile.TemporaryDirectory() as td:
   f=Path(td)/"test.json";d.save_as(f);cfg=json.loads(f.read_text())
   check("custom JSON matches Python schema",cfg==dict(name="tessera-custom",frame_width_mm=777,frame_depth_mm=413,height_mm=1298,pitch_mm=72,shelf_slots=[1,5,10],finish="pearl"),cfg)
  snap(p,"editor")
  p.locator("#reset-config").click();check("reset selected gallery preset",p.locator("#width").input_value()=="1160")
  # Load lazy feature images via scrolling.
  p.locator(".feature-grid").scroll_into_view_if_needed()
  p.wait_for_function("Array.from(document.querySelectorAll('.feature-grid img')).every(x=>x.complete&&x.naturalWidth>0)")
  check("detail and exploded actual image assets",p.locator(".feature-grid img").count()==2)
  check("desktop no script/HTTP errors",not err and not http,{"script":err,"http":http});c.close()
  # Mobile emulation: initial real layouts and touch enabled WebGL at 390 px.
  for width in [390,320]:
   c=browser.new_context(viewport={"width":width,"height":844},is_mobile=True,has_touch=True,reduced_motion="reduce")
   p=c.new_page();err,http=errors(p);p.goto(url,wait_until="domcontentloaded");image_ready(p);p.evaluate("window.scrollTo(0,0)");layout(p,f"mobile {width}");snap(p,f"mobile-{width}")
   p.locator('[data-case="compact"]').click();image_ready(p);check(f"mobile {width} variant",text_of(p,"#case-name")=="Compact")
   if width==390:
    p.locator("#toggle-3d").click();await_3d(p,101);layout(p,"mobile 390 WebGL");snap(p,"mobile-390-3d");p.locator("#toggle-3d").click()
   p.locator("#editor").scroll_into_view_if_needed();layout(p,f"mobile {width} editor");check(f"mobile {width} form",not p.locator("#export-config").is_disabled())
   check(f"mobile {width} errors",not err and not http,{"script":err,"http":http});c.close()
  # Force context unavailability to verify fallback working deliberately.
  c=browser.new_context(viewport={"width":390,"height":844});c.add_init_script("const o=HTMLCanvasElement.prototype.getContext;HTMLCanvasElement.prototype.getContext=function(t,...a){return /^webgl/.test(t)?null:o.call(this,t,...a)}")
  p=c.new_page();err,http=errors(p);p.goto(url,wait_until="domcontentloaded");image_ready(p);p.locator("#toggle-3d").click()
  p.wait_for_function("document.querySelector('#stage-note').textContent.includes('недоступно')")
  check("no WebGL graceful fallback",p.locator("#poster").is_visible() and p.locator("#step-link").is_visible() and p.locator("#tools").is_hidden())
  check("fallback editor remains available",not p.locator("#export-config").is_disabled());c.close();browser.close()
except Exception as exc:
 checks.append({"name":"exception","pass":False,"detail":repr(exc)});raise
finally:
 server.shutdown()
 result={"engine":"Headless Chromium, ANGLE SwiftShader, project-prefix HTTP test; mobile emulation, no physical device","checks":checks,"passed":sum(x["pass"] for x in checks),"total":len(checks),"measurements":metrics}
 (OUT/"browser-results.json").write_text(json.dumps(result,ensure_ascii=False,indent=2)+"\n")
 (ROOT/"verification/browser-results.json").write_text(json.dumps(result,ensure_ascii=False,indent=2)+"\n")
 print(json.dumps(result,ensure_ascii=False,indent=2))

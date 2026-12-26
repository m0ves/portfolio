"""Cross-case viewer regression audit. Run from a full portfolio checkout.

Optional --axe path/to/axe.min.js enables WCAG-tagged automated checks.
Actual Chromium/SwiftShader; no physical phone or full WCAG certification.
"""
import argparse,json,threading,functools,tempfile,time
from pathlib import Path
from http.server import SimpleHTTPRequestHandler,ThreadingHTTPServer
from playwright.sync_api import sync_playwright
ROOT=Path(__file__).resolve().parents[3]
CASES=("parametric-fixture","parametric-retail")
FLAGS=['--no-sandbox','--no-zygote','--disable-dev-shm-usage','--use-gl=angle','--use-angle=swiftshader','--enable-unsafe-swiftshader','--in-process-gpu','--ignore-gpu-blocklist']
INSTRUMENT="""async()=>{const {Viewer}=await import('./viewer.js');const THREE=await import('three');const draw=Viewer.prototype.draw;Viewer.prototype.draw=function(){window.auditViewer=this;return draw.call(this)};window.auditProjection=()=>{const v=window.auditViewer;v.model.updateMatrixWorld(true);v.camera.updateMatrixWorld(true);let n=0,outside=0,maxX=0,maxY=0;const vec=new THREE.Vector3;v.model.traverse(o=>{if(!o.isMesh||!o.visible)return;const pos=o.geometry.attributes.position;for(let i=0;i<pos.count;i++){vec.fromBufferAttribute(pos,i).applyMatrix4(o.matrixWorld).project(v.camera);n++;maxX=Math.max(maxX,Math.abs(vec.x));maxY=Math.max(maxY,Math.abs(vec.y));if(Math.abs(vec.x)>1||Math.abs(vec.y)>1||Math.abs(vec.z)>1)outside++}});return {vertices:n,outside,maxX,maxY,width:v.host.clientWidth,height:v.host.clientHeight,aspect:v.camera.aspect}}}"""
def main():
 ap=argparse.ArgumentParser(description=__doc__);ap.add_argument("--browser",default="/tmp/chromium");ap.add_argument("--axe",type=Path);ap.add_argument("--out",type=Path,required=True);args=ap.parse_args();args.out.mkdir(parents=True,exist_ok=True)
 delayed=set()
 class H(SimpleHTTPRequestHandler):
  def log_message(self,*a):pass
  def do_GET(self):
   if self.path in delayed:time.sleep(2.5)
   try:super().do_GET()
   except (ConnectionResetError,BrokenPipeError):pass
 results={}
 with tempfile.TemporaryDirectory() as td:
  (Path(td)/"portfolio").symlink_to(ROOT,target_is_directory=True)
  server=ThreadingHTTPServer(("127.0.0.1",0),functools.partial(H,directory=td));threading.Thread(target=server.serve_forever,daemon=True).start()
  base=f"http://127.0.0.1:{server.server_port}/portfolio/engineering/"
  with sync_playwright() as pw:
   browser=pw.chromium.launch(executable_path=args.browser,headless=True,args=FLAGS)
   for case in CASES:
    align=case.endswith("fixture");prefix=f"/portfolio/engineering/{case}/"
    url=base+case+"/";controls="#controls" if align else "#tools";button="#activate" if align else "#toggle-3d";modelname="studio" if align else "atelier"
    state={"checks":[],"axe":[],"projection":[],"errors":[]}
    def check(name,value,detail=None):
     state["checks"].append({"name":name,"passed":bool(value),"detail":detail})
     if not value:raise AssertionError(case+"/"+name+":"+str(detail))
    def ready(p,preset=None):
     p.locator(controls).wait_for(state="visible",timeout=30000)
     if preset:
      check("selected "+preset,p.locator(f'[data-case="{preset}"]').get_attribute("aria-pressed")=="true")
     check("one active canvas",p.locator("#canvas-host canvas").count()==1)
    def project(p,label):
     p.wait_for_timeout(150)
     d=p.evaluate("window.auditProjection()");state["projection"].append({"label":label,**d})
     check(label+" within projection",d["outside"]==0,d)
    def axe(p,label):
     if args.axe is None:return
     p.add_script_tag(path=str(args.axe))
     r=p.evaluate("""async()=>await axe.run(document,{runOnly:{type:'tag',values:['wcag2a','wcag2aa','wcag21a','wcag21aa']}})""")
     v=[{"id":x["id"],"impact":x["impact"],"targets":[n["target"] for n in x["nodes"]]} for x in r["violations"]]
     state["axe"].append({"label":label,"violations":v,"passes":len(r["passes"]),"incomplete":[x["id"] for x in r["incomplete"]]})
     check(label+" axe-core",not v,v)
    for width in (1440,390,320,768):
     ctx=browser.new_context(viewport={"width":width,"height":920 if width==1440 else 844},accept_downloads=True,reduced_motion="reduce");p=ctx.new_page()
     p.on("pageerror",lambda e:state["errors"].append(str(e)))
     p.goto(url,wait_until="networkidle")
     check(f"{width} layout",p.evaluate("document.documentElement.scrollWidth<=document.documentElement.clientWidth+1"))
     if width in (1440,390):
      axe(p,f"{width} poster")
     # Click actual keyboard-focused toggle; ensure correct model bounds validated.
     p.evaluate(INSTRUMENT)
     p.locator(button).focus();p.keyboard.press("Enter");ready(p,modelname)
     project(p,f"{width} assembled")
     if width in (1440,390):axe(p,f"{width} 3D")
     p.locator("#explode").fill("100");project(p,f"{width} exploded")
     if width==1440:
      p.set_viewport_size({"width":390,"height":844});project(p,"resize to 390 exploded")
      p.set_viewport_size({"width":1440,"height":920});project(p,"resize to 1440 exploded")
     if align:
      p.locator("#release").fill("8");project(p,f"{width} released")
      p.locator("#top").click();project(p,f"{width} top")
     else:
      p.locator('[data-view="front"]').click();project(p,f"{width} front")
      p.locator("#group").select_option("deck")
      check("filter part selector",p.locator("#part-select option").count()==5)
      p.locator("#part-select").focus();p.keyboard.press("End")
      check("keyboard part detail",p.locator("#part-select").input_value()=="deck_3" and "deck 3" in p.locator("#picked").inner_text())
      p.locator("#group").select_option("frame")
      check("hidden selection reset",p.locator("#part-select").input_value()=="")
     close="#close-viewer" if align else button
     p.locator(close).focus();p.keyboard.press("Enter")
     check(f"{width} closed",p.locator("#canvas-host canvas").count()==0 and p.locator("#poster").is_visible() and p.locator(controls).is_hidden())
     check("GPU disposed flag",p.evaluate("window.auditViewer.dead"))
     check("close keyboard focus",p.evaluate("document.activeElement.id")==button[1:])
     if width==390:
      # Delay metadata response, then cancel while loading. An obsolete request
      # must not resurrect its canvas or alter the poster state.
      delayed_path=prefix+f"examples/{modelname}/"+("manifest.json" if align else "scene.json")
      delayed.add(delayed_path)
      p.route("**/*",lambda route:route.continue_()) # disable HTTP cache for intentional slow response
      p.reload(wait_until="networkidle");p.evaluate(INSTRUMENT)
      p.locator(button).click();p.wait_for_function("(s)=>document.querySelector(s).textContent.includes('Отменить')",arg=button)
      p.locator(button).click();p.wait_for_timeout(3000);delayed.clear();p.unroute("**/*")
      check("cancel pending 3D",p.locator("#canvas-host canvas").count()==0 and p.locator("#poster").is_visible() and p.locator(controls).is_hidden())
      # Wrong-case GLB with the same node names (ALIGN) or different count
      # (TESSERA) must be rejected by the geometry/metadata correspondence guard.
      p.locator('[data-case="compact"]').click()
      bad_url="**/examples/compact/assembly.glb"
      p.route(bad_url,lambda route:route.fulfill(status=200,content_type="model/gltf-binary",body=(ROOT/"engineering"/case/"examples"/modelname/"assembly.glb").read_bytes()))
      p.locator(button).click()
      p.wait_for_function("(s)=>document.querySelector(s).textContent.includes('Открыть')",arg=button,timeout=30000)
      check("mismatched GLB fallback",p.locator("#poster").is_visible() and p.locator(controls).is_hidden() and p.locator("#canvas-host canvas").count()==0)
      p.unroute(bad_url)
      p.locator(button).click();ready(p,"compact");project(p,"reopen correct compact")
      p.locator(close).click()
      if align:
       p.locator("#restore").click();p.locator('[name=work_width_mm]').fill("119.5")
       check("decimal browser validity",p.locator('[name=work_width_mm]').evaluate("e=>!e.validity.stepMismatch"))
       with p.expect_download() as ev:p.locator("#config-form button[type=submit]").click()
       check("decimal JSON download",json.loads(Path(ev.value.path()).read_text())["work_width_mm"]==119.5)
      else:
       p.locator("#width").fill("681.5")
       check("decimal browser validity",p.locator("#width").evaluate("e=>!e.validity.stepMismatch"))
       p.locator('[data-case="gallery"]').click()
       check("custom editor preserved",p.locator("#width").input_value()=="681.5")
       p.locator("#reset-config").click()
       check("reset applies selected gallery",p.locator("#width").input_value()=="1160")
       p.locator("#slots").fill("0, 1")
       check("invalid field announced",p.locator("#slots").get_attribute("aria-invalid")=="true" and p.locator("#export-config").is_disabled())
     ctx.close()
    check("no unhandled page errors",not state["errors"],state["errors"])
    state["passed"]=sum(c["passed"] for c in state["checks"]);state["total"]=len(state["checks"]);results[case]=state
    (args.out/(case+".json")).write_text(json.dumps(state,indent=2,ensure_ascii=False)+"\n")
    print(case,state["passed"],"/",state["total"],flush=True)
   browser.close()
  server.shutdown()
 return 0
if __name__=="__main__":raise SystemExit(main())

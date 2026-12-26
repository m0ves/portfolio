"""Independent baseline probes for both configurators. Browser interactions on actual static project-prefix routes."""
from pathlib import Path
from http.server import SimpleHTTPRequestHandler,ThreadingHTTPServer
import argparse,functools,threading,json,time,traceback,os
from urllib.parse import quote
from playwright.sync_api import sync_playwright
ROOT=Path(__file__).resolve().parents[3]
ap=argparse.ArgumentParser(description='Real browser audit of FORMA and LUMEN, mounted under a GitHub Pages project prefix')
ap.add_argument('--root',type=Path,default=ROOT)
ap.add_argument('--output',type=Path,default=None)
ap.add_argument('--browser',default=os.getenv('CHROMIUM_EXECUTABLE','/tmp/chromium'))
ap.add_argument('--axe',type=Path,help='Optional external axe-core 4.x script, not a runtime dependency')
ap.add_argument('--skip-a11y',action='store_true');ap.add_argument('--skip-graphics',action='store_true')
args=ap.parse_args()
from tempfile import mkdtemp
from urllib.parse import urlsplit
root=args.root.resolve();out=(args.output or Path(mkdtemp(prefix='portfolio-lumen-forma-audit-'))).resolve();out.mkdir(parents=True,exist_ok=True)
class Quiet(SimpleHTTPRequestHandler):
 def log_message(self,*a):pass
 def translate_path(self,path):
  url=urlsplit(path)
  if not url.path.startswith('/portfolio/'):return str(root/'__not_found__')
  return super().translate_path('/'+url.path[len('/portfolio/'):])
server=ThreadingHTTPServer(('127.0.0.1',0),functools.partial(Quiet,directory=str(root)));threading.Thread(target=server.serve_forever,daemon=True).start()
prefix=f'http://127.0.0.1:{server.server_port}/portfolio/web/'
AXE=args.axe
cases={'forma':('forma-configurator/','#enable-3d','#review-kit','#kit-dialog'),'lumen':('lighting-lab/','#activate-3d','#open-spec','#spec-dialog')}
report={'axe_enabled':bool(AXE) and not args.skip_a11y,'engine':'Headless Chromium Angle SwiftShader; local HTTP project prefix; simulated widths, not physical devices','checks':[],'a11y':[],'measurements':[],'logs':[]}
def check(name,value,detail=None):
 report['checks'].append({'name':name,'pass':bool(value),'detail':detail})
 print(('PASS' if value else 'FAIL'),name,str(detail)[:220],flush=True)
def shot(page,name,sel=None):
 try:
  if sel:page.locator(sel).screenshot(path=out/(name+'.png'),animations='disabled',timeout=20000)
  else:page.screenshot(path=out/(name+'.png'),animations='disabled')
 except Exception as e:check(name+' screenshot',False,str(e))
def cfg(p):return json.loads(p.locator('#stage').get_attribute('data-config'))
def choose(p,k,v):p.locator(f'label:has(input[name="{k}"][value="{v}"])').click()
def axis(p,k):return p.locator('#canvas-host').get_attribute('data-'+k)
def live(p,k):
 p.locator('#stage').scroll_into_view_if_needed();p.locator(cases[k][1]).click()
 p.wait_for_function("document.querySelector('#canvas-host canvas') && document.querySelector('#stage-status').textContent.includes('3D /')",timeout=35000)
 p.wait_for_function("Number(document.querySelector('#canvas-host').dataset.drawCount)>0",timeout=35000)
def monitor(p,k):
 errs=[];p.on('pageerror',lambda e:errs.append(('pageerror',str(e))))
 p.on('console',lambda e:errs.append((e.type,e.text)) if e.type in ('error','warning') else None)
 return errs
def setup(b,k,w=1440,h=1024,device_scale_factor=1,touch=False,url=None,init=None):
 c=b.new_context(viewport={'width':w,'height':h},device_scale_factor=device_scale_factor,is_mobile=touch,has_touch=touch,reduced_motion='reduce',accept_downloads=True)
 p=c.new_page();errs=monitor(p,k)
 if init:p.add_init_script(init)
 p.goto(url or prefix+cases[k][0],wait_until='networkidle',timeout=30000)
 p.wait_for_function("document.querySelector('#stage').dataset.estimate",timeout=15000)
 p.evaluate("document.fonts.ready")
 return c,p,errs
def axe(p,k,where):
 if args.skip_a11y or not AXE:return
 p.add_script_tag(path=str(AXE))
 r=p.evaluate("async()=>await axe.run(document,{runOnly:{type:'tag',values:['wcag2a','wcag2aa','wcag21a','wcag21aa','best-practice']}})")
 compact=[]
 for x in r['violations']:
  compact.append({'id':x['id'],'impact':x['impact'],'nodes':[{'target':n['target'],'summary':n['failureSummary'],'html':n['html']} for n in x['nodes']]})
 report['a11y'].append({'case':k,'state':where,'violations':compact,'passes':len(r['passes']),'incomplete':len(r['incomplete'])})
 print('AXE',k,where,[(x['id'],len(x['nodes'])) for x in compact],flush=True)
def safe(f,name):
 try:f()
 except Exception as e:
  check(name,False,'exception: '+str(e))
  print(traceback.format_exc(),flush=True)
TRACK="""(()=>{window.auditContexts=[];const old=HTMLCanvasElement.prototype.getContext;HTMLCanvasElement.prototype.getContext=function(t,...a){const g=old.call(this,t,...a);if(g&&['webgl','webgl2','experimental-webgl'].includes(t)&&!auditContexts.includes(g))auditContexts.push(g);return g};})()"""
with sync_playwright() as pw:
 b=pw.chromium.launch(executable_path=args.browser,headless=True,args=['--no-sandbox','--no-zygote','--disable-dev-shm-usage','--use-gl=angle','--use-angle=swiftshader','--enable-unsafe-swiftshader','--ignore-gpu-blocklist','--in-process-gpu'])
 for k in cases:
  for w,h,dpr,touch in [(1440,1024,1,False),(768,1024,1,False),(720,512,2,False),(390,844,2,True),(320,740,1,True)]:
   def layout():
    c,p,errs=setup(b,k,w,h,dpr,touch)
    try:
     data=p.evaluate("""()=>({width:document.documentElement.clientWidth,scrollWidth:document.documentElement.scrollWidth,initialBytes:performance.getEntriesByType('resource').reduce((s,e)=>s+e.transferSize,0)+performance.getEntriesByType('navigation')[0].transferSize,three:performance.getEntriesByType('resource').some(x=>x.name.includes('three.module')),dcl:performance.getEntriesByType('navigation')[0].domContentLoadedEventEnd})""")
     check(f'{k} layout {w}px',data['scrollWidth']==data['width'] and not data['three'],data);report['measurements'].append({'case':k,'layout':w,**data})
     shot(p,f'{k}-{w}-initial','#stage')
     if k=='forma':
      gap=p.evaluate("()=>document.querySelector('.camera-controls').getBoundingClientRect().top-document.querySelector('#surface').getBoundingClientRect().bottom")
      check(f'forma unobstructed model viewport {w}px',gap>=-0.1,gap)

     if w==320 or w==1440:axe(p,k,f'{w}-initial')
     p.locator(cases[k][2]).click()
     box=p.locator(cases[k][3]).bounding_box()
     good=p.locator(cases[k][3]).evaluate('e=>e.open && e.scrollWidth<=e.clientWidth+1')
     check(f'{k} modal {w}px',good and box['width']<=w and box['height']<=h,box)
     shot(p,f'{k}-{w}-modal',cases[k][3])
     if w==320 or w==1440:axe(p,k,f'{w}-modal')
     p.keyboard.press('Escape')
     check(f'{k} modal focus {w}px',p.evaluate('document.activeElement.id')==cases[k][2][1:])
     check(f'{k} no JS error {w}px',not any(e[0]=='pageerror' for e in errs),errs)
    finally:c.close()
   safe(layout,f'{k} layout suite {w}px')
 def lumen_state():
  init= prefix+cases['lumen'][0]+'?lumen='+quote(json.dumps({'product':'terra','size':'m','shade':'graphite','metal':'nickel','kelvin':4000,'brightness':25}))+'#lab'
  c,p,errs=setup(b,'lumen',url=init)
  try:
   check('lumen valid shared link restores Terra',cfg(p)['product']=='terra',cfg(p))
   choose(p,'product','mira')
   p.locator('#share').click();p.wait_for_function("!document.querySelector('#share-field').hidden")
   choose(p,'shade','chalk')
   share=p.locator('#share-url').input_value()
   check('lumen exposed share URL follows current edits','%22chalk%22' in share,share)
   expected=cfg(p);p.reload(wait_until='networkidle');p.wait_for_function("document.querySelector('#stage').dataset.estimate")
   check('lumen shared-link edits survive reload',cfg(p)==expected,{'before':expected,'after':cfg(p)})
   p.locator('#add-compare').click()
   choose(p,'product','vesper');p.locator('#add-compare').click();axe(p,'lumen','compare')
   p.locator('.compare-remove').first.click();check('lumen remove moves focus to existing actionable element',p.evaluate("!!document.activeElement.closest('.comparison-card,.comparison-empty')"))
   # Malformed imported data must not affect configuration, nor execute interpolated user code.
   expected=cfg(p)
   bad={'schema':'LUMEN-LIGHTING/1','configuration':{**expected,'shade':'<img src=x onerror=window.bad=1>'}}
   p.locator('#import-file').set_input_files({'name':'bad.json','mimeType':'application/json','buffer':json.dumps(bad).encode()})
   p.wait_for_function("document.querySelector('#feedback').dataset.error==='true'")
   check('lumen invalid malicious imported configuration rejected',cfg(p)==expected and not p.evaluate('Boolean(window.bad)'))
   p.locator('#import-file').set_input_files({'name':'with-bom.json','mimeType':'application/json','buffer':b'\xef\xbb\xbf'+json.dumps({'schema':'LUMEN-LIGHTING/1','configuration':{**expected,'brightness':0},'estimate':{'total':1}}).encode()})
   p.wait_for_timeout(300)
   check('lumen imported BOM file accepted and recomputed',cfg(p)['brightness']==0 and p.locator('#stage').get_attribute('data-estimate')!='1',p.locator('#feedback').inner_text())
  finally:c.close()
 safe(lumen_state,'lumen deep link state suite')
 for k in cases:
  if args.skip_graphics:continue
  def graphics():
   c,p,errs=setup(b,k,390,844,2,True,init=TRACK)
   try:
    for i in range(3):
     live(p,k)
     shot(p,f'{k}-390-live-{i}','#stage')
     canv=p.locator('#canvas-host canvas')
     dim=canv.evaluate('e=>({w:e.width,h:e.height})')
     check(f'{k} dpr pixel budget activation {i}',dim['w']*dim['h']<=1100000,dim)
     draws=int(axis(p,'draw-count'));p.wait_for_timeout(700)
     check(f'{k} render-on-demand idle {i}',int(axis(p,'draw-count'))==draws,{'first':draws,'later':axis(p,'draw-count')})
     p.locator('[data-view="front"]').click();p.wait_for_timeout(150)
     p.locator(cases[k][1]).click()
     p.wait_for_timeout(150)
     alive=p.evaluate('auditContexts.filter(x=>!x.isContextLost()).length')
     check(f'{k} explicit context released after disable {i}',alive==0,{'created':p.evaluate('auditContexts.length'),'live':alive})
    live(p,k)
    if k=='lumen':
     check('lumen reopened selects actual orbit',p.locator('#view-orbit').get_attribute('aria-pressed')=='true' and axis(p,'view')=='orbit',{'ui':p.locator('#view-orbit').get_attribute('aria-pressed'),'render':axis(p,'view')})
    # Explicit context loss exercises real WebGL event and the user recovery path.
    p.evaluate("auditContexts.filter(x=>!x.isContextLost()).at(-1).getExtension('WEBGL_lose_context').loseContext()")
    p.wait_for_timeout(300)
    p.wait_for_function("document.querySelector('#fallback').hidden===false")
    check(f'{k} context loss falls back and retry available',p.locator(cases[k][1]).is_enabled(),{'status':p.locator('#stage-status').inner_text(),'pressed':p.locator(cases[k][1]).get_attribute('aria-pressed')})
    if p.locator(cases[k][1]).is_enabled():
     live(p,k);check(f'{k} actual retry after context loss',p.locator('#canvas-host canvas').is_visible())
    else:
     check(f'{k} actual retry after context loss',False,'button disabled')
   finally:
    report['logs'].append({'case':k,'scenario':'lifecycle forced loss','messages':errs})
    c.close()
  safe(graphics,f'{k} context lifecycle suite')
 # Asset outage must preserve meaningful content and explicit recovery.
 def lumen_failure():
  c=b.new_context(viewport={'width':390,'height':844},has_touch=True,is_mobile=True,reduced_motion='reduce');p=c.new_page();errs=monitor(p,'lumen')
  try:
   p.route('**/assets/catalog.json',lambda route:route.fulfill(status=503,content_type='text/plain',body='temporarily unavailable'))
   p.goto(prefix+cases['lumen'][0],wait_until='networkidle');p.wait_for_timeout(400)
   check('lumen catalog recovery visible and no unhandled JS',bool(p.locator('#feedback').inner_text().strip()) and not any(e[0]=='pageerror' for e in errs),{'feedback':p.locator('#feedback').inner_text(),'errors':errs})
   shot(p,'lumen-catalog-failure','.config-panel')
  finally:c.close()
 safe(lumen_failure,'lumen catalog outage suite')
 # Asset failure after initial load and explicit retry all the way back to active controls.
 def recover_catalog():
  c=b.new_context(viewport={'width':390,'height':844},has_touch=True,is_mobile=True,reduced_motion='reduce');p=c.new_page();errs=monitor(p,'lumen')
  try:
   p.route('**/assets/catalog.json',lambda route:route.fulfill(status=503,content_type='text/plain',body='temporarily unavailable'))
   p.goto(prefix+cases['lumen'][0],wait_until='networkidle');p.wait_for_function("!document.querySelector('#catalog-retry').hidden")
   check('lumen catalog gate disables dead commands',not p.locator('#open-spec').is_enabled() and not p.locator('#activate-3d').is_enabled() and p.locator('#stage-poster').is_visible())
   p.unroute('**/assets/catalog.json');p.locator('#catalog-retry').click();p.wait_for_function("document.querySelector('#stage').dataset.estimate")
   check('lumen retry restores actual catalog and controls',p.locator('#open-spec').is_enabled() and cfg(p)['product']=='mira' and p.locator('#stage').get_attribute('data-estimate')=='28400')
  finally:c.close()
 safe(recover_catalog,'catalog recovery click suite')
 for k in cases:
  def failed_poster():
   c=b.new_context(viewport={'width':390,'height':844},has_touch=True,is_mobile=True,reduced_motion='reduce');p=c.new_page();errs=monitor(p,k)
   try:
    route='**/hero.webp' if k=='forma' else '**/assets/mira.webp'
    p.route(route,lambda r:r.fulfill(status=404,content_type='text/plain',body='missing'))
    p.goto(prefix+cases[k][0],wait_until='networkidle');p.wait_for_function("document.querySelector('#stage').dataset.estimate")
    check(f'{k} poster failure shows actual fallback',p.locator('#fallback svg').is_visible() and not any(e[0]=='pageerror' for e in errs))
    choose(p,'wood','oak') if k=='forma' else choose(p,'shade','chalk')
    p.locator('#reset-config').click()
    check(f'{k} reset does not revive missing poster',p.locator('#fallback svg').is_visible())
   finally:c.close()
  safe(failed_poster,f'{k} poster recovery suite')
 def local_blocked():
  init="Object.defineProperty(window,'localStorage',{get(){throw new DOMException('Disabled','SecurityError')}})"
  c,p,errs=setup(b,'lumen',390,844,1,True,init=init)
  try:
   check('lumen storage blocked notice visible',p.locator('#storage-notice').is_visible())
   p.locator('#add-compare').click()
   check('lumen comparison still works without storage',p.locator('.comparison-card').count()==1)
   p.locator('#open-spec').click();comment=' =HYPERLINK("https://example.test","open")'
   p.locator('#brief-comment').fill(comment)
   import csv,io
   with p.expect_download() as e:p.locator('#download-csv').click()
   rows=list(csv.reader(io.StringIO(Path(e.value.path()).read_text(encoding='utf-8-sig')),delimiter=';'))
   row=next(x for x in rows if x and x[0]=='Комментарий')
   check('lumen CSV includes neutralized comment',row[1]=="'"+comment,row)
   with p.expect_download() as e:p.locator('#download-json').click()
   j=json.loads(Path(e.value.path()).read_bytes());check('lumen JSON preserves literal comment',j['comment']==comment,j['comment'])
  finally:c.close()
 safe(local_blocked,'lumen storage and local export suite')
 delay_import='''(()=>{const old=File.prototype.text||Blob.prototype.text;File.prototype.text=function(...a){const raw=old.apply(this,a);return this.name==='first.json'?new Promise(r=>setTimeout(r,700)).then(()=>raw):raw;}})()'''
 for k in cases:
  def concurrent_imports():
   c,p,errs=setup(b,k,1440,1024,1,False,init=delay_import)
   try:
    initial=cfg(p);schema='forma-kit/v1' if k=='forma' else 'LUMEN-LIGHTING/1'
    first={**initial,('width' if k=='forma' else 'brightness'):(1200 if k=='forma' else 11)}
    second={**initial,('width' if k=='forma' else 'brightness'):(2000 if k=='forma' else 99)}
    for f,conf in [('first.json',first),('second.json',second)]:
     p.locator('#import-file').set_input_files({'name':f,'mimeType':'application/json','buffer':json.dumps({'schema':schema,'configuration':conf}).encode()})
    p.wait_for_timeout(900)
    check(f'{k} concurrent import newest file wins',cfg(p)==second,cfg(p))
   finally:c.close()
  safe(concurrent_imports,f'{k} concurrent file reader suite')
 if not args.skip_graphics:
  # Renderer allocation counters and actual pixel changes, not a synthetic data model.
  for k in cases:
   def resources_and_touch():
    c,p,errs=setup(b,k,390,844,2,True,init=TRACK)
    try:
     live(p,k);canvas=p.locator('#canvas-host canvas')
     import hashlib
     firstHash=hashlib.sha256(canvas.screenshot()).hexdigest()
     original={n:axis(p,n) for n in ('geometries','textures','geometry-builds','finish-updates')}
     for i in range(9):
      if k=='forma':
       choose(p,'wood',['oak','ash','walnut'][i%3]);choose(p,'frame',['olive','chalk','graphite'][i%3])
      else:
       choose(p,'shade',['olive','graphite','chalk'][i%3]);choose(p,'metal',['black','nickel','brass'][i%3])
      canvas.scroll_into_view_if_needed();p.wait_for_timeout(110)
     if k=='forma':
      choose(p,'wood','ash')
     else:choose(p,'shade','olive')
     canvas.scroll_into_view_if_needed();p.wait_for_timeout(300)
     finalHash=hashlib.sha256(canvas.screenshot()).hexdigest()
     end={n:axis(p,n) for n in original}
     check(f'{k} same-shape finish edits preserve GL allocations',original['geometries']==end['geometries'] and original['textures']==end['textures'],{'before':original,'after':end})
     if k=='forma':
      check('forma finish edits never rebuild geometry',original['geometry-builds']==end['geometry-builds']=='1' and int(end['finish-updates'])>=10,end)
     check(f'{k} real material pixel differences',firstHash!=finalHash)
     # A true shape edit must update the visible measured dimensions.
     if k=='forma':
      choose(p,'width','2000');canvas.scroll_into_view_if_needed();p.wait_for_function("document.querySelector('#canvas-host').dataset.widthMm==='2000'")
      check('forma shape edit rebuilds once',axis(p,'geometry-builds')=='2')
     else:
      choose(p,'product','terra');choose(p,'size','m');canvas.scroll_into_view_if_needed();p.wait_for_function("document.querySelector('#canvas-host').dataset.heightMm==='1660'")
      check('lumen actual Terra M nondegenerate faces',axis(p,'mesh-triangles')=='8640')
     # Real Chromium touch events; no JS synthetic click or state substitution.
     canvas.scroll_into_view_if_needed();box=canvas.bounding_box();x=box['x']+box['width']*.50;y=box['y']+box['height']*.55
     touch=c.new_cdp_session(p)
     oldAz,oldEl=axis(p,'azimuth'),axis(p,'elevation');oldScroll=p.evaluate('scrollY')
     touch.send('Input.dispatchTouchEvent',{'type':'touchStart','touchPoints':[{'x':x,'y':y}]})
     for d in (20,40,65,90):touch.send('Input.dispatchTouchEvent',{'type':'touchMove','touchPoints':[{'x':x,'y':y-d}]});p.wait_for_timeout(30)
     touch.send('Input.dispatchTouchEvent',{'type':'touchEnd','touchPoints':[]});p.wait_for_timeout(400)
     check(f'{k} vertical swipe scrolls page without orbit change',p.evaluate('scrollY')>oldScroll+10 and axis(p,'azimuth')==oldAz and axis(p,'elevation')==oldEl,{'scroll_before':oldScroll,'scroll_after':p.evaluate('scrollY'),'before':[oldAz,oldEl],'after':[axis(p,'azimuth'),axis(p,'elevation')]})
     canvas.scroll_into_view_if_needed();box=canvas.bounding_box();x=box['x']+box['width']*.40;y=box['y']+box['height']*.5
     oldAz=axis(p,'azimuth');touch.send('Input.dispatchTouchEvent',{'type':'touchStart','touchPoints':[{'x':x,'y':y}]})
     for d in (20,40,65,90):touch.send('Input.dispatchTouchEvent',{'type':'touchMove','touchPoints':[{'x':x+d,'y':y}]});p.wait_for_timeout(30)
     touch.send('Input.dispatchTouchEvent',{'type':'touchEnd','touchPoints':[]});p.wait_for_timeout(200)
     check(f'{k} horizontal swipe changes actual orbit',axis(p,'azimuth')!=oldAz,{'before':oldAz,'after':axis(p,'azimuth')})
     canvas.focus()
     eventAllowed=canvas.evaluate("e=>e.dispatchEvent(new WheelEvent('wheel',{deltaY:-150,ctrlKey:true,cancelable:true,bubbles:true}))")
     check(f'{k} Ctrl-wheel browser zoom not intercepted',eventAllowed)
     shot(p,f'{k}-revised-live-variant','#stage')
    finally:c.close()
   safe(resources_and_touch,f'{k} resources and touch suite')
 b.close()
server.shutdown()
report['total']=len(report['checks']);report['passed']=sum(x['pass'] for x in report['checks'])
(out/'probes.json').write_text(json.dumps(report,ensure_ascii=False,indent=2))
print('RESULT',report['passed'],'/',report['total'])
if report['passed']!=report['total'] or any(x['violations'] for x in report['a11y']):raise SystemExit(1)

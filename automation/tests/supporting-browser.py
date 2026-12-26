#!/usr/bin/env python3
"""Browser smoke/interaction regression for portfolio supporting demos.

Requires Python Playwright and Chromium (playwright install chromium, or --browser).
Serves the checkout under the GitHub Pages URL prefix, denies off-site requests,
uses only demonstration data, and writes a JSON report to the chosen directory.
"""
from pathlib import Path
from http.server import SimpleHTTPRequestHandler,ThreadingHTTPServer
import functools,threading,os,json,argparse,tempfile
from urllib.parse import urlsplit
from playwright.sync_api import sync_playwright
ROOT=Path(__file__).resolve().parents[2]
ap=argparse.ArgumentParser(description=__doc__);ap.add_argument('--width',choices=(320,390,1440),type=int,default=1440)
ap.add_argument('--browser',default=os.getenv('CHROMIUM_PATH'),help='Optional Chromium executable; defaults to Playwright bundled Chromium')
ap.add_argument('--out',type=Path,default=Path(tempfile.gettempdir())/'portfolio-supporting-qa')
args=ap.parse_args();OUT=args.out.resolve();OUT.mkdir(parents=True,exist_ok=True)
class Handler(SimpleHTTPRequestHandler):
 def log_message(self,*a): pass
 def translate_path(self,path):
  p=urlsplit(path).path
  return super().translate_path('/'+p[len('/portfolio/'):]) if p.startswith('/portfolio/') else str(ROOT/'__not_found__')
server=ThreadingHTTPServer(('127.0.0.1',0),functools.partial(Handler,directory=str(ROOT)));threading.Thread(target=server.serve_forever,daemon=True).start()
base=f'http://127.0.0.1:{server.server_port}/portfolio/'
flags=['--no-sandbox','--no-zygote','--disable-dev-shm-usage','--use-gl=angle','--use-angle=swiftshader','--enable-unsafe-swiftshader','--in-process-gpu','--ignore-gpu-blocklist']
report=[]
def ck(name,v,detail=None):
 row={'name':name,'ok':bool(v),'detail':detail};report.append(row);print(row,flush=True)
def active(p):
 return p.evaluate("()=>[document.activeElement?.tagName,document.activeElement?.id,document.activeElement?.className,document.activeElement?.textContent?.trim().slice(0,40)]")
def text(p,sel):return p.locator(sel).inner_text()
def download_json(p,sel):
 with p.expect_download() as e: p.locator(sel).click()
 return json.loads(e.value.path().read_text())
def newpage(b,path,disable_webgl=False):
 ctx=b.new_context(viewport={'width':args.width,'height':900 if args.width>500 else 740},reduced_motion='reduce',is_mobile=args.width<500,has_touch=args.width<500,accept_downloads=True)
 external=[];errors=[];console=[];http=[]
 def onroute(route):
  if route.request.url.startswith(base) or route.request.url.startswith(('blob:','data:','about:')): route.continue_()
  else:external.append(route.request.url);route.abort()
 ctx.route('**/*',onroute)
 if disable_webgl:ctx.add_init_script("""const raw=HTMLCanvasElement.prototype.getContext;HTMLCanvasElement.prototype.getContext=function(t,...a){if(['webgl','webgl2','experimental-webgl'].includes(t))return null;return raw.call(this,t,...a)};""")
 p=ctx.new_page()
 p.on('pageerror',lambda e: errors.append(str(e)))
 p.on('console',lambda m: console.append([m.type,m.text[:400]]) if m.type in ('error','warning') else None)
 p.on('response', lambda res: http.append([res.status,res.url]) if res.status>=400 and res.url.startswith(base) else None)
 p.goto(base+path,wait_until='domcontentloaded',timeout=20000);p.wait_for_timeout(300)
 return ctx,p,errors,console,http,external
def done(ctx,p,errors,console,http,external,path):
 ck(path+' page no errors or nonlocal requests',not(errors or http or external or any(level=='error' for level,_ in console)),[errors,http,external,console])
 ctx.close()
with sync_playwright() as pw:
 b=pw.chromium.launch(executable_path=args.browser,headless=True,args=flags)
 ctx,p,*log=newpage(b,'automation/')
 for scenario in ['intake','documents','order']:
  for i in range(3):
   for j in range(3):
    p.locator(f'[data-scenario="{scenario}"]').click()
    choice=p.locator('#replies button').nth(i).inner_text()
    p.locator('#replies button').nth(i).click()
    focus1=active(p)
    det=p.locator('#replies button').nth(j).inner_text()
    p.locator('#replies button').nth(j).click()
    focus2=active(p)
    data=download_json(p,'#download-result')
    ck(f'automation {scenario} {i}/{j} export',data.get('sent') is False and data['detail']['value']==det and data['task']==text(p,'#result-task') and len(data['route'])==4)
    if i==0 and j==0:
     ck(f'automation {scenario} after selecting task focus', focus1[0]=='BUTTON' and focus1[2] is not None,focus1)
     ck(f'automation {scenario} after selecting detail focus',focus2[0]=='BUTTON',focus2)
     p.locator('#replies button').click()
     ck(f'automation {scenario} focus card after action',active(p)[1] in ('result-title','download-result'),active(p))
    p.locator('#reset-chat').click()
    ck(f'automation {scenario} {i}/{j} reset',p.locator('#download-result').is_disabled() and p.locator('#replies button').count()==3)
 done(ctx,p,*log,'automation')
 ctx,p,*log=newpage(b,'ai/')
 for s in ('document','cad','meeting'):
  p.locator(f'[data-task="{s}"]').click()
  p.locator('[data-node="output"]').click()
  data=download_json(p,'#export-example')
  ck('ai '+s+' inspect and export',data['model_called'] is False and len(data['route'])==5 and len(data['result'])>2 and 'Результат' in text(p,'#inspector-title'))
  p.locator('#run-example').click();p.wait_for_function("document.querySelector('#step-progress').textContent.startsWith('Шаг 2 ')",timeout=6000)
  p.locator('#run-example').click();ck('ai '+s+' pause preserves step','Шаг 2 из 5' in text(p,'#step-progress') and 'Продолжить' in text(p,'#run-example'))
  p.locator('#run-example').click();ck('ai '+s+' continue same step','Шаг 2 из 5' in text(p,'#step-progress'))
  p.wait_for_function("document.querySelector('#next-step').disabled",timeout=6000)
  ck('ai '+s+' run ends',p.locator('#next-step').is_disabled() and 'пример пройден' in text(p,'#step-progress'))
  seen=p.evaluate("()=>{let b=document.querySelector('.n-node.is-current').getBoundingClientRect(),c=document.querySelector('.n-map-scroll').getBoundingClientRect();return b.left>=c.left-1&&b.right<=c.right+1}");ck('ai '+s+' current node visible',seen)
  p.locator('#reset-example').click();ck('ai '+s+' reset','Шаг 1 из 5' in text(p,'#step-progress'))
 done(ctx,p,*log,'ai')
 ctx,p,*log=newpage(b,'media/')
 ck('media document width',p.evaluate('document.documentElement.scrollWidth<=document.documentElement.clientWidth+2'),p.evaluate('document.documentElement.scrollWidth'))
 p.locator('[data-scene-view="diagram"]').click()
 p.locator('[data-chapter="3"]').click()
 p.locator('#layer-captions').uncheck()
 data=download_json(p,'#export-plan')
 ck('media plan matches stage', data['preview']['view']=='diagram' and data['preview']['layers']['captions'] is False and 30<=data['preview']['time_seconds']<=31)
 with p.expect_download() as e:p.locator('#export-frame').click()
 raw=e.value.path().read_bytes();ck('media actual PNG',raw[:8]==b'\x89PNG\r\n\x1a\n' and len(raw)>1000,len(raw))
 p.locator('#scene-screen').focus();p.keyboard.press('Space');p.wait_for_timeout(200)
 ck('media keyboard play','Пауза' in text(p,'#play-text'));p.keyboard.press('ArrowLeft')
 ck('media keyboard seek pauses','Смотреть' in text(p,'#play-text'))
 done(ctx,p,*log,'media')
 ctx,p,*log=newpage(b,'robotics/')
 p.locator('#r-x').fill('350');p.locator('#r-y').fill('350')
 ck('robotics point outside status','Вне' in text(p,'#r-status'))
 p.locator('#r-x').fill('999')
 ck('robotics invalid input explicitly flagged',p.locator('#r-x').get_attribute('aria-invalid')=='true' and 'Цель не изменена' in text(p,'#r-input-error'),p.locator('#r-x').input_value())
 p.locator('#r-reset').click();ck('robotics reset',p.locator('#r-x').input_value()=='180' and p.locator('#r-y').input_value()=='110')
 p.locator('#r-target').focus();p.keyboard.press('ArrowRight');ck('robotics keyboard step',p.locator('#r-x').input_value()=='185')
 for s in ('circle','square','monogram'):
  p.locator(f'[data-path="{s}"]').click()
  with p.expect_download() as e:p.locator('#r-export').click()
  doc=e.value.path().read_text();ck('robotics geometry SVG '+s,'<polyline' in doc and 'no hardware commands' in doc)
 done(ctx,p,*log,'robotics')
 ctx,p,*log=newpage(b,'visual/')
 p.locator('#render-detail').click();ck('visual render dialog',p.locator('#render-viewer').evaluate('(e)=>e.open') and active(p)[1]=='viewer-close')
 p.keyboard.press('+');ck('visual zoom keyboard','110%' in text(p,'#viewer-scale'));
 for _ in range(25):p.keyboard.press('ArrowUp')
 data=p.evaluate("()=>{let i=document.querySelector('#viewer-image'),b=document.querySelector('#viewer-canvas').getBoundingClientRect();return {cw:b.width,ch:b.height,nw:i.naturalWidth,nh:i.naturalHeight,z:parseFloat(i.style.getPropertyValue('--zoom')),py:parseFloat(i.style.getPropertyValue('--pan-y'))}}")
 limit=max(0,(min(data['ch'],data['cw']*data['nh']/data['nw'])*data['z']-data['ch'])/2)
 ck('visual letterbox pan limit',abs(data['py'])<=limit+.1,[data,limit]);p.keyboard.press('Escape')
 ck('visual dialog close restores focus',not p.locator('#render-viewer').evaluate('(e)=>e.open') and active(p)[1]=='render-detail',active(p))
 p.locator('[data-mode="model"]').click()
 try:p.wait_for_function("document.querySelector('#camera-model').loaded && !document.querySelector('#camera-model').hidden",timeout=12000);ck('visual actual GLB',True)
 except Exception:ck('visual actual GLB',False,text(p,'#scene-status'))
 if p.locator('#model-reset').is_visible() and p.locator('#model-reset').is_enabled():p.locator('#model-reset').click()
 p.locator('[data-mode="render"]').click()
 ck('visual render recover',p.locator('#study-render').is_visible())
 done(ctx,p,*log,'visual')
 ctx,p,*log=newpage(b,'engineering/cubesat/')
 ck('cubesat opens poster without 3D requests',p.locator('#c-poster').is_visible() and p.locator('#c-model').is_hidden() and not p.evaluate("performance.getEntriesByType('resource').some(e=>e.name.includes('model-viewer.min.js')||e.name.includes('cubesat.glb'))"))
 p.locator('#c-stage-toggle').click()
 try:
  p.wait_for_function("document.querySelector('#c-model').loaded && !document.querySelector('#c-model').hidden && document.querySelector('#c-stage').classList.contains('is-3d')",timeout=12000)
  ck('cubesat actual GLB',True)
  p.locator('[data-part="electronics"]').click();p.locator('[data-view="front"]').click()
  ck('cubesat part and view',p.locator('[data-part="electronics"]').get_attribute('aria-pressed')=='true' and p.locator('[data-view="front"]').get_attribute('aria-pressed')=='true')
  p.locator('#c-reset').click();ck('cubesat reset',p.locator('[data-part="frame"]').get_attribute('aria-pressed')=='true')
  p.locator('#c-render').click();ck('cubesat poster',p.locator('#c-model').is_hidden() and p.locator('#c-poster').is_visible())
 except Exception as e:ck('cubesat actual GLB',False,str(e)[:150])
 done(ctx,p,*log,'cubesat')
 for path,button,status,poster in [('visual/','[data-mode="model"]','#scene-status','#study-render'),('engineering/cubesat/','#c-render','#c-model-status','#c-poster')]:
  ctx,p,*log=newpage(b,path,True)
  p.locator(button).click()
  p.wait_for_timeout(1500)
  ck(path+' no-WebGL fallback visible, message promptly',p.locator(poster).is_visible() and 'WebGL 2 недоступен' in text(p,status),[text(p,status),p.locator(poster).is_visible(),log[0]])
  ck(path+' no-WebGL fallback did not import renderer',not p.evaluate("performance.getEntriesByType('resource').some(e=>e.name.includes('model-viewer.min.js'))"),log[1])
  done(ctx,p,*log,path+' no-WebGL')
 # Archived layouts retain their original design, but must not claim a
 # loaded model when WebGL context creation fails.
 for path,button,status,poster,container in (
     ('web/experiments/studio-atlas/','#toggle-3d','#model-message','#tank-render','#model-container'),
     ('web/experiments/multiverse/engineering/',None,'#e-model-message','#e-poster','#e-model'),
 ):
  ctx,p,*log=newpage(b,path,True)
  if button:p.locator(button).click()
  ck(path+' no-WebGL fallback visible, message promptly',p.locator(poster).is_visible() and p.locator(container).is_hidden() and 'WebGL 2 недоступен' in text(p,status),text(p,status))
  ck(path+' no-WebGL fallback did not import renderer',not p.evaluate("performance.getEntriesByType('resource').some(e=>e.name.includes('model-viewer.min.js'))"),log[1])
  done(ctx,p,*log,path+' no-WebGL')
 b.close()
server.shutdown()
(OUT/f'interact-{args.width}.json').write_text(json.dumps(report,ensure_ascii=False,indent=2))
print('PASS',sum(x['ok'] for x in report),'/',len(report))

raise SystemExit(0 if all(row['ok'] for row in report) else 1)

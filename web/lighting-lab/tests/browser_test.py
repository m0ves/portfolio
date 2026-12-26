"""Actual Chromium E2E; launch against the static portfolio entry, not a component mock."""
from pathlib import Path
import tempfile,subprocess,os,time,json,hashlib,io
from playwright.sync_api import sync_playwright
from PIL import Image
ROOT=Path(__file__).resolve().parents[3]
OUTPUT=Path(os.environ.get('LUMEN_TEST_OUTPUT',tempfile.mkdtemp(prefix='lumen-test-'))).resolve();OUTPUT.mkdir(parents=True,exist_ok=True)
PORT=int(os.environ.get('LUMEN_PORT','8837'))
URL=f'http://127.0.0.1:{PORT}/web/lighting-lab/'
server=subprocess.Popen(['python','-m','http.server',str(PORT),'--bind','127.0.0.1'],cwd=ROOT,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
checks=[]
def verify(label,ok):
    assert ok,label
    checks.append(label)
def events(page):
    logs=[];responses=[];page.on('pageerror',lambda e:logs.append(('pageerror',str(e))))
    page.on('console',lambda msg:logs.append((msg.type,msg.text)) if msg.type in ('error','warning') else None)
    page.on('requestfailed',lambda r:logs.append(('requestfailed',r.url,str(r.failure))))
    page.on('response',lambda r:responses.append((r.status,r.url)))
    return logs,responses
def load(page):
    page.goto(URL,wait_until='networkidle')
    page.wait_for_function("document.querySelector('#stage').dataset.estimate")
    page.evaluate("document.fonts.ready")
def cfg(page):return json.loads(page.locator('#stage').get_attribute('data-config'))
def price(page):return int(page.locator('#stage').get_attribute('data-estimate'))
def choose(page,key,value):
    page.locator(f'label:has(input[name="{key}"][value="{value}"])').click()
def overflow(page):return page.evaluate("document.documentElement.scrollWidth-document.documentElement.clientWidth")
def screenshot(page,name,full=False):page.screenshot(path=OUTPUT/name,full_page=full,animations='disabled')
def dl(page,key):
    with page.expect_download() as e:page.locator(key).click()
    return Path(e.value.path()).read_bytes()
def resources(page):return page.evaluate("performance.getEntriesByType('resource').map(e=>[e.name,e.decodedBodySize])")
def diag(page):return page.locator('#canvas-host').evaluate('e=>({...e.dataset})')
def scroll_stage(page):
    page.locator('#stage').scroll_into_view_if_needed()
def live(page):
    scroll_stage(page);page.locator('#activate-3d').click();page.wait_for_function("document.querySelector('#stage').dataset.mode==='live'",timeout=35000);page.wait_for_function("Number(document.querySelector('#canvas-host').dataset.drawCount)>0",timeout=35000)
def waitdraw(page,before):
    scroll_stage(page);page.wait_for_function("n=>Number(document.querySelector('#canvas-host').dataset.drawCount)>n",arg=before,timeout=20000)
def hashcanvas(page):return hashlib.sha256(page.locator('#canvas-host canvas').screenshot()).hexdigest()
try:
    time.sleep(.5)
    with sync_playwright() as pw:
        launch={'headless':True,'args':['--no-sandbox','--use-gl=angle','--use-angle=swiftshader','--enable-unsafe-swiftshader','--disable-dev-shm-usage','--renderer-process-limit=2']}
        binary=os.environ.get('LUMEN_CHROMIUM')
        if binary:launch['executable_path']=binary
        browser=pw.chromium.launch(**launch)
        c=browser.new_context(viewport={'width':1440,'height':1000},device_scale_factor=1,accept_downloads=True,reduced_motion='reduce')
        p=c.new_page();logs,resp=events(p);load(p)
        verify('default state 28,400 RUB and expected configuration',price(p)==28400 and cfg(p)=={'product':'mira','size':'s','shade':'clay','metal':'brass','kelvin':2700,'brightness':75})
        verify('desktop 1440 no overflow',overflow(p)==0)
        verify('collection renders loaded',p.locator('.hero-image img').evaluate('e=>e.complete&&e.naturalWidth===1320'))
        initial_res=resources(p)
        verify('cold load avoids downloading Three.js',not any('three.module.js' in x[0] for x in initial_res))
        nav=p.evaluate("performance.getEntriesByType('navigation').map(x=>({dcl:x.domContentLoadedEventEnd,load:x.loadEventEnd,decoded:x.decodedBodySize,transfer:x.transferSize}))[0]")
        screenshot(p,'desktop-home.png')
        # Catalog link and changing products must alter parameter choices.
        p.locator('[data-product="vesper"]').click()
        verify('catalog opens Vesper default with correct size and price',cfg(p)['product']=='vesper' and cfg(p)['size']=='m' and price(p)==38600)
        choose(p,'size','s');choose(p,'shade','olive');choose(p,'metal','brass');choose(p,'kelvin',2200)
        verify('SVG fallback diagram corresponds to changed geometry and lighting',p.locator('#fallback svg').is_visible() and '420' in p.locator('#fallback svg').get_attribute('aria-label') and '2200' in p.locator('#fallback svg').get_attribute('aria-label'))
        verify('alternative estimate independently correct',price(p)==36800)
        # Native keyboard semantics; no DOM reconstruction loses focus in same control set.
        radio=p.locator('input[name="shade"][value="olive"]');radio.focus();radio.press('ArrowRight')
        verify('keyboard radio changes finish and price',cfg(p)['shade']=='graphite' and price(p)==36200)
        p.locator('#brightness').focus();p.locator('#brightness').press('Home')
        verify('brightness zero valid and price unchanged',cfg(p)['brightness']==0 and price(p)==36200)
        p.locator('#night-toggle').click()
        verify('night switches diagram appearance',p.locator('#stage').get_attribute('data-night')=='true' and p.locator('#fallback svg').is_visible())
        p.locator('#night-toggle').click()
        p.locator('#add-compare').click();p.locator('#add-compare').click()
        verify('snapshot duplicate prevented',p.locator('.comparison-card').count()==1)
        choose(p,'product','terra');choose(p,'size','m')
        verify('changed lamp resets valid defaults and alternative size',cfg(p)['product']=='terra' and cfg(p)['size']=='m' and price(p)==57900)
        p.locator('#add-compare').click();choose(p,'product','mira');p.locator('#add-compare').click()
        verify('three independent comparison snapshots',p.locator('.comparison-card').count()==3 and [int(x) for x in p.locator('.compare-price').evaluate_all("els=>els.map(e=>e.dataset.total)")]==[36200,57900,28400])
        choose(p,'shade','chalk');p.locator('#add-compare').click()
        verify('fourth snapshot rejected',p.locator('.comparison-card').count()==3 and p.locator('#feedback').get_attribute('data-error')=='true')
        p.reload(wait_until='networkidle');p.wait_for_function("document.querySelector('#stage').dataset.estimate")
        verify('state and snapshots survive reload',cfg(p)['shade']=='chalk' and p.locator('.comparison-card').count()==3)
        p.locator('.compare-edit').first.click()
        verify('editing snapshot restores original exact parameters',cfg(p)['product']=='vesper' and cfg(p)['brightness']==0 and price(p)==36200)
        p.locator('.compare-remove').last.click();verify('remove individual comparison snapshot',p.locator('.comparison-card').count()==2)
        p.locator('#open-spec').click()
        verify('native accessible dialog and initial focus',p.locator('#spec-dialog').evaluate('d=>d.open') and p.evaluate('document.activeElement.id')=='close-spec')
        screenshot(p,'desktop-dialog.png')
        p.locator('#brief-comment').fill('Локальный бриф')
        exported=json.loads(dl(p,'#download-json'))
        verify('actual JSON download matches state, estimate and brief',exported['configuration']==cfg(p) and exported['estimate']['total']==36200 and exported['comment']=='Локальный бриф')
        downloaded=dl(p,'#download-csv').decode('utf-8-sig')
        verify('actual CSV contains same estimate', '"Итого";"36200"' in downloaded and '"Температура, К";"2200"' in downloaded)
        p.keyboard.press('Escape');verify('Escape closes dialog and restores trigger focus',not p.locator('#spec-dialog').evaluate('d=>d.open') and p.evaluate('document.activeElement.id')=='open-spec')
        choose(p,'product','mira');exported['estimate']['total']=1
        p.locator('#import-file').set_input_files({'name':'test.json','mimeType':'application/json','buffer':json.dumps(exported).encode()})
        p.wait_for_function("document.querySelector('#feedback').textContent.includes('пересчитана')")
        verify('import recalculates tampered price',price(p)==36200 and cfg(p)==exported['configuration'])
        exported['configuration']['shade']='bad'
        p.locator('#import-file').set_input_files({'name':'bad.json','mimeType':'application/json','buffer':json.dumps(exported).encode()})
        p.wait_for_function("document.querySelector('#feedback').dataset.error==='true'")
        verify('invalid import leaves current state unchanged',price(p)==36200 and cfg(p)['shade']=='graphite')
        exported['configuration']={**cfg(p),'brightness':42}
        p.locator('#import-file').set_input_files({'name':'brightness.json','mimeType':'application/json','buffer':json.dumps(exported).encode()})
        p.wait_for_function("document.querySelector('#brightness').value==='42'")
        verify('arbitrary integral brightness imports without range mismatch',cfg(p)['brightness']==42 and p.locator('#brightness-label').text_content()=='42%')
        p.locator('#brightness').focus();p.locator('#brightness').press('Home')
        p.locator('#share').click();p.wait_for_function("document.querySelector('#share-url').value.includes('lumen=')")
        share=p.locator('#share-url').input_value()
        p.goto(share,wait_until='networkidle');p.wait_for_function("document.querySelector('#stage').dataset.estimate")
        verify('share URL reconstructs exact selected configuration',cfg(p)['product']=='vesper' and price(p)==36200 and cfg(p)['brightness']==0)
        p.locator('#clear-compare').click();verify('clear comparisons',p.locator('.comparison-card').count()==0)
        choose(p,'product','mira');live(p)
        d=diag(p);verify('real Mira geometry, size, draws',d['diameterMm']=='300' and d['heightMm']=='470' and int(d['drawCalls'])>5 and int(d['meshTriangles'])==11136 and int(d['triangles'])>=11136)
        h=hashcanvas(p);screenshot(p,'desktop-live.png')
        p.wait_for_timeout(600);before_idle=int(diag(p)['drawCount']);p.wait_for_timeout(600)
        verify('render on demand; no idle frame loop',int(diag(p)['drawCount'])==before_idle)
        led='2700'
        # 6 actual geometric envelopes, not just model state.
        geom=[]
        for product,ds in [('mira',[(300,470),(360,540)]),('vesper',[(420,650),(520,800)]),('terra',[(370,1470),(440,1660)])]:
            choose(p,'product',product)
            for size,(d0,h0) in zip(('s','m'),ds):
                choose(p,'size',size);scroll_stage(p)
                p.wait_for_function("a=>document.querySelector('#canvas-host').dataset.product===a[0]&&Number(document.querySelector('#canvas-host').dataset.diameterMm)===a[1]&&Number(document.querySelector('#canvas-host').dataset.heightMm)===a[2]",arg=[product,d0,h0],timeout=25000)
                g=diag(p);geom.append({'product':product,'size':size,'diameter_mm':int(g['diameterMm']),'height_mm':int(g['heightMm']),'triangles':int(g['triangles']),'mesh_triangles':int(g['meshTriangles']),'draw_calls':int(g['drawCalls']),'parts':int(g['parts'])})
                if size=='m':screenshot(p,product+'-live.png')
        verify('all six Three.js measured envelopes match selected dimensions',len(geom)==6)
        verify('different shapes alter actual rendered pixels',hashcanvas(p)!=h)
        before=int(diag(p)['drawCount']);hash0=hashcanvas(p);choose(p,'shade','clay');choose(p,'metal','black');choose(p,'kelvin',4000);p.locator('#brightness').focus();p.locator('#brightness').press('End');waitdraw(p,before)
        d=diag(p);verify('surface and light changes applied to actual rendered group',d['shade']=='clay' and d['metal']=='black' and d['kelvin']=='4000' and d['brightness']=='100' and hashcanvas(p)!=hash0)
        before=int(diag(p)['drawCount']);hash0=hashcanvas(p);p.locator('#night-toggle').click();waitdraw(p,before);verify('night toggles actual lighting and pixels',diag(p)['night']=='true' and hashcanvas(p)!=hash0)
        before=int(diag(p)['drawCount']);p.locator('#view-front').click();waitdraw(p,before);verify('front camera selected',diag(p)['view']=='front');front=hashcanvas(p)
        before=int(diag(p)['drawCount']);p.locator('#view-under').click();waitdraw(p,before);verify('under camera renders distinct image',diag(p)['view']=='under' and hashcanvas(p)!=front)
        before=int(diag(p)['drawCount']);p.locator('#canvas-host canvas').focus();p.locator('#canvas-host canvas').press('ArrowLeft');waitdraw(p,before);verify('keyboard camera orbit works',diag(p)['view']=='orbit')
        before=int(diag(p)['drawCount']);p.locator('#zoom-in').click();waitdraw(p,before);verify('zoom changes actual camera scale',float(diag(p)['zoom'])>1)
        before=int(diag(p)['drawCount']);p.locator('#reset-camera').click();waitdraw(p,before);verify('reset returns camera to original zoom',diag(p)['zoom']=='1.000')
        perf=p.evaluate("performance.getEntriesByName('lumen-live').map(x=>x.duration)[0]");live_res=resources(p)
        choose(p,'product','mira');p.locator('#night-toggle').click();p.wait_for_function("document.querySelector('#canvas-host').dataset.product==='mira'&&document.querySelector('#canvas-host').dataset.night==='false'")
        p.locator('#stage').scroll_into_view_if_needed()
        screenshot(p,'desktop-final-live.png')
        p.set_viewport_size({'width':1440,'height':1030});p.locator('#lab').evaluate("e=>e.scrollIntoView({block:'start',behavior:'instant'})");p.wait_for_timeout(350)
        screenshot(p,'portfolio-preview.png')
        p.locator('#activate-3d').click();verify('toggle off releases canvas and returns to original poster',p.locator('#canvas-host canvas').count()==0 and p.locator('#stage').get_attribute('data-mode')=='poster')
        live(p);verify('3D can re-open after releasing context',int(diag(p)['drawCount'])>0)
        verify('desktop no JS errors or unexpected HTTP failures',not logs and not [x for x in resp if x[0]>=400])
        verify('no external runtime HTTP requests',all(x[1].startswith('http://127.0.0.1:') for x in resp))
        c.close()
        for w in [390,320]:
            mob=browser.new_context(viewport={'width':w,'height':844 if w==390 else 740},device_scale_factor=1,is_mobile=True,has_touch=True,accept_downloads=True,reduced_motion='reduce')
            mp=mob.new_page();mlogs,mresp=events(mp);load(mp)
            verify(f'mobile {w}px no horizontal overflow',overflow(mp)==0)
            screenshot(mp,f'mobile-{w}-home.png',True)
            choose(mp,'product','terra');choose(mp,'size','m')
            verify(f'mobile {w}px controls update geometry and estimate',cfg(mp)['size']=='m' and price(mp)==57900 and mp.locator('#fallback svg').is_visible())
            mp.locator('#open-spec').click();verify(f'mobile {w}px dialog fits',mp.locator('#spec-dialog').bounding_box()['width']<=w)
            screenshot(mp,f'mobile-{w}-dialog.png');mp.locator('#close-spec').click()
            if w==390:
                live(mp);mp.wait_for_function("document.querySelector('#canvas-host').dataset.heightMm==='1660'");verify('mobile WebGL actually draws and layout remains within viewport',int(diag(mp)['meshTriangles'])==8640 and int(diag(mp)['triangles'])>=8640 and overflow(mp)==0)
                screenshot(mp,'mobile-390-live.png');choose(mp,'shade','chalk');scroll_stage(mp);mp.wait_for_function("document.querySelector('#canvas-host').dataset.shade==='chalk'");verify('mobile live material change',diag(mp)['shade']=='chalk')
            verify(f'mobile {w}px no page errors or HTTP failures',not [v for v in mlogs if v[0]=='pageerror'] and not [x for x in mresp if x[0]>=400])
            mob.close()
        for w in [768,1024,1280,1920]:
            bc=browser.new_context(viewport={'width':w,'height':900},device_scale_factor=1,reduced_motion='reduce')
            bp=bc.new_page();load(bp);verify(f'{w}px intermediate/large layout no overflow',overflow(bp)==0)
            bp.locator('#lab').scroll_into_view_if_needed();verify(f'{w}px stage and configurator fit viewport width',bp.locator('#stage').bounding_box()['width']<=w and bp.locator('.config-panel').bounding_box()['width']<=w);bc.close()
        fallback=browser.new_context(viewport={'width':390,'height':844},device_scale_factor=1,is_mobile=True,has_touch=True,reduced_motion='reduce')
        fp=fallback.new_page();flogs,fresp=events(fp)
        fp.add_init_script("""(() => {const old=HTMLCanvasElement.prototype.getContext;HTMLCanvasElement.prototype.getContext=function(t,...a){if(['webgl','webgl2','experimental-webgl'].includes(t))return null;return old.call(this,t,...a);};})();""")
        load(fp);fp.locator('#activate-3d').click();fp.wait_for_function("document.querySelector('#stage-status').textContent.includes('без WebGL')")
        verify('actual WebGL API unavailable, fallback SVG appears without uncaught JS exception',fp.locator('#fallback svg').is_visible() and not [x for x in flogs if x[0]=='pageerror'])
        choose(fp,'product','vesper');choose(fp,'size','s')
        verify('fallback updates shape and pricing',price(fp)==31800 and '420' in fp.locator('#fallback svg').get_attribute('aria-label'))
        fp.locator('#open-spec').click();verify('spec preserved without WebGL',fp.locator('#spec-dialog').evaluate('d=>d.open'));fp.locator('#close-spec').click();scroll_stage(fp)
        screenshot(fp,'mobile-webgl-off.png');fallback.close()
        browser.close()
        report={'checks':checks,'count':len(checks),'geometry':geom,'initial_resources':initial_res,'live_resources':live_res,'navigation':nav,'activation_ms':perf,'logs':logs,'limitations':['Local Chromium software SwiftShader; no device/physical photometry benchmark.','Forced WebGL context failure exercised.','Latency is a local observation, not production network speed.']}
        (OUTPUT/'verification.json').write_text(json.dumps(report,indent=2,ensure_ascii=False))
        print(json.dumps({'passed':len(checks),'activation_ms':perf,'output':str(OUTPUT),'geometry':geom},ensure_ascii=False))
finally:
    server.terminate();server.wait(timeout=10)

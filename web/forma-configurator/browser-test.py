"""Actual local Chromium E2E. Install Playwright or set FORMA_CHROMIUM to a known browser.
Run from anywhere: python web/forma-configurator/browser-test.py
Outputs screenshots and report under FORMA_TEST_OUTPUT (default temp directory).
"""
import os,json,time,tempfile,subprocess,hashlib,io
from pathlib import Path
from playwright.sync_api import sync_playwright
from PIL import Image
root=Path(__file__).resolve().parents[2]
output=Path(os.environ.get('FORMA_TEST_OUTPUT') or tempfile.mkdtemp(prefix='forma-qa-')).resolve()
output.mkdir(parents=True,exist_ok=True)
port=int(os.environ.get('FORMA_PORT','8138'))
url=f'http://127.0.0.1:{port}/web/forma-configurator/'
server=subprocess.Popen(['python','-m','http.server',str(port),'--bind','127.0.0.1'],cwd=root,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
checks=[]
def verify(test,condition):
    assert condition,test
    checks.append(test)
def select(page,name,value):
    page.locator(f'label:has(input[name="{name}"][value="{value}"])').click()
def cfg(page):return json.loads(page.locator('#stage').get_attribute('data-config'))
def diag(page):return page.locator('#canvas-host').evaluate('e=>({...e.dataset})')
def scroll_stage(page):page.locator('#stage').scroll_into_view_if_needed()
def live(page):
    scroll_stage(page)
    page.locator('#enable-3d').click()
    page.wait_for_function("document.querySelector('#stage-status').textContent==='3D / LIVE'",timeout=35000)
    page.wait_for_function("Number(document.querySelector('#canvas-host').dataset.drawCount)>0",timeout=35000)
def wait_draw(page,previous):
    scroll_stage(page)
    page.wait_for_function("before=>Number(document.querySelector('#canvas-host').dataset.drawCount)>before",arg=previous,timeout=20000)
def shot(page,name,full=False):page.screenshot(path=output/name,full_page=full,animations='disabled')
def canvas_hash(page):return hashlib.sha256(page.locator('#canvas-host canvas').screenshot()).hexdigest()
def overflow(page):return page.evaluate("({w:document.documentElement.clientWidth,scroll:document.documentElement.scrollWidth,body:document.body.scrollWidth})")
def errors(page):
    logs=[];page.on('pageerror',lambda e:logs.append(('pageerror',str(e))))
    page.on('console',lambda msg:logs.append((msg.type,msg.text)) if msg.type in ('error','warning') else None)
    page.on('requestfailed',lambda r:logs.append(('requestfailed',r.url+str(r.failure))))
    return logs
def resources(page):return page.evaluate("performance.getEntriesByType('resource').map(e=>({name:e.name,decoded:e.decodedBodySize,transfer:e.transferSize}))")
def load(page):
    page.goto(url,wait_until='networkidle',timeout=20000)
    page.wait_for_function("document.querySelector('#total').textContent.includes('400')")
    page.evaluate("document.fonts.ready")
    verify('default state 42,400 RUB',page.locator('#stage').get_attribute('data-estimate')=='42400')
def download(page,button):
    with page.expect_download() as d:
        page.locator(button).click()
    return Path(d.value.path()).read_bytes()
try:
    with sync_playwright() as pw:
        launch={'headless':True,'args':['--no-sandbox','--use-gl=angle','--use-angle=swiftshader','--enable-unsafe-swiftshader','--disable-dev-shm-usage','--renderer-process-limit=2']}
        if os.environ.get('FORMA_CHROMIUM'):launch['executable_path']=os.environ['FORMA_CHROMIUM']
        browser=pw.chromium.launch(**launch)
        context=browser.new_context(viewport={'width':1440,'height':1000},device_scale_factor=1,accept_downloads=True)
        page=context.new_page();logs=errors(page);load(page)
        initial_resources=resources(page)
        initial_perf=page.evaluate("performance.getEntriesByType('navigation').map(x=>({domContentLoaded:x.domContentLoadedEventEnd,load:x.loadEventEnd,decoded:x.decodedBodySize,transfer:x.transferSize}))[0]")
        verify('image loaded and no heavy 3D network by default',page.locator('#poster').evaluate('e=>e.complete&&e.naturalWidth===1200') and not any('three.module.js' in r['name'] for r in initial_resources))
        verify('desktop no horizontal overflow',overflow(page)['scroll']==1440)
        shot(page,'desktop-poster.png')
        selected_radio=page.locator('input[name="width"][value="1400"]')
        selected_radio.focus();selected_radio.press('ArrowRight')
        verify('keyboard radio navigation updates dimensions',cfg(page)['width']==1600 and page.locator('#fallback svg').is_visible())
        page.locator('#reset-config').click()
        verify('compact price and main price stay equal',page.locator('#compact-estimate').text_content()==page.locator('#total').text_content())
        live(page)
        d0=diag(page);verify('live measured width/depth/height and floor',d0['widthMm']=='1400' and d0['depthMm']=='750' and d0['heightMm']=='740' and d0['floorMm']=='0')
        verify('real nonzero render',int(d0['triangles'])>10000 and int(d0['drawCalls'])>10)
        default_hash=canvas_hash(page);shot(page,'desktop-live.png')
        page.wait_for_timeout(450);idle_before=int(diag(page)['drawCount']);page.wait_for_timeout(650)
        verify('static WebGL does not continuously render',int(diag(page)['drawCount'])==idle_before)
        live_perf=page.evaluate("performance.getEntriesByName('forma-live-load').map(e=>e.duration)[0]")
        live_res=resources(page)
        before=int(diag(page)['drawCount']);select(page,'width','2000');select(page,'depth','650');select(page,'wood','ash');select(page,'frame','chalk');select(page,'base','central');select(page,'modules','riser');select(page,'modules','drawer')
        wait_draw(page,before)
        page.wait_for_function("document.querySelector('#canvas-host').dataset.widthMm==='2000' && document.querySelector('#canvas-host').dataset.depthMm==='650' && document.querySelector('#canvas-host').dataset.modules==='tray,drawer'",timeout=20000)
        d1=diag(page);verify('live geometric parameter update and selected modules',cfg(page)=={'width':2000,'depth':650,'wood':'ash','frame':'chalk','base':'central','modules':['tray','drawer']} and d1['widthMm']=='2000' and d1['depthMm']=='650')
        # Independent estimate: 1.3*11200 -> 14600, 2*(8400+350)=17500, beam2700, hardware1050, tray2450+drawer3700.
        verify('recomputed changed estimate 42,000',page.locator('#stage').get_attribute('data-estimate')=='42000')
        verify('configuration visibly changes actual rendered pixels',canvas_hash(page)!=default_hash)
        shot(page,'desktop-variant.png')
        before=int(diag(page)['drawCount']);page.locator('[data-view="front"]').click();wait_draw(page,before)
        verify('front view selected',page.locator('[data-view="front"]').get_attribute('aria-pressed')=='true');front=canvas_hash(page)
        before=int(diag(page)['drawCount']);page.locator('[data-view="top"]').click();wait_draw(page,before)
        verify('top view real screenshot differs',canvas_hash(page)!=front and page.locator('[data-view="top"]').get_attribute('aria-pressed')=='true')
        before=int(diag(page)['drawCount']);canvas=page.locator('#canvas-host canvas');canvas.focus();canvas.press('ArrowLeft');wait_draw(page,before)
        verify('keyboard orbit switches active view',page.locator('[data-view="orbit"]').get_attribute('aria-pressed')=='true')
        before=int(diag(page)['drawCount']);page.locator('[data-zoom="in"]').click();wait_draw(page,before)
        verify('zoom requests a new actual frame',int(diag(page)['drawCount'])>before)
        before=int(diag(page)['drawCount']);page.locator('#reset-view').click();wait_draw(page,before)
        page.locator('#review-kit').click()
        verify('specification native dialog and focused close control',page.locator('#kit-dialog').evaluate('e=>e.open') and page.evaluate('document.activeElement.id')=='close-dialog')
        shot(page,'dialog.png')
        saved=download(page,'#download-json');decoded=json.loads(saved)
        verify('JSON download matches chosen configuration and estimate',decoded['configuration']==cfg(page) and decoded['estimate']['total']==42000)
        verify('export baseline height and overall height explicit',decoded['dimensions']['height_mm']==740 and decoded['dimensions']['overall_height_mm']==740)
        csv=download(page,'#download-csv').decode('utf-8-sig')
        verify('CSV includes total and distinct line items', '"42000"' in csv and 'Выдвижной лоток' in csv)
        page.keyboard.press('Escape');verify('Escape closes modal and restores focus',not page.locator('#kit-dialog').evaluate('e=>e.open') and page.evaluate('document.activeElement.id')=='review-kit')
        page.locator('#reset-config').click();verify('reset restores baseline price',page.locator('#stage').get_attribute('data-estimate')=='42400')
        decoded['estimate']['total']=1
        page.locator('#import-file').set_input_files({'name':'changed.json','mimeType':'application/json','buffer':json.dumps(decoded).encode()})
        page.wait_for_function("document.querySelector('#feedback').textContent.includes('пересчитана')")
        verify('JSON import recomputes tampered estimate, retains config',page.locator('#stage').get_attribute('data-estimate')=='42000' and cfg(page)==decoded['configuration'])
        bad={**decoded,'configuration':{**decoded['configuration'],'width':1234}}
        page.locator('#import-file').set_input_files({'name':'bad.json','mimeType':'application/json','buffer':json.dumps(bad).encode()})
        page.wait_for_function("document.querySelector('#feedback').dataset.error==='true'")
        verify('bad file fails without modifying current config',cfg(page)==decoded['configuration'])
        page.evaluate("Object.defineProperty(navigator,'clipboard',{value:undefined,configurable:true})")
        page.locator('#share-button').click()
        verify('clipboard unavailable fallback supplies actual share URL',page.locator('#share-url').is_visible() and 'w=2000' in page.locator('#share-url').input_value())
        share=page.locator('#share-url').input_value()
        page.goto(share,wait_until='networkidle')
        verify('share URL loads variant, real SVG fallback before 3D',cfg(page)==decoded['configuration'] and page.locator('#fallback svg').is_visible())
        verify('no desktop runtime errors/warnings',not logs)
        context.close()

        # Real responsive desktop/mobile Chromium emulation. No physical phone claim.
        mobile=browser.new_context(viewport={'width':390,'height':844},device_scale_factor=2,is_mobile=True,has_touch=True,accept_downloads=True)
        mp=mobile.new_page();mlogs=errors(mp);load(mp)
        verify('390px mobile no overflow',overflow(mp)['scroll']==390)
        shot(mp,'mobile-poster.png',True)
        verify('mobile return-to-model link available',mp.locator('.mobile-model-link').is_visible() and mp.locator('.mobile-model-link').get_attribute('href')=='#stage')
        select(mp,'wood','oak');verify('mobile variant diagram changes',mp.locator('#fallback svg').is_visible())
        live(mp)
        verify('mobile WebGL actual selected material state and no overflow',cfg(mp)['wood']=='oak' and int(diag(mp)['triangles'])>10000 and overflow(mp)['scroll']==390)
        shot(mp,'mobile-live.png')
        select(mp,'modules','drawer');scroll_stage(mp);mp.wait_for_function("document.querySelector('#canvas-host').dataset.modules.includes('drawer')")
        verify('mobile checkbox updates actual rendered group',diag(mp)['modules']=='riser,tray,drawer')
        mp.locator('#review-kit').click();verify('mobile dialog opens within viewport',mp.locator('#kit-dialog').bounding_box()['width']<=390)
        shot(mp,'mobile-dialog.png');mp.locator('#close-dialog').click()
        verify('no mobile runtime errors/warnings',not mlogs)
        mobile.close()

        tiny=browser.new_context(viewport={'width':320,'height':740},device_scale_factor=1,is_mobile=True,has_touch=True)
        tp=tiny.new_page();tp.goto(url,wait_until='networkidle')
        verify('320px mobile no overflow',overflow(tp)['scroll']==320)
        shot(tp,'mobile-320.png',True);tiny.close()

        # Actual WebGL disabled by runtime API fault injection, not mock state.
        fallback_ctx=browser.new_context(viewport={'width':390,'height':844},device_scale_factor=1,is_mobile=True,has_touch=True)
        bp=fallback_ctx.new_page();flogs=errors(bp)
        bp.add_init_script("""(() => {const old=HTMLCanvasElement.prototype.getContext;HTMLCanvasElement.prototype.getContext=function(type,...args){if(type==='webgl'||type==='webgl2'||type==='experimental-webgl')return null;return old.call(this,type,...args);};})();""")
        load(bp);bp.locator('#enable-3d').click()
        bp.wait_for_function("document.querySelector('#stage-status').textContent.includes('без WebGL')")
        verify('actual WebGL failure switches to current SVG without JS exception',bp.locator('#fallback svg').is_visible() and not any(x[0]=='pageerror' for x in flogs))
        select(bp,'width','1800');verify('fallback changes dimensions without WebGL',cfg(bp)['width']==1800 and bp.locator('#fallback svg').get_attribute('aria-label').startswith('Размерная схема: 1800'))
        verify('fallback preserves estimate',bp.locator('#stage').get_attribute('data-estimate')!='42400')
        scroll_stage(bp);shot(bp,'mobile-webgl-off.png')
        fallback_ctx.close()
        browser_version=browser.version
        browser.close()
        result={
          'checks':checks,'passed':len(checks),'browser':browser_version,
          'environment':'Headless Chromium, SwiftShader software WebGL; mobile viewport/touch emulation, no device benchmark.',
          'initial_navigation_ms':initial_perf,'initial_resource_decoded_bytes':sum(r['decoded'] for r in initial_resources),'initial_resource_count':len(initial_resources),
          'initial_three_requests':sum('three.module.js' in r['name'] for r in initial_resources),
          'live_activation_ms':round(live_perf,1),'default_render':d0,'changed_render':d1,
          'resources_after_live_decoded_bytes':sum(r['decoded'] for r in live_res),
          'console_errors_desktop':logs,'console_errors_mobile':mlogs,'webgl_off_fault_expected_errors':flogs,
          'files':[p.name for p in output.glob('*.png')]
        }
        (output/'report.json').write_text(json.dumps(result,ensure_ascii=False,indent=2))
        print(json.dumps(result,ensure_ascii=False,indent=2))
finally:
    server.terminate();server.wait()

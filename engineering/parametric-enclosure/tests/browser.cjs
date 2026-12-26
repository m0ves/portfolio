/* Real local HTTP + Chromium checks. Requires Playwright; browser binary may be supplied. */
const {chromium}=require('playwright');
const fs=require('node:fs/promises');
const http=require('node:http');
const path=require('node:path');
const assert=require('node:assert/strict');
const crypto=require('node:crypto');
const caseRoot=path.resolve(__dirname,'..'), repoRoot=path.resolve(caseRoot,'../..');
const sharedRoot=process.env.PORTFOLIO_SHARED_ROOT||repoRoot;
const evidence=process.env.BENCHCASE_EVIDENCE||path.resolve(caseRoot,'../../evidence-browser');
const prefix='/engineering/parametric-enclosure/';
const mime={'.html':'text/html; charset=utf-8','.css':'text/css; charset=utf-8','.js':'text/javascript; charset=utf-8','.json':'application/json','.webp':'image/webp','.woff2':'font/woff2','.glb':'model/gltf-binary','.step':'application/step','.csv':'text/csv','.zip':'application/zip'};
const sha=b=>crypto.createHash('sha256').update(b).digest('hex');
let checks=[];
function ok(name,detail=true){checks.push({name,detail});console.log('PASS',name,typeof detail==='object'?JSON.stringify(detail):detail)}
const server=http.createServer(async(req,res)=>{
  try{
    let pathname=decodeURIComponent(new URL(req.url,'http://localhost').pathname);
    if(pathname.endsWith('/'))pathname+='index.html';
    const base=pathname.startsWith(prefix)?caseRoot:sharedRoot;
    const relative=pathname.startsWith(prefix)?pathname.slice(prefix.length):pathname.slice(1);
    const file=path.resolve(base,relative);
    if(!file.startsWith(base+path.sep))throw Error('wrong path');
    const data=await fs.readFile(file);
    res.writeHead(200,{'Content-Type':mime[path.extname(file)]||'application/octet-stream','Content-Length':data.length,'Cache-Control':'no-store'});
    res.end(req.method==='HEAD'?undefined:data);
  }catch{res.writeHead(404);res.end('not found')}
});
async function launch(fallback=false){
  let executablePath=process.env.CHROMIUM_BIN;
  if(process.env.SPARTICUZ_PACKAGE){
    const runtime=(await import(process.env.SPARTICUZ_PACKAGE)).default;
    executablePath=await runtime.executablePath();
  }
  const args=['--no-sandbox','--no-zygote','--disable-dev-shm-usage','--use-gl=angle','--use-angle=swiftshader','--enable-unsafe-swiftshader','--in-process-gpu','--ignore-gpu-blocklist'];
  if(fallback)args.push('--disable-webgl','--disable-webgl2');
  return chromium.launch({executablePath,headless:true,args});
}
async function loadPage(browser,url,mobile=false){
  const page=await browser.newPage({viewport:mobile?{width:390,height:844}:{width:1440,height:1000},
    deviceScaleFactor:1,isMobile:mobile,hasTouch:mobile});
  const errors=[],bad=[],requests=[];
  page.on('pageerror',e=>errors.push(String(e)));
  page.on('request',r=>requests.push(r.url()));
  page.on('response',r=>{if(r.status()>=400)bad.push([r.status(),r.url()])});
  await page.goto(url,{waitUntil:'networkidle'});
  await page.locator('#model-image').evaluate(img=>img.decode());
  return {page,errors,bad,requests};
}
async function overflow(page){
  return page.evaluate(()=>({window:document.documentElement.clientWidth,body:document.documentElement.scrollWidth}));
}
async function ensureModel(page,parts,triangles){
  await page.waitForFunction(()=>document.querySelector('#viewport').dataset.state==='ready',{},{timeout:20000});
  const v=page.locator('#viewport');
  assert.equal(await v.getAttribute('data-parts'),String(parts));
  assert.equal(await v.getAttribute('data-triangles'),String(triangles));
  await page.waitForTimeout(300);
  assert.ok((await v.locator('canvas').count())===1);
}
(async()=>{
  await fs.mkdir(evidence,{recursive:true});
  await new Promise(resolve=>server.listen(0,'127.0.0.1',resolve));
  const base='http://127.0.0.1:'+server.address().port+prefix;
  let browser;
  try{
    browser=await launch();
    const d=await loadPage(browser,base);
    const page=d.page;
    assert.equal(await page.title(),'BenchCase / Параметрический CAD — m0ves');
    const lazy=!d.requests.some(x=>/viewer\.js|three\.module|assembly\.glb/.test(x));
    assert.ok(lazy);ok('desktop: no 3D JS or GLB request before click');
    let of=await overflow(page);assert.equal(of.window,of.body);ok('desktop: no horizontal overflow',of);
    const bytes=await page.evaluate(()=>performance.getEntriesByType('resource').reduce((n,r)=>n+(r.transferSize||0),0));
    ok('initial resource transfer bytes before full-page screenshot (local Chromium cold load)',bytes);
    await page.screenshot({path:path.join(evidence,'desktop-photo.png'),fullPage:true});
    await page.screenshot({path:path.join(evidence,'desktop-top.png')});
    await page.locator('[data-case=compact]').focus();await page.keyboard.press('Space');
    assert.equal(await page.locator('[data-case=compact]').getAttribute('aria-pressed'),'true');
    assert.equal(await page.locator('#model-size').textContent(),'160 × 120 × 58 мм');
    assert.ok((await page.locator('#download-step').getAttribute('href')).includes('compact/assembly.step'));
    assert.ok((await page.locator('#hero-download-step').getAttribute('href')).includes('compact/assembly.step'));
    await page.locator('#model-image').evaluate(img=>img.decode());
    ok('keyboard variant selection changes dimensions, image, and STEP path');
    await page.locator('#toggle-3d').click();await ensureModel(page,29,34116);ok('compact actual GLB: 29 nodes, 34,116 triangles');
    const viewport=page.locator('#viewport');
    const a=await viewport.screenshot({path:path.join(evidence,'compact-assembled.png')});
    await page.locator('#explode').focus();await page.keyboard.press('End');
    await page.waitForTimeout(300);
    assert.equal(await page.locator('#explode-value').textContent(),'100%');
    const b=await viewport.screenshot({path:path.join(evidence,'compact-exploded.png')});
    assert.notEqual(sha(a),sha(b));ok('explosion control changes actual rendered canvas');
    await page.locator('[data-view=rear]').click();await page.waitForTimeout(300);
    const c=await viewport.screenshot({path:path.join(evidence,'compact-rear.png')});
    assert.notEqual(sha(b),sha(c));ok('rear camera changes actual rendered canvas');
    await page.locator('[data-case=wide]').click();await ensureModel(page,29,38796);
    assert.equal(await page.locator('#explode-value').textContent(),'0%');ok('switch model rebuilds actual mesh and resets exploded state');
    await page.locator('[data-view=iso]').click();await page.waitForTimeout(250);
    await page.screenshot({path:path.join(evidence,'desktop-wide-3d.png'),fullPage:true});
    await page.locator('[data-case=service]').click();await ensureModel(page,29,31504);
    await page.locator('#toggle-3d').click();await page.locator('#model-image').evaluate(img=>img.decode());
    assert.equal(await viewport.isVisible(),false);ok('service model loaded and static render view restored');
    for(const id of ['step','glb','config','parts','bom','qa']){
      const href=await page.locator('#download-'+id).getAttribute('href');
      assert.ok(href.includes('/service/'));
      const r=await page.request.get(new URL(href,base).href);
      assert.equal(r.status(),200);assert.ok((await r.body()).length>100);
    }
    ok('selected file downloads exist and return nonempty data');
    const source=await page.request.get(new URL('benchcase-source.zip',base).href);
    assert.equal(source.status(),200);assert.equal((await source.body()).subarray(0,2).toString(),'PK');
    ok('direct source kit download returns a ZIP');
    assert.deepEqual(d.errors,[]);assert.deepEqual(d.bad,[]);assert.ok(d.requests.every(url=>url.startsWith(new URL(base).origin+'/')));ok('desktop: no page errors, failed HTTP requests, or external network requests');
    await page.close();
    const m=await loadPage(browser,base,true),mp=m.page;
    of=await overflow(mp);assert.equal(of.window,of.body);ok('390px mobile: no horizontal overflow',of);
    await mp.screenshot({path:path.join(evidence,'mobile-photo.png'),fullPage:true});
    await mp.screenshot({path:path.join(evidence,'mobile-top.png')});
    await mp.locator('#toggle-3d').click();await ensureModel(mp,29,38796);
    await mp.locator('#explode').fill('65');await mp.waitForTimeout(250);
    assert.equal(await mp.locator('#explode-value').textContent(),'65%');
    await mp.screenshot({path:path.join(evidence,'mobile-3d.png'),fullPage:true});
    of=await overflow(mp);assert.equal(of.window,of.body);
    assert.deepEqual(m.errors,[]);assert.deepEqual(m.bad,[]);ok('mobile: actual GLB, slider input, no request or JS failures');
    await mp.close();
    const narrow=await loadPage(browser,base,true),np=narrow.page;
    for(const width of [320,768]){await np.setViewportSize({width,height:844});await np.waitForTimeout(150);const bounds=await overflow(np);assert.equal(bounds.window,bounds.body);}
    assert.deepEqual(narrow.errors,[]);assert.deepEqual(narrow.bad,[]);ok('additional 320px and 768px layout widths without overflow');
    await np.close();await browser.close();
    browser=await launch(true);
    const f=await loadPage(browser,base,true);
    await f.page.locator('#toggle-3d').click();
    await f.page.waitForFunction(()=>document.querySelector('#viewport').dataset.state==='fallback',{},{timeout:10000});
    assert.ok(await f.page.locator('#model-image').isVisible());
    assert.ok((await f.page.locator('#viewer-status').textContent()).includes('недоступна'));
    assert.equal(await f.page.locator('#viewer-controls').isVisible(),false);
    assert.deepEqual(f.errors,[]);ok('WebGL disabled: image and file links remain usable');
    await f.page.close();await browser.close();browser=null;
    const report={passed:true,checks,browser:'Chromium/Playwright headless; SwiftShader software WebGL. Not physical phone/GPU.',screenshots:await fs.readdir(evidence)};
    await fs.writeFile(path.join(caseRoot,'verification','browser.json'),JSON.stringify(report,null,2)+'\n');
  }finally{if(browser)await browser.close();server.close()}
})().catch(err=>{console.error(err);process.exitCode=1;server.close()});

/** Real browser integration test. Install playwright or point NODE_PATH at it.
 * Optional CHROMIUM_RUNTIME points to @sparticuz/chromium/build/index.js.
 * PORTFOLIO_ROOT supplies common assets when the case is staged outside the repo.
 */
import http from 'node:http';
import fs from 'node:fs/promises';
import path from 'node:path';
import {fileURLToPath,pathToFileURL} from 'node:url';
import {createRequire} from 'node:module';
import assert from 'node:assert/strict';
const require=createRequire(import.meta.url);
const {chromium}=require('playwright');
const CASE=path.resolve(path.dirname(fileURLToPath(import.meta.url)),'..');
const ROOT=process.env.PORTFOLIO_ROOT||path.resolve(CASE,'../..');
const EVIDENCE=process.env.EVIDENCE_DIR||path.join(CASE,'verification');
await fs.mkdir(EVIDENCE,{recursive:true});
const types={'.html':'text/html;charset=utf-8','.css':'text/css;charset=utf-8','.js':'text/javascript;charset=utf-8','.json':'application/json','.webp':'image/webp','.svg':'image/svg+xml','.glb':'model/gltf-binary','.woff2':'font/woff2','.zip':'application/zip','.step':'application/octet-stream'};
const server=http.createServer(async(req,res)=>{
  let url=decodeURIComponent(new URL(req.url,'http://127.0.0.1').pathname);
  if(url.endsWith('/'))url+='index.html';
  const prefix='/engineering/parametric-workshop/';
  const base=url.startsWith(prefix)?CASE:ROOT;
  const rel=url.startsWith(prefix)?url.slice(prefix.length):url.slice(1);
  const local=path.resolve(base,rel);
  if(!local.startsWith(base+path.sep)){res.writeHead(403);res.end();return;}
  try{const bytes=await fs.readFile(local);res.writeHead(200,{'Content-Type':types[path.extname(local)]||'application/octet-stream','Content-Length':bytes.length});res.end(bytes);}
  catch{res.writeHead(404);res.end('Not found');}
});
await new Promise(r=>server.listen(0,'127.0.0.1',r));
const url='http://127.0.0.1:'+server.address().port+'/engineering/parametric-workshop/';
let executablePath=process.env.CHROMIUM_EXECUTABLE||undefined;
if(process.env.CHROMIUM_RUNTIME){
  const runtime=(await import(pathToFileURL(process.env.CHROMIUM_RUNTIME).href)).default;
  executablePath=await runtime.executablePath();
}
const browser=await chromium.launch({executablePath,headless:true,args:['--no-sandbox','--no-zygote','--disable-dev-shm-usage','--use-gl=angle','--use-angle=swiftshader','--enable-unsafe-swiftshader','--in-process-gpu','--ignore-gpu-blocklist']});
const report={browser:browser.version(),assertions:[],errors:[],performance:{}};
const pass=(name,value=true)=>{assert.ok(value,name);report.assertions.push(name);};
async function setup(viewport,mobile=false){
  const page=await browser.newPage({viewport,deviceScaleFactor:1,isMobile:mobile,hasTouch:mobile,acceptDownloads:true});
  page.on('pageerror',err=>report.errors.push(err.message));
  page.on('console',msg=>{if(msg.type()==='error') report.errors.push(msg.text());});
  return page;
}
const p=await setup({width:1440,height:1000});
let desktopBytes=[];
p.on('response',async r=>{try{desktopBytes.push({url:r.url(),status:r.status(),bytes:Number((await r.allHeaders())['content-length']||0)});}catch{}});
try{
  await p.goto(url,{waitUntil:'networkidle'});
  await p.evaluate(()=>document.fonts.ready);
  await p.waitForFunction(()=>document.querySelector('#poster').complete&&document.querySelector('#poster').naturalWidth>0);
  pass('initial poster available');
  pass('no GLB loaded before user action',desktopBytes.every(r=>!r.url.endsWith('.glb')));
  pass('no WebGL canvas before user action',await p.locator('canvas').count()===0);
  pass('desktop no horizontal overflow',await p.evaluate(()=>document.documentElement.scrollWidth===innerWidth));
  pass('initial dimensions',await p.locator('#base-dims').textContent()==='194 × 150 мм');
  const jsonPreview=JSON.parse(await p.locator('#code-sample').textContent());
  pass('compact code preview is valid one-module JSON',jsonPreview.name==='bench44'&&jsonPreview.modules.length===1&&jsonPreview.grid.join(',')==='4,3');
  report.performance.initialLocalBytes=desktopBytes.reduce((a,r)=>a+r.bytes,0);
  report.performance.initialRequestCount=desktopBytes.length;
  report.performance.initialLocalOnly=desktopBytes.every(r=>r.url.startsWith(url.split('/engineering/')[0]));
  pass('local requests only',report.performance.initialLocalOnly);
  await p.screenshot({path:path.join(EVIDENCE,'browser-desktop.png'),fullPage:true});
  await p.locator('[data-case=drawer38]').focus();await p.keyboard.press('Enter');
  pass('keyboard selects second configuration',await p.locator('#base-dims').textContent()==='130 × 206 мм');
  pass('code preview follows selected configuration',JSON.parse(await p.locator('#code-sample').textContent()).name==='drawer38');
  pass('second STEP path', (await p.locator('#step-link').getAttribute('href')).endsWith('drawer38/assembly.step'));
  pass('second ZIP path', (await p.locator('#stl-link').getAttribute('href')).endsWith('drawer38/parts-stl.zip'));
  const clicked=Date.now();await p.locator('#toggle-3d').click();
  await p.waitForFunction(()=>document.querySelector('#stage-status').textContent==='Геометрия CAD / 3D',{timeout:30000});
  report.performance.desktopLoad3dMs=Date.now()-clicked;
  pass('actual GLB requested',desktopBytes.some(r=>r.url.endsWith('drawer38/assembly.glb')&&r.status===200));
  pass('visible WebGL canvas',await p.locator('canvas').isVisible());
  pass('accepted context',await p.locator('canvas').evaluate(c=>!!(c.getContext('webgl2')||c.getContext('webgl'))));
  const stage=p.locator('#stage');
  await stage.screenshot({path:path.join(EVIDENCE,'browser-3d-assembled.png')});
  await p.locator('#explode').focus();await p.keyboard.press('End');
  pass('keyboard explode 100%',await p.locator('#explode-value').textContent()==='100%');
  await stage.screenshot({path:path.join(EVIDENCE,'browser-3d-exploded.png')});
  const a=await fs.readFile(path.join(EVIDENCE,'browser-3d-assembled.png'));
  const b=await fs.readFile(path.join(EVIDENCE,'browser-3d-exploded.png'));
  pass('3D pixels changed after explosion',!a.equals(b));
  await p.locator('#angle-top').click();
  pass('top view active',await p.locator('#angle-top').getAttribute('aria-pressed')==='true');
  await p.locator('[data-case=service50]').click();
  await p.waitForFunction(()=>document.querySelector('#stage-status').textContent==='Геометрия CAD / 3D');
  pass('third model real reload',desktopBytes.some(r=>r.url.endsWith('service50/assembly.glb')&&r.status===200));
  pass('explosion reset on variant',await p.locator('#explode-value').textContent()==='0%');
  pass('third dimensions',await p.locator('#base-dims').textContent()==='274 × 124 мм');
  await p.locator('#toggle-3d').click();
  pass('poster returns',await p.locator('#poster').isVisible());
  pass('GPU canvas removed',await p.locator('canvas').count()===0);
  const download=await Promise.all([p.waitForEvent('download'),p.locator('#step-link').click()]);
  pass('actual downloadable STEP',download[0].suggestedFilename()==='assembly.step');
  pass('download matches exact source STEP bytes',(await fs.readFile(await download[0].path())).equals(await fs.readFile(path.join(CASE,'examples/service50/assembly.step'))));
  await p.locator('[data-case=bench44]').click();
  await p.locator('#toggle-3d').click();
  await p.waitForFunction(()=>document.querySelector('#stage-status').textContent==='Геометрия CAD / 3D');
  pass('first model real WebGL reload',desktopBytes.some(r=>r.url.endsWith('bench44/assembly.glb')&&r.status===200));
  pass('single canvas after restart',await p.locator('canvas').count()===1);
  await p.locator('#stage').screenshot({path:path.join(EVIDENCE,'browser-3d-bench44.png')});
  await p.close();
  const mobile=await setup({width:390,height:844},true);
  await mobile.goto(url,{waitUntil:'networkidle'});
  pass('mobile no horizontal overflow',await mobile.evaluate(()=>document.documentElement.scrollWidth===innerWidth));
  pass('mobile correct poster',await mobile.locator('#poster').evaluate(i=>i.complete&&i.naturalWidth>0));
  await mobile.screenshot({path:path.join(EVIDENCE,'browser-mobile.png'),fullPage:true});
  await mobile.locator('[data-case=service50]').tap();
  pass('mobile touch configuration',await mobile.locator('#base-dims').textContent()==='274 × 124 мм');
  await mobile.locator('#toggle-3d').tap();
  await mobile.waitForFunction(()=>document.querySelector('#stage-status').textContent==='Геометрия CAD / 3D');
  pass('mobile emulated 3D canvas visible',await mobile.locator('canvas').isVisible());
  pass('mobile 3D no horizontal overflow',await mobile.evaluate(()=>document.documentElement.scrollWidth===innerWidth));
  await mobile.locator('#stage').screenshot({path:path.join(EVIDENCE,'browser-mobile-3d.png')});
  await mobile.close();
  const narrow=await setup({width:320,height:780},true);
  await narrow.goto(url,{waitUntil:'networkidle'});
  pass('320px mobile no horizontal overflow',await narrow.evaluate(()=>document.documentElement.scrollWidth===innerWidth));
  await narrow.close();
  // Intentional load error must fall back, not leave a blank stage. Network console
  // error in this injected failure case is expected and isolated from real run.
  const bad=await browser.newPage({viewport:{width:800,height:700}});
  await bad.route('**/*.glb',route=>route.abort());
  await bad.goto(url,{waitUntil:'networkidle'});
  await bad.locator('#toggle-3d').click();
  await bad.waitForFunction(()=>document.querySelector('#view-help').textContent.includes('3D недоступно'));
  pass('failed GLB retains poster and STEP link',await bad.locator('#poster').isVisible() && (await bad.locator('#step-link').getAttribute('href')).endsWith('.step'));
  await bad.close();
  pass('no unexpected JS or console errors',report.errors.length===0);
  report.pass=true;
}catch(e){report.pass=false;report.failure=String(e);throw e;}
finally{
  await fs.writeFile(path.join(EVIDENCE,'browser-results.json'),JSON.stringify(report,null,2)+'\n');
  console.log(JSON.stringify(report,null,2));
  await browser.close();server.close();
}

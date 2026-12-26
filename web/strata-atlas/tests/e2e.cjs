const {chromium}=require("playwright"),fs=require("node:fs"),path=require("node:path"),http=require("node:http"),crypto=require("node:crypto"),assert=require("node:assert/strict");
const root=path.resolve(__dirname,"../../.."),out=path.resolve(process.env.STRATA_QA_DIR||path.join(require("node:os").tmpdir(),"strata-atlas-qa"));fs.mkdirSync(out,{recursive:true});
const mime={".html":"text/html; charset=utf-8",".mjs":"text/javascript",".js":"text/javascript",".css":"text/css",".svg":"image/svg+xml",".woff2":"font/woff2",".webp":"image/webp",".png":"image/png"};
const server=http.createServer((req,res)=>{try {let rel=decodeURIComponent(new URL(req.url,"http://127.0.0.1").pathname).replace(/^\/portfolio\//,"").replace(/^\/+/, "");let p=path.resolve(root,rel);if(!p.startsWith(root+path.sep))throw Error();if(fs.statSync(p).isDirectory())p=path.join(p,"index.html");res.setHeader("Content-Type",mime[path.extname(p)]||"application/octet-stream");res.setHeader("Cache-Control","no-store");res.end(fs.readFileSync(p));}catch{res.statusCode=404;res.end("Not found")}});
const report={checks:[],metrics:{},errors:[],externalRequests:[]};
async function check(label,fn){await fn();report.checks.push({label,pass:true});console.log("PASS",label)}
const hash=b=>crypto.createHash("sha256").update(b).digest("hex");
const stage=page=>page.locator("#stage");
const stats=page=>stage(page).evaluate(el=>({...el.dataset,cls:el.className}));
async function waitReady(page){await stage(page).scrollIntoViewIfNeeded();await page.waitForFunction(()=>document.querySelector("#stage").dataset.ready==="true",{},{timeout:20000})}
async function waitScene(page,level,room,mode){await page.waitForFunction(({level,room,mode})=>{const s=document.querySelector("#stage").dataset;return s.level===level&&s.room===room&&s.mode===mode},{level,room,mode},{timeout:10000})}
async function overflow(page){return page.evaluate(()=>({body:document.body.scrollWidth,doc:document.documentElement.scrollWidth,width:innerWidth}))}
async function noOverflow(page){const o=await overflow(page);assert.ok(Math.max(o.body,o.doc)<=o.width+1,JSON.stringify(o))}
function monitor(page,allowExpected=false){
 page.on("pageerror",e=>report.errors.push("pageerror: "+String(e)));
 page.on("console",m=>{if(m.type()==="error"){const t=m.text();if(allowExpected&&t.includes("WebGL"))return;report.errors.push("console: "+t)}});
 page.on("request",r=>{if(/^https?:\/\//.test(r.url())&&!r.url().startsWith(`http://127.0.0.1:${server.address().port}/`))report.externalRequests.push(r.url())});
 page.on("response",r=>{if(r.status()>=400)report.errors.push("HTTP "+r.status()+" "+r.url())});
}
let browser;
(async()=>{
 await new Promise(resolve=>server.listen(0,"127.0.0.1",resolve));
 let executablePath=process.env.CHROMIUM_EXECUTABLE||undefined;
 if(process.env.STRATA_CHROMIUM_PACKAGE){const runtime=(await import(require("node:url").pathToFileURL(path.resolve(process.env.STRATA_CHROMIUM_PACKAGE)).href)).default;executablePath=await runtime.executablePath()}
 browser=await chromium.launch({executablePath,headless:true,args:["--no-sandbox","--no-zygote","--disable-dev-shm-usage","--use-gl=angle","--use-angle=swiftshader","--enable-unsafe-swiftshader","--in-process-gpu","--ignore-gpu-blocklist"]});
 report.browser=await browser.version();
 const url=`http://127.0.0.1:${server.address().port}/portfolio/web/strata-atlas/`;
 let ctx=await browser.newContext({viewport:{width:1440,height:1000},deviceScaleFactor:1,acceptDownloads:true,reducedMotion:"reduce"}),page=await ctx.newPage();monitor(page);
 await page.goto(url,{waitUntil:"load"});await waitReady(page);
 await check("desktop local 3D module rendered at /portfolio/ prefix",async()=>{const s=await stats(page);assert.equal(s.mode,"building");assert.ok(Number(s.triangles)>10000);assert.ok(Number(s.drawCalls)>0);assert.equal(await page.locator("canvas").count(),1);report.metrics.desktopExterior=s});
 await check("desktop no horizontal overflow and 3 residence cards",async()=>{await noOverflow(page);assert.equal(await page.locator(".res-card").count(),3)});
 await check("idle rendering is event-driven",async()=>{await page.waitForTimeout(300);const f=(await stats(page)).frames;await page.waitForTimeout(600);assert.equal((await stats(page)).frames,f)});
 await page.locator("#explorer").screenshot({path:path.join(out,"desktop-explorer.png")});
 await page.screenshot({path:path.join(out,"desktop-full.png"),fullPage:true});
 // Real WebGL still, without navigation overlays, for the offline poster.
 const overlay=await page.addStyleTag({content:".figure-label,.view-actions,.compass{visibility:hidden!important}"});
 await stage(page).screenshot({path:path.join(out,"building-actual.png")});await overlay.evaluate(el=>el.remove());
 await check("floor 2 cutaway and equal lower-level area",async()=>{await page.locator("button[data-level=canopy]").click();await waitScene(page,"canopy","living","floor");assert.equal(await page.locator("#unit-area").innerText(),"114,8");assert.equal(await page.locator("#rooms button").count(),6);report.metrics.desktopCutaway=await stats(page)});
 await page.locator("#explorer").screenshot({path:path.join(out,"desktop-cutaway.png")});
 await check("room button updates actual scene and inspector",async()=>{const before=hash(await stage(page).screenshot());await page.locator("button[data-room=bath]").click();await waitScene(page,"canopy","bath","floor");assert.match(await page.locator("#room-detail").innerText(),/Ванная/);assert.notEqual(hash(await stage(page).screenshot()),before)});
 await check("pointer raycast selects bedroom 2 on physical cutaway",async()=>{
  const r=await stage(page).boundingBox(),aspect=r.width/r.height,span=Math.max(15.5,16.5/aspect),a=.46,e=.98,x=4.275,y=-.034,z=.95;
  const sx=x*Math.cos(a)-z*Math.sin(a),sy=-x*Math.sin(e)*Math.sin(a)+y*Math.cos(e)-z*Math.sin(e)*Math.cos(a);
  await page.mouse.click(r.x+r.width*(.5+sx/(span*aspect)),r.y+r.height*(.5-sy/span));await waitScene(page,"canopy","bedroom2","floor");assert.equal(await page.locator("button[data-room=bedroom2]").getAttribute("aria-pressed"),"true")
 });
 await check("keyboard orbit changes actual frame; zoom and reset work",async()=>{
  await stage(page).focus();const old=hash(await stage(page).screenshot()),f=Number((await stats(page)).frames);
  await page.keyboard.press("ArrowRight");await page.waitForFunction(n=>Number(document.querySelector("#stage").dataset.frames)>n,f);assert.notEqual(hash(await stage(page).screenshot()),old);
  const a=hash(await stage(page).screenshot());await page.locator("#zoom-in").click();await page.waitForTimeout(250);assert.notEqual(hash(await stage(page).screenshot()),a);
  await page.locator("#reset-view").click();await page.waitForTimeout(250)
 });
 await check("switch floor 3, actual scene, smaller canonical area",async()=>{await page.locator("button[data-level=sky]").click();await waitScene(page,"sky","living","floor");assert.equal(await page.locator("#unit-area").innerText(),"84,0")});
 await check("keyboard focus remains on native room control",async()=>{await page.locator("button[data-room=bedroom]").focus();await page.keyboard.press("Enter");await waitScene(page,"sky","bedroom","floor");assert.equal(await page.evaluate(()=>document.activeElement.dataset.room),"bedroom")});
 await check("selection, filter, add another, persistent brief download",async()=>{
  await page.locator("#add-current").click();assert.equal(await page.locator("#selection-count").innerText(),"1");
  await page.locator("[data-filter='1']").click();assert.equal(await page.locator(".res-card").count(),1);assert.equal(await page.locator(".res-card").getAttribute("data-card"),"garden");
  await page.locator("[data-select=garden]").click();assert.equal(await page.locator("#selection-count").innerText(),"2");
  await page.locator("[data-filter=all]").click();assert.equal(await page.locator(".res-card").count(),3);
  const dlPromise=page.waitForEvent("download");await page.locator("#download").click();const dl=await dlPromise;assert.equal(dl.suggestedFilename(),"strata-atlas-brief.txt");await dl.saveAs(path.join(out,"downloaded-brief.txt"));const text=fs.readFileSync(path.join(out,"downloaded-brief.txt"),"utf8");assert.match(text,/Sky/);assert.match(text,/Garden/);assert.match(text,/Никакая заявка не отправлена/);
  await page.reload({waitUntil:"load"});await waitReady(page);assert.equal(await page.locator("#selection-count").innerText(),"2");await page.locator("[data-remove=sky]").click();assert.equal(await page.locator("#selection-count").innerText(),"1")
 });
 await check("plan card enters synchronized cutaway",async()=>{await page.locator("[data-open=sky]").click();await waitScene(page,"sky","living","floor");assert.equal(await page.locator("button[data-level=sky]").getAttribute("aria-pressed"),"true")});
 await check("manual 2D keeps interactive plan and can restore 3D",async()=>{
  await page.locator("#toggle-3d").click();assert.ok(await page.locator("#stage.fallback.plan").count());assert.ok(await page.locator("#plan-fallback svg").isVisible());assert.equal(await page.locator("canvas").count(),0);
  await page.locator("button[data-room=bath]").click();assert.match(await page.locator("#room-detail").innerText(),/Ванная/);
  await page.locator("#toggle-3d").click();await waitReady(page);await waitScene(page,"sky","bath","floor")
 });
 report.metrics.resources=await page.evaluate(()=>performance.getEntriesByType("resource").map(r=>({name:new URL(r.name).pathname,bytes:r.encodedBodySize,transfer:r.transferSize,durationMs:Math.round(r.duration)})));
 await ctx.close();
 ctx=await browser.newContext({viewport:{width:390,height:844},deviceScaleFactor:1.5,isMobile:true,hasTouch:true,reducedMotion:"reduce"});page=await ctx.newPage();monitor(page);
 await page.goto(url,{waitUntil:"load"});await waitReady(page);
 await check("mobile 390px actual 3D and no horizontal overflow",async()=>{await noOverflow(page);assert.ok(Number((await stats(page)).triangles)>10000);report.metrics.mobileExterior=await stats(page)});
 await page.screenshot({path:path.join(out,"mobile-full.png"),fullPage:true});await stage(page).screenshot({path:path.join(out,"mobile-model.png")});
 await check("mobile room and filter taps update presentation",async()=>{await page.locator("button[data-level=sky]").tap();await waitScene(page,"sky","living","floor");await page.locator("button[data-room=kitchen]").tap();await waitScene(page,"sky","kitchen","floor");await page.locator("[data-filter='2']").tap();assert.equal(await page.locator(".res-card").count(),2);await noOverflow(page)});
 await stage(page).screenshot({path:path.join(out,"mobile-cutaway.png")});
 await ctx.close();
 ctx=await browser.newContext({viewport:{width:360,height:800},deviceScaleFactor:1});page=await ctx.newPage();monitor(page,true);
 // Simulate a device that cannot create WebGL, not an intentional module failure.
 await page.addInitScript(()=>{const orig=HTMLCanvasElement.prototype.getContext;HTMLCanvasElement.prototype.getContext=function(type,...args){if(type==="webgl"||type==="webgl2"||type==="experimental-webgl")return null;return orig.call(this,type,...args)}});
 await page.goto(url,{waitUntil:"load"});await stage(page).scrollIntoViewIfNeeded();await page.waitForFunction(()=>document.querySelector("#stage").dataset.error);
 await check("real WebGL context creation failure degrades to usable 2D",async()=>{assert.match(await page.locator("#model-status").innerText(),/3D недоступно/);assert.equal(await page.locator("canvas").count(),0);await page.locator("button[data-level=canopy]").click();assert.ok(await page.locator("#plan-fallback svg").isVisible());await page.locator("button[data-room=bedroom2]").click();assert.match(await page.locator("#room-detail").innerText(),/Спальня 2/);await noOverflow(page);await page.locator("#add-current").click();assert.equal(await page.locator("#selection-count").innerText(),"1")});
 await page.screenshot({path:path.join(out,"mobile-fallback.png"),fullPage:true});await ctx.close();
 await check("no uncaught JS errors, failed local HTTP responses, or external requests",async()=>{assert.deepEqual(report.errors,[]);assert.deepEqual(report.externalRequests,[])});
 report.success=true;
})().catch(err=>{report.success=false;report.failure=String(err.stack||err);console.error(err);process.exitCode=1}).finally(async()=>{if(browser)await browser.close().catch(()=>{});server.close();fs.writeFileSync(path.join(out,"e2e-report.json"),JSON.stringify(report,null,2));console.log(JSON.stringify({success:report.success,checks:report.checks.length,metrics:report.metrics,errors:report.errors,externalRequests:report.externalRequests},null,2))});

'use strict';
(() => {
  const $ = s => document.querySelector(s);
  const $$ = s => [...document.querySelectorAll(s)];
  const variants = {
    tall: {name:'высокий',solids:102,flange:[-.0222,.499,.05015],target:[-.0222,.49625,0],dimensions:'740 × 345 × 470',wall:3.2},
    wide: {name:'широкий',solids:97,flange:[-.22,.274,-.0207],target:[-.22,.27125,-.07],dimensions:'880 × 500 × 245',wall:4.5}
  };
  const model=$('#e-model'), art=$('#e-art'), poster=$('#e-poster'), slider=$('#e-explode'), toggle=$('#e-render-toggle');
  const code=$('#e-code'), codeStatus=$('#e-code-status'), copyJson=$('#e-copy-json');
  const reduced=matchMedia('(prefers-reduced-motion: reduce)');
  const variantFromUrl=()=>new URLSearchParams(location.search).get('variant')==='wide'?'wide':'tall';
  const absolute=path=>new URL(path,location.href).href;
  const modelPath=name=>`../assets/${name}.glb`;
  const hasModelViewer=()=>Boolean(customElements.get('model-viewer'));
  let variant=variantFromUrl(), codeRevision=0, requestedUrl=null, loaded=null, wants3D=false, explode=0, camera='overview', loadRevision=0, timer, modulePromise, moduleAttempt=0, rawConfig='';
  const vector=a=>a.map(v=>`${v.toFixed(7)}m`).join(' ');
  const codeCache=new Map();
  async function setCode(name){
    if(!Object.hasOwn(variants,name))return;
    const revision=++codeRevision,path=`parametric-tank-generator/examples/${name}.json`;
    $$('[data-code]').forEach(b=>b.setAttribute('aria-pressed',String(b.dataset.code===name)));
    $('#e-json').href=path;copyJson.disabled=true;rawConfig='';
    codeStatus.textContent='Загрузка файла…';code.textContent='Загрузка полного JSON…';
    try {
      let raw=codeCache.get(name);
      if(!raw){const response=await fetch(path,{credentials:'same-origin'});if(!response.ok)throw Error('HTTP '+response.status);raw=await response.text();JSON.parse(raw);codeCache.set(name,raw);}
      if(revision!==codeRevision)return;
      rawConfig=raw;
      code.textContent=JSON.stringify(JSON.parse(raw),null,2);
      codeStatus.textContent='Полный файл '+name+'.json';
      copyJson.disabled=false;
    } catch {
      if(revision===codeRevision){code.textContent='Не удалось открыть JSON. Попробуйте скачать исходный файл по ссылке.';codeStatus.textContent='Ошибка загрузки';}
    }
  }
  copyJson.addEventListener('click',async()=>{
    if(!rawConfig)return;
    try{await navigator.clipboard.writeText(code.textContent);codeStatus.textContent='JSON скопирован';}
    catch {
      const selection=getSelection(),range=document.createRange();range.selectNodeContents(code);
      selection.removeAllRanges();selection.addRange(range);
      codeStatus.textContent='JSON выделен. Скопируйте текст вручную.';
    }
  });
  function hotspot(){
    const point=[...variants[variant].flange];point[1]+=.14*explode;
    $('#e-flange').dataset.position=vector(point);
    if(typeof model.updateHotspot==='function')model.updateHotspot({name:'hotspot-flange',position:vector(point),normal:'0 1 0'});
  }
  function setCamera(name){
    camera=name;
    $$('[data-camera]').forEach(b=>b.setAttribute('aria-pressed',String(b.dataset.camera===name)));
    if(!hasModelViewer())return;
    const expanded=explode>0;
    model.cameraTarget='auto auto auto';
    const cameras={overview:`35deg 66deg ${expanded?'140%':'105%'}`,top:`0deg 5deg ${expanded?'145%':'110%'}`,end:`90deg 80deg ${expanded?'145%':'105%'}`};
    if(name==='flange'){const p=[...variants[variant].target];p[1]+=.14*explode;model.cameraTarget=vector(p);model.cameraOrbit='35deg 48deg 40%';}
    else model.cameraOrbit=cameras[name]||cameras.overview;
    if(reduced.matches&&typeof model.jumpCameraToGoal==='function')model.jumpCameraToGoal();
  }
  function setExplode(percent){
    const old=explode;explode=Math.max(0,Math.min(1,Number(percent)/100));
    slider.value=String(Math.round(explode*100));$('#e-explode-value').textContent=`${Math.round(explode*100)}%`;
    slider.setAttribute('aria-valuetext',`${Math.round(explode*100)} процентов разнесения деталей`);
    if(loaded===variant&&typeof model.pause==='function'){model.pause();const duration=Number.isFinite(model.duration)&&model.duration>0?model.duration:2;model.currentTime=Math.min(duration*explode,duration-.000001);}
    hotspot();if(camera==='flange'||(old===0)!==(explode===0))setCamera(camera);
  }
  function disable3DControls(){
    slider.disabled=true;$$('[data-camera]').forEach(b=>b.disabled=true);
  }
  function showPoster(message='',{release=false}={}){
    ++loadRevision;clearTimeout(timer);wants3D=false;requestedUrl=null;model.hidden=true;art.classList.remove('is-3d');$('#e-loading').hidden=true;disable3DControls();
    // A canceled/failed load must be retriable, including for the same URL.
    if(release||(!loaded&&model.hasAttribute('src'))){model.removeAttribute('src');loaded=null;}
    toggle.textContent='Открыть 3D';toggle.setAttribute('aria-expanded','false');
    $('#e-model-message').textContent=message;
    $('#e-mode-status').textContent='Студийный рендер CAD-модели';
  }
  function reveal(){
    if(!wants3D||loaded!==variant)return;
    clearTimeout(timer);model.hidden=false;model.style.visibility='visible';art.classList.add('is-3d');$('#e-loading').hidden=true;
    $('#e-model-message').textContent='';toggle.textContent='Показать рендер';toggle.setAttribute('aria-expanded','true');
    $$('[data-camera]').forEach(b=>b.disabled=false);slider.disabled=!(model.availableAnimations||[]).includes('Explode');
    if(!slider.disabled){model.animationName='Explode';model.pause();setExplode(slider.value);}
    $('#e-mode-status').textContent='Перетаскивайте модель для вращения';hotspot();
  }
  function supports3D(){
    try{
      const canvas=document.createElement('canvas'),gl=canvas.getContext('webgl2')||canvas.getContext('webgl');
      if(!gl)return false;
      gl.getExtension('WEBGL_lose_context')?.loseContext();return true;
    }catch{return false;}
  }
  async function load3D(){
    const revision=++loadRevision,target=variant,url=absolute(modelPath(target));
    wants3D=true;requestedUrl=url;
    $('#e-model-message').textContent='';$('#e-loading').hidden=false;toggle.textContent='Отменить загрузку';toggle.setAttribute('aria-expanded','false');
    if(loaded===target&&model.loaded&&model.src&&absolute(model.src)===url){reveal();return;}
    model.hidden=true;art.classList.remove('is-3d');disable3DControls();
    clearTimeout(timer);timer=setTimeout(()=>{if(revision===loadRevision&&wants3D)showPoster('3D загружается слишком долго. Рендер и STEP доступны; 3D можно открыть повторно.',{release:true});},25000);
    try{
      if(!hasModelViewer()){
        if(!supports3D()){showPoster('WebGL недоступен. Рендер, JSON и STEP остаются доступны.');return;}
        if(!modulePromise){const moduleUrl=new URL('../assets/vendor/model-viewer.min.js',location.href);if(moduleAttempt)moduleUrl.searchParams.set('retry',String(moduleAttempt));modulePromise=import(moduleUrl.href).catch(e=>{modulePromise=null;moduleAttempt++;throw e;});}
        await modulePromise;await customElements.whenDefined('model-viewer');
      }
      if(!wants3D||revision!==loadRevision||target!==variant)return;
      model.hidden=false;model.style.visibility='hidden';
      if(model.src&&absolute(model.src)===url&&model.loaded){loaded=target;reveal();return;}
      model.src=modelPath(target);setCamera('overview');hotspot();
    }catch{if(revision===loadRevision)showPoster('3D не удалось открыть в этом браузере. Студийный рендер и исходный STEP доступны.',{release:true});}
  }
  function setVariant(name,{sync=true}={}){
    if(!Object.hasOwn(variants,name))return;
    const changed=variant!==name;
    variant=name;if(changed)loaded=null;
    setExplode(0);setCamera('overview');
    $$('[data-variant]').forEach(b=>b.setAttribute('aria-pressed',String(b.dataset.variant===name)));
    const d=variants[name];$('#e-solids').textContent=d.solids;
    const stem=`../assets/${name}-studio`;poster.srcset=[480,960,1440].map(w=>stem+'-'+w+'.webp '+w+'w').join(', ');poster.src=stem+'-960.webp';
    poster.alt=`Студийный рендер: ${d.name} бак, корпус ${d.dimensions} мм`;
    model.alt=`Интерактивная модель: ${d.name} бак, корпус ${d.dimensions} мм. Перетаскивайте для вращения.`;
    $('#e-step').href=`parametric-tank-generator/examples/step/${name}.step`;setCode(name);
    if(sync){const url=new URL(location.href);if(name==='wide')url.searchParams.set('variant','wide');else url.searchParams.delete('variant');if(url.href!==location.href)history.pushState(null,'',url);}
    if(wants3D)load3D();else showPoster('',{release:changed});
  }
  $$('[data-variant]').forEach(b=>b.addEventListener('click',()=>setVariant(b.dataset.variant)));
  $$('[data-code]').forEach(b=>b.addEventListener('click',()=>setCode(b.dataset.code)));
  $$('[data-camera]').forEach(b=>b.addEventListener('click',()=>setCamera(b.dataset.camera)));
  slider.addEventListener('input',()=>setExplode(slider.value));
  toggle.addEventListener('click',()=>wants3D?showPoster('',{release:true}):load3D());
  window.addEventListener('popstate',()=>{if(variantFromUrl()!==variant)setVariant(variantFromUrl(),{sync:false});});
  $$('[data-dialog]').forEach(b=>b.addEventListener('click',()=>$('#'+b.dataset.dialog).showModal()));
  $$('[data-close]').forEach(b=>b.addEventListener('click',()=>$('#'+b.dataset.close).close()));
  $('#e-flange').addEventListener('click',()=>$('#e-proof').showModal());
  $('#e-proof').addEventListener('click',e=>{if(e.target!==e.currentTarget)return;const r=e.currentTarget.getBoundingClientRect();if(e.clientX<r.left||e.clientX>r.right||e.clientY<r.top||e.clientY>r.bottom)e.currentTarget.close();});
  model.addEventListener('load',e=>{
    if(!wants3D||!requestedUrl||!e.detail?.url||absolute(e.detail.url)!==requestedUrl||requestedUrl!==absolute(modelPath(variant)))return;
    loaded=variant;reveal();
  });
  model.addEventListener('error',()=>{if(wants3D)showPoster('3D-модель не загрузилась. Рендер, исходники и STEP остаются доступны.',{release:true});});
  setVariant(variant,{sync:false});
})();

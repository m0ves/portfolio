'use strict';
(() => {
  const $ = s => document.querySelector(s);
  const $$ = s => [...document.querySelectorAll(s)];
  const variants = {
    tall: {name:'высокий',solids:102,flange:[-.0222,.499,.05015],target:[-.0222,.49625,0],dimensions:'740 × 345 × 470',wall:3.2,radius:55,u:.47,y:0},
    wide: {name:'широкий',solids:97,flange:[-.22,.274,-.0207],target:[-.22,.27125,-.07],dimensions:'880 × 500 × 245',wall:4.5,radius:67,u:.25,y:70}
  };
  const model=$('#e-model'), art=$('#e-art'), poster=$('#e-poster'), slider=$('#e-explode');
  const reduced=matchMedia('(prefers-reduced-motion: reduce)');
  let variant=new URLSearchParams(location.search).get('variant')==='wide'?'wide':'tall';
  let codeVariant=variant, loaded=null, wants3D=true, explode=0, camera='overview', pending=null, timer, modulePromise;
  const vector=a=>a.map(v=>`${v.toFixed(7)}m`).join(' ');
  function setCode(name){
    const d=variants[name], dims=d.dimensions.split(' × ');
    codeVariant=name;
    $$('[data-code]').forEach(b=>b.setAttribute('aria-pressed',String(b.dataset.code===name)));
    $('#e-code').textContent=`{\n  "length": ${dims[0]},\n  "width": ${dims[1]},\n  "height": ${dims[2]},\n  "wall": ${d.wall},\n  "corner_radius": ${d.radius},\n  "top": [\n    { "kind": "tower",\n      "u": ${d.u}, "y": ${d.y} }\n  ]\n}`;
    $('#e-json').href=`../../../../engineering/parametric-tank-generator/examples/${name}.json`;
  }
  function hotspot(){
    const point=[...variants[variant].flange];point[1]+=.14*explode;
    $('#e-flange').dataset.position=vector(point);
    if(typeof model.updateHotspot==='function') model.updateHotspot({name:'hotspot-flange',position:vector(point),normal:'0 1 0'});
  }
  function setCamera(name){
    camera=name; const expanded=explode>0;
    $$('[data-camera]').forEach(b=>b.setAttribute('aria-pressed',String(b.dataset.camera===name)));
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
  function showPoster(message=''){
    clearTimeout(timer);wants3D=false;model.hidden=true;art.classList.remove('is-3d');$('#e-loading').hidden=true;slider.disabled=true;
    $('#e-model-message').textContent=message;$('#e-render-toggle').textContent='Открыть 3D';$('#e-render-toggle').setAttribute('aria-pressed','true');
    $$('[data-camera]').forEach(b=>b.disabled=true);$('#e-mode-status').textContent='Студийный рендер CAD-модели';
  }
  function reveal(){
    if(!wants3D||loaded!==variant)return;
    clearTimeout(timer);model.hidden=false;model.style.visibility='visible';art.classList.add('is-3d');$('#e-loading').hidden=true;
    $('#e-model-message').textContent='';$('#e-render-toggle').textContent='Рендер';$('#e-render-toggle').setAttribute('aria-pressed','false');
    $$('[data-camera]').forEach(b=>b.disabled=false);slider.disabled=!(model.availableAnimations||[]).includes('Explode');
    if(!slider.disabled){model.animationName='Explode';model.pause();setExplode(slider.value);}
    $('#e-mode-status').textContent='Перетаскивайте модель для вращения';hotspot();
  }
  function supportsWebGL2(){
    try{const gl=document.createElement('canvas').getContext('webgl2');if(!gl)return false;gl.getExtension('WEBGL_lose_context')?.loseContext();return true;}catch{return false;}
  }
  async function load3D(){
    if(!supportsWebGL2()){showPoster('WebGL 2 недоступен. Студийный рендер и исходный STEP доступны.');return;}
    wants3D=true;$('#e-model-message').textContent='';$('#e-loading').hidden=false;
    if(loaded===variant&&model.loaded){reveal();return;}
    model.hidden=true;art.classList.remove('is-3d');slider.disabled=true;$$('[data-camera]').forEach(b=>b.disabled=true);
    clearTimeout(timer);timer=setTimeout(()=>{if(wants3D)showPoster('3D загружается слишком долго. Рендер и STEP доступны; 3D можно открыть повторно.');},25000);
    try{
      if(!customElements.get('model-viewer')){
        if(!modulePromise)modulePromise=import('../../../../assets/vendor/model-viewer.min.js').catch(e=>{modulePromise=null;throw e;});
        await modulePromise;await customElements.whenDefined('model-viewer');
      }
      if(!wants3D)return;
      pending=variant;model.hidden=false;model.style.visibility='hidden';model.src=`../../../../assets/${variant}.glb`;setCamera('overview');hotspot();
    }catch(e){showPoster('3D не удалось открыть в этом браузере. Студийный рендер и исходный STEP доступны.');}
  }
  function setVariant(name){
    variant=name;loaded=loaded===name?loaded:null;setExplode(0);setCamera('overview');
    $$('[data-variant]').forEach(b=>b.setAttribute('aria-pressed',String(b.dataset.variant===name)));
    const d=variants[name];$('#e-solids').textContent=d.solids;poster.src=`../../../../assets/${name}-studio.webp`;poster.alt=`Студийный рендер: ${d.name} бак, корпус ${d.dimensions} мм`;
    model.alt=`Интерактивная модель: ${d.name} бак, корпус ${d.dimensions} мм. Перетаскивайте для вращения.`;
    $('#e-step').href=`../../../../engineering/parametric-tank-generator/examples/step/${name}.step`;setCode(name);
    const url=new URL(location.href);if(name==='wide')url.searchParams.set('variant','wide');else url.searchParams.delete('variant');history.replaceState(null,'',url);
    if(wants3D)load3D();else showPoster();
  }
  $$('[data-variant]').forEach(b=>b.addEventListener('click',()=>setVariant(b.dataset.variant)));
  $$('[data-code]').forEach(b=>b.addEventListener('click',()=>setCode(b.dataset.code)));
  $$('[data-camera]').forEach(b=>b.addEventListener('click',()=>setCamera(b.dataset.camera)));
  slider.addEventListener('input',()=>setExplode(slider.value));
  $('#e-render-toggle').addEventListener('click',()=>wants3D?showPoster():load3D());
  $$('[data-dialog]').forEach(b=>b.addEventListener('click',()=>$('#'+b.dataset.dialog).showModal()));
  $$('[data-close]').forEach(b=>b.addEventListener('click',()=>$('#'+b.dataset.close).close()));
  $('#e-flange').addEventListener('click',()=>$('#e-proof').showModal());
  $('#e-proof').addEventListener('click',e=>{if(e.target!==e.currentTarget)return;const r=e.currentTarget.getBoundingClientRect();if(e.clientX<r.left||e.clientX>r.right||e.clientY<r.top||e.clientY>r.bottom)e.currentTarget.close();});
  model.addEventListener('load',()=>{loaded=pending||variant;if(loaded===variant)reveal();});
  model.addEventListener('error',()=>{loaded=null;if(wants3D)showPoster('3D-модель не загрузилась. Рендер, исходники и STEP остаются доступны.');});
  setVariant(variant);
})();

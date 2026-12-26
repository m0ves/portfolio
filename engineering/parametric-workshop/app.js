import {CASES} from './data.js';

const $=(s)=>document.querySelector(s);
const el={
  stage:$('#stage'), host:$('#canvas-host'), poster:$('#poster'), status:$('#stage-status'),
  serial:$('#serial'), toggle:$('#toggle-3d'), tools:$('#view-tools'), slider:$('#explode'),
  value:$('#explode-value'), help:$('#view-help'), iso:$('#angle-iso'), top:$('#angle-top')
};
const titles={bench44:'01 / BENCH',drawer38:'02 / DRAWER',service50:'03 / SERVICE'};
const fmt=n=>n.toLocaleString('ru-RU',{maximumFractionDigits:2});
let current='bench44',viewer=null,enabled=false,epoch=0;
function choose(key){
  if(!Object.hasOwn(CASES,key))return;
  current=key;
  const c=CASES[key];
  document.querySelectorAll('.variant').forEach(button=>{
    const yes=button.dataset.case===key;
    button.classList.toggle('active',yes);
    button.setAttribute('aria-pressed',String(yes));
  });
  el.serial.textContent=titles[key];
  el.poster.src='assets/'+key+'.webp';
  el.poster.alt='Студийный рендер GRIDFORM, '+key;
  $('#base-dims').textContent=c.base_mm.map(fmt).join(' × ')+' мм';
  $('#body-count').textContent=c.count+' / '+c.config.modules.length;
  $('#side-fit').textContent=c.fit.toLocaleString('ru-RU',{minimumFractionDigits:2,maximumFractionDigits:2})+' мм';
  $('#overlap').textContent=fmt(c.overlap)+' мм³';
  $('#step-link').href='examples/'+key+'/assembly.step';
  $('#stl-link').href='examples/'+key+'/parts-stl.zip';
  $('#cfg-link').href='examples/'+key+'.json';
  $('#bom-link').href='examples/'+key+'/bom.csv';
  $('#qa-link').href='examples/'+key+'/verification.json';
  const fragment={...c.config,modules:[c.config.modules[0]]};
  $('#code-sample').textContent=JSON.stringify(fragment,null,2).replace(/\[\s*([0-9.,\s]+?)\s*\]/g,(_match,value)=>'['+value.split(',').map(p=>p.trim()).join(', ')+']');
  el.slider.value='0';el.value.textContent='0%';
  el.iso.setAttribute('aria-pressed','true');el.top.setAttribute('aria-pressed','false');
  if(enabled)load();
}
async function load(){
  const rev=++epoch;
  el.status.textContent='Загрузка CAD-меша…';
  el.help.textContent='Загрузка выбранной модели';
  el.poster.hidden=false;
  el.host.hidden=true;
  el.tools.hidden=true;
  el.toggle.disabled=true;
  try {
    if(!viewer){
      const {GridViewer}=await import('./viewer.js');
      if(rev!==epoch)return;
      viewer=new GridViewer(el.host,()=>fallback('Контекст WebGL потерян. Рендер сохранён.'));
    }
    const ok=await viewer.load('examples/'+current+'/assembly.glb',CASES[current].parts);
    if(rev!==epoch||!ok)return;
    el.poster.hidden=true;
    el.host.hidden=false;
    viewer.resize(); viewer.iso();
    el.tools.hidden=false;
    el.status.textContent='Геометрия CAD / 3D';
    el.help.textContent='Вращайте модель, используйте колесо или касание.';
    el.toggle.innerHTML='<span aria-hidden="true">↙</span> Показать рендер';
    el.toggle.disabled=false;
  }catch(err){
    if(rev!==epoch)return;
    fallback('3D недоступно в этом браузере. Рендер и STEP доступны.');
  }
}
function fallback(msg='Студийный рендер.'){
  ++epoch;enabled=false;
  viewer?.dispose();viewer=null;
  el.host.hidden=true;el.poster.hidden=false;el.tools.hidden=true;
  el.status.textContent='Студийный рендер';
  el.help.textContent=msg;
  el.toggle.innerHTML='<span aria-hidden="true">⤢</span> Открыть 3D';
  el.toggle.disabled=false;
}
el.toggle.addEventListener('click',()=>{if(enabled)fallback();else{enabled=true;load();}});
document.querySelectorAll('.variant').forEach(button=>button.addEventListener('click',()=>choose(button.dataset.case)));
el.slider.addEventListener('input',()=>{
  const x=Number(el.slider.value);el.value.textContent=x+'%';viewer?.explode(x/100);
});
el.iso.addEventListener('click',()=>{viewer?.iso();el.iso.setAttribute('aria-pressed','true');el.top.setAttribute('aria-pressed','false');});
el.top.addEventListener('click',()=>{viewer?.top();el.top.setAttribute('aria-pressed','true');el.iso.setAttribute('aria-pressed','false');});
window.addEventListener('pagehide',()=>{viewer?.dispose();viewer=null;});
choose(current);

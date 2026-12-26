import { WIDTHS,DEPTHS,WOODS,FRAMES,BASES,MODULES,HEIGHT,createDefault,normalize,derive,fromURL,toURL,modulePrice,exportConfiguration,importConfiguration,billCSV } from './config.mjs';
import { makeDiagram } from './preview.mjs';

const $=id=>document.getElementById(id);
const currency=new Intl.NumberFormat('ru-RU',{style:'currency',currency:'RUB',maximumFractionDigits:0});
const money=n=>currency.format(n);
const defaultKey=JSON.stringify(createDefault());
let state=fromURL(location.href),current=derive(state),preview=null,loadState='idle',webglUnavailable=false,posterFailed=false;
const form=$('config-form');
const host=$('canvas-host');
const poster=$('poster'),fallback=$('fallback');
const enable=$('enable-3d');
const viewButtons=[...document.querySelectorAll('[data-view]')],zoomButtons=[...document.querySelectorAll('[data-zoom]')];
const dialog=$('kit-dialog');
let previousFocus=null,importEpoch=0;

function radio(name,value,content,ariaLabel){
  const label=document.createElement('label');
  const input=document.createElement('input');input.type='radio';input.name=name;input.value=String(value);input.setAttribute('aria-label',ariaLabel);
  label.append(input,content);return label;
}
function span(text,className=''){
  const e=document.createElement('span');e.className=className;e.textContent=text;return e;
}
for(const [name,values,id] of [['width',WIDTHS,'width-choices'],['depth',DEPTHS,'depth-choices']]){
  for(const n of values)$(id).append(radio(name,n,span(n),`${name==='width'?'Ширина':'Глубина'} ${n} мм`));
}
for(const [key,wood] of Object.entries(WOODS)){
  const content=document.createElement('span');content.className='swatch-content';
  const swatch=span('',`sample wood-sample ${key}`);swatch.append(Object.assign(document.createElement('i'),{textContent:'✓'}));content.append(swatch,span(wood.label,'swatch-name'));
  $('wood-choices').append(radio('wood',key,content,`Столешница: ${wood.label}`));
}
for(const [key,frame] of Object.entries(FRAMES)){
  const content=document.createElement('span');content.className='swatch-content';
  const swatch=span('','sample');swatch.style.setProperty('--color',frame.color);swatch.append(Object.assign(document.createElement('i'),{textContent:'✓'}));content.append(swatch,span(frame.label,'swatch-name'));
  $('frame-choices').append(radio('frame',key,content,`Опоры: ${frame.label}`));
}
for(const [key,base] of Object.entries(BASES)){
  const content=span(base.label);
  const icon=document.createElementNS('http://www.w3.org/2000/svg','svg');
  icon.setAttribute('viewBox','0 0 28 20');icon.setAttribute('aria-hidden','true');
  const path=document.createElementNS('http://www.w3.org/2000/svg','path');
  path.setAttribute('d',key==='portal'?'M4 3h20v14M4 17V3':'M4 3h20M14 3v14M5 17h18');
  path.setAttribute('fill','none');path.setAttribute('stroke','currentColor');path.setAttribute('stroke-width','2.3');path.setAttribute('stroke-linecap','square');
  icon.append(path);content.prepend(icon);
  $('base-choices').append(radio('base',key,content,`Опора: ${base.label}`));
}
for(const [key,mod] of Object.entries(MODULES)){
  const label=document.createElement('label');label.className='module-row';
  const input=document.createElement('input');input.type='checkbox';input.name='modules';input.value=key;input.setAttribute('aria-label',mod.label);
  const info=document.createElement('span');info.className='module-info';
  const strong=document.createElement('strong');strong.textContent=mod.label;const small=document.createElement('small');small.textContent=mod.detail;info.append(strong,small);
  const price=span('','module-price');price.dataset.modulePrice=key;
  label.append(input,info,price);$('module-choices').append(label);
}
function report(text,error=false){$('feedback').textContent=text;$('feedback').dataset.error=String(error);}
function setViewButtons(mode){
  for(const btn of viewButtons)btn.setAttribute('aria-pressed',String(btn.dataset.view===mode));
  $('stage').querySelector('.stage-number').textContent=`${{orbit:'01',front:'02',top:'03'}[mode]||'01'} / 03`;
}
function refreshFallback(force=false){
  if (loadState==='ready'&&!force) return;
  const defaultState=JSON.stringify(state)===defaultKey;
  poster.hidden=!defaultState||force||posterFailed;
  fallback.hidden=defaultState&&!force&&!posterFailed;
  if(!fallback.hidden)fallback.innerHTML=makeDiagram(state);
  $('stage-status').textContent=webglUnavailable?'Схема · без WebGL':(loadState==='loading'?'Загрузка 3D…':defaultState&&!posterFailed?'Изображение':'Актуальная схема');
}
function handlePosterError(){posterFailed=true;if(loadState!=='ready')refreshFallback(true);}
poster.addEventListener('error',handlePosterError);
if(poster.complete&&!poster.naturalWidth)posterFailed=true;
function refreshBill(){
  const target=$('kit-items');
  const fragment=document.createDocumentFragment();
  for(const item of current.bill.items){
    const tr=document.createElement('tr');
    for(const v of [item.name,item.quantity,money(item.amount)]){const td=document.createElement('td');td.textContent=v;tr.append(td);}
    fragment.append(tr);
  }
  target.replaceChildren(fragment);$('kit-total').textContent=money(current.bill.total);
  $('kit-dimensions').textContent=`${current.size} (без модулей) · ${WOODS[state.wood].label} / ${FRAMES[state.frame].label} · ${BASES[state.base].label.toLowerCase()} опора`+(state.modules.includes('riser')?' · Высота с полкой 851 мм.':'');
}
function update(config,{syncURL=false}={}){
  state=normalize(config);current=derive(state);
  for(const input of form.querySelectorAll('input')){
    input.checked=input.name==='modules'?state.modules.includes(input.value):String(state[input.name])===input.value;
  }
  $('dimensions-summary').textContent=`${state.width/10} × ${state.depth/10} см`;
  $('wood-summary').textContent=WOODS[state.wood].label;
  $('frame-summary').textContent=FRAMES[state.frame].label;
  $('module-summary').textContent=`${state.modules.length} из ${Object.keys(MODULES).length}`;
  $('finish-caption').textContent=WOODS[state.wood].label.toUpperCase()+' / '+FRAMES[state.frame].label.toUpperCase();
  $('stage-dim').textContent='Стол '+current.size;
  $('build-code').textContent=current.code;
  $('area').replaceChildren(document.createTextNode(new Intl.NumberFormat('ru-RU',{minimumFractionDigits:2,maximumFractionDigits:2}).format(current.area)+' '),Object.assign(document.createElement('small'),{textContent:'м²'}));
  $('total').textContent=money(current.bill.total);$('compact-estimate').textContent=money(current.bill.total);
  for(const p of document.querySelectorAll('[data-module-price]'))p.textContent='+ '+money(modulePrice(p.dataset.modulePrice,state));
  $('stage').dataset.config=JSON.stringify(state);
  $('stage').dataset.estimate=String(current.bill.total);
  refreshBill();
  if(loadState==='ready'&&preview)preview.setConfig(state);
  else refreshFallback();
  if(syncURL)try{const next=new URL(toURL(state,location.href));next.hash=location.hash;history.replaceState(null,'',next.href);}catch{/* Embedded views may restrict history. */}
  if(!$('share-feedback').hidden)$('share-url').value=toURL(state,location.href);
}
function setControlsReady(ready){for(const btn of [...viewButtons,...zoomButtons])btn.disabled=!ready;$('reset-view').disabled=!ready;}
async function start3D(){
  if(loadState==='ready'||loadState==='loading')return;
  loadState='loading';enable.disabled=true;enable.setAttribute('aria-busy','true');$('stage-status').textContent='Загрузка 3D…';
  $('stage-help').textContent='Модель загружается';
  const before=JSON.stringify(state);
  try{
    // Do not download the 2.1 MB local Three.js module until user explicitly activates.
    performance.mark('forma-live-start');
    const mod=await import('./scene.mjs');
    host.hidden=false;
    preview=await mod.makePreview(host,state,{
      onViewChange:setViewButtons,
      onTextureError:()=>report('Фактура не загрузилась; геометрия доступна.'),
      onContextLost:()=>{
        // Explicit recovery is available immediately, including when a device never
        // restores the old context. Preserve domain state and dispose the old view.
        const wasFocused=host.contains(document.activeElement);const old=preview;preview=null;old?.dispose();
        loadState='failed';host.hidden=true;webglUnavailable=true;setControlsReady(false);setViewButtons('orbit');refreshFallback(true);
        $('stage-help').textContent='Графический контекст потерян, схема доступна';
        enable.disabled=false;enable.setAttribute('aria-pressed','false');enable.title='Повторить попытку 3D';
        if(wasFocused)enable.focus({preventScroll:true});
        report('Графический контекст потерян. Можно повторно включить модель; размеры и спецификация доступны.');
      }
    });
    loadState='ready';webglUnavailable=false;host.hidden=false;poster.hidden=true;fallback.hidden=true;enable.disabled=false;enable.setAttribute('aria-pressed','true');enable.title='Переключиться на размерную схему';
    $('stage-status').textContent='3D / LIVE';$('stage-help').textContent='Перетащите для вращения';setControlsReady(true);
    if(before!==JSON.stringify(state))preview.setConfig(state);
    performance.mark('forma-live-ready');performance.measure('forma-live-load','forma-live-start','forma-live-ready');
    // Keep focus on the explicitly activated button so keyboard users stay oriented.
  }catch(err){
    // Graphics may be disabled or a local asset unavailable. The domain, estimate,
    // imports/exports and an accurate diagram remain available without WebGL.
    loadState='failed';webglUnavailable=true;host.hidden=true;preview?.dispose();preview=null;
    enable.disabled=false;enable.setAttribute('aria-pressed','false');enable.title='Повторить попытку 3D';
    $('stage-help').textContent='3D недоступно · схема обновляется';setControlsReady(false);refreshFallback(true);
    report('3D не запустилось. Размеры и спецификация доступны.'); 
  }finally{enable.removeAttribute('aria-busy');}
}
enable.addEventListener('click',()=>{
  if(loadState==='ready'){
    preview.dispose();preview=null;loadState='idle';host.hidden=true;enable.setAttribute('aria-pressed','false');enable.title='Включить интерактивную модель';
    setControlsReady(false);setViewButtons('orbit');$('stage-help').textContent='Включите 3D, чтобы вращать модель';refreshFallback();return;
  }
  if(loadState==='failed')webglUnavailable=false;
  start3D();
});
for(const btn of viewButtons)btn.addEventListener('click',()=>preview?.setView(btn.dataset.view));
for(const btn of zoomButtons)btn.addEventListener('click',()=>preview?.zoomBy(btn.dataset.zoom==='in'?.88:1.13));
$('reset-view').addEventListener('click',()=>preview?.reset());
form.addEventListener('change',e=>{
  if(!(e.target instanceof HTMLInputElement))return;
  const {name,value,checked}=e.target;
  const next={...state,modules:[...state.modules]};
  if(name==='modules')next.modules=checked?[...new Set([...next.modules,value])]:next.modules.filter(x=>x!==value);
  else if(name==='width'||name==='depth')next[name]=Number(value);
  else if(['wood','frame','base'].includes(name))next[name]=value;else return;
  update(next,{syncURL:true});report('');
});
form.addEventListener('submit',e=>e.preventDefault());
$('reset-config').addEventListener('click',()=>{update(createDefault(),{syncURL:true});report('Восстановлены параметры по умолчанию.');});
$('review-kit').addEventListener('click',()=>{
  previousFocus=document.activeElement;refreshBill();dialog.showModal();$('close-dialog').focus();
});
$('close-dialog').addEventListener('click',()=>dialog.close());
dialog.addEventListener('click',e=>{if(e.target===dialog)dialog.close();});
dialog.addEventListener('close',()=>previousFocus?.focus());
function download(filename,text,type){
  const blob=new Blob([text],{type});const url=URL.createObjectURL(blob);
  const a=document.createElement('a');a.href=url;a.download=filename;document.body.append(a);a.click();a.remove();setTimeout(()=>URL.revokeObjectURL(url),4000);
}
$('download-json').addEventListener('click',()=>download(current.code+'.json',JSON.stringify(exportConfiguration(state),null,2)+'\n','application/json;charset=utf-8'));
$('download-csv').addEventListener('click',()=>download(current.code+'.csv',billCSV(state),'text/csv;charset=utf-8'));
$('import-button').addEventListener('click',()=>$('import-file').click());
$('import-file').addEventListener('change',async()=>{
  const file=$('import-file').files?.[0];if(!file)return;
  const epoch=++importEpoch;
  try{
    if(file.size>65536)throw new Error('Файл слишком большой.');
    const config=importConfiguration(await file.text());
    if(epoch!==importEpoch)return;
    update(config,{syncURL:true});report('Комплект загружен, стоимость пересчитана.');
  }catch(e){if(epoch===importEpoch)report(e.message||'Не удалось открыть комплект.',true);}
  finally{if(epoch===importEpoch)$('import-file').value='';}
});
$('share-button').addEventListener('click',async()=>{
  const url=toURL(state,location.href);
  try{
    if(!navigator.clipboard?.writeText)throw new Error('No clipboard');
    await navigator.clipboard.writeText(url);report('Ссылка скопирована.');$('share-feedback').hidden=true;
  }catch{
    $('share-feedback').hidden=false;$('share-url').value=url;$('share-url').focus();$('share-url').select();report('Скопируйте выделенную ссылку.');
  }
});
window.addEventListener('popstate',()=>update(fromURL(location.href)));
setControlsReady(false);update(state);

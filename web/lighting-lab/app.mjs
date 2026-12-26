import {normalize,defaultFor,resolve,code,total,FORMAT,lines,specification,csv,extractSpec,addSnapshot,restore,stateJSON,encodeURL,decodeURL,equal} from './domain.mjs';
import {diagram} from './diagram.mjs';
const $=id=>document.getElementById(id);
const catalog=await fetch(new URL('./assets/catalog.json',import.meta.url)).then(r=>{if(!r.ok)throw new Error('Каталог недоступен');return r.json();});
const storageKey='lumen-lighting-lab:v1';
let saved;
try{saved=restore(catalog,localStorage.getItem(storageKey));}catch{saved=restore(catalog,null);}
let config=decodeURL(catalog,location.href)||saved.config,comparisons=saved.list.slice(),night=false,live=null,loading=false,failed=false,modalConfig=null,modelBuilt=null;
const viewButtons=[...document.querySelectorAll('[data-view]')];
const stageButtons=[...viewButtons,$('zoom-in'),$('zoom-out'),$('reset-camera')];
function say(msg,error=false){$('feedback').textContent=msg;$('feedback').dataset.error=String(error);}
function persist(){try{localStorage.setItem(storageKey,stateJSON(catalog,config,comparisons));}catch{/* private mode: no persistence */}}
function choices(id,name,options,hueFn=null){
  $(id).replaceChildren();
  for(const item of options){
    const l=document.createElement('label');l.className='choice';
    const radio=document.createElement('input');radio.type='radio';radio.name=name;radio.value=String(item.value);radio.setAttribute('aria-label',item.label+(item.sub?' · '+item.sub:''));
    const control=document.createElement('span');control.className=hueFn?'swatch':'segment';
    if(hueFn){const i=document.createElement('i');i.style.setProperty('--swatch',hueFn(item));i.setAttribute('aria-hidden','true');control.append(i);}
    control.append(document.createTextNode(item.label));
    if(item.sub){const sm=document.createElement('small');sm.textContent=item.sub;control.append(sm);}
    l.append(radio,control);$(id).append(l);
  }
}
function makeChoices(){
  choices('model-choices','product',catalog.products.map(x=>({value:x.id,label:x.name})));
  choices('shade-choices','shade',catalog.shades.map(x=>({value:x.id,label:x.label,hex:x.hex})),x=>x.hex);
  choices('metal-choices','metal',catalog.metals.map(x=>({value:x.id,label:x.label,hex:x.hex})),x=>x.hex);
  choices('light-choices','kelvin',catalog.light.map(x=>({value:x.kelvin,label:String(x.kelvin),sub:x.label})));
}
function setMode(mode){
  $('stage').dataset.mode=mode;
  $('stage-poster').hidden=mode!=='poster';
  $('fallback').hidden=mode!=='diagram';
  $('canvas-host').hidden=mode!=='live';
  $('activate-3d').setAttribute('aria-pressed',String(mode==='live'));
  stageButtons.forEach(b=>b.disabled=mode!=='live');
  $('stage-status').textContent=mode==='live'?'3D / ВЖИВУЮ':mode==='poster'?'Студийный рендер':failed?'Схема / без WebGL':'Параметрическая схема';
  $('model-notice').textContent=mode==='live'?'Мышь или стрелки — вращение, +/− — масштаб. Освещение условное, не расчёт освещённости.':mode==='poster'?'Студийный рендер базовой конфигурации. Измените параметры или включите 3D.':'Схема выбранных параметров, материалов и свечения. Для объёмного просмотра включите 3D.';
}
function stageUpdate(){
  const {p,s,shade,metal,light,cfg}=resolve(catalog,config);
  $('stage').dataset.config=JSON.stringify(cfg);$('stage').dataset.estimate=String(total(catalog,cfg));$('stage').dataset.night=String(night);
  $('stage-name').textContent=p.name.toUpperCase();$('stage-dim').textContent='Ø '+s.diameter+' × '+s.height+' мм';$('config-code').textContent=code(catalog,cfg);
  $('dimensions-fact').textContent='Ø '+s.diameter+' × '+s.height+' мм';$('source-fact').textContent=p.watt+' Вт / '+p.lumen+' лм*';$('temperature-fact').textContent=cfg.kelvin+' К · '+cfg.brightness+'%';
  $('night-toggle').setAttribute('aria-pressed',String(night));$('night-toggle').innerHTML=night?'<span aria-hidden="true">☼</span> Дневной свет':'<span aria-hidden="true">◐</span> Вечерний свет';
  if(live){setMode('live');live.update(cfg,night);return;}
  if(!night&&!failed&&equal(config,defaultFor(catalog,p.id))){
    $('stage-poster').src='assets/'+p.id+'.webp';$('stage-poster').alt='Студийный рендер базовой конфигурации '+p.name;setMode('poster');
  }else{
    $('fallback').innerHTML=diagram(catalog,cfg,night);setMode('diagram');
  }
}
function refresh(){
  const {p,s,shade,metal,light,cfg}=resolve(catalog,config);
  if(modelBuilt!==p.id){
    choices('size-choices','size',p.sizes.map(x=>({value:x.id,label:x.label,sub:'Ø '+x.diameter+' × '+x.height+' мм'})));
    modelBuilt=p.id;
  }
  for(const radio of $('config-form').querySelectorAll('input[type="radio"]'))radio.checked=String(config[radio.name])===radio.value;
  $('brightness').value=config.brightness;$('brightness-label').value=config.brightness+'%';
  $('product-kind').textContent=p.number+' / '+p.kind.toUpperCase();$('product-name').textContent=p.name+'.';$('product-description').textContent=p.description;
  $('size-label').value='Ø '+s.diameter+' × '+s.height+' мм';$('shade-label').value=shade.label;$('metal-label').value=metal.label;$('kelvin-label').value=light.label;
  $('estimate').textContent=FORMAT(total(catalog,config));stageUpdate();persist();
}
function choose(next,notify=true){
  config=normalize(catalog,next);refresh();
  if(notify)say('');
}
function jump(){document.getElementById('lab').scrollIntoView({behavior:matchMedia('(prefers-reduced-motion: reduce)').matches?'instant':'smooth'});}
$('config-form').addEventListener('change',e=>{
  if(e.target.type!=='radio')return;
  const n=e.target.name;
  if(n==='product'){choose(defaultFor(catalog,e.target.value));return;}
  choose({...config,[n]:n==='kelvin'?Number(e.target.value):e.target.value});
});
$('brightness').addEventListener('input',e=>choose({...config,brightness:Number(e.target.value)}));
for(const b of document.querySelectorAll('[data-product]'))b.addEventListener('click',()=>{choose(defaultFor(catalog,b.dataset.product));jump();});
$('reset-config').addEventListener('click',()=>{choose(defaultFor(catalog,config.product));say('Стандартная конфигурация восстановлена.');});
$('night-toggle').addEventListener('click',()=>{night=!night;stageUpdate();});
$('activate-3d').addEventListener('click',async()=>{
  if(loading)return;
  if(live){live.dispose();live=null;failed=false;stageUpdate();return;}
  loading=true;$('activate-3d').disabled=true;$('stage-status').textContent='Загрузка 3D…';
  try{
    performance.mark('lumen-live-start');
    // Show host before constructing WebGL so its layout is measured.
    $('stage-poster').hidden=true;$('fallback').hidden=true;$('canvas-host').hidden=false;
    const {createViewer}=await import('./scene.mjs');
    live=await createViewer($('canvas-host'),catalog,config,night,mode=>{
      for(const b of viewButtons)b.setAttribute('aria-pressed',String(b.dataset.view===mode));
    },()=>{
      live?.dispose();live=null;failed=true;stageUpdate();$('activate-3d').disabled=false;
    });
    setMode('live');live.update(config,night);
    performance.mark('lumen-live-ready');performance.measure('lumen-live','lumen-live-start','lumen-live-ready');
    $('activate-3d').disabled=false;
  }catch{
    live=null;failed=true;stageUpdate();
    $('model-notice').textContent='WebGL недоступен. Схема, расчёт и спецификация продолжают работать.';
    $('activate-3d').disabled=false;
  }finally{loading=false;}
});
for(const b of viewButtons)b.addEventListener('click',()=>live?.view(b.dataset.view));
$('zoom-in').addEventListener('click',()=>live?.zoom(1.16));$('zoom-out').addEventListener('click',()=>live?.zoom(1/1.16));$('reset-camera').addEventListener('click',()=>live?.reset());
function row(dt,dd){const pair=document.createElement('div'),a=document.createElement('dt'),b=document.createElement('dd');a.textContent=dt;b.textContent=dd;pair.append(a,b);return pair;}
function renderComparisons(){
  $('nav-count').textContent=String(comparisons.length);$('compare-status').textContent=comparisons.length+' ИЗ 3 ВАРИАНТОВ';$('clear-compare').disabled=comparisons.length===0;
  $('compare-grid').replaceChildren();
  comparisons.forEach((c,i)=>{
    const {p,s,shade,metal,light,cfg}=resolve(catalog,c);
    const card=document.createElement('article');card.className='comparison-card';card.dataset.index=i;
    const top=document.createElement('div');top.className='compare-top';const label=document.createElement('div');const small=document.createElement('small');small.textContent='ВАРИАНТ '+String(i+1).padStart(2,'0');const h=document.createElement('h3');h.textContent=p.name+' / '+s.label;label.append(small,h);
    const rm=document.createElement('button');rm.type='button';rm.className='compare-remove';rm.textContent='×';rm.setAttribute('aria-label','Удалить вариант '+(i+1));rm.addEventListener('click',()=>{comparisons.splice(i,1);renderComparisons();persist();const next=$('compare-grid').querySelector('button')||$('compare-grid').querySelector('a');next?.focus({preventScroll:true});});
    top.append(label,rm);
    const graphic=document.createElement('div');graphic.className='compare-graphic';graphic.innerHTML=diagram(catalog,c,false,true);
    const dl=document.createElement('dl');dl.className='compare-spec';dl.append(row('Размер','Ø '+s.diameter+' × '+s.height+' мм'),row('Плафон',shade.label),row('Металл',metal.label),row('Свет',cfg.kelvin+' К / '+cfg.brightness+'%'));
    const price=document.createElement('strong');price.className='compare-price';price.textContent=FORMAT(total(catalog,c));price.dataset.total=String(total(catalog,c));
    const edit=document.createElement('button');edit.type='button';edit.className='compare-edit';edit.textContent='Открыть в лаборатории ↗';edit.addEventListener('click',()=>{choose(c);jump();$('product-name').setAttribute('tabindex','-1');$('product-name').focus({preventScroll:true});});
    card.append(top,graphic,dl,price,edit);$('compare-grid').append(card);
  });
  for(let i=comparisons.length;i<3;i++)$('compare-grid').append($('empty-template').content.cloneNode(true));
}
$('add-compare').addEventListener('click',()=>{
  const result=addSnapshot(catalog,comparisons,config);comparisons=result.list;
  if(result.status==='added'){renderComparisons();persist();say('Вариант сохранён. Откройте раздел «Сравнение».');}
  else if(result.status==='duplicate')say('Этот вариант уже в сравнении.');
  else say('Сохранено три варианта. Сначала удалите один из них.',true);
});
$('clear-compare').addEventListener('click',()=>{comparisons=[];renderComparisons();persist();$('compare-grid').querySelector('a')?.focus({preventScroll:true});});
$('share').addEventListener('click',async()=>{
  const url=encodeURL(catalog,config,location.href);
  $('share-field').hidden=false;$('share-url').value=url;$('share-url').focus();$('share-url').select();
  try{await navigator.clipboard.writeText(url);say('Ссылка скопирована.');}catch{say('Скопируйте выделенную ссылку.');}
});
$('import').addEventListener('click',()=>$('import-file').click());
$('import-file').addEventListener('change',async e=>{
  const file=e.target.files?.[0];if(!file)return;
  try{
    if(file.size>100_000)throw new Error('Файл слишком большой.');
    const next=extractSpec(catalog,JSON.parse(await file.text()));choose(next);say('Конфигурация загружена; цена пересчитана по каталогу.');
  }catch(e){say('Не удалось загрузить: '+e.message,true);}
  finally{e.target.value='';}
});
$('open-spec').addEventListener('click',()=>{
  modalConfig={...config};
  const {p,s,shade,metal,light,cfg}=resolve(catalog,modalConfig);
  const summary=$('spec-summary');summary.replaceChildren();
  const top=document.createElement('div');top.className='spec-main';const name=document.createElement('strong');name.textContent=p.name+' / '+s.label;const a=document.createElement('span');a.textContent=code(catalog,cfg);top.append(name,a);
  const desc=document.createElement('p');desc.className='spec-config';desc.textContent='Ø '+s.diameter+' × '+s.height+' мм · '+shade.label+' · '+metal.label+' · '+cfg.kelvin+' К · '+cfg.brightness+'%';summary.append(top,desc);
  $('spec-lines').replaceChildren();for(const line of lines(catalog,cfg)){const tr=document.createElement('tr');const td=document.createElement('td');td.textContent=line.label;const value=document.createElement('td');value.textContent=FORMAT(line.price);tr.append(td,value);$('spec-lines').append(tr);}
  $('spec-total').textContent=FORMAT(total(catalog,cfg));$('brief-comment').value='';$('spec-dialog').showModal();$('close-spec').focus();
});
$('close-spec').addEventListener('click',()=>$('spec-dialog').close());
$('spec-dialog').addEventListener('close',()=>{$('open-spec').focus();});
function saveFile(name,type,content){const blob=new Blob([content],{type});const href=URL.createObjectURL(blob);const a=document.createElement('a');a.href=href;a.download=name;document.body.append(a);a.click();a.remove();setTimeout(()=>URL.revokeObjectURL(href),1500);}
$('download-json').addEventListener('click',()=>saveFile('LUMEN-'+modalConfig.product+'.json','application/json',JSON.stringify(specification(catalog,modalConfig,$('brief-comment').value),null,2)));
$('download-csv').addEventListener('click',()=>saveFile('LUMEN-'+modalConfig.product+'.csv','text/csv;charset=utf-8',csv(catalog,modalConfig)));
makeChoices();refresh();renderComparisons();

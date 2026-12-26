import {CASES} from './data.js';
const $=s=>document.querySelector(s);
const variantButtons=[...document.querySelectorAll('.variant')],form=$('#config-form'),fieldNames=['base_width_mm','base_depth_mm','base_thickness_mm','work_width_mm','work_depth_mm','work_height_mm','reach_mm'];
let current='studio',viewer=null,active=false,loading=false,generation=0;
const segment=(key)=>(['compact','studio','wide'].includes(key)?key:'studio');
function display(key){
 current=key=segment(key);
 const d=CASES[key], g=d.configuration;
 for(const b of variantButtons)b.setAttribute('aria-pressed',String(b.dataset.case===key));
 $('#visual-id').textContent=d.code;
 $('#base-dim').textContent=[g.base_width_mm,g.base_depth_mm,g.base_thickness_mm].join(' × ');
 $('#work-dim').textContent=[g.work_width_mm,g.work_depth_mm,g.work_height_mm].join(' × ');
 $('#solid-count').textContent=d.solids+' тела';
 $('#poster').src=d.poster;$('#poster').alt=d.code+' — рендер кондуктора';
 for(const [id,file] of Object.entries({step:'assembly.step',unique:'unique-parts.zip','all-stl':'parts.zip',bom:'bom.csv',qa:'verification.json'}))$('#'+id).href='examples/'+key+'/'+file;
 resetMotion();
 if(active)open3D();
}
function resetMotion(){
 $('#explode').value=0;$('#release').value=0;$('#explode-value').value='0%';$('#release-value').value='0 мм';
}
function fallback(msg){
 generation++;loading=false;active=false;
 try{viewer?.dispose()}catch{}
 viewer=null;$('#canvas-host').hidden=true;$('#poster').hidden=false;$('#overlay').hidden=false;$('#controls').hidden=true;
 $('#view-status').textContent='Студийный рендер';$('#activate').disabled=false;$('#activate').innerHTML='Открыть 3D <span>↗</span>';
 $('#viewer-note').textContent=msg||'WebGL недоступен. Рендер, размеры и скачивания работают.';
}
async function open3D(){
 const rev=++generation,key=current;active=true;loading=true;
 $('#activate').disabled=true;$('#activate').textContent='Загрузка…';$('#view-status').textContent='Загрузка 3D…';$('#poster').hidden=false;$('#canvas-host').hidden=true;$('#overlay').hidden=false;$('#controls').hidden=true;
 try{
  if(!viewer){
   const {Viewer}=await import('./viewer.js');
   if(rev!==generation)return;
   viewer=new Viewer($('#canvas-host'),fallback);
  }
  const resp=await fetch('examples/'+key+'/manifest.json');
  if(!resp.ok)throw Error('Manifest '+resp.status);
  const manifest=await resp.json();if(rev!==generation)return;
  $('#canvas-host').hidden=false;
  const done=await viewer.load('examples/'+key+'/assembly.glb',manifest);
  if(!done||rev!==generation)return;
  $('#poster').hidden=true;$('#overlay').hidden=true;$('#controls').hidden=false;$('#view-status').textContent='3D / '+manifest.parts.length+' тел';
  $('#viewer-note').textContent='Вращайте сборку мышью или касанием. Разборка иллюстративна; отвод винтов — 0/4/8 мм. 3D без условной заготовки.';
  loading=false;
 }catch(e){if(rev===generation)fallback('Не удалось включить 3D. '+(String(e?.message||'').includes('WebGL')?'Проверьте поддержку WebGL. ':'')+'Рендер и CAD-файлы доступны.')}
}
for(const button of variantButtons)button.addEventListener('click',()=>display(button.dataset.case));
$('#activate').addEventListener('click',open3D);
$('#iso').addEventListener('click',()=>viewer?.iso());$('#top').addEventListener('click',()=>viewer?.top());
$('#explode').addEventListener('input',e=>{if(!viewer||loading)return;$('#release').value=0;$('#release-value').value='0 мм';const v=Number(e.target.value);$('#explode-value').value=v+'%';viewer.explode(v/100)});
$('#release').addEventListener('input',e=>{if(!viewer||loading)return;$('#explode').value=0;$('#explode-value').value='0%';const v=Number(e.target.value);$('#release-value').value=v+' мм';viewer.release(v)});
const limits={base_width_mm:[250,520],base_depth_mm:[190,390],base_thickness_mm:[10,20],work_width_mm:[100,360],work_depth_mm:[70,230],work_height_mm:[28,60],reach_mm:[25,34]};
function read(){return Object.fromEntries(fieldNames.map(k=>[k,form.elements[k].value.trim()===''?NaN:Number(form.elements[k].value)]))}
export function validate(g){
 const errors=[];
 for(const k of fieldNames){const [lo,hi]=limits[k];if(!Number.isFinite(g[k])||g[k]<lo||g[k]>hi)errors.push([k,'Диапазон '+lo+'–'+hi+' мм.'])}
 if(errors.length)return errors;
 for(const [b,w] of [['base_width_mm','work_width_mm'],['base_depth_mm','work_depth_mm']]){
  if(g[b]/2-19<g[w]/2+Math.max(29,g.reach_mm+13)+.5)errors.push([b,'Недостаточная длина паза для выбранной заготовки.']);
  if(g[b]/2-8<g[w]/2+g.reach_mm+20)errors.push([b,'Прижим выходит за допустимую границу плиты.']);
  if(g[w]/2+29<37)errors.push([w,'Недостаточный размер заготовки.'])
 }
 if(g.work_depth_mm*.32<22)errors.push(['work_depth_mm','Между прижимами слишком мало места.']);
 if(g.base_depth_mm/2-g.work_depth_mm*.32<46)errors.push(['base_depth_mm','Ряд прижимов близко к опорам плиты.']);
 return errors;
}
function validateForm(){
 const g=read(),errors=validate(g);
 for(const k of fieldNames)form.elements[k].setAttribute('aria-invalid',String(errors.some(e=>e[0]===k)));
 $('#form-status').textContent=errors.length?errors[0][1]+' Измените выделенный параметр.':'Входные размеры допустимы. Полная геометрическая проверка — при запуске Python.';
 $('#form-status').style.color=errors.length?'#ffc0ad':'#c6d6c9';return {g,errors};
}
for(const k of fieldNames)form.elements[k].addEventListener('input',validateForm);
$('#restore').addEventListener('click',()=>{for(const k of fieldNames)form.elements[k].value=CASES[current].configuration[k];validateForm()});
form.addEventListener('submit',e=>{e.preventDefault();const {g,errors}=validateForm();if(errors.length){form.elements[errors[0][0]].focus();return}
 const blob=new Blob([JSON.stringify({name:'align_custom',...g},null,2)+'\n'],{type:'application/json'});const url=URL.createObjectURL(blob),a=document.createElement('a');a.href=url;a.download='align-custom.json';a.click();setTimeout(()=>URL.revokeObjectURL(url),2000);
 $('#form-status').textContent='JSON подготовлен. Запустите generate.py, чтобы построить и проверить новую CAD-сборку.'
});
display('studio');

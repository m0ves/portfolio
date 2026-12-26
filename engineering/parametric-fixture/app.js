import {CASES} from './data.js';
import {fieldNames,validate} from './config.mjs';
export {validate} from './config.mjs';
const $=s=>document.querySelector(s);
const variantButtons=[...document.querySelectorAll('.variant')],form=$('#config-form');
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
 const moveFocus=$('#controls').contains(document.activeElement);
 generation++;loading=false;active=false;
 try{viewer?.dispose()}catch{}
 viewer=null;$('#canvas-host').hidden=true;$('#canvas-host').style.visibility='';$('#viewer').setAttribute('aria-busy','false');$('#poster').hidden=false;$('#overlay').hidden=false;$('#controls').hidden=true;
 $('#view-status').textContent='Студийный рендер';$('#activate').disabled=false;$('#activate').innerHTML='Открыть 3D <span>↗</span>';
 $('#viewer-note').textContent=msg||'3D закрыто. Студийный рендер, размеры и скачивания доступны.';
 if(moveFocus)$('#activate').focus();
}
async function open3D(){
 const rev=++generation,key=current;active=true;loading=true;
 $('#activate').disabled=false;$('#activate').textContent='Отменить 3D';$('#viewer').setAttribute('aria-busy','true');$('#canvas-host').style.visibility='hidden';$('#view-status').textContent='Загрузка 3D…';$('#poster').hidden=false;$('#canvas-host').hidden=true;$('#overlay').hidden=false;$('#controls').hidden=true;
 try{
  if(!viewer){
   const {Viewer}=await import('./viewer.js');
   if(rev!==generation)return;
   viewer=new Viewer($('#canvas-host'),fallback);
  }
  const resp=await fetch('examples/'+key+'/manifest.json',{cache:'no-cache'});
  if(!resp.ok)throw Error('Manifest '+resp.status);
  const manifest=await resp.json();if(rev!==generation)return;
  $('#canvas-host').hidden=false;
  const done=await viewer.load('examples/'+key+'/assembly.glb',manifest);
  if(!done||rev!==generation)return;
  const moveFocus=document.activeElement===$('#activate');$('#canvas-host').style.visibility='';$('#poster').hidden=true;$('#overlay').hidden=true;$('#controls').hidden=false;$('#viewer').setAttribute('aria-busy','false');$('#view-status').textContent='3D / '+manifest.parts.length+' тел';
  $('#viewer-note').textContent='Вращайте сборку мышью или касанием. Разборка иллюстративна; отвод винтов — 0/4/8 мм. 3D без условной заготовки.';
  loading=false;if(moveFocus)$('#iso').focus();
 }catch(e){if(rev===generation)fallback('Не удалось включить 3D. '+(String(e?.message||'').includes('WebGL')?'Проверьте поддержку WebGL. ':'')+'Рендер и CAD-файлы доступны.')}
}
for(const button of variantButtons)button.addEventListener('click',()=>display(button.dataset.case));
$('#activate').addEventListener('click',()=>loading?fallback('Загрузка 3D отменена.'):open3D());
$('#close-viewer').addEventListener('click',()=>fallback());
$('#iso').addEventListener('click',()=>viewer?.iso());$('#top').addEventListener('click',()=>viewer?.top());
$('#explode').addEventListener('input',e=>{if(!viewer||loading)return;$('#release').value=0;$('#release-value').value='0 мм';const v=Number(e.target.value);$('#explode-value').value=v+'%';viewer.explode(v/100)});
$('#release').addEventListener('input',e=>{if(!viewer||loading)return;$('#explode').value=0;$('#explode-value').value='0%';const v=Number(e.target.value);$('#release-value').value=v+' мм';viewer.release(v)});
function read(){return Object.fromEntries(fieldNames.map(k=>[k,form.elements[k].value.trim()===''?NaN:Number(form.elements[k].value)]))}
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

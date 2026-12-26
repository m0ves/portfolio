import {CASES} from './data.js';
import {validateConfig,configError,maxSlot,envelope,deckHeights,readSlots,numbersOkay} from './config.mjs';
const $=s=>document.querySelector(s), $$=s=>[...document.querySelectorAll(s)];
const fmt=x=>Number(x).toLocaleString('ru-RU',{maximumFractionDigits:2});
const state={active:CASES.find(x=>x.key==='atelier'),viewer:null,enabled:false,rev:0,parts:[],editorDirty:false};
const refs={poster:$('#poster'),host:$('#canvas-host'),tools:$('#tools'),toggle:$('#toggle-3d'),note:$('#stage-note'),status:$('#status'),picked:$('#picked')};
function setPicked(part){
 refs.picked.textContent=part?part.name.replaceAll('_',' '):'T–01 / сборка';
 if(part){refs.note.textContent=part.detail;refs.picked.title=part.detail;}
 else {refs.note.textContent='Вращайте модель, выберите деталь или разнесите сборку.';refs.picked.removeAttribute('title');}
 $('#part-select').value=part?.name||'';
}
const groupTypes={frame:new Set(['post','base','plate','pad','cap','tie','rail']),deck:new Set(['deck']),fastener:new Set(['fastener'])};
function populateParts(group='all'){
 const select=$('#part-select'),selected=select.value;
 const options=state.parts.filter(p=>group==='all'||groupTypes[group]?.has(p.kind)).map(p=>new Option(p.name.replaceAll('_',' '),p.name));
 select.replaceChildren(new Option('Не выбрана',''),...options);
 if([...select.options].some(o=>o.value===selected))select.value=selected;else setPicked(null);
}
function setButtons(view='iso'){$$('[data-view]').forEach(x=>x.setAttribute('aria-pressed',String(x.dataset.view===view)));}
function resetViewControls(){$('#explode').value=0;$('#explode-value').value='0%';$('#group').value='all';setButtons();refs.host.dataset.explode='0';}
function stop3D(message='Рендер из экспортированной CAD-геометрии. 3D загружается только по запросу.'){
 const moveFocus=refs.tools.contains(document.activeElement);state.rev++;state.enabled=false;state.viewer?.dispose();state.viewer=null;state.parts=[];populateParts();
 refs.host.hidden=true;refs.host.style.visibility='';Object.keys(refs.host.dataset).forEach(k=>delete refs.host.dataset[k]);$('#stage').setAttribute('aria-busy','false');refs.poster.hidden=false;refs.tools.hidden=true;refs.toggle.disabled=false;refs.toggle.innerHTML='⤢ &nbsp; Открыть 3D';refs.status.textContent='Студийный рендер';refs.note.textContent=message;refs.picked.textContent='T–01 / сборка';refs.picked.removeAttribute('title');if(moveFocus)refs.toggle.focus();
}
async function load3D(){
 const rev=++state.rev;state.enabled=true;refs.toggle.disabled=false;refs.toggle.textContent='Отменить 3D';refs.status.textContent='Загрузка CAD-меша…';$('#stage').setAttribute('aria-busy','true');refs.note.textContent='Загружается облегчённый GLB, STEP остаётся отдельной загрузкой.';
 refs.host.style.visibility='hidden';refs.host.hidden=false;refs.poster.hidden=false;refs.tools.hidden=true;resetViewControls();
 try{
  const c=state.active;let v=state.viewer;
  if(!v){const {Viewer}=await import('./viewer.js');if(rev!==state.rev)return;v=new Viewer(refs.host,setPicked,()=>stop3D('Контекст WebGL потерян. Доступны рендер, чертёж и файлы.'));state.viewer=v;}
  const response=await fetch('examples/'+c.key+'/scene.json',{cache:'no-cache'});if(!response.ok)throw new Error('scene '+response.status);const json=await response.json();if(rev!==state.rev)return;
  if(!(await v.load('examples/'+c.key+'/assembly.glb',json))||rev!==state.rev)return;
  state.parts=json.parts;populateParts();refs.host.style.visibility='';refs.poster.hidden=true;$('#stage').setAttribute('aria-busy','false');
  refs.tools.hidden=false;refs.status.textContent='Интерактивная CAD-модель';refs.toggle.disabled=false;refs.toggle.textContent='Закрыть 3D';setPicked(null);
  v.explode(0);v.select('all');
 }catch(e){if(rev===state.rev)stop3D('3D недоступно в этом браузере. Рендер, редактор и скачивания работают.');}
}
function caseSelect(c){
 state.active=c;
 $$('.case').forEach(x=>{const on=x.dataset.case===c.key;x.classList.toggle('active',on);x.setAttribute('aria-pressed',String(on))});
 $('#case-name').textContent=c.name;$('#serial').textContent=c.serial+' / '+c.name.toUpperCase();
 $('#poster-wide').srcset='assets/'+c.key+'_wide.webp';refs.poster.src='assets/'+c.key+'.webp';refs.poster.alt='Витрина TESSERA '+c.name+', рендер фактической CAD-сборки';
 $('#dims').textContent=c.dims.map(fmt).join(' × ');$('#heights').textContent=c.heights.map(fmt).join(' / ');$('#pitch').textContent=fmt(c.config.pitch_mm)+' мм';$('#bodies').textContent=c.count+' / '+c.joints;
 for(const [id,file] of [['step-link','assembly.step'],['parts-link','parts.zip'],['bom-link','bom.csv'],['glb-link','assembly.glb'],['qa-link','verification.json']])$('#'+id).href='examples/'+c.key+'/'+file;
 if(!state.editorDirty)applyForm(c.config);else $('#editor-state').textContent='Ваши параметры сохранены при смене примера. Сбросить — применить выбранный каталог.';
 if(state.enabled)load3D();else {refs.note.textContent='Рендер из экспортированной CAD-геометрии. 3D загружается только по запросу.';refs.picked.textContent='T–01 / сборка';}
}
$$('.case').forEach(b=>b.addEventListener('click',()=>caseSelect(CASES.find(c=>c.key===b.dataset.case))));
refs.toggle.addEventListener('click',()=>state.enabled?stop3D():load3D());
$$('[data-view]').forEach(b=>b.addEventListener('click',()=>{setButtons(b.dataset.view);state.viewer?.setView(b.dataset.view)}));
$('#explode').addEventListener('input',e=>{const value=Number(e.target.value);$('#explode-value').value=value+'%';state.viewer?.explode(value/100)});
$('#group').addEventListener('change',e=>{state.viewer?.select(e.target.value);populateParts(e.target.value)});
$('#part-select').addEventListener('change',e=>{setPicked(state.parts.find(p=>p.name===e.target.value)||null)});
const inputs=['width','depth','height','hole-pitch','finish','slots'];
const numeric=['width','depth','height','hole-pitch'];
function readForm(){return {name:'tessera-custom',frame_width_mm:$('#width').valueAsNumber,frame_depth_mm:$('#depth').valueAsNumber,height_mm:$('#height').valueAsNumber,pitch_mm:$('#hole-pitch').valueAsNumber,shelf_slots:readSlots($('#slots').value),finish:$('#finish').value}}
function applyForm(c){state.editorDirty=false;$('#editor-state').textContent='Редактор использует параметры '+state.active.name+'.';$('#width').value=c.frame_width_mm;$('#depth').value=c.frame_depth_mm;$('#height').value=c.height_mm;$('#hole-pitch').value=c.pitch_mm;$('#finish').value=c.finish;$('#slots').value=c.shelf_slots.join(', ');updateForm();}
function markDirty(){state.editorDirty=true;$('#editor-state').textContent='Свои параметры · JSON для локальной генерации';updateForm()}
inputs.forEach(id=>$('#'+id).addEventListener('input',markDirty));
$('#finish').addEventListener('change',markDirty);
$('#reset-config').addEventListener('click',()=>applyForm(state.active.config));
function slotButtons(c){
 const el=$('#slot-list');
 if(!numbersOkay(c)){el.replaceChildren();return;}
 const max=maxSlot(c),current=[...el.querySelectorAll('button')];
 const focus=document.activeElement?.dataset?.slot;
 if(current.length!==max+1){
  const buttons=[];
  for(let i=0;i<=max;i++){const b=document.createElement('button');b.type='button';b.dataset.slot=i;b.textContent=i;b.setAttribute('aria-label','Уровень '+i);b.addEventListener('click',()=>{const slots=readSlots($('#slots').value);const next=slots.includes(i)?slots.filter(k=>k!==i):[...new Set([...slots,i])].sort((a,b)=>a-b);$('#slots').value=next.join(', ');markDirty()});buttons.push(b);}
  el.replaceChildren(...buttons);if(focus!==undefined)el.querySelector('[data-slot="'+focus+'"]')?.focus();
 }
 for(const b of el.querySelectorAll('button'))b.setAttribute('aria-pressed',String(c.shelf_slots.includes(Number(b.dataset.slot))));
}
const NS='http://www.w3.org/2000/svg';
function svgNode(name,attrs,text){
 const n=document.createElementNS(NS,name);for(const [k,v] of Object.entries(attrs))n.setAttribute(k,String(v));if(text!==undefined)n.textContent=text;return n;
}
function sketch(c,error){
 const sv=$('#blueprint');sv.replaceChildren(svgNode('title',{id:'sketch-title'},'Размерный эскиз новой витрины'));
 if(!numbersOkay(c)){sv.append(svgNode('text',{x:320,y:245,fill:'#f1e8d8','font-size':16,'text-anchor':'middle'},'Исправьте габариты каркаса'));$('#sketch-caption').textContent='Эскиз появится после корректного ввода размеров.';return;}
 const W=c.frame_width_mm,H=c.height_mm,D=c.frame_depth_mm,S=Math.min(385/(W+74),380/H),cx=320,fy=445;
 const px=x=>cx+x*S,py=z=>fy-z*S;
 const line=(x1,y1,x2,y2,stroke='#879a8a',extra={})=>sv.append(svgNode('line',{x1,y1,x2,y2,stroke,'stroke-width':1,...extra}));
 const rect=(x,y,w,h,fill,stroke='#cbd5c8')=>sv.append(svgNode('rect',{x,y,width:w,height:h,fill,stroke,'stroke-width':1.2}));
 const text=(x,y,t,extra={})=>sv.append(svgNode('text',{x,y,fill:'#d9e3d6','font-size':13,'font-family':'Onest,system-ui,sans-serif',...extra},t));
 for(let x=45;x<600;x+=22)line(x,40,x,478,'#43564b',{'stroke-width':.45});
 for(let y=48;y<480;y+=22)line(45,y,595,y,'#43564b',{'stroke-width':.45});
 for(const sx of [-1,1]){const xx=sx*(W/2-18);rect(px(xx-55),py(23),110*S,10*S,'#889a86');rect(px(xx-50),py(13),100*S,13*S,'#738575');}
 for(const z of [115,H-70])rect(px(-W/2),py(z+19),W*S,38*S,'#52695b','#819484');
 const frameColor=c.finish==='pearl'?'#d9d4c2':c.finish==='moss'?'#879d85':'#93a29a';
 for(const sx of [-1,1])rect(px(sx<0?-W/2:W/2-36),py(H),36*S,(H-29)*S,frameColor,'#d7e2d5');
 const lim=maxSlot(c);
 for(let i=0;i<=lim;i++){
  const z=250+i*c.pitch_mm;for(const sx of [-1,1])sv.append(svgNode('circle',{cx:px(sx*(W/2+9)),cy:py(z),r:1.75,fill:'#c9d6c6'}));
 }
 for(const i of c.shelf_slots.filter(x=>x>=0&&x<=lim)){
  const z=250+i*c.pitch_mm;
  rect(px(-W/2+38),py(z+40),(W-76)*S,22*S,'#c7a77b','#e2c89d');
  line(px(-W/2+36),py(z),px(W/2-36),py(z),'#d0b183',{'stroke-width':1,'stroke-dasharray':'4 4'});
  text(px(W/2+27),py(z+40)+4,fmt(z+40),{'font-size':12,fill:'#dfc699'});
 }
 const left=px(-W/2-37),right=px(W/2+37),by=fy+28;
 line(left,fy,left,by+9);line(right,fy,right,by+9);line(left,by,right,by,'#b4c7b5',{'stroke-width':1.2});
 text(cx,by-6,fmt(W+74)+' мм',{'text-anchor':'middle','font-weight':700});
 const xx=left-34,top=py(H);line(left,top,xx-7,top);line(left,fy,xx-7,fy);line(xx,top,xx,fy,'#b4c7b5',{'stroke-width':1.2});
 text(xx-7,(top+fy)/2,fmt(H)+' мм',{transform:'rotate(-90 '+(xx-7)+' '+((top+fy)/2)+')','text-anchor':'middle','font-weight':700});
 text(45,28,'ГЛУБИНА ОСНОВАНИЯ '+fmt(D+110)+' ММ',{'font-size':11,'letter-spacing':1});
 $('#sketch-caption').textContent='Габарит основания '+envelope(c).slice(0,2).map(fmt).join(' × ')+' мм; '+c.shelf_slots.length+' полки. Точки — условные уровни боковых отверстий. '+(error?'Сначала исправьте параметры.':'Эскиз не является CAD или расчётом несущей способности.');
}
function updateForm(){
 const c=readForm(),issue=configError(c),error=issue?.message??null;slotButtons(c);sketch(c,error);
 const fields={frame_width_mm:'width',frame_depth_mm:'depth',height_mm:'height',pitch_mm:'hole-pitch',shelf_slots:'slots',finish:'finish'};
 for(const [key,id] of Object.entries(fields)){$('#'+id).setAttribute('aria-invalid',String(issue?.field===key));}const msg=$('#form-message');msg.classList.toggle('error',Boolean(error));msg.textContent=error||'Параметры допустимы. Высоты полок: '+deckHeights(c).map(fmt).join(' / ')+' мм.';$('#export-config').disabled=Boolean(error);
}
$('#export-config').addEventListener('click',()=>{const c=readForm();if(validateConfig(c))return;const blob=new Blob([JSON.stringify(c,null,2)+'\n'],{type:'application/json'}),url=URL.createObjectURL(blob),a=document.createElement('a');a.href=url;a.download='tessera-custom.json';a.click();setTimeout(()=>URL.revokeObjectURL(url),1000)});
caseSelect(state.active);

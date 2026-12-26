const $ = selector => document.querySelector(selector);
const $$ = selector => [...document.querySelectorAll(selector)];
const model=$('#c-model'),stage=$('#c-stage'),reduced=matchMedia('(prefers-reduced-motion: reduce)');
const parts={
  frame:{target:[0,0,0],orbit:'28deg 65deg 105%',radius:'105%',metric:'100 × 100 × 340,5 мм',description:'Угловые направляющие с L-образным сечением, поперечные связи, крепёж и частично открытый приборный отсек.'},
  payload:{target:[0,.121,.025],orbit:'24deg 62deg 45%',radius:'45%',metric:'Апертура + верхняя площадка',description:'Приборный блок с оправой, блендой и выпуклой оптической поверхностью. На верхней площадке — плоская антенна.'},
  'solar-left':{target:[-.151,0,0],orbit:'12deg 78deg 82%',radius:'82%',metric:'36 отдельных фотоэлементов',description:'Геометрические контактные дорожки, рамка и задние усилители. У основания — два шарнира с пружинами и гибкий жгут.'},
  'solar-right':{target:[.151,0,0],orbit:'-12deg 78deg 82%',radius:'82%',metric:'Симметричное раскрытое крыло',description:'Вторая панель продолжает компоновку первой: 36 фотоэлементов, крепёж, контактный блок и отдельные шарнирные узлы.'},
  electronics:{target:[0,0,.012],orbit:'28deg 65deg 51%',radius:'51%',metric:'6 плат в открытом отсеке',description:'Стойки, микросхемы, пассивные элементы, контактные гребёнки и проводка. Детали можно рассмотреть с разных сторон.'}
};
let selected='frame',view='detail',loaded=false,wants3D=false,rotating=false,modulePromise,timeout,gpuAvailable;
function supports3D(){
  if(gpuAvailable===true)return true;
  try{const gl=document.createElement('canvas').getContext('webgl2');if(!gl)return false;gl.getExtension('WEBGL_lose_context')?.loseContext();gpuAvailable=true;return true;}catch{return false;}
}
const vector=point=>point.map(value=>`${value}m`).join(' ');

function updateControls(){
  const enabled=loaded&&wants3D;
  $$('[data-view],#c-reset,#c-rotate').forEach(button=>button.disabled=!enabled);
  $('#c-rotate').hidden=reduced.matches;
  $('#c-rotate').setAttribute('aria-pressed',String(rotating&&enabled));
  ['#c-render','#c-stage-toggle'].forEach(sel=>{const button=$(sel);button.setAttribute('aria-pressed',String(wants3D));button.textContent=wants3D?(loaded?'Рендер':'Отмена 3D'):'Открыть 3D';});
}
function rotate(value){
  rotating=!!value&&!reduced.matches;
  model.toggleAttribute('auto-rotate',rotating&&wants3D&&loaded);
  model.setAttribute('auto-rotate-delay','0');model.setAttribute('rotation-per-second','8deg');
  updateControls();
}
function aim(){
  if(!loaded)return;
  const part=parts[selected];model.cameraTarget=vector(part.target);
  model.cameraOrbit=view==='front'?`0deg 90deg ${part.radius}`:view==='top'?`0deg 4deg ${part.radius}`:part.orbit;
  if(reduced.matches)model.jumpCameraToGoal();
  $$('[data-view]').forEach(button=>button.setAttribute('aria-pressed',String(button.dataset.view===view)));
}
function choosePart(name){
  selected=name;view='detail';rotate(false);
  $$('[data-part]').forEach(button=>button.setAttribute('aria-pressed',String(button.dataset.part===name)));
  $('#c-part-metric').textContent=parts[name].metric;$('#c-part-description').textContent=parts[name].description;
  aim();
}
function poster(message=''){
  clearTimeout(timeout);wants3D=false;rotate(false);stage.classList.remove('is-3d');model.hidden=true;
  $('#c-loading').hidden=true;$('#c-model-status').textContent=message;
  $('#c-interaction').textContent='Предметный рендер модели';updateControls();
}
function reveal(){
  if(!wants3D)return;
  clearTimeout(timeout);model.hidden=false;model.style.visibility='visible';stage.classList.add('is-3d');
  $('#c-loading').hidden=true;$('#c-model-status').textContent='';$('#c-interaction').textContent='Вращайте объект мышью или касанием';
  aim();updateControls();
}
async function load3D(){
  if(!loaded&&!supports3D()){poster('WebGL 2 недоступен. Рендер, GLB и исходники можно изучить ниже.');return;}
  wants3D=true;updateControls();$('#c-loading').hidden=false;$('#c-model-status').textContent='';
  if(loaded){reveal();return;}
  clearTimeout(timeout);timeout=setTimeout(()=>poster('Модель загружается дольше обычного. Можно открыть 3D повторно; рендер и файлы доступны.'),25000);
  try{
    if(!customElements.get('model-viewer')){
      modulePromise ||= import('../../assets/vendor/model-viewer.min.js').catch(error=>{modulePromise=null;throw error;});
      await modulePromise;await customElements.whenDefined('model-viewer');
    }
    if(!wants3D)return;
    model.hidden=false;model.style.visibility='hidden';
    model.removeAttribute('src');model.src=new URL('../../assets/cubesat.glb',import.meta.url).href;
  }catch(error){poster('В этом браузере 3D не открылось. Рендер и исходная модель доступны ниже.');}
}
$$('[data-part]').forEach(button=>button.addEventListener('click',()=>choosePart(button.dataset.part)));
$$('[data-view]').forEach(button=>button.addEventListener('click',()=>{rotate(false);view=button.dataset.view;aim();}));
$('#c-reset').addEventListener('click',()=>choosePart('frame'));
$('#c-rotate').addEventListener('click',()=>rotate(!rotating));
['#c-render','#c-stage-toggle'].forEach(sel=>$(sel).addEventListener('click',()=>wants3D?poster():load3D()));
model.addEventListener('load',()=>{loaded=true;reveal();});
model.addEventListener('error',()=>{loaded=false;if(wants3D)poster('Не удалось загрузить 3D-модель. Рендер, GLB и исходники доступны.');});
model.addEventListener('camera-change',event=>{if(event.detail.source==='user-interaction'&&rotating)rotate(false);});
reduced.addEventListener('change',()=>{if(reduced.matches)rotate(false);updateControls();});
document.addEventListener('visibilitychange',()=>{if(document.hidden)model.removeAttribute('auto-rotate');else if(rotating&&loaded&&wants3D)model.setAttribute('auto-rotate','');});
poster();

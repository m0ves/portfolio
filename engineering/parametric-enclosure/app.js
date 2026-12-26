import {CASES} from './case-data.js';
const $=id=>document.getElementById(id);
const fmt=new Intl.NumberFormat('ru-RU',{maximumFractionDigits:2});
const size=c=>[c.width,c.depth,c.height].map(n=>fmt.format(n)).join(' × ')+' мм';
const fromURL=()=>{const key=new URLSearchParams(location.search).get('variant');return Object.hasOwn(CASES,key)?key:'wide'};
let current=fromURL(), showing=false, viewer=null, serial=0, timer=0;
const vp=$('viewport'), status=$('viewer-status'), toggle=$('toggle-3d'), image=$('model-image'),range=$('explode');
const buttons=[...document.querySelectorAll('[data-case]')];
const initialStatus='Рендер получен из экспортированной CAD-геометрии. 3D загружается по запросу.';
const links={step:'assembly.step',glb:'assembly.glb',config:'config.json',parts:'candidate_parts_mm.zip',bom:'bom.csv',qa:'verification.json'};
function text(id,value){$(id).textContent=value}
function setStatus(value){status.textContent=value}
function updateLabels(){
  const item=CASES[current],c=item.config;
  text('model-label',item.name.toUpperCase());text('model-size',size(c));
  text('metric-solids',fmt.format(item.solids));text('metric-pairs',fmt.format(item.pairs));
  text('metric-overlap',fmt.format(item.clashes));text('metric-step',item.step?'PASS':'FAIL');
  $('metric-step').classList.toggle('pass',item.step);
  text('variant-name',item.name);text('variant-intro',item.name+' — '+item.intro.charAt(0).toLowerCase()+item.intro.slice(1));
  image.src=item.image;image.alt=item.alt;
  buttons.forEach(b=>b.setAttribute('aria-pressed',String(b.dataset.case===current)));
  const specs=[
    ['Габариты корпуса',size(c)],['Толщина стенок',fmt.format(c.wall)+' мм'],
    ['Толщина панели',fmt.format(c.panel)+' мм'],
    ['Монтажный шаг',fmt.format(c.tray.pitch_x)+' × '+fmt.format(c.tray.pitch_y)+' мм'],
    ['Прорези крышки',fmt.format(c.vent.banks*c.vent.slots)],
    ['Размеры посадки','зазор '+fmt.format(c.clearance)+' мм'],
    ['Пробы отверстий и входов',fmt.format(item.probes)]
  ];
  const frag=document.createDocumentFragment();
  for(const [a,b] of specs){
    const row=document.createElement('div'),dt=document.createElement('dt'),dd=document.createElement('dd');
    dt.textContent=a;dd.textContent=b;row.append(dt,dd);frag.append(row);
  }
  $('specs').replaceChildren(frag);
  for(const [id,file] of Object.entries(links))$('download-'+id).href='examples/'+current+'/'+file;
  $('hero-download-step').href='examples/'+current+'/assembly.step';
}
function state(value){vp.dataset.state=value}
function fallback(msg){
  serial++;showing=false;clearTimeout(timer);
  viewer?.dispose();viewer=null;vp.hidden=true;image.hidden=false;
  $('loading').hidden=true;$('viewer-controls').hidden=true;toggle.setAttribute('aria-expanded','false');
  toggle.firstChild.textContent='Открыть 3D ';
  text('view-label','01 / РЕНДЕР CAD');state('fallback');setStatus(msg);
}
async function loadModel(){
  const n=++serial, selected=current;
  clearTimeout(timer);timer=setTimeout(()=>{if(n===serial&&showing)fallback('3D не загрузилась за 12 секунд. Рендер, STEP и GLB доступны.');},12000);
  showing=true;image.hidden=true;vp.hidden=false;$('loading').hidden=false;
  $('viewer-controls').hidden=true;toggle.setAttribute('aria-expanded','true');
  toggle.firstChild.textContent='К рендеру ';
  text('view-label','02 / ИНТЕРАКТИВНЫЙ CAD');setStatus('Загрузка сохранённой CAD-модели…');state('loading');
  try{
    if(!viewer){
      const mod=await import('./viewer.js');
      if(n!==serial || !showing)return;
      viewer=mod.createViewer(vp,()=>fallback('Контекст WebGL потерян. Рендер и файлы STEP/GLB остаются доступны.'));
    }
    viewer.setVisible(true);
    const info=await viewer.load('examples/'+selected+'/assembly.glb');
    if(n!==serial||!showing||selected!==current||!info)return;
    if(info.parts!==CASES[current].solids || info.triangles!==CASES[current].triangles)throw new Error('incomplete CAD mesh');
    clearTimeout(timer);range.value='0';text('explode-value','0%');$('loading').hidden=true;$('viewer-controls').hidden=false;
    setView('iso');
    state('ready');vp.dataset.parts=String(info.parts);vp.dataset.triangles=String(info.triangles);
    setStatus(info.parts+' отдельных деталей · '+fmt.format(info.triangles)+' треугольников · мышь / касание; в области 3D клавиши ← ↑ → ↓, +/−');
  }catch(e){
    if(n===serial)fallback('Интерактивная 3D-сцена недоступна на этом устройстве. Используйте рендер или скачайте STEP/GLB.');
  }
}
function select(key,sync=true){
  if(!Object.hasOwn(CASES,key)||key===current)return;
  current=key;updateLabels();
  if(sync){const url=new URL(location.href);if(key==='wide')url.searchParams.delete('variant');else url.searchParams.set('variant',key);history.replaceState(null,'',url);}
  if(showing)loadModel();
}
buttons.forEach(b=>b.addEventListener('click',()=>select(b.dataset.case)));
toggle.addEventListener('click',()=>{
  if(showing){fallback(initialStatus);state('photo')}
  else loadModel();
});
function setView(view){
  document.querySelectorAll('[data-view]').forEach(b=>b.setAttribute('aria-pressed',String(b.dataset.view===view)));
  viewer?.setView(view);
}
document.querySelectorAll('[data-view]').forEach(b=>b.addEventListener('click',()=>setView(b.dataset.view)));
window.addEventListener('popstate',()=>select(fromURL(),false));
window.addEventListener('pagehide',()=>{if(showing||viewer){fallback(initialStatus);state('photo')}});
range.addEventListener('input',()=>{
  const v=Number(range.value);text('explode-value',v+'%');viewer?.explode(v/100);
});
updateLabels();

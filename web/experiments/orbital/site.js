const $ = s => document.querySelector(s);
const projects = [
  {id:'visual',title:'FORM 01',word:'FORM 01',category:'3D-графика',status:'Авторский 3D-этюд',description:'Кинокамера как исследование формы, оптики и студийного света.',href:'../../../visual/',type:'3D / PRODUCT STUDY',detail:'Материал. Свет. Форма.',poster:'../../../assets/camera-studio.webp',alt:'Авторский предметный рендер кинокамеры FORM 01'},
  {id:'space',title:'CubeSat',word:'ORBIT',category:'Космическая техника',status:'Визуальная концепция',description:'Малый аппарат. Каркас, электроника и солнечные панели в одной сцене.',href:'../../../engineering/cubesat/',type:'SPACE / COMPOSITION STUDY',detail:'Новая визуальная модель.',poster:'../../../assets/cubesat-poster.webp',alt:'Оригинальная визуальная концепция CubeSat с раскрытыми солнечными панелями'},
  {id:'engineering',title:'Параметрика',word:'PARAMETRIC',category:'CAD / инженерия',status:'Проверяемый кейс',description:'Один Python-скрипт. Два JSON. Две разные сборки с экспортом STEP.',href:'../../../engineering/',type:'CAD / PYTHON / STEP',detail:'Геометрия с результатами проверок.',poster:'../../../assets/tall-studio.webp',alt:'Настоящая CAD-сборка высокого бака'},
  {id:'web',title:'Digital spaces',word:'DIGITAL',category:'Веб-дизайн',status:'Живые демонстрации',description:'Разные характеры и интерфейсы. Восемь работ, которые можно открыть и попробовать.',href:'../../../web/',type:'WEB / DESIGN & DEVELOPMENT',detail:'Сайты. Интерфейсы. Эксперименты.',poster:'',alt:'Трёхмерная композиция из браузерных окон'},
  {id:'automation',title:'Flow',word:'FLOW',category:'Автоматизация',status:'Интерактивный концепт',description:'От сообщения до понятной задачи: сценарии Telegram и обработки данных.',href:'../../../automation/',type:'AUTOMATION / TASK FLOW',detail:'Запрос. Сценарий. Результат.',poster:'',alt:'Визуальная композиция маршрута автоматизации'},
  {id:'robotics',title:'Kinematics',word:'MOTION',category:'Робототехника',status:'Демонстрация кинематики',description:'Задайте цель и исследуйте движение двухзвенного механизма.',href:'../../../robotics/',type:'ROBOTICS / KINEMATICS',detail:'Координаты. Движение. Управление.',poster:'',alt:'Концептуальная модель роботизированной руки'},
  {id:'media',title:'Motion study',word:'FRAME',category:'Motion / визуализация',status:'Интерактивный этюд',description:'Соберите визуальную историю: время, слои и движение под вашим управлением.',href:'../../../media/',type:'MOTION / VISUAL NARRATIVE',detail:'История складывается из кадров.',poster:'',alt:'Абстрактный орбитальный объект для motion-дизайна'}
];
let index = 0, engine, generation = 0, exploded = false;
const legacy = new URLSearchParams(location.search).get('view');
if (legacy === 'studio' || legacy === 'atlas') location.replace(`../../../web/experiments/studio-atlas/?view=${legacy}`);
const requested = location.hash.slice(1);
if (projects.some(p=>p.id === requested)) index = projects.findIndex(p=>p.id===requested);
const reduced = matchMedia('(prefers-reduced-motion: reduce)').matches;

function renderCaption() {
  const p = projects[index];
  $('#project-title').replaceChildren(document.createTextNode(p.title));
  const dot = document.createElement('span');dot.className='title-period';dot.textContent='.';$('#project-title').append(dot);
  for (const [id,key] of [['project-category','category'],['project-status','status'],['project-description','description'],['scene-word','word'],['scene-type','type'],['scene-detail','detail']]) $('#'+id).textContent=p[key];
  $('#project-link').href=p.href;$('#project-counter').textContent=`${String(index+1).padStart(2,'0')} / ${String(projects.length).padStart(2,'0')}`;
  $('#scene').setAttribute('aria-label',`Интерактивная 3D-сцена: ${p.alt}`);
  const poster=$('#scene-poster');poster.alt=p.alt;poster.hidden=!p.poster;if(p.poster)poster.src=p.poster;
  document.querySelectorAll('[data-project]').forEach(button=>{const chosen=button.dataset.project===p.id;button.classList.toggle('is-selected',chosen);button.setAttribute('aria-pressed',String(chosen));});
  $('#explode-view').hidden=!['space','engineering'].includes(p.id);$('#explode-view').setAttribute('aria-pressed','false');exploded=false;
}
async function choose(next, updateHash=true) {
  index=(next+projects.length)%projects.length;const p=projects[index],request=++generation;renderCaption();
  if(updateHash)history.replaceState(null,'',`#${p.id}`);
  document.querySelector(`[data-project="${p.id}"]`)?.scrollIntoView({block:'nearest',inline:'center',behavior:reduced?'instant':'smooth'});
  if(engine) {
    $('#scene-loading').textContent='Загрузка 3D';$('#scene-loading').hidden=false;
    try { await engine.select(p.id); if(request===generation){$('#scene-loading').hidden=true;$('#scene-poster').classList.add('is-hidden');document.body.classList.remove('scene-failed');} }
    catch { if(request===generation) showFallback(); }
  }
}
function showFallback(){document.body.classList.add('scene-failed');$('#scene-poster').classList.remove('is-hidden');$('#scene-loading').textContent='3D недоступно · откройте страницу проекта';$('#scene-loading').hidden=false;document.querySelectorAll('.scene-tools button').forEach(b=>b.disabled=true);}

document.querySelectorAll('[data-project]').forEach(button=>button.addEventListener('click',()=>choose(projects.findIndex(p=>p.id===button.dataset.project))));
$('#previous-project').addEventListener('click',()=>choose(index-1));$('#next-project').addEventListener('click',()=>choose(index+1));
document.addEventListener('keydown',event=>{if(document.querySelector('dialog[open]')||event.target.closest('input,textarea,select,button,a,canvas,[contenteditable]'))return;if(event.key==='ArrowRight'){event.preventDefault();choose(index+1);}if(event.key==='ArrowLeft'){event.preventDefault();choose(index-1);}});
window.addEventListener('hashchange',()=>{const found=projects.findIndex(p=>p.id===location.hash.slice(1));if(found>=0)choose(found,false);});
$('#auto-rotate').addEventListener('click',()=>{const enabled=$('#auto-rotate').getAttribute('aria-pressed')!=='true';$('#auto-rotate').setAttribute('aria-pressed',String(enabled));$('#auto-rotate').title=enabled?'Остановить вращение':'Включить вращение';engine?.setAutoRotate(enabled);});
$('#reset-view').addEventListener('click',()=>engine?.resetView());$('#explode-view').addEventListener('click',()=>{exploded=!exploded;$('#explode-view').setAttribute('aria-pressed',String(exploded));engine?.setExploded(exploded);});
for (const [trigger,id] of [['open-index','project-index'],['open-about','about-dialog']]) {
  const dialog=$('#'+id);let returnFocus;
  $('#'+trigger).addEventListener('click',()=>{returnFocus=document.activeElement;dialog.showModal();document.body.style.overflow='hidden';});
  dialog.querySelector('.dialog-close').addEventListener('click',()=>dialog.close());dialog.addEventListener('close',()=>{document.body.style.overflow='';returnFocus?.focus();});
  dialog.addEventListener('click',event=>{if(event.target===dialog){const r=dialog.getBoundingClientRect();if(event.clientX<r.left||event.clientX>r.right||event.clientY<r.top||event.clientY>r.bottom)dialog.close();}});
  dialog.querySelectorAll('[data-brief]').forEach(button=>button.addEventListener('click',()=>dialog.close()));
}
renderCaption();
import('../../../shared/orbit-scene.js').then(({createOrbitScene})=>createOrbitScene($('#scene'),{onReady:()=>{},onError:showFallback,onInteract:()=>$('#scene-instruction').classList.add('is-muted')})).then(async scene=>{engine=scene;engine.setAutoRotate(false);await choose(index,false);}).catch(showFallback);
window.addEventListener('pagehide',event=>{if(!event.persisted)engine?.dispose();});

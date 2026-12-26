import {STATUSES, PRIORITIES, OWNERS, DEPARTMENTS, emptyFilters, visibleOrders, normalize, formatDate, parseImport, exportJSON, exportCSV, updateOrder, addOrder, transition, deleteOrder, analytics, blockers, MAX_IMPORT_BYTES} from './domain.mjs';
import {demoState} from './fixture.mjs';
import {icon} from './icons.mjs';
import {esc,option,renderMetrics,renderBoard,renderRegistry,renderOrderDialog,renderAnalytics} from './view.mjs';
const $=s=>document.querySelector(s);
const $$=s=>[...document.querySelectorAll(s)];
const KEY='orbital-ops-v1';
const ui={view:'board',filters:emptyFilters(),editing:null,dirty:false,importCandidate:null,importSequence:0,confirm:null,toastTimer:null,dragId:null,opener:null};
let state;
let storageNote='',storedSnapshot=null,storageConflict=false;
const conflictMessage='Другая вкладка изменила сохранённую копию. Изменения здесь остаются в памяти и не перезаписывают её. Выгрузите текущий JSON или загрузите сохранённую копию.';
try {
  storedSnapshot=localStorage.getItem(KEY);state=storedSnapshot?parseImport(storedSnapshot):demoState();
}catch(e){state=demoState();storageNote='Предыдущая копия не прочитана. Загружен исходный пример. '+e.message;}
function updateStorageStatus(){
  $('#storage-warning').hidden=!storageNote;
  $$('[data-storage-block]').forEach(x=>x.hidden=!storageNote);
  $$('[data-storage-message]').forEach(x=>{x.hidden=!storageNote;x.textContent=storageNote;});
  $$('[data-load-saved]').forEach(x=>x.hidden=!storageConflict);
  $('#side-storage').innerHTML=storageNote?'<i></i>Копия в памяти':'<i></i>Локальное сохранение';
}
function markConflict(){
  storageConflict=true;storageNote=conflictMessage;updateStorageStatus();
}
function save(){
  try {
    // Guard both the storage event and the actual write, including a change
    // made while a dialog was open. No automatic overwrite of a newer copy.
    if(storageConflict||localStorage.getItem(KEY)!==storedSnapshot){markConflict();return false;}
    const serialized=exportJSON(state);
    localStorage.setItem(KEY,serialized);storedSnapshot=serialized;storageNote='';
  } catch {
    storageNote='Локальное хранилище недоступно. Работайте в этой вкладке или экспортируйте JSON до её закрытия.';
    updateStorageStatus();return false;
  }
  updateStorageStatus();return true;
}
function loadSavedCopy(){
  try{
    const raw=localStorage.getItem(KEY),next=raw?parseImport(raw):demoState();
    state=next;storedSnapshot=raw;storageConflict=false;storageNote='';
    updateStorageStatus();resetAfterReplacement();notify('Сохранённая копия загружена.');
  }catch(e){storageNote='Сохранённую копию не удалось прочитать. Текущие данные оставлены в памяти. '+e.message;updateStorageStatus();notify(storageNote,true);}
}
function notify(text,bad=false){
  const toast=$('#toast');toast.innerHTML=icon(bad?'warning':'check')+'<span>'+esc(text)+'</span>';
  toast.classList.toggle('error',bad);toast.classList.add('show');
  clearTimeout(ui.toastTimer);ui.toastTimer=setTimeout(()=>toast.classList.remove('show'),4000);
}
function setState(next){state=next;const persisted=save();render();return persisted;}
const filterFields={query:'#search',owner:'#owner-filter',priority:'#priority-filter',urgency:'#urgency-filter',sort:'#sort-filter',status:'#stage-filter'};
function syncFilters(){for(const [k,s] of Object.entries(filterFields))$(s).value=ui.filters[k];}
function filterCount(){return Object.entries(ui.filters).filter(([k,v])=>v!==emptyFilters()[k]).length;}
function hasFilters(){return filterCount()>0;}
function ruCount(n){const k=n%100,m=n%10;return n+' '+(k>=11&&k<=14?'заказов':m===1?'заказ':m>=2&&m<=4?'заказа':'заказов');}
const viewInfo={
  board:{title:'Диспетчерская',subtitle:'Ведите заказы от планирования до приёмки.',work:'Поток заказов'},
  registry:{title:'Реестр заказов',subtitle:'Сроки, этапы и ответственные в едином списке.',work:'Все заказы'},
  analytics:{title:'Аналитика',subtitle:'Состояние портфеля, сроки и трудоёмкость по исполнителям.',work:''}
};
function render(){
  const view=viewInfo[ui.view];
  const newOrderButton=$('#new-order'),orderLimit=state.orders.length>=200,idLimit=state.lastOrderNumber>=99999999;
  newOrderButton.disabled=orderLimit||idLimit;
  newOrderButton.title=orderLimit?'Достигнут лимит в 200 заказов.':idLimit?'Исчерпан диапазон номеров заказов.':'';
  $('#new-order-label').textContent=orderLimit?'Лимит 200':idLimit?'Лимит ID':'Новый заказ';
  $('#page-title').textContent=view.title;
  $('#page-subtitle').textContent=view.subtitle;
  $('#breadcrumb').textContent=view.title;
  $('#work-heading').textContent=view.work;
  $('#reference-date').textContent=new Intl.DateTimeFormat('ru-RU',{year:'numeric',month:'short',day:'numeric',timeZone:'UTC'}).format(new Date(state.referenceDate+'T00:00:00Z')).replace(/\s*г\.$/,'');
  $('#nav-count').textContent=analytics(state).open;
  $$('.nav-btn[data-view]').forEach(x=>{if(x.dataset.view===ui.view)x.setAttribute('aria-current','page');else x.removeAttribute('aria-current');});
  $$('.switch-btn').forEach(x=>x.setAttribute('aria-pressed',String(x.dataset.view===ui.view)));
  $('#metrics').innerHTML=renderMetrics(state,ui.filters,ui.view);
  const isAnalytics=ui.view==='analytics';
  $('#work-view').hidden=isAnalytics;$('#analytics-view').hidden=!isAnalytics;
  $('#board-foot').hidden=ui.view!=='board';
  if(isAnalytics){$('#analytics-view').innerHTML=renderAnalytics(state);return;}
  const rows=visibleOrders(state,ui.filters);
  $('#result-count').textContent=rows.length===state.orders.length?ruCount(rows.length):rows.length+' / '+state.orders.length;
  $('#reset-filters').hidden=!hasFilters();
  $('#mobile-filter-label').textContent='Фильтры'+(filterCount()?' · '+filterCount():'');
  $('#order-content').innerHTML=ui.view==='board'?renderBoard(state,rows,ui.filters):renderRegistry(state,rows);
}
function chooseView(view,{hash=true,replace=false}={}){
  if(!Object.hasOwn(viewInfo,view))return;
  ui.view=view;
  if(hash&&location.hash!=='#'+view)history[replace?'replaceState':'pushState'](null,'','#'+view);
  render();
}
function resetFilters(){ui.filters=emptyFilters();syncFilters();render();}
function applyMetric(metric){
  const active=metric==='active'?ui.filters.status==='active':ui.filters.urgency===metric;
  const wasAnalytics=ui.view==='analytics';
  ui.filters=emptyFilters();
  if(!active||wasAnalytics){
    if(metric==='active')ui.filters.status='active';
    else ui.filters.urgency=metric;
  }
  syncFilters();
  if(wasAnalytics)chooseView('board');else render();
  document.querySelector('[data-metric="'+metric+'"]')?.focus({preventScroll:true});
  if(innerWidth<581)$('#work-view').scrollIntoView({block:'start',behavior:'auto'});
}
function download(name,content,mime){
  const url=URL.createObjectURL(new Blob([content],{type:mime}));
  const a=document.createElement('a');a.href=url;a.download=name;document.body.append(a);a.click();a.remove();
  setTimeout(()=>URL.revokeObjectURL(url),2000);
}
function showConfirm({title,body,label='Подтвердить',action}){
  $('#confirm-title').textContent=title;$('#confirm-body').textContent=body;$('#confirm-accept').textContent=label;ui.confirm=action;
  $('#confirm-dialog').showModal();
}
function closeConfirm(){if($('#confirm-dialog').open)$('#confirm-dialog').close();ui.confirm=null;}
function closeOrder({force=false}={}){
  if(!$('#order-dialog').open)return;
  if(ui.dirty&&!force){
    showConfirm({title:'Отменить изменения?',body:'Несохранённые поля будут потеряны.',label:'Не сохранять',action:()=>closeOrder({force:true})});return;
  }
  const id=ui.editing;
  $('#order-dialog').close();ui.editing=null;ui.dirty=false;
  const focus=id?document.querySelector('[data-open="'+id+'"]'):$('#new-order');
  const preferred=focus||ui.opener?.isConnected&&ui.opener||$('#new-order');(preferred.disabled?$('#search'):preferred).focus({preventScroll:true});
}
function focusDialog(isNew){
  if(!$('#order-dialog').open)$('#order-dialog').showModal();
  (isNew?$('#order-form [name=title]'):$('#order-dialog [data-close="order-dialog"]')).focus({preventScroll:true});
}
function openOrder(id=null,{notice='',keep=false}={}){
  if(!keep)ui.opener=document.activeElement;
  const order=id?state.orders.find(o=>o.id===id):null;
  if(id&&!order){notify('Заказ не найден.',true);return;}
  ui.editing=id;ui.dirty=false;
  $('#order-dialog-content').innerHTML=renderOrderDialog(state,order,notice);
  updateStorageStatus();focusDialog(!id);
}
function showFormError(text){
  const target=$('#form-error');if(!target)return;
  target.textContent=text;target.hidden=false;target.scrollIntoView({block:'nearest'});
}
function setDirty(){
  ui.dirty=true;
  const note=$('#dirty-note');if(note)note.hidden=false;
  $$('.transition-btn').forEach(b=>b.disabled=true);
}
function changeStage(id,next,fromDrawer=false){
  if(fromDrawer&&ui.dirty){showFormError('Сохраните изменения формы перед изменением этапа.');return;}
  try{
    const nextState=transition(state,id,next);
    const persisted=setState(nextState);
    const msg=id+': '+STATUSES.find(s=>s.id===next).label+(persisted?'':' · в памяти');
    if(fromDrawer)openOrder(id,{notice:msg,keep:true});else{notify(msg);document.querySelector('[data-open="'+id+'"]')?.focus({preventScroll:true});}
  }catch(error){if(fromDrawer)showFormError(error.message);else notify(error.message,true);}
}
function openData(){
  ui.importCandidate=null;ui.importSequence++;
  $('#import-file').value='';$('#import-preview').textContent='';$('#export-status').textContent='';$('#import-confirm').hidden=true;
  updateStorageStatus();$('#data-dialog').showModal();$('#export-json').focus();
}
function cancelData(){ui.importSequence++;ui.importCandidate=null;$('#data-dialog').close();}
function resetAfterReplacement(){
  ui.filters=emptyFilters();syncFilters();chooseView('board');
  if($('#data-dialog').open)cancelData();
}
function renderImportStatus(message,bad=false){
  $('#import-preview').innerHTML='<p class="import-status'+(bad?' error':'')+'">'+esc(message)+'</p>';
}
async function handleImport(event){
  const file=event.target.files?.[0],seq=++ui.importSequence;
  ui.importCandidate=null;$('#import-preview').textContent='';$('#import-confirm').hidden=true;
  if(!file)return;
  if(file.size>MAX_IMPORT_BYTES){renderImportStatus('Файл должен быть не больше 2 МБ.',true);return;}
  try{
    const data=parseImport(await file.text());
    if(seq!==ui.importSequence)return;
    const a=analytics(data);
    ui.importCandidate=data;
    renderImportStatus('Файл проверен: '+a.total+' заказов, '+a.open+' открыто, '+a.blocked+' заблокировано. Срез '+formatDate(data.referenceDate,true)+'.');
    $('#import-confirm').hidden=false;
  }catch(err){if(seq===ui.importSequence)renderImportStatus(err.message,true);}
}
function clearDrop(){
  $$('.column').forEach(l=>l.classList.remove('drop-ok','drop-no'));
  $$('.order-card.dragging').forEach(c=>c.classList.remove('dragging'));
  ui.dragId=null;
}
function onClick(event){
  const t=event.target.closest('button');
  if(!t)return;
  if(t.matches('[data-load-saved]')){
    showConfirm({title:'Загрузить сохранённую копию?',body:'Текущая рабочая копия в этой вкладке будет заменена. При необходимости сначала экспортируйте её через «Данные и экспорт».',label:'Загрузить сохранённую',action:loadSavedCopy});return;
  }
  if(t.matches('[data-view]')){chooseView(t.dataset.view);return;}
  if(t.matches('[data-metric]')){applyMetric(t.dataset.metric);return;}
  if(t.matches('[data-open]')){openOrder(t.dataset.open);return;}
  if(t.matches('[data-related]')){
    const nextId=t.dataset.related;
    if(ui.dirty)showConfirm({title:'Открыть связанный заказ?',body:'Несохранённые поля текущего заказа будут потеряны.',label:'Открыть',action:()=>openOrder(nextId,{keep:true})});
    else openOrder(nextId,{keep:true});
    return;
  }
  if(t.matches('[data-transition]')){changeStage(ui.editing,t.dataset.transition,true);return;}
  if(t.matches('[data-close]')){
    if(t.dataset.close==='order-dialog')closeOrder();
    if(t.dataset.close==='data-dialog')cancelData();
    if(t.dataset.close==='confirm-dialog')closeConfirm();
    return;
  }
  switch(t.id){
    case 'new-order':openOrder();break;
    case 'reset-filters':resetFilters();$('#search').focus();break;
    case 'mobile-filters':{const collapsed=$('#toolbar').classList.toggle('filters-collapsed');t.setAttribute('aria-expanded',String(!collapsed));break;}
    case 'data-nav':case 'data-top':case 'data-footer':openData();break;
    case 'export-json':download('orbital-ops-'+state.referenceDate+'.json',exportJSON(state),'application/json;charset=utf-8');$('#export-status').textContent='JSON подготовлен к скачиванию.';break;
    case 'export-csv':download('orbital-ops-'+state.referenceDate+'.csv',exportCSV(state),'text/csv;charset=utf-8');$('#export-status').textContent='CSV подготовлен к скачиванию.';break;
    case 'import-confirm':
      if(ui.importCandidate)showConfirm({title:'Заменить текущие заказы?',body:'Текущая рабочая копия будет заменена данными из проверенного JSON. При необходимости сначала экспортируйте её.',label:'Заменить',action:()=>{const candidate=ui.importCandidate;if(!candidate)return;const persisted=setState(candidate);resetAfterReplacement();notify(persisted?'Рабочая копия восстановлена.':'Рабочая копия восстановлена в памяти.');}});
      break;
    case 'reset-demo':
      showConfirm({title:'Вернуть исходный пример?',body:'Все изменения этой рабочей копии будут удалены. Можно предварительно экспортировать JSON.',label:'Вернуть пример',action:()=>{const persisted=setState(demoState());resetAfterReplacement();notify(persisted?'Исходные демо-данные восстановлены.':'Исходные демо-данные загружены в память.');}});
      break;
    case 'delete-order':
      if(ui.editing){const id=ui.editing;if(state.orders.some(o=>o.dependencies.includes(id))){showFormError('Нельзя удалить заказ, от которого зависят другие работы.');break;}
        showConfirm({title:'Удалить '+id+'?',body:'Заказ будет удалён из рабочей копии. Это действие нельзя отменить без резервного JSON.',label:'Удалить заказ',action:()=>{try{const persisted=setState(deleteOrder(state,id));closeOrder({force:true});notify(id+' удалён'+(persisted?'.':' из копии в памяти.'));}catch(e){showFormError(e.message);}}});}
      break;
    case 'confirm-accept':{const action=ui.confirm;closeConfirm();if(action)action();break;}
  }
}
function handleFormSubmit(event){
  if(event.target.id!=='order-form')return;
  event.preventDefault();
  const data=new FormData(event.target);
  const patch={title:data.get('title'),client:data.get('client'),description:data.get('description'),department:data.get('department'),owner:data.get('owner'),due:data.get('due'),estimate:Number(data.get('estimate')),priority:data.get('priority'),dependencies:data.getAll('dependency')};
  try{
    if(ui.editing){const id=ui.editing;const persisted=setState(updateOrder(state,id,patch));openOrder(id,{notice:persisted?'Заказ сохранён.':'Заказ изменён в памяти.',keep:true});}
    else {const ns=addOrder(state,patch),id=ns.orders.at(-1).id;const persisted=setState(ns);ui.editing=id;closeOrder({force:true});notify(id+' создан в плане'+(persisted?'.':' в памяти.'));}
  }catch(e){showFormError(e.message);}
}
function allIcons(){$$('[data-icon]').forEach(el=>{el.innerHTML=icon(el.dataset.icon,18);});}
function initialize(){
  allIcons();$('#owner-filter').innerHTML+=OWNERS.map(o=>option(o.id,o.name)).join('');
  $('#stage-filter').innerHTML+=STATUSES.map(s=>option(s.id,s.label)).join('');
  syncFilters();updateStorageStatus();
  const initial=location.hash.slice(1);chooseView(Object.hasOwn(viewInfo,initial)?initial:'board',{hash:!!initial&&!Object.hasOwn(viewInfo,initial),replace:true});
  document.addEventListener('click',onClick);
  document.addEventListener('submit',handleFormSubmit);
  document.addEventListener('input',e=>{
    if(e.target.id==='dep-search'){
      const query=e.target.value.trim().toLocaleLowerCase('ru-RU'),labels=$$('.dep-option');
      labels.forEach(label=>{label.hidden=!label.textContent.toLocaleLowerCase('ru-RU').includes(query);});
      const empty=$('#dep-empty');if(empty)empty.hidden=labels.some(x=>!x.hidden);
      return;
    }
    if(e.target.closest('#order-form')){const error=$('#form-error');if(error)error.hidden=true;setDirty();}
  });
  document.addEventListener('change',e=>{
    if(e.target.id==='dep-search')return;
    if(e.target.matches('[name=dependency]')){
      const checked=$$('#order-form [name=dependency]:checked');
      if(checked.length>40){e.target.checked=false;showFormError('Допустимо не более 40 зависимостей.');}
      const count=$('#dep-count');if(count)count.textContent=$$('#order-form [name=dependency]:checked').length+' / 40 выбрано';
    }
    if(e.target.closest('#order-form'))setDirty();
  });
  $('#order-dialog').addEventListener('cancel',e=>{e.preventDefault();closeOrder();});
  $('#data-dialog').addEventListener('cancel',e=>{e.preventDefault();cancelData();});
  $('#confirm-dialog').addEventListener('cancel',e=>{e.preventDefault();closeConfirm();});
  $('#import-file').addEventListener('change',handleImport);
  for(const [key,selector] of Object.entries(filterFields)){
    const el=$(selector);
    el.addEventListener(key==='query'?'input':'change',()=>{ui.filters[key]=el.value;render();});
  }
  const syncRoute=()=>{const v=location.hash.slice(1),valid=Object.hasOwn(viewInfo,v),next=valid?v:'board';if(ui.view!==next||(!valid&&v))chooseView(next,{hash:!!v&&!valid,replace:true});};
  window.addEventListener('hashchange',syncRoute);window.addEventListener('popstate',syncRoute);
  window.addEventListener('storage',e=>{if(e.key!==KEY&&e.key!==null)return;try{if(e.storageArea===localStorage&&localStorage.getItem(KEY)!==storedSnapshot)markConflict();}catch{/* storage unavailable: save path reports it */}});
  document.addEventListener('keydown',e=>{if(e.key==='/'&&!e.ctrlKey&&!e.metaKey&&!e.altKey&&!document.querySelector('dialog[open]')&&!['INPUT','TEXTAREA','SELECT'].includes(document.activeElement.tagName)&&!$('#work-view').hidden){e.preventDefault();$('#search').focus();}});
  const content=$('#order-content');
  content.addEventListener('dragstart',e=>{const card=e.target.closest('.order-card');if(!card)return;ui.dragId=card.dataset.order;card.classList.add('dragging');e.dataTransfer.effectAllowed='move';e.dataTransfer.setData('text/plain',ui.dragId);});
  content.addEventListener('dragover',e=>{
    const col=e.target.closest('[data-lane]');if(!col||!ui.dragId)return;e.preventDefault();
    $$('.column').forEach(c=>{if(c!==col)c.classList.remove('drop-ok','drop-no');});
    const o=state.orders.find(o=>o.id===ui.dragId);if(!o){clearDrop();return;}const delta=STATUSES.findIndex(s=>s.id===col.dataset.lane)-STATUSES.findIndex(s=>s.id===o.status);
    const blocked=(delta>0&&blockers(state,o).length)||(o.status==='done'&&state.orders.some(x=>x.dependencies.includes(o.id)&&x.status!=='queued'));
    const okay=Math.abs(delta)===1&&!blocked;
    col.classList.toggle('drop-ok',okay);col.classList.toggle('drop-no',!okay);e.dataTransfer.dropEffect=okay?'move':'none';
  });
  content.addEventListener('dragleave',e=>{const col=e.target.closest('[data-lane]');if(col&&!col.contains(e.relatedTarget))col.classList.remove('drop-ok','drop-no');});
  content.addEventListener('drop',e=>{const col=e.target.closest('[data-lane]');if(!col||!ui.dragId)return;e.preventDefault();const id=ui.dragId;clearDrop();changeStage(id,col.dataset.lane);});
  document.addEventListener('dragend',clearDrop);
}
initialize();

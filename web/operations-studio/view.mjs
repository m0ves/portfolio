import {STATUSES, PRIORITIES, OWNERS, DEPARTMENTS, ownerById, statusById, blockers, overdue, dueSoon, formatDate, dependentsOf, transitionReason, analytics, compareOrderIds} from './domain.mjs';
import {icon} from './icons.mjs';
export const esc=x=>String(x??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'})[c]);
export const option=(value,label,selected=false)=>'<option value="'+esc(value)+'"'+(selected?' selected':'')+'>'+esc(label)+'</option>';
const avatar=(o,decorative=false)=>'<span class="avatar '+esc(o.color)+'" '+(decorative?'aria-hidden="true"':'role="img" aria-label="'+esc(o.name)+'"')+' title="'+esc(o.name)+'">'+esc(o.initials)+'</span>';
const shortName=o=>o.id==='nr'?'Не назначен':o.name.split(' ')[0];
const assignee=o=>'<span class="assignee">'+avatar(o)+'<span aria-hidden="true">'+esc(shortName(o))+'</span></span>';
const priority=o=>'<span class="priority '+esc(o.priority)+'">'+esc(PRIORITIES.find(p=>p.id===o.priority)?.label)+'</span>';
const status=o=>{const s=statusById(o.status);return '<span class="status-tag" style="--status:'+s.color+'"><span class="status-dot"></span>'+esc(s.label)+'</span>';};
const deadline=(state,o)=>{
  const done=o.status==='done',late=overdue(state,o),soon=dueSoon(state,o),fullDate=formatDate(o.due,true),labelDate=formatDate(o.due,o.due.slice(0,4)!==state.referenceDate.slice(0,4));
  return '<span class="card-date'+(late?' late':!done&&soon?' today':'')+'" title="'+esc(done?'Завершён; плановый срок '+fullDate:late?'Просрочено: '+fullDate:'Срок: '+fullDate)+'">'+icon(done?'check':late?'warning':'calendar',13)+esc(labelDate)+(late?'<span class="sr">, просрочено</span>':'')+'</span>';
};
export function renderMetrics(state,filters,view) {
  const a=analytics(state);
  return '<div class="metric metric--lead"><span class="metric-top">Открытые заказы<span class="metric-icon">'+icon('box')+'</span></span><span class="metric-mid"><strong class="metric-number">'+a.open+'</strong><small>из '+a.total+'</small></span><span class="metric-bottom"><span>'+a.progress+'% завершено</span><span class="mini-meter" role="progressbar" aria-label="Доля завершённых заказов" aria-valuenow="'+a.progress+'" aria-valuemin="0" aria-valuemax="100"><span style="width:'+a.progress+'%"></span></span></span></div>'+
   '<button class="metric clickable" data-metric="active" aria-pressed="'+(view!=='analytics'&&filters.status==='active')+'" type="button"><span class="metric-top">В работе<span class="metric-icon">'+icon('spark')+'</span></span><span class="metric-mid"><strong class="metric-number">'+a.counts.active+'</strong><small>из '+a.open+'</small></span><span class="metric-bottom"><span class="tiny-dot"></span>'+a.openHours+' ч в незавершённых заказах</span></button>'+
   '<button class="metric clickable alert" data-metric="late" aria-pressed="'+(view!=='analytics'&&filters.urgency==='late')+'" type="button"><span class="metric-top">Просрочено<span class="metric-icon">'+icon('clock')+'</span></span><span class="metric-mid"><strong class="metric-number">'+a.late+'</strong><small>из '+a.open+'</small></span><span class="metric-bottom"><span class="tiny-dot"></span>Ещё '+a.soon+' со сроком до 3 дней</span></button>'+
   '<button class="metric clickable warning" data-metric="blocked" aria-pressed="'+(view!=='analytics'&&filters.urgency==='blocked')+'" type="button"><span class="metric-top">Заблокировано<span class="metric-icon">'+icon('chain')+'</span></span><span class="metric-mid"><strong class="metric-number">'+a.blocked+'</strong><small>из '+a.open+'</small></span><span class="metric-bottom"><span class="tiny-dot"></span>Ожидают выполнения связей</span></button>';
}
function renderCard(state,o) {
  const waiting=blockers(state,o);
  const cardLabel = [o.id,o.title,statusById(o.status).label,'Срок '+formatDate(o.due,true),overdue(state,o)?'Просрочено':'',PRIORITIES.find(p=>p.id===o.priority).label+' приоритет',ownerById(o.owner).name,waiting.length?'Заблокирован, ждёт '+waiting.map(d=>d.id).join(', '):''].filter(Boolean).join('. ');
  const dependency=waiting.length
    ?'<span class="card-link blocked">'+icon('lock',13)+'<span>Ждёт '+esc(waiting[0].id)+(waiting.length>1?' +'+(waiting.length-1):'')+'</span></span>'
    :o.dependencies.length?'<span class="card-link">'+icon('chain',13)+'<span>Связи готовы · '+o.dependencies.length+'</span></span>':'<span class="card-link-placeholder" aria-hidden="true"></span>';
  return '<article draggable="true" class="order-card '+(o.status==='done'?'done-card':'')+'" data-order="'+esc(o.id)+'"><button type="button" class="open-card" data-open="'+esc(o.id)+'" aria-label="'+esc(cardLabel)+'"><span class="card-top"><span class="code">'+esc(o.id)+'</span>'+priority(o)+'</span><span class="card-title">'+esc(o.title)+'</span><span class="client">'+esc(o.client)+'</span>'+dependency+'<span class="card-bottom">'+deadline(state,o)+assignee(ownerById(o.owner))+'</span></button></article>';
}
export function renderBoard(state,orders,filters){
  const statuses=filters.status==='all'?STATUSES:STATUSES.filter(s=>s.id===filters.status);
  return '<div class="board'+(statuses.length===1?' single':'')+'" role="group" aria-label="Канбан заказов">'+statuses.map(s=>{
    const lane=orders.filter(o=>o.status===s.id),total=state.orders.filter(o=>o.status===s.id).length;
    return '<section class="column" data-lane="'+s.id+'" aria-label="'+s.label+'" style="--status:'+s.color+'"><header class="column-head"><span class="status-dot"></span><h3>'+s.label+'</h3><span class="column-count"><span aria-hidden="true">'+lane.length+(lane.length!==total?'/'+total:'')+'</span><span class="sr">'+lane.length+' из '+total+' заказов</span></span></header><div class="lanes">'+(lane.length?lane.map(o=>renderCard(state,o)).join(''):'<div class="empty-column">Нет заказов</div>')+'</div></section>';
  }).join('')+'</div>';
}
export function renderRegistry(state,orders){
  return '<p class="table-hint">'+icon('info',15)+' Прокрутите реестр по горизонтали для остальных столбцов.</p><div class="table-wrap" role="region" tabindex="0" aria-label="Реестр заказов, горизонтальная прокрутка"><table class="data-table"><thead><tr><th scope="col">Номер / заказ</th><th scope="col">Этап</th><th scope="col">Срок</th><th scope="col">Исполнитель</th><th scope="col">Приоритет</th><th scope="col">Оценка, ч</th><th scope="col">Связи</th></tr></thead><tbody>'+
    orders.map(o=>'<tr><td><span class="code">'+esc(o.id)+'</span><button type="button" class="table-open" data-open="'+esc(o.id)+'">'+esc(o.title)+'</button><span class="table-client">'+esc(o.client)+'</span></td><td>'+status(o)+'</td><td>'+deadline(state,o)+'</td><td>'+assignee(ownerById(o.owner))+'</td><td>'+priority(o)+'</td><td>'+o.estimate+'</td><td>'+ (blockers(state,o).length?'<span class="card-link blocked">'+icon('lock',13)+' '+blockers(state,o).length+' ждёт</span>':o.dependencies.length?'<span class="card-link">'+icon('chain',13)+' '+o.dependencies.length+' готовы</span>':'—')+'</td></tr>').join('')+
    (!orders.length?'<tr><td colspan="7" class="table-empty">По выбранным условиям заказов нет.</td></tr>':'')+'</tbody></table></div>';
}
function dependencyBox(state,id,selected){
  const candidates=state.orders.filter(o=>o.id!==id).sort((a,b)=>compareOrderIds(a.id,b.id));
  if(!candidates.length)return '<p class="small-muted">Нет заказов для привязки.</p>';
  const toolbar=candidates.length>12?'<label class="dependency-filter"><span>Найти зависимость</span><input id="dep-search" type="search" autocomplete="off" placeholder="Номер или название" aria-controls="dep-options"></label>':'';
  return toolbar+'<p class="dep-selection-count" id="dep-count" role="status">'+selected.length+' / 40 выбрано</p><div class="dep-options" id="dep-options">'+candidates.map(o=>'<label class="dep-option"><input name="dependency" type="checkbox" value="'+esc(o.id)+'"'+(selected.includes(o.id)?' checked':'')+'><span><span class="code">'+esc(o.id)+'</span> '+esc(o.title)+'<small>'+esc(statusById(o.status).label)+'</small></span></label>').join('')+'</div><p class="small-muted" id="dep-empty" hidden>По этому запросу ничего не найдено.</p>';
}
export function renderOrderDialog(state,order,notice=''){
  const isNew=!order;
  const o=order||{title:'',client:'',description:'',owner:'nr',department:DEPARTMENTS[0],priority:'normal',due:state.referenceDate,estimate:8,dependencies:[],status:'queued'};
  const stageIdx=STATUSES.findIndex(s=>s.id===o.status),prev=STATUSES[stageIdx-1],next=STATUSES[stageIdx+1];
  const prevReason=prev&&!isNew?transitionReason(state,o,prev.id):'',nextReason=next&&!isNew?transitionReason(state,o,next.id):'';
  const disableReason=nextReason||prevReason;
  const deps=order?dependentsOf(state,o.id):[];
  return '<header class="drawer-head"><div><div class="eyebrow">'+esc(isNew?'НОВЫЙ ЗАКАЗ':o.id+' / '+statusById(o.status).label.toUpperCase())+'</div><h2 id="dialog-title">'+esc(isNew?'Создать заказ':o.title)+'</h2><p>'+esc(isNew?'Новый заказ попадает в план.':o.client)+'</p></div><button type="button" class="icon-button" data-close="order-dialog" aria-label="Закрыть заказ">'+icon('cross')+'</button></header>'+
   '<div class="drawer-body"><p class="warning-panel" data-storage-message role="status" hidden></p>'+(notice?'<p class="import-status" role="status">'+esc(notice)+'</p>':'')+
    (isNew?'':'<section aria-label="Этап заказа"><h3 class="section-label">Этап выполнения</h3><div class="stepper">'+STATUSES.map((s,i)=>'<div class="stepper-step '+(i===stageIdx?'current':i<stageIdx?'past':'')+'"'+(i===stageIdx?' aria-current="step"':'')+'>'+esc(s.short)+'</div>').join('')+'</div><div class="transitions">'+
    (prev?'<button type="button" class="secondary transition-btn" data-transition="'+prev.id+'"'+(prevReason?' disabled data-rule-disabled="true"':'')+'>'+icon('back',15)+esc(prev.label)+'</button>':'')+
    (next?'<button type="button" class="primary transition-btn" data-transition="'+next.id+'"'+(nextReason?' disabled data-rule-disabled="true"':'')+'>'+esc(next.label)+icon('arrow',15)+'</button>':'')+
    '</div>'+(disableReason?'<p class="reason">'+icon('lock',15)+esc(disableReason)+'</p>':'')+'<p class="reason" id="dirty-note" hidden>'+icon('info',15)+'Сначала сохраните изменения формы.</p></section>')+
    '<form class="order-form" id="order-form"><label class="field"><span>Название заказа *</span><input name="title" value="'+esc(o.title)+'" maxlength="100" required placeholder="Например, партия панелей"></label><label class="field"><span>Клиент / проект *</span><input name="client" value="'+esc(o.client)+'" maxlength="70" required placeholder="Название компании"></label>'+
    '<div class="fields2"><label class="field"><span>Подразделение</span><select name="department">'+DEPARTMENTS.map(d=>option(d,d,d===o.department)).join('')+'</select></label><label class="field"><span>Исполнитель</span><select name="owner">'+OWNERS.map(p=>option(p.id,p.name,p.id===o.owner)).join('')+'</select></label></div>'+
    '<div class="fields2"><label class="field"><span>Срок выполнения *</span><input type="date" name="due" required value="'+esc(o.due)+'" min="1900-01-01" max="2099-12-31"></label><label class="field"><span>Оценка, часов *</span><input type="number" name="estimate" min="1" max="400" step="1" required value="'+o.estimate+'"></label></div>'+
    '<label class="field"><span>Приоритет</span><select name="priority">'+PRIORITIES.map(p=>option(p.id,p.label,p.id===o.priority)).join('')+'</select></label>'+
    '<label class="field"><span>Задача</span><textarea name="description" rows="3" maxlength="1500" placeholder="Краткое описание результата">'+esc(o.description)+'</textarea></label>'+
    '<fieldset class="field dep-group"><legend>Работы, которые нужно завершить раньше</legend>'+dependencyBox(state,o.id,o.dependencies)+'<small>Выбранные заказы должны быть в «Готово» до начала работы.</small></fieldset>'+
    (deps.length?'<div class="dep-note"><strong>Зависят от этого заказа:</strong><br>'+deps.map(d=>'<button type="button" data-related="'+esc(d.id)+'">'+esc(d.id)+'</button>').join('')+'</div>':'')+
    '<p class="form-error" id="form-error" role="alert" hidden></p><div class="form-actions">'+
    (isNew?'':'<button type="button" class="icon-button destructive delete-order" aria-label="Удалить заказ" title="Удалить заказ" id="delete-order">'+icon('trash')+'</button>')+
    '<button type="button" class="secondary" data-close="order-dialog">Отмена</button><button type="submit" class="primary">'+icon(isNew?'plus':'check',16)+(isNew?'Создать':'Сохранить')+'</button></div></form></div>';
}
function donutGradient(a){
  if(!a.total)return '#edf1ec';
  let offset=0;
  let sections=[];
  for(const s of STATUSES){
    const end=offset+a.counts[s.id]/a.total*100;
    if(end>offset)sections.push(s.color+' '+offset+'% '+end+'%');
    offset=end;
  }
  return 'conic-gradient('+sections.join(',')+')';
}
export function renderAnalytics(state) {
  const a=analytics(state),loadMax=Math.max(1,...Object.values(a.hours).map(h=>h.queued+h.active+h.review));
  const dueLabels=[['late','Просрочено','#bb574c'],['today','Сегодня','#b68a40'],['soon','1–3 дня','#639571'],['later','Позже','#819287']];
  const dueMax=Math.max(1,...Object.values(a.dueBuckets));
  const dueBar=dueLabels.map(([key,label,color])=>'<div class="due-row"><span>'+label+'</span><span class="track"><i style="width:'+100*a.dueBuckets[key]/dueMax+'%;background:'+color+'"></i></span><strong>'+a.dueBuckets[key]+'</strong></div>').join('');
  return '<div class="analysis-grid"><section class="analysis-card"><h2>Состояние портфеля</h2><p class="caption">Распределение всех '+a.total+' заказов по этапам.</p><div class="status-summary"><div class="donut" style="background:'+donutGradient(a)+'" role="img" aria-label="Завершено '+a.progress+' процентов"><div class="donut-inner"><strong>'+a.progress+'%</strong><small>готово</small></div></div><div class="legend">'+STATUSES.map(s=>'<div class="legend-row" style="--status:'+s.color+'"><span class="status-dot"></span><span>'+s.label+'</span><strong>'+a.counts[s.id]+'</strong></div>').join('')+'</div></div></section>'+
    '<section class="analysis-card"><h2>Горизонт сроков</h2><p class="caption">Открытые заказы по отношению к дате среза.</p>'+dueBar+'</section>'+
    '<section class="analysis-card wide"><h2>Трудоёмкость по исполнителям</h2><p class="caption">Сумма оценок незавершённых заказов, часы. Это не учёт фактически затраченного времени.</p>'+
    OWNERS.map(o=>{const h=a.hours[o.id],total=h.queued+h.active+h.review;return '<div class="load-row"><div class="load-name">'+avatar(o,true)+'<span>'+esc(o.name)+'</span></div><div class="load-track" role="img" aria-label="'+esc(o.name)+': '+total+' ч, в плане '+h.queued+', в работе '+h.active+', приёмка '+h.review+'">'+STATUSES.slice(0,3).map(s=>'<i style="width:'+100*h[s.id]/loadMax+'%;background:'+s.color+'"></i>').join('')+'</div><strong class="load-value">'+total+' ч</strong></div>';}).join('')+
    '<div class="load-legend">'+STATUSES.slice(0,3).map(s=>'<span class="status-tag" style="--status:'+s.color+'"><span class="status-dot"></span>'+s.label+'</span>').join('')+'</div></section>'+
    '<section class="analysis-card wide"><h2>Подразделения</h2><p class="caption">Количество открытых и завершённых заказов.</p><div class="dept-grid">'+DEPARTMENTS.map(d=>{const m=a.departments[d];return '<div class="dept-card"><h3>'+esc(d)+'</h3><strong>'+m.open+'</strong><small>готово '+m.done+' из '+m.total+'</small><div class="track"><i style="width:'+(m.total?100*m.done/m.total:0)+'%;background:#44875c"></i></div></div>';}).join('')+'</div></section>'+
    '<section class="analysis-card wide"><h2>История изменений</h2><p class="caption">До 30 последних событий в рабочей копии. Время в UTC.</p><div class="events">'+(state.events.length?state.events.slice(0,10).map(e=>'<div class="event"><span class="code">'+esc(e.id)+'</span><strong>'+esc(e.text)+'</strong><span class="event-time">'+esc(e.time.slice(0,16).replace('T',' '))+'</span></div>').join(''):'<p class="caption">История пуста.</p>')+'</div></section></div>';
}

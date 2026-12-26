/* Business rules: one canonical, independently testable order graph. */
export const STATUSES = [
  { id: 'queued', label: 'В плане', short: 'План', color: '#68778a' },
  { id: 'active', label: 'В работе', short: 'Работа', color: '#315fbd' },
  { id: 'review', label: 'Приёмка', short: 'Приёмка', color: '#a16207' },
  { id: 'done', label: 'Готово', short: 'Готово', color: '#19784d' }
];
export const PRIORITIES = [{id:'high', label:'Высокий'}, {id:'normal',label:'Обычный'}, {id:'low',label:'Низкий'}];
export const OWNERS = [
  {id:'av',name:'Алексей Воронов',initials:'АВ', color:'sand',role:'Проектирование'},
  {id:'mk',name:'Мария Ким',initials:'МК',color:'pink',role:'Производство'},
  {id:'ds',name:'Дмитрий Серов',initials:'ДС',color:'blue',role:'Монтаж'},
  {id:'ep',name:'Елена Петрова',initials:'ЕП',color:'mint',role:'Приёмка'},
  {id:'nr',name:'Не назначен',initials:'—',color:'gray',role:'Резерв'}
];
export const DEPARTMENTS = ['Проектирование','Производство','Монтаж','Логистика','Контроль качества'];
export const SNAPSHOT = '2026-12-21';
export const MAX_IMPORT_BYTES=2*1024*1024;
const canonicalId=/^OP-(?:\d{4}|[1-9]\d{4,7})$/;
export const compareOrderIds=(a,b)=>Number(a.slice(3))-Number(b.slice(3))||a.localeCompare(b);
export const ownerById = id => OWNERS.find(x=>x.id===id);
export const statusById = id => STATUSES.find(x=>x.id===id);
const err = text => { throw new Error(text); };
const clone = x => JSON.parse(JSON.stringify(x));
export function isDate(d) {
  return typeof d === 'string' && d >= '1900-01-01' && d <= '2099-12-31' && /^\d{4}-\d{2}-\d{2}$/.test(d) && Number.isFinite(Date.parse(d)) && new Date(d+'T00:00:00Z').toISOString().slice(0,10) === d;
}
export function daysBetween(a,b){return Math.round((Date.parse(b)-Date.parse(a))/86400000);}
export function formatDate(s,withYear=false) { return new Intl.DateTimeFormat('ru-RU',{day:'numeric',month:'short',...(withYear?{year:'numeric'}:{}),timeZone:'UTC'}).format(new Date(s+'T00:00:00Z')).replace(/\s*г\.$/,''); }
function bounded(s,name,max,empty=false){
  if(typeof s!=='string' || (!empty && !s.trim()) || s.length>max || /[\u0000-\u0008\u000b\u000c\u000e-\u001f]/.test(s)) err('Некорректное поле: '+name);
  // JSON can carry escaped lone surrogates which cannot represent Unicode
  // scalar values. Reject them so rendering and UTF-8 round trips agree.
  if([...s].some(c=>c.length===1&&c.charCodeAt(0)>=0xD800&&c.charCodeAt(0)<=0xDFFF))err('Некорректное поле: '+name);
  return s.trim();
}
function integer(x,min,max,name){ if(!Number.isInteger(x)||x<min||x>max)err('Некорректное поле: '+name);return x; }
export function normalize(raw) {
  if(!raw||typeof raw!=='object'||Array.isArray(raw)||raw.version!==1)err('Нужен файл ORBITAL OPS формата v1.');
  if(!isDate(raw.referenceDate))err('Некорректная дата рабочего среза.');
  if(!Array.isArray(raw.orders)||raw.orders.length>200)err('Допустимо не более 200 заказов.');
  const orders = raw.orders.map((o,i)=>{
    if(!o||typeof o!=='object'||Array.isArray(o))err('Некорректный заказ '+(i+1));
    if(typeof o.id!=='string'||!canonicalId.test(o.id))err('Некорректный номер заказа '+(i+1));
    if(!statusById(o.status))err('Некорректный этап: '+o.id);
    if(!PRIORITIES.some(p=>p.id===o.priority))err('Некорректный приоритет: '+o.id);
    if(!ownerById(o.owner))err('Неизвестный исполнитель: '+o.id);
    if(!DEPARTMENTS.includes(o.department))err('Неизвестное подразделение: '+o.id);
    if(!isDate(o.due))err('Некорректный срок: '+o.id);
    if(!Array.isArray(o.dependencies)||o.dependencies.length>40||o.dependencies.some(d=>typeof d!=='string'||!canonicalId.test(d))||new Set(o.dependencies).size!==o.dependencies.length)err('Некорректные зависимости: '+o.id);
    return {
      id:o.id,title:bounded(o.title,'название',100),client:bounded(o.client,'клиент',70),
      description:bounded(o.description,'описание',1500,true),department:o.department,owner:o.owner,
      due:o.due,estimate:integer(o.estimate,1,400,'трудоёмкость'),priority:o.priority,status:o.status,
      dependencies:[...o.dependencies]
    };
  });
  const map=new Map(orders.map(o=>[o.id,o]));
  if(map.size!==orders.length)err('Номера заказов должны быть уникальными.');
  for(const o of orders)for(const d of o.dependencies)if(!map.has(d)||d===o.id)err('Некорректная ссылка '+o.id+' → '+d);
  const visiting=new Set(),visited=new Set();
  function visit(o){
    if(visiting.has(o.id))err('Циклическая зависимость у '+o.id);
    if(visited.has(o.id))return;
    visiting.add(o.id);for(const d of o.dependencies)visit(map.get(d));visiting.delete(o.id);visited.add(o.id);
  }
  for(const o of orders)visit(o);
  for(const o of orders)if(o.status!=='queued'&&o.dependencies.some(d=>map.get(d).status!=='done'))err(o.id+': работу нельзя начинать до выполнения зависимостей.');
  let events=[];
  if(raw.events!==undefined&&!Array.isArray(raw.events))err('Некорректная история.');
  if(Array.isArray(raw.events)){
    if(raw.events.length>30)err('История содержит больше 30 событий.');
    events=raw.events.map(e=>{
      if(!e||typeof e!=='object')err('Некорректная история.');
      if(typeof e.id!=='string'||!canonicalId.test(e.id))err('Некорректный номер в истории.');
      if(typeof e.time!=='string'||!/^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d{3})?Z$/.test(e.time)||!Number.isFinite(Date.parse(e.time)))err('Некорректное время в истории.');
      if(new Date(e.time).toISOString()!==e.time.replace(/Z$/,e.time.includes('.')?'Z':'.000Z'))err('Некорректное время в истории.');
      return {id:e.id,text:bounded(e.text,'действие',200),time:e.time};
    });
  }
  // Legacy v1 snapshots did not store their high-water mark; infer it from
  // both live orders and retained history without reusing a deleted ID.
  const observedMax=Math.max(1000,...orders.map(o=>Number(o.id.slice(3))),...events.map(e=>Number(e.id.slice(3))));
  const lastOrderNumber=raw.lastOrderNumber===undefined?observedMax:Math.max(observedMax,integer(raw.lastOrderNumber,1000,99999999,'последний номер заказа'));
  return {version:1,referenceDate:raw.referenceDate,orders,events,lastOrderNumber};
}
export function dependenciesOf(state,order){return order.dependencies.map(id=>state.orders.find(o=>o.id===id));}
export function blockers(state,order){return dependenciesOf(state,order).filter(o=>o.status!=='done');}
export function overdue(state,o){return o.status!=='done'&&o.due<state.referenceDate;}
export function dueSoon(state,o){return o.status!=='done'&&daysBetween(state.referenceDate,o.due)>=0&&daysBetween(state.referenceDate,o.due)<=3;}
export function dependentsOf(state,id){return state.orders.filter(o=>o.dependencies.includes(id));}
export function transitionReason(state,order,nextStatus){
  const pos=STATUSES.findIndex(s=>s.id===order.status),next=STATUSES.findIndex(s=>s.id===nextStatus);
  if(next<0||pos<0)return 'Неизвестный этап.';
  if(pos===next)return 'Заказ уже на этом этапе.';
  if(Math.abs(pos-next)!==1)return 'Переносите заказ на соседний этап.';
  if(next>0&&blockers(state,order).length)return 'Сначала завершите: '+blockers(state,order).map(o=>o.id+' «'+o.title+'»').join(', ')+'.';
  if(order.status==='done'&&dependentsOf(state,order.id).some(o=>o.status!=='queued'))return 'Зависимый заказ уже запущен. Сначала верните его в план.';
  return '';
}
function log(state,id,text) {
  return {...state,events:[{id,text,time:new Date().toISOString()},...state.events].slice(0,30)};
}
export function transition(state,id,nextStatus){
  const order=state.orders.find(o=>o.id===id);if(!order)err('Заказ не найден.');
  const reason=transitionReason(state,order,nextStatus);if(reason)err(reason);
  const result={...state,orders:state.orders.map(o=>o.id===id?{...o,status:nextStatus}:o)};
  return log(normalize(result),id,statusById(order.status).label+' → '+statusById(nextStatus).label);
}
export function updateOrder(state,id,patch) {
  const order=state.orders.find(o=>o.id===id);if(!order)err('Заказ не найден.');
  const result={...state,orders:state.orders.map(o=>o.id===id?{...o,...patch,id,status:o.status}:o)};
  return log(normalize(result),id,'Параметры заказа обновлены');
}
export function addOrder(state,patch) {
  if(state.orders.length>=200)err('Достигнут лимит в 200 заказов.');
  const n=normalize(state).lastOrderNumber+1;
  if(n>99999999)err('Исчерпан диапазон номеров заказов.');
  const id='OP-'+String(n).padStart(4,'0'),o={...patch,id,status:'queued'};
  return log(normalize({...state,orders:[...state.orders,o],lastOrderNumber:n}),id,'Создан новый заказ');
}
export function deleteOrder(state,id){
  if(!state.orders.some(o=>o.id===id))err('Заказ не найден.');
  if(dependentsOf(state,id).length)err('Удаление невозможно: у заказа есть зависимые работы.');
  return log(normalize({...state,orders:state.orders.filter(o=>o.id!==id)}),id,'Заказ удалён');
}
export const emptyFilters=()=>({query:'',owner:'all',priority:'all',urgency:'all',sort:'priority',status:'all'});
export function visibleOrders(state,filters){
  const query=filters.query.trim().toLocaleLowerCase('ru-RU');
  const rank={high:0,normal:1,low:2};
  return state.orders.filter(o=>(!query||[o.id,o.title,o.client,o.description].some(s=>s.toLocaleLowerCase('ru-RU').includes(query)))&&
    (filters.owner==='all'||o.owner===filters.owner)&&(filters.priority==='all'||o.priority===filters.priority)&&
    (filters.status==='all'||o.status===filters.status)&&
    (filters.urgency==='all'||(filters.urgency==='late'&&overdue(state,o))||(filters.urgency==='soon'&&dueSoon(state,o))||(filters.urgency==='blocked'&&blockers(state,o).length)))
    .sort((a,b)=>filters.sort==='due'?a.due.localeCompare(b.due)||rank[a.priority]-rank[b.priority]||compareOrderIds(a.id,b.id):filters.sort==='id'?compareOrderIds(a.id,b.id):rank[a.priority]-rank[b.priority]||a.due.localeCompare(b.due)||compareOrderIds(a.id,b.id));
}
export function analytics(state) {
  const counts=Object.fromEntries(STATUSES.map(s=>[s.id,0]));
  const hours=Object.fromEntries(OWNERS.map(o=>[o.id,{queued:0,active:0,review:0}]));
  const departments=Object.fromEntries(DEPARTMENTS.map(d=>[d,{total:0,open:0,done:0}]));
  let late=0,soon=0,blocked=0,openHours=0,completeHours=0;
  let dueBuckets={late:0,today:0,soon:0,later:0};
  for(const o of state.orders){
    counts[o.status]++;departments[o.department].total++;
    if(o.status==='done'){completeHours+=o.estimate;departments[o.department].done++;continue;}
    departments[o.department].open++;hours[o.owner][o.status]+=o.estimate;openHours+=o.estimate;
    if(overdue(state,o)){late++;dueBuckets.late++;}
    else if(o.due===state.referenceDate){soon++;dueBuckets.today++;}
    else if(dueSoon(state,o)){soon++;dueBuckets.soon++;}
    else dueBuckets.later++;
    if(blockers(state,o).length)blocked++;
  }
  const total=state.orders.length,completed=counts.done;
  return {total,completed,open:total-completed,counts,hours,departments,late,soon,blocked,openHours,completeHours,dueBuckets,progress:total?Math.round(completed*100/total):0};
}
export function safeCSV(value) {
  let str=String(value??'');
  if(/^\s*[=+\-@]/.test(str)||/^[\t\r\n]/.test(str))str="'"+str;
  return '"'+str.replace(/"/g,'""')+'"';
}
export function exportCSV(state, orders=state.orders){
  const head=['Номер','Заказ','Клиент','Подразделение','Исполнитель','Этап','Приоритет','Срок','Оценка, ч','Зависимости','Описание'];
  return '\uFEFF'+[head,...orders.map(o=>[o.id,o.title,o.client,o.department,ownerById(o.owner).name,statusById(o.status).label,PRIORITIES.find(p=>p.id===o.priority).label,o.due,o.estimate,o.dependencies.join('; '),o.description])].map(xs=>xs.map(safeCSV).join(';')).join('\r\n')+'\r\n';
}
export function parseImport(text){
  if(typeof text!=='string'||new TextEncoder().encode(text).length>MAX_IMPORT_BYTES)err('Файл должен быть не больше 2 МБ.');
  let raw;try{raw=JSON.parse(text.replace(/^\uFEFF/,''));}catch{err('Файл не является корректным JSON.');}
  return normalize(raw);
}
export function exportJSON(state){return JSON.stringify(normalize(state),null,2)+'\n';}
export const copyState=clone;

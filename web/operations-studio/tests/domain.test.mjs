import test from 'node:test';
import assert from 'node:assert/strict';
import {demoState} from '../fixture.mjs';
import {normalize,isDate,daysBetween,analytics,blockers,dependentsOf,overdue,dueSoon,transitionReason,transition,updateOrder,addOrder,deleteOrder,emptyFilters,visibleOrders,safeCSV,exportJSON,exportCSV,parseImport,copyState,STATUSES,SNAPSHOT,MAX_IMPORT_BYTES,formatDate} from '../domain.mjs';
import {renderBoard,renderRegistry,renderOrderDialog,renderAnalytics} from '../view.mjs';
const order=(s,id)=>s.orders.find(o=>o.id===id);
const get=()=>demoState();
const mutate=(fn)=>{const s=get();fn(s);return s;};
const queuedPatch={title:'Новый комплект',client:'Фиктивный заказчик',department:'Производство',owner:'mk',due:'2026-12-29',estimate:6,priority:'normal',description:'Новый заказ',dependencies:[]};
test('demo fixture has exact canonical counts and reference date',()=>{const s=get(),a=analytics(s);assert.equal(s.referenceDate,SNAPSHOT);assert.deepEqual(a.counts,{queued:4,active:4,review:3,done:4});assert.equal(a.total,15);assert.equal(a.open,11);assert.equal(a.progress,27);assert.equal(a.late,2);assert.equal(a.soon,6);assert.equal(a.blocked,3);assert.equal(a.openHours,124);assert.equal(a.completeHours,37);});
test('chart buckets and hours derive from dataset, no additive discrepancy',()=>{const a=analytics(get());assert.equal(Object.values(a.dueBuckets).reduce((x,y)=>x+y),a.open);assert.equal(Object.values(a.hours).flatMap(Object.values).reduce((x,y)=>x+y),a.openHours);assert.equal(Object.values(a.departments).reduce((x,y)=>x+y.total,0),a.total);});
test('date validation rejects impossible dates and noncanonical strings',()=>{for(const x of ['2026-02-29','2026-13-01','2026-1-01','2026-00-12','1800-01-01','2100-01-01',null,'1999-02-30'])assert.equal(isDate(x),false,x);for(const x of ['2024-02-29','2026-01-01','2099-12-31'])assert.equal(isDate(x),true);assert.equal(daysBetween('2026-12-21','2026-12-26'),5);});
test('late and soon boundaries include due today and exclude completed',()=>{const s=get();assert(overdue(s,order(s,'OP-1035')));assert(!overdue(s,order(s,'OP-1029')));assert(dueSoon(s,order(s,'OP-1033')));assert(dueSoon(s,order(s,'OP-1041')));assert(!dueSoon(s,order(s,'OP-1047')));});
test('blocked order lists real prerequisite; reverse edge works',()=>{const s=get();assert.deepEqual(blockers(s,order(s,'OP-1042')).map(x=>x.id),['OP-1033']);assert.deepEqual(dependentsOf(s,'OP-1033').map(x=>x.id),['OP-1042']);});
test('invalid move to work rejected; state not mutated',()=>{const s=get(),before=JSON.stringify(s);assert.throws(()=>transition(s,'OP-1042','active'),/завершите/);assert.equal(JSON.stringify(s),before);});
test('complete prerequisite, unblock dependent, then start',()=>{const s=get(),a=transition(s,'OP-1033','done'),b=transition(a,'OP-1042','active');assert.equal(blockers(a,order(a,'OP-1042')).length,0);assert.equal(order(b,'OP-1042').status,'active');assert.equal(order(s,'OP-1033').status,'review');assert.equal(analytics(b).blocked,2);assert.match(b.events[0].text,/В плане → В работе/);});
test('completed prerequisite cannot reopen once dependent started',()=>{const s=transition(transition(get(),'OP-1033','done'),'OP-1042','active');assert.throws(()=>transition(s,'OP-1033','review'),/зависимый/i);});
test('return dependent to plan, reopen prerequisite, block again',()=>{const s=transition(transition(get(),'OP-1033','done'),'OP-1042','active');const a=transition(transition(s,'OP-1042','queued'),'OP-1033','review');assert.equal(blockers(a,order(a,'OP-1042')).length,1);});
test('skip, same, unknown stage and missing order rejected',()=>{const s=get();assert.throws(()=>transition(s,'OP-1045','review'),/соседний/);assert.throws(()=>transition(s,'OP-1045','queued'),/уже/);assert.throws(()=>transition(s,'OP-1045','fake'),/Неизвестный/);assert.throws(()=>transition(s,'OP-9999','done'),/не найден/);});
test('status changes not possible through field patch; ID protected',()=>{const s=updateOrder(get(),'OP-1045',{id:'OP-9999',status:'done',title:'Переименован'});assert.equal(order(s,'OP-1045').title,'Переименован');assert.equal(order(s,'OP-1045').status,'queued');assert(!order(s,'OP-9999'));});
test('add validates and generates unique queued ID',()=>{const s=addOrder(get(),{...queuedPatch,id:'OP-1042',status:'done'}),o=s.orders.at(-1);assert.equal(o.id,'OP-1048');assert.equal(o.status,'queued');assert.equal(o.estimate,6);assert.equal(s.events[0].id,o.id);});
test('add rejects unknown owner, invalid dates and empty fields',()=>{for(const patch of [{owner:'invalid'},{due:'2026-02-29'},{title:' '},{estimate:401},{priority:'urgent'}])assert.throws(()=>addOrder(get(),{...queuedPatch,...patch}));});
test('deleting prerequisite rejected, leaf deletion succeeds',()=>{assert.throws(()=>deleteOrder(get(),'OP-1033'),/зависимые/);const s=deleteOrder(get(),'OP-1045');assert.equal(s.orders.length,14);assert(!order(s,'OP-1045'));});
test('duplicate IDs rejected',()=>assert.throws(()=>normalize(mutate(s=>s.orders.push(copyState(s.orders[0])))),/уникальными/));
test('missing dependency, self dependency and duplicate links rejected',()=>{assert.throws(()=>normalize(mutate(s=>order(s,'OP-1045').dependencies=['OP-9999'])),/ссылка/);assert.throws(()=>normalize(mutate(s=>order(s,'OP-1045').dependencies=['OP-1045'])),/ссылка/);assert.throws(()=>normalize(mutate(s=>order(s,'OP-1045').dependencies=['OP-1042','OP-1042'])),/зависимости/);});
test('indirect cyclic dependency detected before accepting patch',()=>{const s=updateOrder(get(),'OP-1042',{dependencies:['OP-1045']});assert.throws(()=>updateOrder(s,'OP-1045',{dependencies:['OP-1042']}),/Циклическая/);});
test('active order with unfinished dependency rejected',()=>assert.throws(()=>updateOrder(get(),'OP-1035',{dependencies:['OP-1042']}),/до выполнения/));
test('import graph invariant independent of UI',()=>assert.throws(()=>normalize(mutate(s=>order(s,'OP-1042').status='done')),/до выполнения/));
test('empty dataset analytics safe (no divide by zero)',()=>{const s=normalize({version:1,referenceDate:SNAPSHOT,orders:[]});const a=analytics(s);assert.equal(a.total,0);assert.equal(a.progress,0);assert.equal(a.openHours,0);assert.match(renderAnalytics(s),/История пуста/);});
test('invalid version, date, array, order limit, history rejected',()=>{for(const raw of [null,{version:2},mutate(s=>s.referenceDate='2026-02-29'),mutate(s=>s.orders={}),mutate(s=>s.orders=Array.from({length:201},()=>s.orders[0])),mutate(s=>s.events={}),mutate(s=>s.events=[{id:'OP-1042',text:'Hi',time:'fake time'}])])assert.throws(()=>normalize(raw));});
test('import invalid JSON and oversized input rejected',()=>{assert.throws(()=>parseImport('{xxx'),/JSON/);assert.throws(()=>parseImport('я'.repeat(MAX_IMPORT_BYTES/2+1)),/2 МБ/);});
test('JSON export/import round trip equal and strips unknown properties',()=>{const s=get(),text=exportJSON(s);assert.deepEqual(parseImport(text),s);const result=normalize({...s,privateTokens:'discard',orders:s.orders.map(o=>({...o,deceptive:'discard'}))});assert.deepEqual(result,s);});
test('safe CSV defuses spreadsheet formulas and preserves escapes',()=>{assert.equal(safeCSV('=SUM(1,2)'),'"\'=SUM(1,2)"');assert.equal(safeCSV('  @X'),'"\'  @X"');assert.equal(safeCSV('A"B'),'"A""B"');assert.equal(safeCSV('\tcommand'),'"\'\tcommand"');const csv=exportCSV(get());assert(csv.startsWith('\ufeff'));assert(csv.includes('"Оценка, ч"'));assert(csv.includes('"OP-1042"'));assert.equal(csv.trim().split('\r\n').length,16);});
test('filter search is case insensitive, includes descriptions and precise ID',()=>{const s=get(),f=emptyFilters();assert.deepEqual(visibleOrders(s,{...f,query:'op-1042'}).map(x=>x.id),['OP-1042']);assert(visibleOrders(s,{...f,query:'УПАКОВОЧНЫЙ'}).some(o=>o.id==='OP-1047'));});
test('filters compose owner and high priority, urgency and status',()=>{const s=get(),f=emptyFilters();assert.equal(visibleOrders(s,{...f,owner:'mk',priority:'high'}).length,2);assert.equal(visibleOrders(s,{...f,urgency:'blocked'}).length,3);assert.equal(visibleOrders(s,{...f,urgency:'late',status:'review'}).length,1);assert.equal(visibleOrders(s,{...f,query:'nonexistent'}).length,0);});
test('due and priority sorting reliable',()=>{const s=get(),f=emptyFilters();const a=visibleOrders(s,{...f,sort:'due'});assert(a.every((o,i)=>!i||a[i-1].due<=o.due));const p=visibleOrders(s,f),rank={high:0,normal:1,low:2};assert(p.every((o,i)=>!i||rank[p[i-1].priority]<=rank[o.priority]));});
test('rendered HTML escapes stored script-like text and imported names',()=>{const s=updateOrder(get(),'OP-1045',{title:'<img src=x onerror=alert(1)>',client:'<script>evil()</script>',description:'</textarea><img src=x>'});for(const html of [renderBoard(s,s.orders,emptyFilters()),renderRegistry(s,s.orders),renderOrderDialog(s,order(s,'OP-1045'))]){assert(!html.includes('<img src=x'));assert(!html.includes('<script>evil'));assert(html.includes('&lt;img'));}});
test('history bounded to 30 while preserving canonical import',()=>{let s=get();for(let i=0;i<35;i++)s=updateOrder(s,'OP-1045',{estimate:i+1});assert.equal(s.events.length,30);assert.deepEqual(parseImport(exportJSON(s)),s);});
test('status transition reasons describe rules; clean leaf can advance',()=>{const s=get();assert.equal(transitionReason(s,order(s,'OP-1045'),'active'),'');assert.match(transitionReason(s,order(s,'OP-1042'),'active'),/OP-1033/);});
test('business graph remains consistent across many legal adjacent moves',()=>{let s=get();for(let i=0;i<160;i++){const o=s.orders[i%s.orders.length],idx=STATUSES.findIndex(x=>x.id===o.status),next=STATUSES[idx+(i%2?1:-1)];if(next&&!transitionReason(s,o,next.id))s=transition(s,o.id,next.id);normalize(s);}assert.equal(s.orders.length,15);});

// Regression cases from independent audit (not generated fixtures).
test('valid maximum-length multilingual snapshot can be exported and restored',()=>{
 const seed=get().orders[0];
 const raw={version:1,referenceDate:SNAPSHOT,orders:Array.from({length:200},(_,i)=>({...seed,id:'OP-'+(10000+i),title:'漢'.repeat(100),client:'漢'.repeat(70),description:'漢'.repeat(1500),status:'queued',dependencies:[]})),events:[]};
 const state=normalize(raw),text=exportJSON(state);
 assert(Buffer.byteLength(text)>1024*1024);assert(Buffer.byteLength(text)<MAX_IMPORT_BYTES);
 assert.deepEqual(parseImport(text),state);
});
test('high-water mark survives deletion, history eviction, and v1 export/import',()=>{
 let s=addOrder(get(),queuedPatch),allocated=s.orders.at(-1).id;
 s=deleteOrder(s,allocated);
 for(let i=0;i<35;i++)s=updateOrder(s,'OP-1045',{estimate:i+1});
 assert(!s.events.some(e=>e.id===allocated));
 s=parseImport(exportJSON(s));s=addOrder(s,queuedPatch);
 assert.equal(allocated,'OP-1048');assert.equal(s.orders.at(-1).id,'OP-1049');
 assert.equal(s.lastOrderNumber,1049);
});
test('legacy v1 high-water mark derived from retained historical ID even without live order',()=>{
 let s=deleteOrder(addOrder(get(),queuedPatch),'OP-1048');delete s.lastOrderNumber;
 assert.equal(normalize(s).lastOrderNumber,1048);
 assert.equal(addOrder(normalize(s),queuedPatch).orders.at(-1).id,'OP-1049');
});
test('ID ordering is numeric across digit widths and malformed duplicate-padding rejected',()=>{
 const seed=get().orders[0],raw={version:1,referenceDate:SNAPSHOT,orders:['OP-9999','OP-10000','OP-0001'].map(id=>({...seed,id,status:'queued',dependencies:[]}))};
 assert.deepEqual(visibleOrders(normalize(raw),{...emptyFilters(),sort:'id'}).map(o=>o.id),['OP-0001','OP-9999','OP-10000']);
 assert.throws(()=>normalize({...raw,orders:[...raw.orders,{...raw.orders[0],id:'OP-09999'}]}),/номер заказа/);
});
test('deadlines from a different reference year include year in card and all accessible deadline labels',()=>{
 const s=updateOrder(get(),'OP-1045',{due:'2027-12-21'});
 assert.match(formatDate('2027-12-21',true),/2027/);
 const html=renderBoard(s,[order(s,'OP-1045')],emptyFilters());
 assert.match(html,/21 дек\. 2027/);
 assert.match(html,/Срок 21 дек\. 2027/);
});
test('malformed escaped surrogate rejected; valid astral Unicode survives UTF-8 export',()=>{
 assert.throws(()=>addOrder(get(),{...queuedPatch,title:'\ud800'}),/Некорректное поле/);
 const s=addOrder(get(),{...queuedPatch,title:'Комплект 🌿'});
 assert.deepEqual(parseImport(exportJSON(s)),s);
});
test('seeded maximum-size DAG and dense prerequisite lists remain consistent under legal moves',()=>{
 const seed=get().orders[0],orders=Array.from({length:200},(_,i)=>({...seed,id:'OP-'+(10000+i),status:'queued',dependencies:Array.from({length:Math.min(i,40)},(_,j)=>'OP-'+(10000+i-j-1))}));
 let s=normalize({version:1,referenceDate:SNAPSHOT,orders});
 assert.equal(analytics(s).blocked,199);
 // Resolve first three in topological order, then reject going backwards.
 for(let i=0;i<3;i++)for(const target of ['active','review','done'])s=transition(s,'OP-'+(10000+i),target);
 assert.equal(analytics(s).completed,3);
 assert.throws(()=>transition(s,'OP-10000','review'),/зависимый/i);
 assert.throws(()=>updateOrder(s,'OP-10000',{dependencies:['OP-10199']}),/Циклическая/);
 assert.deepEqual(parseImport(exportJSON(s)),s);
});

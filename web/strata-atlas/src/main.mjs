import {LEVELS,fmt,levelOf,roomOf,TYPE_COLORS,planSvg} from "./data.mjs";
import {initialState,reduce,matchingLevels,makeBrief,cleanSelection,viewFromQuery,viewQuery} from "./state.mjs";

const $=id=>document.getElementById(id);
const storageKey="strata-atlas.selection.v1";
let storageMessage="",memoryOnly=false,shareTimer=0;
const unavailable="Подборка доступна в этой вкладке. Хранилище недоступно — скачайте бриф до закрытия страницы.";
function load(){
 if(memoryOnly)return null;
 try{const parsed=JSON.parse(localStorage.getItem(storageKey)||"[]");if(!Array.isArray(parsed))throw new Error("storage");storageMessage="";return cleanSelection(parsed)}
 catch{storageMessage=unavailable;memoryOnly=true;return null}
}
function persist(){
 if(memoryOnly){storageMessage=unavailable;return}
 try{localStorage.setItem(storageKey,JSON.stringify(state.selection));storageMessage=""}
 catch{storageMessage=unavailable;memoryOnly=true}
}
function syncStorageMessage(){
 const el=$("selection-status");el.hidden=!storageMessage;el.textContent=storageMessage;
}
let state=initialState(load()||[],location.search),scene=null,loading=false,force2D=false,failed=false,observer=null,cardFilter=null,renderedLevel=null;
const stage=$("stage"),host=$("canvas-host"),status=$("model-status"),hint=$("model-hint");
function announce(text){$("announcement").textContent=text}
function toggleModeButton(){$("toggle-3d").setAttribute("aria-pressed",String(force2D||failed));$("toggle-3d").textContent=force2D||failed?"3D":"2D";$("toggle-3d").setAttribute("aria-label",force2D||failed?"Попробовать открыть 3D":"Переключиться в 2D")}
function setFallback(){
 stage.classList.add("fallback");stage.classList.remove("ready","dragging");stage.classList.toggle("plan",state.mode==="floor");$("rotate-actions").hidden=true;
 stage.querySelector(".compass svg").style.transform="none";
 $("plan-fallback").hidden=state.mode!=="floor";
 stage.setAttribute("aria-label",state.mode==="floor"?"Схема этажа. Выберите помещение на схеме или в списке.":"Схема здания. Для выбора этажа используйте кнопки.");
 stage.tabIndex=-1;
 status.textContent=failed?"3D недоступно · схема":force2D?"Режим 2D":"Подготовка модели";
 hint.textContent=state.mode==="floor"?"Нажмите на помещение или выберите его в списке.":"Выберите этаж кнопками справа или ниже.";
 toggleModeButton();
}
function updateVisual(){
 const level=levelOf(state.level);
 $("figure-mode").textContent=state.mode==="building"?"AXO / 01":"CUT / "+level.code;
 $("plan-fallback").innerHTML=planSvg(level,state.room,false);
 if(scene&&!force2D&&!failed){
  stage.classList.remove("fallback");stage.classList.toggle("plan",state.mode==="floor");
  $("plan-fallback").hidden=true;stage.tabIndex=0;$("rotate-actions").hidden=!stage.classList.contains("ready");
  stage.setAttribute("aria-label","Интерактивная модель здания. Стрелки вращают, плюс и минус приближают. В разрезе можно выбрать помещение.");
  status.textContent=stage.classList.contains("ready")?"3D · активна":"Подготовка модели";
  hint.textContent=state.mode==="building"?"Перетащите модель или используйте кнопки поворота.":"Выберите помещение на схеме или в списке.";
  scene.setView(state);
 } else setFallback();
 toggleModeButton();
}
async function load3D(){
 if(loading||force2D||scene)return;loading=true;failed=false;delete stage.dataset.error;stage.dataset.ready="false";const start=performance.now();status.textContent="Загрузка локальной 3D-модели";
 try{
  const {createScene}=await import("./scene.mjs");
  if(force2D)return;
  scene=createScene({host,stage,onRoom:id=>dispatch({type:"room",id}),onFrame:()=>{
    if(force2D||failed)return;stage.classList.add("ready");$("rotate-actions").hidden=false;status.textContent="3D · активна";stage.dataset.ready="true";stage.dataset.loadMs=(performance.now()-start).toFixed(2);
   }});
  updateVisual()
 }catch(err){
  // Fallback is fully usable. Keep diagnostic in data attributes without an uncaught error.
  scene?.dispose();scene=null;host.replaceChildren();failed=true;stage.dataset.error=String(err?.message||err);setFallback()
 }finally{loading=false}
}
function toggle3D(){
 if(!force2D&&!failed){force2D=true;scene?.dispose();scene=null;stage.dataset.ready="false";setFallback()}
 else {force2D=false;failed=false;load3D()}
 toggleModeButton()
}
stage.addEventListener("strata-context-lost",()=>{const focused=stage.contains(document.activeElement);scene?.dispose();scene=null;failed=true;stage.dataset.ready="false";setFallback();if(focused)$("toggle-3d").focus({preventScroll:true})});
function renderFloors(){
 $("floors").innerHTML=LEVELS.map(l=>`<button type="button" data-level="${l.id}" aria-pressed="false" aria-label="Этаж ${l.level}, ${l.name}"><strong>${l.code}</strong>Этаж ${l.level}</button>`).join("");
}
function renderInspector(){
 const l=levelOf(state.level),r=roomOf(state.level,state.room);
 $("floor-counter").textContent=l.code;
 for(const b of $("floors").querySelectorAll("button"))b.setAttribute("aria-pressed",String(b.dataset.level===state.level));
 $("unit-title").textContent=l.code+" / "+l.name;
 $("unit-description").textContent=l.description;
 $("unit-area").textContent=fmt(l.area);
 if(renderedLevel!==l.id){
  $("rooms").innerHTML=l.rooms.map(r=>`<button type="button" data-room="${r.id}" aria-pressed="false" aria-label="${r.label}, ${fmt(r.area)} м²"><span class="room-name"><span class="room-swatch" style="background:${TYPE_COLORS[r.type]}" aria-hidden="true"></span>${r.label}</span><span>${fmt(r.area)}</span></button>`).join("");
  renderedLevel=l.id;
 }
 for(const b of $("rooms").querySelectorAll("button"))b.setAttribute("aria-pressed",String(b.dataset.room===state.room));
 $("room-detail").innerHTML=`<strong>${r.label}:</strong> ${r.note}`;
 const selected=state.selection.includes(l.id);
 $("add-current").innerHTML=selected?"<span>В подборке · убрать</span><span aria-hidden='true'>−</span>":"<span>В подборку</span><span aria-hidden='true'>＋</span>";
 $("add-current").setAttribute("aria-pressed",String(selected));
}
function renderCards(){
 if(cardFilter!==state.filter){
  const shown=matchingLevels(state);
  $("res-grid").innerHTML=shown.map(l=>`<article class="res-card" data-card="${l.id}"><div class="res-meta"><span>RES / ${l.code}</span><span>${l.aspect}</span></div><div class="plan-thumb">${planSvg(l,null,true)}</div><h3>${l.name}</h3><div class="res-stats"><span><strong>${fmt(l.area)}</strong> м²</span><span><strong>${l.bedrooms}</strong> ${l.bedrooms===1?"спальня":"спальни"}</span><span>Терраса ${fmt(l.terrace)} м²</span></div><p class="subtle" style="color:#536557;margin-bottom:16px">${l.story}</p><div class="card-actions"><button type="button" data-open="${l.id}">Изучить план ↗</button><button type="button" class="select-card" data-select="${l.id}" aria-pressed="false" aria-label="В подборку: ${l.name}">＋</button></div></article>`).join("");
  $("result-count").textContent=shown.length+" "+(shown.length===1?"резиденция":shown.length<5?"резиденции":"резиденций");
  cardFilter=state.filter;
 }
 for(const card of $("res-grid").querySelectorAll(".res-card")){
  const has=state.selection.includes(card.dataset.card),button=card.querySelector("[data-select]");
  card.classList.toggle("selected",has);button.textContent=has?"−":"＋";button.setAttribute("aria-pressed",String(has));button.setAttribute("aria-label",(has?"Убрать из подборки: ":"В подборку: ")+levelOf(card.dataset.card).name)
 }
 for(const b of $("filters").querySelectorAll("button"))b.setAttribute("aria-pressed",String(b.dataset.filter===state.filter));
}
function renderSelection(){
 $("selection-count").textContent=String(state.selection.length);
 const oldFocus=document.activeElement?.dataset.remove;
 $("selection-items").innerHTML=state.selection.map(id=>`<span class="selection-item">${levelOf(id).name} · ${fmt(levelOf(id).area)} м² <button type="button" data-remove="${id}" aria-label="Убрать ${levelOf(id).name}">×</button></span>`).join("");
 $("download").disabled=!state.selection.length;syncStorageMessage();
 if(oldFocus){let b=$("selection-items").querySelector("button");(b||$("selection-title")).focus?.({preventScroll:true})}
}
function syncViewURL(){
 const url=new URL(location.href);url.search=viewQuery(state,url.search);
 if(url.href!==location.href)history.replaceState(null,"",url);
 $("share-fallback").hidden=true;
}
function renderView(previous){
 for(const b of $("view-modes").querySelectorAll("button")){const active=b.dataset.mode===state.mode;b.classList.toggle("active",active);b.setAttribute("aria-pressed",String(active))}
 renderInspector();renderCards();
 if(!previous||previous.mode!==state.mode||previous.level!==state.level||previous.room!==state.room)updateVisual();
}
function dispatch(e){
 const previous=state;
 // Sequential edits in another tab are read before applying this toggle.
 // An inaccessible store must not erase the in-memory selection.
 if(e.type==="toggle"){
  const latest=load();
  if(latest!==null)state={...state,selection:latest};
 }
 state=reduce(state,e);renderView(previous);
 if(e.type==="toggle"){persist();renderSelection();announce("В подборке: "+state.selection.length+(storageMessage?". Подборка только в этой вкладке.":""))}
 else syncViewURL();
}
window.addEventListener("storage",e=>{
 if(e.key!==storageKey&&e.key!==null)return;
 const latest=load();
 if(latest!==null){state={...state,selection:latest};renderInspector();renderCards();renderSelection()}
 else syncStorageMessage();
});
window.addEventListener("popstate",()=>{const previous=state;state=viewFromQuery(state,location.search);renderView(previous);$("share-fallback").hidden=true;});
async function shareView(){
 syncViewURL();const link=new URL(location.href);link.hash="explorer";
 try{if(!navigator.clipboard?.writeText)throw new Error("clipboard");await navigator.clipboard.writeText(link.href);announce("Ссылка на вид скопирована");$("share-view").textContent="Скопировано ✓";clearTimeout(shareTimer);shareTimer=setTimeout(()=>$("share-view").textContent="Ссылка на вид ↗",2200)}
 catch{const input=$("share-url");input.value=link.href;$("share-fallback").hidden=false;input.focus();input.select();announce("Скопируйте ссылку вручную")}
}
function download(){
 const data=makeBrief(state);
 if(!data.residences.length)return;
 const lines=[data.project,"",data.units,"Площади округлены отдельно до 0,1 м². Итог рассчитан по исходным значениям.","",...data.residences.flatMap(r=>[`Этаж ${r.level} / ${r.name}`,`Площадь ${fmt(r.area)} м² · спален ${r.bedrooms} · терраса ${fmt(r.terrace)} м² · ${r.aspect}`,...r.rooms.map(x=>`  ${x.name}: ${fmt(x.area)} м²`),""]),"Создано локально в браузере. Никакая заявка не отправлена."];
 const blob=new Blob([lines.join("\n")],{type:"text/plain;charset=utf-8"}),url=URL.createObjectURL(blob),a=document.createElement("a");a.href=url;a.download="strata-atlas-brief.txt";document.body.appendChild(a);a.click();a.remove();setTimeout(()=>URL.revokeObjectURL(url),4000);announce("Бриф сохранён")
}
$("floors").addEventListener("click",e=>{const b=e.target.closest("[data-level]");if(b)dispatch({type:"level",id:b.dataset.level})});
$("rooms").addEventListener("click",e=>{const b=e.target.closest("[data-room]");if(b)dispatch({type:"room",id:b.dataset.room})});
$("view-modes").addEventListener("click",e=>{const b=e.target.closest("[data-mode]");if(b)dispatch({type:"mode",mode:b.dataset.mode})});
$("filters").addEventListener("click",e=>{const b=e.target.closest("[data-filter]");if(b)dispatch({type:"filter",filter:b.dataset.filter})});
$("add-current").addEventListener("click",()=>dispatch({type:"toggle",id:state.level}));
$("res-grid").addEventListener("click",e=>{
 const open=e.target.closest("[data-open]"),select=e.target.closest("[data-select]");
 if(open){dispatch({type:"level",id:open.dataset.open});$("explorer").scrollIntoView({behavior:matchMedia("(prefers-reduced-motion: reduce)").matches?"instant":"smooth"});$("floors").querySelector("[aria-pressed=true]").focus({preventScroll:true})}
 if(select)dispatch({type:"toggle",id:select.dataset.select})
});
$("selection-items").addEventListener("click",e=>{const b=e.target.closest("[data-remove]");if(b)dispatch({type:"toggle",id:b.dataset.remove})});
$("download").addEventListener("click",download);
$("zoom-in").addEventListener("click",()=>scene?.adjust("in"));$("zoom-out").addEventListener("click",()=>scene?.adjust("out"));$("reset-view").addEventListener("click",()=>scene?.adjust("reset"));
$("toggle-3d").addEventListener("click",toggle3D);
$("rotate-left").addEventListener("click",()=>scene?.adjust("left"));$("rotate-right").addEventListener("click",()=>scene?.adjust("right"));
$("share-view").addEventListener("click",shareView);
$("plan-fallback").addEventListener("click",e=>{const room=e.target.closest("[data-plan-room]");if(room&&stage.classList.contains("fallback")&&state.mode==="floor")dispatch({type:"room",id:room.dataset.planRoom})});
$("selection-title").tabIndex=-1;
renderFloors();renderView(null);renderSelection();syncViewURL();
// Only the 3D module needs Three.js. The editorial page, room plans,
// filters and selection initialize independently and remain usable on failure.
if("IntersectionObserver" in window){
 observer=new IntersectionObserver(entries=>{if(entries.some(e=>e.isIntersecting)){observer.disconnect();load3D()}},{rootMargin:"180px"});observer.observe(stage)
}else load3D();

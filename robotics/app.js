import {clamp, solveIK, makePath, measurePath, samplePath} from './kinematics.mjs';

const $ = selector => document.querySelector(selector);
const $$ = selector => [...document.querySelectorAll(selector)];
const svg=$('#r-scene'), target=$('#r-target'), inputX=$('#r-x'), inputY=$('#r-y');
const origin={x:500,y:350}, scale=1, initial={x:180,y:110};
let branch=1, point={...initial}, pathName='circle', path=measurePath(makePath(pathName));
let playing=false, progress=0, lastTime=null, frame=null, speed=60, trace=[], pointerId=null;
const screen=p=>({x:origin.x+p.x*scale,y:origin.y-p.y*scale});
const degree=angle=>`${(angle*180/Math.PI).toFixed(1).replace('.',',')}°`;
const position=p=>`${p.x.toFixed(2)},${p.y.toFixed(2)}`;

function line(id,a,b){const el=$(id);el.setAttribute('x1',a.x);el.setAttribute('y1',a.y);el.setAttribute('x2',b.x);el.setAttribute('y2',b.y);}
function updateTrace(p){
  const previous=trace.at(-1);
  if(!previous||Math.hypot(p.x-previous.x,p.y-previous.y)>.9){trace.push({...p});if(trace.length>1200)trace.shift();$('#r-trace').setAttribute('points',trace.map(screen).map(position).join(' '));}
}
function render(track=false){
  const result=solveIK(point.x,point.y,branch), elbow=screen(result.elbow), end=screen(result.end), desired=screen(point);
  line('#r-link1-edge',origin,elbow);line('#r-link1',origin,elbow);line('#r-link2-edge',elbow,end);line('#r-link2',elbow,end);
  $('#r-elbow').setAttribute('transform',`translate(${elbow.x} ${elbow.y})`);$('#r-tool').setAttribute('transform',`translate(${end.x} ${end.y})`);
  target.setAttribute('transform',`translate(${desired.x} ${desired.y})`);target.classList.toggle('is-outside',!result.reachable);
  target.setAttribute('aria-label',`Цель: X ${point.x.toFixed(0)}, Y ${point.y.toFixed(0)} миллиметров. ${result.reachable?'Достижима':'Вне рабочей области'}. Стрелки — 5 мм, Shift и стрелки — 1 мм, Home — сброс.`);
  const labels=[['#r-link1-label',origin,elbow],['#r-link2-label',elbow,end]];
  labels.forEach(([id,a,b])=>{const el=$(id),dx=b.x-a.x,dy=b.y-a.y,length=Math.hypot(dx,dy);el.setAttribute('x',(a.x+b.x)/2+dy/length*29);el.setAttribute('y',(a.y+b.y)/2-dx/length*29);el.setAttribute('text-anchor','middle');});
  $('#r-angle1').value=degree(result.theta1);$('#r-angle2').value=degree(result.theta2);
  if(document.activeElement!==inputX)inputX.value=point.x.toFixed(0);if(document.activeElement!==inputY)inputY.value=point.y.toFixed(0);
  const reachability=result.reachable?'Цель достижима':'Вне рабочей области';if($('#r-status').textContent!==reachability)$('#r-status').textContent=reachability;$('#r-status').classList.toggle('is-outside',!result.reachable);
  $('#r-unreachable-line').toggleAttribute('hidden',result.reachable);line('#r-unreachable-line',end,desired);
  $('#r-control-note').textContent=result.reachable?'Два звена, две ветви решения. Обе приводят инструмент в одну точку.':'Цель находится вне кольца 40–280 мм. Инструмент показан в ближайшей достижимой точке.';
  if(track&&result.reachable)updateTrace(result.end);
}
function setPoint(x,y,track=false){point={x:clamp(x,-350,350),y:clamp(y,-350,350)};render(track);
  if(document.activeElement!==inputX&&document.activeElement!==inputY){[inputX,inputY].forEach(input=>input.removeAttribute('aria-invalid'));showInputError(false);}
}
function setPlaying(value){
  playing=value;$('#r-play').setAttribute('aria-pressed',String(value));$('#r-play-icon').textContent=value?'Ⅱ':'▶';$('#r-play-label').textContent=value?'Приостановить':'Запустить траекторию';
  if(value){lastTime=null;frame=requestAnimationFrame(tick);}else{if(frame!==null)cancelAnimationFrame(frame);frame=null;lastTime=null;}
}
function tick(time){
  if(!playing)return;
  if(lastTime!==null)progress=Math.min(1,progress+Math.min((time-lastTime)/1000,.1)*speed/path.length);
  lastTime=time;const p=samplePath(path,progress);setPoint(p.x,p.y,true);$('#r-progress-fill').style.width=`${progress*100}%`;
  if(progress>=1){setPlaying(false);return;}frame=requestAnimationFrame(tick);
}
function clearTrace(){trace=[];$('#r-trace').setAttribute('points','');}
function choosePath(name,move=true){
  setPlaying(false);pathName=name;path=measurePath(makePath(name));progress=0;clearTrace();$('#r-progress-fill').style.width='0%';
  $$('[data-path]').forEach(button=>button.setAttribute('aria-pressed',String(button.dataset.path===name)));
  $('#r-guide').setAttribute('points',path.points.map(screen).map(position).join(' '));
  if(move){const p=samplePath(path,0);setPoint(p.x,p.y);}
}
function pointerPoint(event){
  const matrix=svg.getScreenCTM();if(!matrix)return null;
  const p=new DOMPoint(event.clientX,event.clientY).matrixTransform(matrix.inverse());return{x:(p.x-origin.x)/scale,y:(origin.y-p.y)/scale};
}
target.addEventListener('pointerdown',event=>{if(event.button!==0)return;setPlaying(false);pointerId=event.pointerId;target.setPointerCapture(pointerId);target.focus({preventScroll:true});event.preventDefault();});
target.addEventListener('pointermove',event=>{if(event.pointerId!==pointerId)return;const p=pointerPoint(event);if(p)setPoint(p.x,p.y,true);});
const release=()=>{pointerId=null;};target.addEventListener('pointerup',release);target.addEventListener('pointercancel',release);target.addEventListener('lostpointercapture',release);
target.addEventListener('keydown',event=>{
  const step=event.shiftKey?1:5,delta={ArrowLeft:[-step,0],ArrowRight:[step,0],ArrowUp:[0,step],ArrowDown:[0,-step]}[event.key];
  if(delta){event.preventDefault();setPlaying(false);setPoint(point.x+delta[0],point.y+delta[1],true);}
  if(event.key==='Home'){event.preventDefault();setPlaying(false);setPoint(initial.x,initial.y);}
});
function showInputError(invalid){
  const note=$('#r-input-error');
  note.classList.toggle('is-error',invalid);
  const message=invalid?'Ошибка ввода. Цель не изменена.':'Целые числа от −350 до 350 мм.';if(note.textContent!==message)note.textContent=message;
}
function inputPoint(){
  const x=inputX.valueAsNumber,y=inputY.valueAsNumber;
  setPlaying(false);
  const fields=[inputX,inputY];
  const invalid=fields.filter(input=>!input.validity.valid || !Number.isFinite(input.valueAsNumber));
  fields.forEach(input=>{if(invalid.includes(input))input.setAttribute('aria-invalid','true');else input.removeAttribute('aria-invalid');});
  showInputError(invalid.length!==0);
  if(invalid.length)return;
  setPoint(x,y,true);
}
inputX.addEventListener('input',inputPoint);inputY.addEventListener('input',inputPoint);
function resetCoordinateFields(){
  inputX.value=point.x.toFixed(0);inputY.value=point.y.toFixed(0);
  [inputX,inputY].forEach(input=>input.removeAttribute('aria-invalid'));
  showInputError(false);
}
[inputX,inputY].forEach(input=>input.addEventListener('blur',()=>{
  if(inputX.getAttribute('aria-invalid')==='true'||inputY.getAttribute('aria-invalid')==='true')resetCoordinateFields();
  else {inputX.value=point.x.toFixed(0);inputY.value=point.y.toFixed(0);}
}));
$$('[data-elbow]').forEach(button=>button.addEventListener('click',()=>{branch=Number(button.dataset.elbow);$$('[data-elbow]').forEach(b=>b.setAttribute('aria-pressed',String(Number(b.dataset.elbow)===branch)));render();}));
$$('[data-path]').forEach(button=>button.addEventListener('click',()=>choosePath(button.dataset.path)));
$('#r-speed').addEventListener('input',event=>{speed=Number(event.target.value);$('#r-speed-value').value=`${speed} мм/с`;});
$('#r-play').addEventListener('click',()=>{if(playing){setPlaying(false);return;}if(progress>=1){progress=0;clearTrace();}setPlaying(true);});
$('#r-reset').addEventListener('click',()=>{choosePath(pathName,false);setPoint(initial.x,initial.y);});
$('#r-export').addEventListener('click',()=>{
  const points=path.points.map(p=>`${p.x.toFixed(3)},${(-p.y).toFixed(3)}`).join(' ');
  const content=`<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 -190 240 210" width="720" height="630"><title>Кинематика / 2R-механизм — ${pathName}</title><desc>Geometric path in millimetre coordinates. Ideal planar two-link simulation; no hardware commands.</desc><polyline points="${points}" fill="none" stroke="#ed4f1b" stroke-width="1.5" stroke-linejoin="round" stroke-linecap="round"/></svg>`;
  const url=URL.createObjectURL(new Blob([content],{type:'image/svg+xml'})),a=document.createElement('a');a.href=url;a.download=`kinematics-${pathName}.svg`;document.body.append(a);a.click();a.remove();setTimeout(()=>URL.revokeObjectURL(url),1000);
});
document.addEventListener('visibilitychange',()=>{if(document.hidden&&playing)setPlaying(false);});
choosePath('circle',false);render();

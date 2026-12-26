'use strict';
(() => {
  const $ = selector => document.querySelector(selector);
  const canvas = $('#orbit-canvas');
  let context;
  try {context = canvas.getContext('2d');} catch {context=null;}
  const screen = $('#scene-screen');
  const range = $('#timeline-scrubber');
  const motionPreference = matchMedia('(prefers-reduced-motion: reduce)');
  const chapters = [
    {start:0,end:8,name:'Вопрос',title:'Движение\nстановится понятным.',caption:'Как описать движение одной точки?',description:'Сначала зритель понимает, что мы собираемся объяснить.'},
    {start:8,end:18,name:'Траектория',title:'Одна точка.\nЦелая траектория.',caption:'Положение меняется во времени. Траектория связывает эти положения.',description:'Графика раскрывает форму движения и сохраняет контекст.'},
    {start:18,end:30,name:'Координаты',title:'Геометрия\nобретает язык.',caption:'Оси и векторы помогают описать положение и направление движения.',description:'На изображении появляются связи, необходимые для объяснения.'},
    {start:30,end:40,name:'Демонстрация',title:'Показать.\nОбъяснить. Связать.',caption:'Изображение, формула и движение работают на один сюжет.',description:'Зритель может наблюдать изменение системы во времени.'}
  ];
  const state = {time:7.6,playing:false,speed:1,view:'cinema',layers:{orbit:true,vectors:true,labels:true,captions:true}};
  let width = 1,height = 1,ratio = 1,lastStamp = 0,animationId = 0,chapterIndex = -1;
  const stars = Array.from({length:110},(_,i) => {const a=Math.sin(i*12.9898+3.1)*43758.5453,b=Math.sin(i*6.782+29)*15326.243;return {x:a-Math.floor(a),y:b-Math.floor(b),size:.4+(i%4)*.26,alpha:.14+(i%8)*.055};});

  function formatTime(value) {const tenths=Math.floor(value*10+1e-7),seconds=Math.floor(tenths/10);return `${String(Math.floor(seconds/60)).padStart(2,'0')}:${String(seconds%60).padStart(2,'0')}.${tenths%10}`;}
  function chapterAt(time) {return chapters.findIndex(chapter => time>=chapter.start && time<chapter.end) >=0 ? chapters.findIndex(chapter => time>=chapter.start && time<chapter.end) : chapters.length-1;}
  function updateInterface() {
    range.value=String(state.time);
    range.setAttribute('aria-valuetext',`${state.time.toFixed(1).replace('.',',')} секунды из 40`);
    $('#current-time').textContent=formatTime(state.time);
    $('#timeline-content').style.setProperty('--progress',`${state.time/40*100}%`);
    const index=chapterAt(state.time);
    if(index!==chapterIndex){chapterIndex=index;const chapter=chapters[index];$('#scene-title').replaceChildren();chapter.title.split('\n').forEach((line,i)=>{if(i)$('#scene-title').append(document.createElement('br'));$('#scene-title').append(document.createTextNode(line));});$('#caption-text').textContent=chapter.caption;$('#inspector-chapter').textContent=chapter.name;$('#inspector-description').textContent=chapter.description;document.querySelectorAll('[data-chapter]').forEach(button=>button.setAttribute('aria-pressed',String(Number(button.dataset.chapter)===index)));}
    $('#screen-caption').hidden=!state.layers.captions;
    $('.screen-title').hidden=!state.layers.labels;
  }
  function setTime(value) {state.time=Math.min(40,Math.max(0,Number(value)||0));updateInterface();draw();}
  function setPlaying(next) {
    state.playing=Boolean(next);
    $('#play-text').textContent=state.playing?'Пауза':'Смотреть';
    $('#play-button').setAttribute('aria-label',state.playing?'Приостановить анимацию':'Воспроизвести анимацию');
    $('#play-icon').setAttribute('d',state.playing?'M6 5H10V19H6ZM14 5H18V19H14Z':'M8 5L19 12L8 19Z');
    cancelAnimationFrame(animationId);lastStamp=0;
    if(state.playing){if(state.time>=40)setTime(0);animationId=requestAnimationFrame(tick);}
  }
  function tick(stamp) {
    if(!state.playing)return;
    const dt=lastStamp?Math.min(.1,(stamp-lastStamp)/1000):0;lastStamp=stamp;
    state.time=Math.min(40,state.time+dt*state.speed);updateInterface();draw();
    if(state.time>=40)setPlaying(false);else animationId=requestAnimationFrame(tick);
  }
  function setView(view) {state.view=view==='diagram'?'diagram':'cinema';screen.dataset.view=state.view;$('#scene-mode-label').textContent=state.view==='cinema'?'КИНО / СХЕМАТИЧЕСКАЯ ОРБИТА':'СХЕМА / СИСТЕМА КООРДИНАТ';document.querySelectorAll('[data-scene-view]').forEach(button=>button.setAttribute('aria-pressed',String(button.dataset.sceneView===state.view)));draw();}
  function resize(){const bounds=screen.getBoundingClientRect();width=Math.max(1,bounds.width);height=Math.max(1,bounds.height);ratio=Math.min(2,window.devicePixelRatio||1);canvas.width=Math.round(width*ratio);canvas.height=Math.round(height*ratio);$('.frame-ratio').textContent=`${canvas.width} × ${canvas.height}`;draw();}
  function project(x,y,z=0) {
    const cinematic=state.view==='cinema';
    const yaw=cinematic?.32:0;
    const xp=x*Math.cos(yaw)-y*Math.sin(yaw),depth=x*Math.sin(yaw)+y*Math.cos(yaw);
    const scale=Math.min(width/(width<500?6.6:7.2),height/(cinematic?4.7:5.7));
    const cx=width*(width<500?.59:.59),cy=height*(width<500?.58:.57);
    return {x:cx+xp*scale,y:cy+depth*scale*(cinematic?.43:.88)-z*scale,depth,scale};
  }
  function position(time){const a=2.5,e=.34,b=a*Math.sqrt(1-e*e),m=(time/24*2*Math.PI+.2)%(2*Math.PI);let E=m;for(let i=0;i<8;i++)E-=(E-e*Math.sin(E)-m)/(1-e*Math.cos(E));return {x:a*(Math.cos(E)-e),y:b*Math.sin(E),vx:-a*Math.sin(E)/(1-e*Math.cos(E)),vy:b*Math.cos(E)/(1-e*Math.cos(E)),E};}
  function line(points,color,lineWidth=1,dash=[]){if(!points.length)return;context.save();context.beginPath();context.moveTo(points[0].x,points[0].y);for(const point of points.slice(1))context.lineTo(point.x,point.y);context.strokeStyle=color;context.lineWidth=lineWidth;context.setLineDash(dash);context.stroke();context.restore();}
  function arrow(from,to,color,label){line([from,to],color,1.3);const angle=Math.atan2(to.y-from.y,to.x-from.x);context.save();context.translate(to.x,to.y);context.rotate(angle);context.fillStyle=color;context.beginPath();context.moveTo(0,0);context.lineTo(-7,-3.3);context.lineTo(-7,3.3);context.closePath();context.fill();context.restore();if(state.layers.labels){context.font='12px Onest, Arial';context.fillStyle=color;context.fillText(label,to.x+8,to.y+4);}}
  function drawOrbit(front){const a=2.5,e=.34,b=a*Math.sqrt(1-e*e);let segment=[];const color=state.view==='cinema'?(front?'#9eb4c76b':'#66768b45'):(front?'#667d8c99':'#7187954d');for(let i=0;i<=300;i++){const angle=i/300*Math.PI*2,p=project(a*(Math.cos(angle)-e),b*Math.sin(angle));if((p.depth>=0)===front)segment.push(p);else{line(segment,color,1);segment=[];}}line(segment,color,1);}
  function drawBody(){const center=project(0,0),radius=center.scale*.75,diagram=state.view==='diagram';context.save();const glow=context.createRadialGradient(center.x,center.y,radius*.7,center.x,center.y,radius*1.65);glow.addColorStop(0,diagram?'#416b7617':'#679aaf25');glow.addColorStop(1,'#426d9000');context.fillStyle=glow;context.beginPath();context.arc(center.x,center.y,radius*1.7,0,Math.PI*2);context.fill();const gradient=context.createRadialGradient(center.x-radius*.44,center.y-radius*.5,0,center.x+radius*.42,center.y+radius*.18,radius*1.5);gradient.addColorStop(0,diagram?'#bdcdd0':'#93aeb3');gradient.addColorStop(.24,diagram?'#91aeb4':'#678891');gradient.addColorStop(.6,diagram?'#557d89':'#254350');gradient.addColorStop(1,diagram?'#263f4c':'#080f1c');context.fillStyle=gradient;context.beginPath();context.arc(center.x,center.y,radius,0,Math.PI*2);context.fill();context.clip();const rotation=state.time*.035;for(let lat=-60;lat<=60;lat+=30){const phi=lat*Math.PI/180,points=[];for(let j=0;j<=120;j++){const theta=j/120*Math.PI*2+rotation;points.push(project(.75*Math.cos(phi)*Math.cos(theta),.75*Math.cos(phi)*Math.sin(theta),.75*Math.sin(phi)));}line(points,diagram?'#dce7e13d':'#c3d6d82b',.65);}for(let mer=0;mer<180;mer+=30){const theta=mer*Math.PI/180+rotation,points=[];for(let j=0;j<=120;j++){const phi=j/120*Math.PI*2;points.push(project(.75*Math.cos(phi)*Math.cos(theta),.75*Math.cos(phi)*Math.sin(theta),.75*Math.sin(phi)));}line(points,diagram?'#e4efea3b':'#e0e9e62b',.65);}context.restore();context.save();context.strokeStyle=diagram?'#355c6c':'#a2c6d45e';context.lineWidth=.8;context.beginPath();context.arc(center.x,center.y,radius,0,Math.PI*2);context.stroke();context.restore();}
  function draw(){if(!context)return;context.setTransform(ratio,0,0,ratio,0,0);context.clearRect(0,0,width,height);const diagram=state.view==='diagram';const background=context.createLinearGradient(0,0,width,height);background.addColorStop(0,diagram?'#e8edef':'#070d17');background.addColorStop(.65,diagram?'#dfe7ea':'#10202c');background.addColorStop(1,diagram?'#e9eeef':'#090f19');context.fillStyle=background;context.fillRect(0,0,width,height);if(!diagram){for(const star of stars){context.fillStyle=`rgba(202,217,230,${star.alpha})`;context.beginPath();context.arc(star.x*width,star.y*height,star.size,0,Math.PI*2);context.fill();}}else{context.strokeStyle='#7d969c16';context.lineWidth=1;context.beginPath();for(let x=0;x<width;x+=40){context.moveTo(x,0);context.lineTo(x,height);}for(let y=0;y<height;y+=40){context.moveTo(0,y);context.lineTo(width,y);}context.stroke();}
    if(state.layers.orbit)drawOrbit(false);
    drawBody();
    if(state.layers.orbit){drawOrbit(true);const trail=[];for(let i=0;i<=70;i++){const pos=position(state.time-i*.075);trail.push(project(pos.x,pos.y));}for(let i=1;i<trail.length;i++)line([trail[i-1],trail[i]],diagram?`rgba(212,62,40,${.8*(1-i/trail.length)})`:`rgba(255,104,75,${.8*(1-i/trail.length)})`,2);}
    const pos=position(state.time),point=project(pos.x,pos.y),center=project(0,0),accent=diagram?'#d3432b':'#ff7450';
    if(state.layers.vectors){arrow(center,point,diagram?'#ad7770aa':'#b77f70a8','r');const end=project(pos.x+pos.vx*.2,pos.y+pos.vy*.2);arrow(point,end,accent,'v');if(diagram){arrow(project(0,0),project(1.7,0),'#4f6b7b','x');arrow(project(0,0),project(0,1.5),'#4f6b7b','y');}}
    context.save();context.translate(point.x,point.y);const tangent=project(pos.x+pos.vx*.03,pos.y+pos.vy*.03);context.rotate(Math.atan2(tangent.y-point.y,tangent.x-point.x));context.fillStyle=diagram?'#f8f8ef':'#e4e6d9';context.strokeStyle=diagram?'#304d63':'#b8cce1';context.lineWidth=.8;context.fillRect(-6,-4,12,8);context.strokeRect(-6,-4,12,8);context.fillStyle=diagram?'#446272':'#6289a6';context.fillRect(-4,-15,8,9);context.fillRect(-4,6,8,9);context.strokeRect(-4,-15,8,9);context.strokeRect(-4,6,8,9);context.restore();context.fillStyle=accent;context.beginPath();context.arc(point.x,point.y,2.5,0,Math.PI*2);context.fill();
    if(state.layers.labels){context.font='10px Onest, Arial';context.fillStyle=diagram?'#405b6a':'#a8bdcd';context.fillText('ОБЪЕКТ',point.x+14,point.y-13);context.font='9px Onest, Arial';context.fillStyle=diagram?'#6a7e85':'#71879b';context.fillText('ЦИКЛ АНИМАЦИИ · 24 С',Math.max(16,width-182),height-19);const label=project(0,-.8,-.52);context.fillText('ЦЕНТР',label.x-19,label.y);}
  }
  function download(blob,name){const url=URL.createObjectURL(blob),link=document.createElement('a');link.href=url;link.download=name;document.body.append(link);link.click();link.remove();setTimeout(()=>URL.revokeObjectURL(url),20000);}

  $('#play-button').addEventListener('click',()=>setPlaying(!state.playing));
  $('#restart-button').addEventListener('click',()=>setTime(0));
  $('#playback-speed').addEventListener('change',event=>{state.speed=Number(event.target.value)||1;});
  range.addEventListener('input',event=>{setPlaying(false);setTime(event.target.value);});
  document.querySelectorAll('[data-chapter]').forEach(button=>button.addEventListener('click',()=>{setPlaying(false);setTime(chapters[Number(button.dataset.chapter)].start+.04);}));
  document.querySelectorAll('[data-scene-view]').forEach(button=>button.addEventListener('click',()=>setView(button.dataset.sceneView)));
  Object.keys(state.layers).forEach(name=>$('#layer-'+name).addEventListener('change',event=>{state.layers[name]=event.target.checked;updateInterface();draw();}));
  screen.addEventListener('keydown',event=>{if(event.key===' '){event.preventDefault();setPlaying(!state.playing);}if(event.key==='ArrowRight'||event.key==='ArrowLeft'){event.preventDefault();setPlaying(false);setTime(state.time+(event.key==='ArrowRight'?.2:-.2));}});
  $('#export-frame').addEventListener('click',()=>{if(!context)return;const captureTime=state.time;canvas.toBlob(blob=>{if(blob){download(blob,`motion-study-frame-${captureTime.toFixed(2)}.png`);$('#media-announcement').textContent='Кадр анимации подготовлен. Титры интерфейса в файл не входят.';}else{$('#media-announcement').textContent='Не удалось сформировать кадр. План демонстрации доступен в JSON.';}},'image/png');});
  $('#export-plan').addEventListener('click',()=>{const data={project:'Motion Study / Adaptive Editor',status:'Монтажный прототип',duration_seconds:40,chapters,preview:{time_seconds:Number(state.time.toFixed(2)),view:state.view,layers:{...state.layers}},scene:{description:'Схематическая орбита; размеры условные',animation_period_seconds:24,eccentricity:.34}};download(new Blob([JSON.stringify(data,null,2)+'\n'],{type:'application/json;charset=utf-8'}),'motion-study-editor-plan.json');$('#media-announcement').textContent='План демонстрации подготовлен в JSON.';});
  document.addEventListener('visibilitychange',()=>{if(document.hidden)setPlaying(false);});
  motionPreference.addEventListener('change',()=>{if(motionPreference.matches)setPlaying(false);});
  if(!context){$('#canvas-fallback').hidden=false;$('#export-frame').disabled=true;}
  new ResizeObserver(resize).observe(screen);
  setView('cinema');updateInterface();resize();
})();

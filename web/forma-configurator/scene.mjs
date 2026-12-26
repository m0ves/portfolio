import * as THREE from '../../assets/vendor/three/build/three.module.js';
import { createDesk, applyDeskFinish, disposeDesk } from './desk-model.mjs';
import { normalize } from './config.mjs';

export async function makePreview(host, initial, callbacks={}) {
  const renderer = new THREE.WebGLRenderer({antialias:true, alpha:false, powerPreference:'low-power', preserveDrawingBuffer:false});
  renderer.setClearColor(0xe5e2d9);
  renderer.outputColorSpace=THREE.SRGBColorSpace;
  renderer.toneMapping=THREE.ACESFilmicToneMapping;
  renderer.toneMappingExposure=.97;
  renderer.shadowMap.enabled=true;
  renderer.shadowMap.type=THREE.PCFShadowMap;
  const canvas=renderer.domElement;
  canvas.tabIndex=0;
  canvas.setAttribute('role','img');
  canvas.setAttribute('aria-label','Интерактивная модель стола. Клавиши со стрелками вращают, плюс и минус приближают. Перетаскивайте мышью.');
  host.replaceChildren(canvas);
  const scene=new THREE.Scene();
  scene.background=new THREE.Color('#e6e1d7');
  scene.fog=new THREE.Fog('#e6e1d7',7,22);
  const camera=new THREE.OrthographicCamera(-1,1,1,-1,.05,30);
  const main=new THREE.DirectionalLight('#fff1dd',2.55);
  main.position.set(-2.8,4.2,2.1);
  main.castShadow=true;
  main.shadow.mapSize.set(1024,1024);
  main.shadow.camera.left=-2.2;main.shadow.camera.right=2.2;main.shadow.camera.top=2.2;main.shadow.camera.bottom=-2.2;
  main.shadow.camera.near=.1;main.shadow.camera.far=9;main.shadow.normalBias=.012;main.shadow.bias=-.00015;main.shadow.radius=4;
  scene.add(main,main.target,new THREE.HemisphereLight('#f5f2e9','#bbb3a0',1.72));
  const fill=new THREE.DirectionalLight('#d9e3eb',1.12);fill.position.set(3.2,3.8,-1.7);scene.add(fill);
  const rim=new THREE.DirectionalLight('#fff4de',.88);rim.position.set(-.6,2.1,-3.6);scene.add(rim);
  const floor=new THREE.Mesh(new THREE.PlaneGeometry(42,42),new THREE.MeshStandardMaterial({color:'#ded8cc',roughness:1}));
  floor.rotation.x=-Math.PI/2;floor.position.y=-.0008;floor.receiveShadow=true;scene.add(floor);
  // A soft low-resolution neutral equirectangular studio map supplies real material reflections.
  const envCanvas=document.createElement('canvas');envCanvas.width=256;envCanvas.height=128;
  const e=envCanvas.getContext('2d');const grad=e.createLinearGradient(0,0,0,128);
  grad.addColorStop(0,'#c5c6bf');grad.addColorStop(.46,'#9b9d98');grad.addColorStop(.65,'#77746b');grad.addColorStop(1,'#686459');
  e.fillStyle=grad;e.fillRect(0,0,256,128);
  for(const [x,y,rx,ry,col] of [[45,31,42,18,'#fff6e2'],[190,25,24,16,'#e1ebff'],[110,39,13,35,'#f2e2c7']]){
    e.save();e.translate(x,y);e.scale(rx,ry);const light=e.createRadialGradient(0,0,0,0,0,1);light.addColorStop(0,col);light.addColorStop(.55,col);light.addColorStop(1,'#ffffff00');e.fillStyle=light;e.fillRect(-1,-1,2,2);e.restore();
  }
  const environment=new THREE.CanvasTexture(envCanvas);
  environment.colorSpace=THREE.SRGBColorSpace;environment.mapping=THREE.EquirectangularReflectionMapping;
  scene.environment=environment;scene.environmentIntensity=.58;
  let grain=null;
  try {
    grain=await new THREE.TextureLoader().loadAsync(new URL('./grain.webp',import.meta.url).href);
    grain.colorSpace=THREE.SRGBColorSpace;grain.wrapS=grain.wrapT=THREE.RepeatWrapping;
    grain.anisotropy=Math.min(8,renderer.capabilities.getMaxAnisotropy());
  } catch {callbacks.onTextureError?.();}
  let config=normalize(initial),model=createDesk(config,grain);
  scene.add(model);

  let azimuth=.68,elevation=.37,zoom=1,mode='orbit',frame=0,disposed=false,inside=true;
  let contextLost=false,needsRender=true,renderCount=0,firstDrawTime=0,geometryBuilds=1,finishUpdates=0,bufferKey='';
  const initialTime=performance.now();
  function dimensions(){
    const rect=host.getBoundingClientRect();
    const width=Math.max(1,Math.round(rect.width)),height=Math.max(1,Math.round(rect.height));
    // Bound pixel budget for weaker graphics hardware, including mobile.
    let dpr=Math.min(window.devicePixelRatio||1,1.5,Math.sqrt(1000000/(width*height)));
    dpr=Math.max(.65,dpr);
    // Three.js floors internal sizes, while Math.round may differ by one pixel.
    // Compare the requested size key, not rounded drawing-buffer dimensions.
    const key=width+':'+height+':'+dpr.toFixed(5);
    if(key!==bufferKey){renderer.setPixelRatio(dpr);renderer.setSize(width,height,false);bufferKey=key;}
    return {width,height,dpr,aspect:width/height};
  }
  function updateCamera(){
    const {aspect}=dimensions();
    const w=config.width/1000,d=config.depth/1000,full=model.userData.dimensions.fullHeight;
    let vspan=Math.max(1.70,(w+.49)/aspect)*zoom*(aspect<1.14?1.115:1);
    if(mode==='top')vspan=Math.max(d+.42,(w+.34)/aspect)*zoom;
    if(mode==='front')vspan=Math.max(1.36,(w+.38)/aspect)*zoom;
    camera.top=vspan/2;camera.bottom=-vspan/2;camera.left=-vspan*aspect/2;camera.right=vspan*aspect/2;
    camera.updateProjectionMatrix();
    const target=new THREE.Vector3(0,full*(aspect<1.14?.31:.44),0);
    if(mode==='top'){
      camera.position.set(0,5,0);camera.up.set(0,0,-1);camera.lookAt(0,0,0);
    }else if(mode==='front'){
      camera.position.set(0,target.y,4.5);camera.up.set(0,1,0);camera.lookAt(target);
    }else{
      const r=4.2;
      camera.position.set(Math.sin(azimuth)*Math.cos(elevation)*r,target.y+Math.sin(elevation)*r,Math.cos(azimuth)*Math.cos(elevation)*r);
      camera.up.set(0,1,0);camera.lookAt(target);
    }
  }
  function draw(){
    frame=0;if(disposed||contextLost||document.hidden||!inside)return;
    if(!needsRender)return;needsRender=false;
    updateCamera();renderer.render(scene,camera);renderCount++;
    if(renderCount===1)firstDrawTime=performance.now()-initialTime;
    const measured=model.userData.dimensions;
    host.dataset.drawCount=String(renderCount);
    host.dataset.widthMm=String(Math.round(measured.width*1000));
    host.dataset.depthMm=String(Math.round(measured.depth*1000));
    host.dataset.heightMm=String(Math.round(measured.tableHeight*1000));
    host.dataset.floorMm=String(Math.round(measured.floor*1000));
    host.dataset.modules=model.userData.options.join(',');
    host.dataset.triangles=String(renderer.info.render.triangles);
    host.dataset.drawCalls=String(renderer.info.render.calls);
    host.dataset.firstDrawMs=String(Math.round(firstDrawTime));
    host.dataset.geometryBuilds=String(geometryBuilds);host.dataset.finishUpdates=String(finishUpdates);
    host.dataset.azimuth=azimuth.toFixed(5);host.dataset.elevation=elevation.toFixed(5);host.dataset.zoom=zoom.toFixed(5);
    host.dataset.geometries=String(renderer.info.memory.geometries);host.dataset.textures=String(renderer.info.memory.textures);
    callbacks.onFrame?.({renders:renderCount,dimensions:measured,view:mode});
  }
  function schedule(){needsRender=true;if(!frame&&!disposed&&!contextLost&&inside&&!document.hidden)frame=requestAnimationFrame(draw);}
  function selectView(v,notify=true){
    mode=['front','top','orbit'].includes(v)?v:'orbit';zoom=1;
    if(mode==='orbit'){azimuth=.68;elevation=.37;}
    schedule();if(notify)callbacks.onViewChange?.(mode);
  }
  const observer=new ResizeObserver(schedule);observer.observe(host);
  const io=new IntersectionObserver(entries=>{inside=entries.some(x=>x.isIntersecting);if(inside&&needsRender)schedule();},{rootMargin:'100px'});
  io.observe(host);
  const onVisibility=()=>{if(!document.hidden)schedule();};
  document.addEventListener('visibilitychange',onVisibility);
  let pointer=null;
  canvas.addEventListener('pointerdown',event=>{
    if(event.button!==0||pointer!==null)return;
    pointer={id:event.pointerId,x:event.clientX,y:event.clientY,moved:false};canvas.setPointerCapture?.(event.pointerId);
  });
  const pointerEnd=e=>{if(pointer?.id===e.pointerId)pointer=null;};
  canvas.addEventListener('pointerup',pointerEnd);
  canvas.addEventListener('pointercancel',pointerEnd);
  canvas.addEventListener('lostpointercapture',pointerEnd);
  canvas.addEventListener('pointermove',event=>{
    if(pointer?.id!==event.pointerId)return;
    const dx=event.clientX-pointer.x,dy=event.clientY-pointer.y;
    if(!dx&&!dy)return;
    if(event.pointerType==='touch'&&!pointer.moved){
      if(Math.max(Math.abs(dx),Math.abs(dy))<6)return;
      if(Math.abs(dy)>Math.abs(dx)){pointer=null;return;} // preserve vertical page scroll
    }
    pointer.moved=true;
    if(mode!=='orbit'){mode='orbit';callbacks.onViewChange?.(mode);}
    azimuth-=dx*.008;elevation=THREE.MathUtils.clamp(elevation+dy*.007,.07,1.25);
    pointer.x=event.clientX;pointer.y=event.clientY;schedule();
  });
  canvas.addEventListener('wheel',event=>{
    // A focused model accepts wheel zoom; browser Ctrl/Command-wheel zoom must remain available.
    if(event.ctrlKey||event.metaKey||document.activeElement!==canvas)return;
    event.preventDefault();zoom=THREE.MathUtils.clamp(zoom*Math.exp(event.deltaY*.0012),.62,1.68);schedule();
  },{passive:false});
  canvas.addEventListener('keydown',event=>{
    const deltas={ArrowLeft:[.13,0],ArrowRight:[-.13,0],ArrowUp:[0,.09],ArrowDown:[0,-.09]};
    if(deltas[event.key]){
      event.preventDefault();if(mode!=='orbit'){mode='orbit';callbacks.onViewChange?.(mode);}
      azimuth+=deltas[event.key][0];elevation=THREE.MathUtils.clamp(elevation+deltas[event.key][1],.07,1.25);schedule();
    }else if(['+','=','-','_'].includes(event.key)){
      event.preventDefault();zoom=THREE.MathUtils.clamp(zoom*(event.key==='-'||event.key==='_'?1.12:.9),.62,1.68);schedule();
    }else if(event.key==='Home'){event.preventDefault();selectView('orbit');}
  });
  canvas.addEventListener('webglcontextlost',event=>{event.preventDefault();if(!disposed){contextLost=true;callbacks.onContextLost?.();}});
  canvas.addEventListener('webglcontextrestored',()=>{if(!disposed){contextLost=false;schedule();callbacks.onContextRestored?.();}});
  function dispose(){
    if(disposed)return;disposed=true;if(frame)cancelAnimationFrame(frame);observer.disconnect();io.disconnect();document.removeEventListener('visibilitychange',onVisibility);
    disposeDesk(model);floor.geometry.dispose();floor.material.dispose();grain?.dispose();environment.dispose();main.shadow.dispose();
    renderer.dispose();
    if(!renderer.getContext().isContextLost())renderer.forceContextLoss();
    host.replaceChildren();
    for(const key of Object.keys(host.dataset))delete host.dataset[key];
  }
  // First render occurs synchronously to avoid reporting live before the renderer succeeds.
  try {draw();if(renderer.getContext().isContextLost())throw new Error('Графический контекст потерян');}
  catch(err){dispose();throw err;}
  return {
    setConfig(input){
      const next=normalize(input),old=config;
      const shapeChanged=next.width!==old.width||next.depth!==old.depth||next.base!==old.base||next.modules.join(',')!==old.modules.join(',');
      const finishChanged=next.wood!==old.wood||next.frame!==old.frame;
      config=next;
      if(shapeChanged){
        const previous=model;model=createDesk(next,grain);scene.remove(previous);disposeDesk(previous);scene.add(model);geometryBuilds++;
      }else if(finishChanged){applyDeskFinish(model,next);finishUpdates++;}
      if(shapeChanged||finishChanged)schedule();
    },
    setView:selectView,
    zoomBy(factor){zoom=THREE.MathUtils.clamp(zoom*factor,.62,1.68);schedule();},
    reset(){selectView('orbit');},
    diagnostics(){return {draws:renderCount,...model.userData.dimensions,camera:mode,options:[...model.userData.options],triangles:renderer.info.render.triangles,drawCalls:renderer.info.render.calls,firstDrawTime,geometryBuilds,finishUpdates};},
    dispose
  };
}

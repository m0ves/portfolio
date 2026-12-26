import * as THREE from '../../assets/vendor/three/build/three.module.js';
import {resolve,scale,normalize,equal} from './domain.mjs';
function area2(points){
  let s=0;for(let i=0;i<points.length-1;i++)s+=points[i][0]*points[i+1][1]-points[i+1][0]*points[i][1];return s;
}
// LatheGeometry emits duplicated triangles at points on the rotation axis.
// Removing zero-area faces preserves the profile, normals and silhouette while
// avoiding work on 1,536–1,920 non-renderable faces per model.
export function removeDegenerateFaces(geometry){
  const pos=geometry.getAttribute('position'),index=geometry.getIndex(),keep=[];
  const a=new THREE.Vector3(),b=new THREE.Vector3(),c=new THREE.Vector3();
  for(let i=0;i<index.count;i+=3){
    const ai=index.getX(i),bi=index.getX(i+1),ci=index.getX(i+2);
    a.fromBufferAttribute(pos,ai);b.fromBufferAttribute(pos,bi);c.fromBufferAttribute(pos,ci);
    if(b.sub(a).cross(c.sub(a)).lengthSq()>1e-22)keep.push(ai,bi,ci);
  }
  geometry.setIndex(keep);return geometry;
}
export function geometryFor(cat,c){
  const {p,shade,metal,light,cfg}=resolve(cat,c),sc=scale(cat,c);
  const colors={
    shade:new THREE.MeshStandardMaterial({color:shade.hex,roughness:shade.roughness,metalness:.08}),
    metal:new THREE.MeshStandardMaterial({color:metal.hex,roughness:metal.roughness,metalness:metal.metalness}),
    black:new THREE.MeshStandardMaterial({color:'#292827',roughness:.72,metalness:0}),
    diffuser:new THREE.MeshStandardMaterial({color:cfg.brightness?light.hex:'#e5e0d4',roughness:.48,metalness:0,emissive:light.hex,emissiveIntensity:cfg.brightness/100*1.8})
  };
  const group=new THREE.Group();group.name=p.name;group.userData.materials=colors;
  for(const part of p.parts){
    let pts=part.points.slice();
    if(area2(pts)<0)pts.reverse();
    const g=removeDegenerateFaces(new THREE.LatheGeometry(pts.map(([r,y])=>new THREE.Vector2(r*sc.radius,y*sc.height)),96));
    g.computeBoundingBox();const m=new THREE.Mesh(g,colors[part.material]);m.name=part.name;m.castShadow=part.material!=='diffuser';m.receiveShadow=true;group.add(m);
  }
  return group;
}
function setMaterials(group,cat,c){
  const {shade,metal,light,cfg}=resolve(cat,c),m=group.userData.materials;
  m.shade.color.set(shade.hex);m.shade.roughness=shade.roughness;
  m.metal.color.set(metal.hex);m.metal.roughness=metal.roughness;m.metal.metalness=metal.metalness;
  m.diffuser.color.set(cfg.brightness?light.hex:'#e5e0d4');m.diffuser.emissive.set(light.hex);m.diffuser.emissiveIntensity=cfg.brightness/100*1.8;
}
function disposeGroup(group){
  const mats=new Set(Object.values(group.userData.materials||{}));
  group.traverse(o=>{if(o.isMesh){o.geometry.dispose();mats.add(o.material);}});
  mats.forEach(m=>m.dispose());
}
function reflection(){
  const cnv=document.createElement('canvas');cnv.width=256;cnv.height=128;
  const x=cnv.getContext('2d'),g=x.createLinearGradient(0,0,0,128);
  g.addColorStop(0,'#e1ded1');g.addColorStop(.4,'#aaa79a');g.addColorStop(.63,'#7c7568');g.addColorStop(1,'#68665b');x.fillStyle=g;x.fillRect(0,0,256,128);
  for(const [a,b,w,h,color] of [[43,32,28,21,'#fff2dc'],[165,22,25,12,'#e4f0ff'],[222,62,12,30,'#f1deb9']]){
    x.save();x.translate(a,b);x.scale(w,h);const radial=x.createRadialGradient(0,0,0,0,0,1.3);radial.addColorStop(0,color);radial.addColorStop(.66,color);radial.addColorStop(1,'#ffffff00');x.fillStyle=radial;x.fillRect(-1.3,-1.3,2.6,2.6);x.restore();
  }
  const tex=new THREE.CanvasTexture(cnv);tex.mapping=THREE.EquirectangularReflectionMapping;tex.colorSpace=THREE.SRGBColorSpace;return tex;
}
export async function createViewer(host,cat,initial,initialNight,onView,onLost){
  const renderer=new THREE.WebGLRenderer({antialias:true,alpha:false,powerPreference:'low-power'});
  renderer.outputColorSpace=THREE.SRGBColorSpace;renderer.toneMapping=THREE.ACESFilmicToneMapping;renderer.toneMappingExposure=.98;
  renderer.shadowMap.enabled=true;renderer.shadowMap.type=THREE.PCFShadowMap;
  const canvas=renderer.domElement;canvas.tabIndex=0;canvas.setAttribute('role','img');canvas.setAttribute('aria-label','Трёхмерная модель светильника. Стрелки вращают, плюс и минус приближают.');
  host.replaceChildren(canvas);
  const scene=new THREE.Scene();scene.background=new THREE.Color('#a49c88');
  const env=reflection();scene.environment=env;scene.environmentIntensity=.62;
  const camera=new THREE.OrthographicCamera(-1,1,1,-1,.001,80);
  const fill=new THREE.HemisphereLight('#fff4dd','#8f8475',1.45);scene.add(fill);
  const sun=new THREE.DirectionalLight('#fff0d9',2.55);sun.position.set(-2.2,3.8,1.5);sun.castShadow=true;sun.shadow.mapSize.set(1024,1024);sun.shadow.camera.left=-1.85;sun.shadow.camera.right=1.85;sun.shadow.camera.top=1.85;sun.shadow.camera.bottom=-1.85;sun.shadow.camera.near=.1;sun.shadow.camera.far=9;sun.shadow.bias=-.00015;sun.shadow.normalBias=.004;sun.shadow.radius=4;scene.add(sun,sun.target);
  const kicker=new THREE.DirectionalLight('#d9e8f4',1.3);kicker.position.set(1.9,2.6,-2.4);scene.add(kicker);
  const floor=new THREE.Mesh(new THREE.PlaneGeometry(25,25),new THREE.MeshStandardMaterial({color:'#beb3a0',roughness:.86}));floor.rotation.x=-Math.PI/2;floor.receiveShadow=true;scene.add(floor);
  const led=new THREE.PointLight('#ffd1a3',.5,4,2);scene.add(led);
  const ceiling=new THREE.Mesh(new THREE.CylinderGeometry(.085,.085,.014,64),new THREE.MeshStandardMaterial({color:'#b8b2a1',side:THREE.DoubleSide,roughness:.92}));scene.add(ceiling);
  let current=normalize(cat,initial),night=Boolean(initialNight),group=geometryFor(cat,current);scene.add(group);
  let az=.62,el=.19,z=1,mode='orbit',frame=0,draws=0,disposed=false,drag=null,visibility=true,lost=false;
  function lighting(){
    const {p,s,light,cfg}=resolve(cat,current);
    const h=s.height/1000,d=s.diameter/1000,sc=scale(cat,current);
    floor.position.y=p.id==='vesper'?-Math.max(.5,h*.62):-.001;
    ceiling.visible=p.id==='vesper';ceiling.position.y=h+.007;ceiling.scale.set(d/.42,1,d/.42);
    const bottom=Math.min(...p.parts.find(x=>x.material==='diffuser').points.map(a=>a[1]))*sc.height;
    led.position.set(0,bottom-.012,0);led.color.set(light.hex);led.intensity=cfg.brightness/100*(p.id==='mira'?.55:p.id==='terra'?1.9:2.4);led.distance=Math.max(.4,h*2.7);
    sun.target.position.y=h*.5;sun.target.updateMatrixWorld();
    scene.background.set(night?'#393a32':'#a49c88');floor.material.color.set(night?'#575448':'#bcb09d');
    fill.intensity=night?.34:1.55;sun.intensity=night?.36:2.55;kicker.intensity=night?.19:1.25;scene.environmentIntensity=night?.17:.60;
  }
  let bufferKey='';
  function size(){
    const w=Math.max(1,host.clientWidth),h=Math.max(1,host.clientHeight),dpr=Math.max(.65,Math.min(devicePixelRatio||1,1.5,Math.sqrt(1000000/(w*h))));
    const key=w+':'+h+':'+dpr.toFixed(5);if(key!==bufferKey){renderer.setPixelRatio(dpr);renderer.setSize(w,h,false);bufferKey=key;}return {w,h};
  }
  function position(){
    const {w,h}=size(),{s,p}=resolve(cat,current),mh=s.height/1000,md=s.diameter/1000,aspect=w/h;
    const target=new THREE.Vector3(0,mh*.5,0),radius=Math.max(mh,md)*2.8;
    const half=Math.max(mh*.79,md*.80/aspect)/z;
    camera.left=-half*aspect;camera.right=half*aspect;camera.top=half;camera.bottom=-half;camera.near=.001;camera.far=50;
    camera.position.copy(target).add(new THREE.Vector3(Math.sin(az)*Math.cos(el),Math.sin(el),Math.cos(az)*Math.cos(el)).multiplyScalar(radius));
    // Keep a low camera above the physical floor.
    camera.position.y=Math.max(camera.position.y,floor.position.y+.025);
    camera.lookAt(target);camera.updateProjectionMatrix();
  }
  function draw(){
    frame=0;if(disposed||lost||!visibility||host.hidden||document.hidden)return;
    position();renderer.render(scene,camera);draws++;
    const bb=new THREE.Box3().setFromObject(group),size0=bb.getSize(new THREE.Vector3()),diag=renderer.info.render;
    Object.assign(host.dataset,{drawCount:String(draws),drawCalls:String(diag.calls),triangles:String(diag.triangles),parts:String(group.children.length),meshTriangles:String(group.children.reduce((sum,o)=>sum+o.geometry.index.count/3,0)),diameterMm:String(Math.round(Math.max(size0.x,size0.z)*1000)),heightMm:String(Math.round(size0.y*1000)),product:current.product,shade:current.shade,metal:current.metal,kelvin:String(current.kelvin),brightness:String(current.brightness),night:String(night),view:mode,zoom:z.toFixed(3),azimuth:az.toFixed(5),elevation:el.toFixed(5),geometries:String(renderer.info.memory.geometries),textures:String(renderer.info.memory.textures)});
  }
  function request(){if(!frame&&!disposed&&!lost&&visibility&&!document.hidden)frame=requestAnimationFrame(draw);}
  function view(next){
    mode=next;
    if(next==='front'){az=0;el=0;}
    else if(next==='under'){az=.32;el=-.19;}
    else{az=.62;el=.19;}
    onView(mode);request();
  }
  function zoom(factor){z=Math.max(.58,Math.min(2.4,z*factor));request();}
  function start(e){
    if(drag||e.button!==0&&e.pointerType!=='touch')return;
    drag={id:e.pointerId,x:e.clientX,y:e.clientY,pending:e.pointerType==='touch'};
    if(!drag.pending)canvas.setPointerCapture?.(e.pointerId);
  }
  function move(e){
    if(!drag||drag.id!==e.pointerId)return;
    const dx=e.clientX-drag.x,dy=e.clientY-drag.y;
    if(drag.pending){
      if(Math.max(Math.abs(dx),Math.abs(dy))<6)return;
      if(Math.abs(dy)>Math.abs(dx)){drag=null;return;} // preserve vertical page scrolling
      drag.pending=false;canvas.setPointerCapture?.(e.pointerId);
    }
    drag.x=e.clientX;drag.y=e.clientY;az-=dx*.009;el=Math.max(-.34,Math.min(.83,el+dy*.007));mode='orbit';onView(mode);request();
  }
  function end(e){if(drag?.id===e.pointerId)drag=null;}
  canvas.addEventListener('pointerdown',start);canvas.addEventListener('pointermove',move);canvas.addEventListener('pointerup',end);canvas.addEventListener('pointercancel',end);canvas.addEventListener('lostpointercapture',end);
  canvas.addEventListener('wheel',e=>{
    if(e.ctrlKey||e.metaKey||document.activeElement!==canvas)return;
    e.preventDefault();zoom(Math.exp(-e.deltaY*.0012));
  },{passive:false});
  canvas.addEventListener('keydown',e=>{
    if(e.key==='ArrowLeft'||e.key==='ArrowRight'||e.key==='ArrowUp'||e.key==='ArrowDown'){e.preventDefault();az+=e.key==='ArrowLeft'?-.13:e.key==='ArrowRight'?.13:0;el=Math.max(-.34,Math.min(.83,el+(e.key==='ArrowUp'?.09:e.key==='ArrowDown'?-.09:0)));mode='orbit';onView(mode);request();}
    if(e.key==='+'||e.key==='='){e.preventDefault();zoom(1.16);}if(e.key==='-'){e.preventDefault();zoom(1/1.16);}if(e.key==='Home'){e.preventDefault();z=1;view('orbit');}
  });
  const resize=new ResizeObserver(()=>request());resize.observe(host);
  const observer=new IntersectionObserver(rows=>{visibility=rows.some(r=>r.isIntersecting);if(visibility)request();});observer.observe(host);
  const onVisibility=()=>{if(!document.hidden)request();};
  document.addEventListener('visibilitychange',onVisibility);
  canvas.addEventListener('webglcontextlost',event=>{event.preventDefault();if(!disposed){lost=true;onLost?.();}});
  function update(next,isNight){
    next=normalize(cat,next);const old=current;
    if(!equal(old,next)){
      current=next;
      if(old.product!==next.product||old.size!==next.size){
        scene.remove(group);disposeGroup(group);group=geometryFor(cat,next);scene.add(group);z=1;view('orbit');
      }else setMaterials(group,cat,next);
    }
    night=Boolean(isNight);lighting();request();
  }
  function dispose(){
    if(disposed)return;disposed=true;
    resize.disconnect();observer.disconnect();document.removeEventListener('visibilitychange',onVisibility);cancelAnimationFrame(frame);
    disposeGroup(group);floor.geometry.dispose();floor.material.dispose();ceiling.geometry.dispose();ceiling.material.dispose();env.dispose();sun.shadow.dispose();
    renderer.dispose();
    // Discard the actual context, not only Three.js listeners/caches. Repeated enable/
    // disable must not accumulate GPU contexts while the browser waits for GC.
    if(!renderer.getContext().isContextLost())renderer.forceContextLoss();
    host.replaceChildren();
    for(const key of Object.keys(host.dataset))delete host.dataset[key];
  }
  try{
    onView(mode);lighting();draw();
    if(renderer.getContext().isContextLost())throw new Error('Графический контекст потерян');
  }catch(error){dispose();throw error;}
  return {update,view,zoom,reset(){z=1;view('orbit');},dispose};
}

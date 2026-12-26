import * as THREE from 'three';
import {OrbitControls} from 'three/addons/controls/OrbitControls.js';
import {GLTFLoader} from 'three/addons/loaders/GLTFLoader.js';
const groups={frame:new Set(['post','base','plate','pad','cap','tie','rail']),deck:new Set(['deck']),fastener:new Set(['fastener'])};
function clean(model){
 if(!model)return;const gs=new Set(),ms=new Set();
 model.traverse(o=>{if(o.geometry)gs.add(o.geometry);if(o.material)for(const m of [].concat(o.material))ms.add(m);});
 for(const g of gs)g.dispose();for(const m of ms)m.dispose();
}
export class Viewer{
 constructor(host,onPick,onFail){
  this.host=host;this.onPick=onPick;this.onFail=onFail;this.dead=false;
  this.scene=new THREE.Scene();this.scene.background=new THREE.Color(0xc9cbc0);
  this.camera=new THREE.PerspectiveCamera(36,1,.005,40);
  this.renderer=new THREE.WebGLRenderer({antialias:true,alpha:false,powerPreference:'low-power'});
  this.renderer.setPixelRatio(Math.min(window.devicePixelRatio||1,1.5));this.renderer.outputColorSpace=THREE.SRGBColorSpace;
  this.renderer.toneMapping=THREE.ACESFilmicToneMapping;this.renderer.toneMappingExposure=1.05;
  this.renderer.shadowMap.enabled=true;this.renderer.shadowMap.type=THREE.PCFShadowMap;
  const canvas=this.renderer.domElement;canvas.setAttribute('aria-label','Интерактивная CAD-сборка TESSERA');host.append(canvas);
  canvas.addEventListener('webglcontextlost',e=>{e.preventDefault();if(!this.dead)this.onFail();});
  this.scene.add(new THREE.HemisphereLight(0xfffaf0,0x8c978c,2.4));
  const key=new THREE.DirectionalLight(0xffe6c6,2.55);key.position.set(-2.2,3.8,2.5);
  key.castShadow=true;key.shadow.mapSize.set(1024,1024);key.shadow.camera.left=-1.9;key.shadow.camera.right=1.9;key.shadow.camera.top=2.3;key.shadow.camera.bottom=-2.3;key.shadow.camera.near=.1;key.shadow.camera.far=9;key.shadow.normalBias=.0015;key.shadow.bias=-.00015;this.scene.add(key);
  const fill=new THREE.DirectionalLight(0xdceafb,1.3);fill.position.set(2,2,-1);this.scene.add(fill);
  this.ground=new THREE.Mesh(new THREE.PlaneGeometry(12,12),new THREE.ShadowMaterial({opacity:.16}));this.ground.rotation.x=-Math.PI/2;this.ground.position.y=-.00025;this.ground.receiveShadow=true;this.scene.add(this.ground);
  this.controls=new OrbitControls(this.camera,canvas);this.controls.enableDamping=false;this.controls.enablePan=false;this.controls.minPolarAngle=.03;this.controls.maxPolarAngle=Math.PI*.94;
  this.controls.addEventListener('change',()=>this.draw());
  this.ro=new ResizeObserver(()=>this.resize());this.ro.observe(host);
  this.ray=new THREE.Raycaster();
  let start=null;
  canvas.addEventListener('pointerdown',e=>{start=[e.clientX,e.clientY]});
  canvas.addEventListener('pointerup',e=>{if(!start)return;const moved=Math.hypot(e.clientX-start[0],e.clientY-start[1])>5;start=null;if(moved)return;const rect=canvas.getBoundingClientRect();this.ray.setFromCamera(new THREE.Vector2((e.clientX-rect.left)/rect.width*2-1,-((e.clientY-rect.top)/rect.height)*2+1),this.camera);const hit=this.ray.intersectObjects(this.model?.children||[],true).find(h=>h.object.visible&&this.nodes.some(n=>n.mesh===h.object&&n.mesh.visible));if(hit)this.onPick(this.nodes.find(n=>n.mesh===hit.object).part);else this.onPick(null);});
  canvas.addEventListener('pointercancel',()=>{start=null});
  this.loader=new GLTFLoader();this.model=null;this.nodes=[];this.rev=0;this.amount=0;this.group='all';this.view='iso';
 }
 async load(url,metadata){
  const parts=metadata.parts;
  const revision=++this.rev;
  const gltf=await this.loader.loadAsync(url);
  if(this.dead||revision!==this.rev){clean(gltf.scene);return false;}
  const model=gltf.scene;model.updateMatrixWorld(true);
  let nodes;
  try{
   function checkBounds(object,b){
    const bounds=new THREE.Box3().setFromObject(object);
    const expected=[b[0],b[2],-b[4],b[3],b[5],-b[1]].map(x=>x/1000);
    const observed=[...bounds.min.toArray(),...bounds.max.toArray()];
    if(observed.some((x,i)=>!Number.isFinite(expected[i])||Math.abs(x-expected[i])>.00015))throw new Error('GLB bounds do not match CAD: '+object.name);
   }
   checkBounds(model,metadata.bbox_mm);
   nodes=parts.map(part=>{
    const mesh=model.getObjectByName(part.name);
    if(!mesh||!mesh.isMesh)throw new Error('Named CAD body missing: '+part.name);
    checkBounds(mesh,part.bbox_mm);
    mesh.castShadow=true;mesh.receiveShadow=true;
    return {part,mesh,original:mesh.position.clone(),delta:new THREE.Vector3(part.explode[0],part.explode[2],-part.explode[1]).multiplyScalar(.001)}
   });
  }catch(e){clean(model);throw e}
  if(this.model){this.scene.remove(this.model);clean(this.model)}
  this.model=model;this.scene.add(model);this.nodes=nodes;
  this.amount=0;this.group='all';this.model.updateMatrixWorld(true);
  this.host.dataset.parts=String(this.nodes.length);
  this.host.dataset.modelTriangles=String(this.nodes.reduce((a,n)=>a+(n.mesh.geometry.index?.count||n.mesh.geometry.attributes.position.count)/3,0));
  this.resize(false);this.setView('iso');return true;
 }
 resize(refit=true){if(this.dead)return;const w=this.host.clientWidth,h=this.host.clientHeight;if(!w||!h)return;const changed=Math.abs(this.camera.aspect-w/h)>.001;this.renderer.setSize(w,h,false);this.camera.aspect=w/h;this.camera.updateProjectionMatrix();if(refit&&changed&&this.model)this.frame(this.camera.position.clone().sub(this.controls.target));else this.draw()}
 draw(){if(this.dead||!this.model||!this.host.clientWidth||document.hidden)return;this.renderer.render(this.scene,this.camera);this.host.dataset.drawCalls=String(this.renderer.info.render.calls);}
 frame(direction){
  if(!this.model)return;this.model.updateMatrixWorld(true);const box=new THREE.Box3().setFromObject(this.model),center=box.getCenter(new THREE.Vector3()),size=box.getSize(new THREE.Vector3());
  const radius=size.length()/2;const vfov=THREE.MathUtils.degToRad(this.camera.fov)*.5;const hfov=Math.atan(Math.tan(vfov)*Math.max(.15,this.camera.aspect));
  const distance=radius/Math.sin(Math.min(vfov,hfov))*1.02;
  this.camera.position.copy(center).addScaledVector(direction.clone().normalize(),distance);this.controls.target.copy(center);
  this.controls.minDistance=radius*.37;this.controls.maxDistance=radius*12;this.controls.update();this.draw();
 }
 setView(view){this.view=view;const direction=view==='front'?new THREE.Vector3(0,0,1):view==='back'?new THREE.Vector3(0,0,-1):new THREE.Vector3(1,.51,1.42);this.frame(direction);}
 explode(amount){
  if(!this.model)return;this.amount=amount;const direction=this.camera.position.clone().sub(this.controls.target);
  for(const n of this.nodes)n.mesh.position.copy(n.original).addScaledVector(n.delta,amount);
  this.model.updateMatrixWorld(true);const b=new THREE.Box3().setFromObject(this.model);this.ground.position.y=b.min.y-.00025;this.host.dataset.explode=String(amount);this.frame(direction);
 }
 select(group){
  this.group=group;for(const n of this.nodes)n.mesh.visible=group==='all'||groups[group]?.has(n.part.kind);
  this.host.dataset.visibleParts=String(this.nodes.filter(n=>n.mesh.visible).length);this.draw();
 }
 dispose(){if(this.dead)return;this.dead=true;this.rev++;this.ro.disconnect();this.controls.dispose();clean(this.model);clean(this.ground);this.scene.traverse(o=>{if(o.shadow)o.shadow.dispose()});this.renderer.dispose();this.renderer.forceContextLoss();this.renderer.domElement.remove();}
}

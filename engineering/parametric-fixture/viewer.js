import * as THREE from 'three';
import {OrbitControls} from 'three/addons/controls/OrbitControls.js';
import {GLTFLoader} from 'three/addons/loaders/GLTFLoader.js';
import {RoomEnvironment} from 'three/addons/environments/RoomEnvironment.js';

const elevations={base:0,stop:.045,clamp:.045,shaft:.068,knob:.078,pad:.062,bolt:.092,washer:-.032,nut:-.049,foot:-.038,footbolt:.023};
function clearModel(model){
 if(!model)return;
 const materials=new Set,geometries=new Set;
 model.traverse(o=>{if(o.geometry)geometries.add(o.geometry);if(o.material)for(const m of [].concat(o.material))materials.add(m)});
 for(const g of geometries)g.dispose();for(const m of materials)m.dispose();
}
export class Viewer{
 constructor(host,onLost){
  this.host=host;this.onLost=onLost;this.scene=new THREE.Scene();this.scene.background=new THREE.Color(0xd0cec2);
  this.camera=new THREE.PerspectiveCamera(36,1,.005,7);
  this.renderer=new THREE.WebGLRenderer({antialias:true,powerPreference:'low-power'});
  this.renderer.setPixelRatio(Math.min(window.devicePixelRatio||1,1.35));
  this.renderer.outputColorSpace=THREE.SRGBColorSpace;
  this.renderer.toneMapping=THREE.ACESFilmicToneMapping;this.renderer.toneMappingExposure=.85;
  this.renderer.shadowMap.enabled=true;this.renderer.shadowMap.type=THREE.PCFShadowMap;
  const env=new RoomEnvironment();const pmrem=new THREE.PMREMGenerator(this.renderer);this.environment=pmrem.fromScene(env,.04);this.scene.environment=this.environment.texture;this.scene.environmentIntensity=.75;env.dispose();pmrem.dispose();
  const hemi=new THREE.HemisphereLight(0xfff9e9,0x89949c,1.45);this.scene.add(hemi);
  const key=new THREE.DirectionalLight(0xfff5e0,2.1);key.position.set(-.6,.85,.58);key.castShadow=true;
  const c=key.shadow.camera;c.left=-.38;c.right=.38;c.bottom=-.38;c.top=.38;c.near=.04;c.far=3;key.shadow.mapSize.set(1024,1024);key.shadow.normalBias=.00035;key.shadow.bias=-.00015;this.scene.add(key);
  const rim=new THREE.DirectionalLight(0xe4efff,1.2);rim.position.set(.5,.4,-.5);this.scene.add(rim);
  this.plane=new THREE.Mesh(new THREE.PlaneGeometry(5,5),new THREE.ShadowMaterial({opacity:.25}));this.plane.rotation.x=-Math.PI/2;this.plane.position.y=-.0161;this.plane.receiveShadow=true;this.scene.add(this.plane);
  this.renderer.domElement.setAttribute('aria-label','Вращаемая CAD-сборка ALIGN');
  this.host.appendChild(this.renderer.domElement);
  this.renderer.domElement.addEventListener('webglcontextlost',event=>{event.preventDefault();if(!this.dead)this.onLost('Контекст WebGL потерян. Возврат к рендеру.')});
  this.controls=new OrbitControls(this.camera,this.renderer.domElement);this.controls.enableDamping=false;this.controls.enablePan=false;this.controls.minPolarAngle=.001;this.controls.maxPolarAngle=Math.PI*.94;
  this.controls.addEventListener('change',()=>this.draw());this.resizeObs=new ResizeObserver(()=>this.resize());this.resizeObs.observe(host);
  this.loader=new GLTFLoader;this.version=0;this.model=null;this.nodes=[];this.dead=false;
  this.onVisibility=()=>{if(!document.hidden)this.draw()};document.addEventListener('visibilitychange',this.onVisibility);
 }
 async load(url,manifest){
  const version=++this.version;const gltf=await this.loader.loadAsync(url);
  if(this.dead||version!==this.version){clearModel(gltf.scene);return false}
  const model=gltf.scene;model.updateMatrixWorld(true);
  const bbox=new THREE.Box3().setFromObject(model);const size=bbox.getSize(new THREE.Vector3);
  if(!Number.isFinite(size.length())||size.length()<.10||size.length()>1.0){clearModel(model);throw Error('Размер GLB не соответствует метрической модели')}
  let by;
  try{
   by=manifest.parts.map(p=>{const mesh=model.getObjectByName(p.name);if(!mesh||!mesh.isMesh)throw Error('Missing '+p.name);
    const b=p.bbox_mm, actual=new THREE.Box3().setFromObject(mesh);
    const expected=[b[0],b[2],-b[4],b[3],b[5],-b[1]].map(x=>x/1000);
    const observed=[...actual.min.toArray(),...actual.max.toArray()];
    if(observed.some((x,i)=>!Number.isFinite(expected[i])||Math.abs(x-expected[i])>.00013))throw Error('Габарит детали не соответствует CAD: '+p.name);
    return {mesh,p,start:mesh.position.clone(),dx:(b[0]+b[3])*.0005*.22,dz:-(b[1]+b[4])*.0005*.22}
   });
  }catch(e){clearModel(model);throw e}
  if(this.model){this.scene.remove(this.model);clearModel(this.model)}
  this.model=model;this.scene.add(model);this.nodes=by;model.traverse(o=>{if(o.isMesh){o.castShadow=true;o.receiveShadow=true}});
  this.resize(false);this.frame(new THREE.Vector3(1,.92,1.25));return true;
 }
 resize(refit=true){
  if(this.dead)return;
  const w=this.host.clientWidth,h=this.host.clientHeight;if(!w||!h)return;
  const changed=Math.abs(this.camera.aspect-w/h)>.001;this.renderer.setSize(w,h,false);this.camera.aspect=w/h;this.camera.updateProjectionMatrix();
  if(refit&&changed&&this.model)this.frame(this.direction());else this.draw()
 }
 draw(){if(!this.dead&&this.model&&this.host.clientWidth&&!document.hidden)this.renderer.render(this.scene,this.camera)}
 frame(dir){
  if(!this.model)return;this.model.updateMatrixWorld(true);
  const box=new THREE.Box3().setFromObject(this.model),center=box.getCenter(new THREE.Vector3),radius=box.getSize(new THREE.Vector3).length()/2;
  const vertical=THREE.MathUtils.degToRad(this.camera.fov)/2;
  const horizontal=Math.atan(Math.tan(vertical)*this.camera.aspect);const fit=Math.min(vertical,horizontal);
  const distance=radius/Math.sin(fit)*1.045;
  this.camera.position.copy(center).addScaledVector(dir.clone().normalize(),distance);this.controls.target.copy(center);
  this.controls.minDistance=radius*.50;this.controls.maxDistance=radius*9;this.controls.update();this.draw()
 }
 direction(){const d=this.camera.position.clone().sub(this.controls.target);return d.lengthSq()>1e-10?d:new THREE.Vector3(1,.92,1.25)}
 iso(){this.frame(new THREE.Vector3(1,.92,1.25))}
 top(){this.frame(new THREE.Vector3(0,1,.001))}
 explode(t){
  if(!this.model)return;
  for(const n of this.nodes){const {p,mesh,start,dx,dz}=n;mesh.position.copy(start);
   if(p.kind!=='base'){mesh.position.x+=dx*t;mesh.position.z+=dz*t;mesh.position.y+=(elevations[p.kind]||0)*t}}
  this.model.updateMatrixWorld(true);const box=new THREE.Box3().setFromObject(this.model);this.plane.position.y=box.min.y-.00015;this.frame(this.direction())
 }
 release(mm){
  if(!this.model)return;
  for(const {mesh,p,start} of this.nodes){mesh.position.copy(start);
   if(['shaft','knob','pad'].includes(p.kind)){if(p.group==='y_clamp')mesh.position.z-=mm/1000;else mesh.position.x+=mm/1000}}
  this.plane.position.y=-.0161;this.model.updateMatrixWorld(true);this.frame(this.direction())
 }
 dispose(){
  if(this.dead)return;this.dead=true;this.version++;this.resizeObs.disconnect();document.removeEventListener('visibilitychange',this.onVisibility);
  this.controls.dispose();clearModel(this.model);this.plane.geometry.dispose();this.plane.material.dispose();this.environment.dispose();
  this.scene.traverse(o=>o.shadow?.dispose());this.renderer.dispose();this.renderer.forceContextLoss();this.renderer.domElement.remove()
 }
}

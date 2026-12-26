import * as THREE from 'three';
import {OrbitControls} from 'three/addons/controls/OrbitControls.js';
import {GLTFLoader} from 'three/addons/loaders/GLTFLoader.js';

function release(obj){
  const geometries=new Set(),materials=new Set();
  obj?.traverse(o=>{if(o.geometry)geometries.add(o.geometry);if(o.material){for(const m of [].concat(o.material))materials.add(m);}});
  geometries.forEach(g=>g.dispose());materials.forEach(m=>m.dispose());
}
export class GridViewer{
  constructor(host,onLost){
    this.host=host;
    this.disposed=false;
    this.scene=new THREE.Scene();
    this.scene.background=new THREE.Color(0xd8d6ca);
    this.camera=new THREE.PerspectiveCamera(36,1,.003,10);
    this.renderer=new THREE.WebGLRenderer({antialias:true,alpha:false,powerPreference:'low-power'});
    this.renderer.outputColorSpace=THREE.SRGBColorSpace;
    this.renderer.toneMapping=THREE.ACESFilmicToneMapping;
    this.renderer.toneMappingExposure=.95;
    this.renderer.shadowMap.enabled=true;
    this.renderer.shadowMap.type=THREE.PCFShadowMap;
    this.renderer.setPixelRatio(Math.min(window.devicePixelRatio||1,1.5));
    this.renderer.domElement.setAttribute('aria-label','Вращаемая CAD-сборка, стрелки: вращение, плюс и минус: масштаб, Home: общий вид');
    this.renderer.domElement.tabIndex=0;
    this.renderer.domElement.style.touchAction='none';
    host.appendChild(this.renderer.domElement);
    this.contextLost=event=>{event.preventDefault();if(!this.disposed)onLost();};
    this.renderer.domElement.addEventListener('webglcontextlost',this.contextLost);
    this.keyHandler=e=>this.keyOrbit(e);this.renderer.domElement.addEventListener('keydown',this.keyHandler);
    this.scene.add(new THREE.HemisphereLight(0xfff8e9,0x69716a,2.1));
    [[-1,2,1.2,2.0],[1,1,-1,1.0],[1.3,1.8,1.4,.35]].forEach(([x,y,z,power],i)=>{
      const light=new THREE.DirectionalLight(0xffffff,power);light.position.set(x,y,z);this.scene.add(light);
      if(i===0){
        light.castShadow=true;
        const c=light.shadow.camera;c.left=-.38;c.right=.38;c.top=.38;c.bottom=-.38;c.near=.1;c.far=5;
        light.shadow.mapSize.set(1024,1024);light.shadow.normalBias=.00035;light.shadow.bias=-.00015;
      }
    });
    this.ground=new THREE.Mesh(new THREE.PlaneGeometry(5,5),new THREE.ShadowMaterial({opacity:.16}));
    this.ground.rotation.x=-Math.PI/2;this.ground.position.y=-.0003;this.ground.receiveShadow=true;this.scene.add(this.ground);
    this.controls=new OrbitControls(this.camera,this.renderer.domElement);
    this.controls.enableDamping=false;
    this.controls.enablePan=false;
    this.controls.minPolarAngle=0;
    this.controls.maxPolarAngle=Math.PI*.94;
    this.controls.addEventListener('change',()=>this.draw());
    this.resizeObserver=new ResizeObserver(()=>this.resize());this.resizeObserver.observe(host);
    this.visibility=()=>{if(!document.hidden)this.draw();};document.addEventListener('visibilitychange',this.visibility);
    this.loader=new GLTFLoader();
    this.rev=0;this.model=null;this.nodes=[];this.center=new THREE.Vector3();this.size=.2;
  }
  async load(url,parts){
    const rev=++this.rev;
    const gltf=await this.loader.loadAsync(url);
    if(this.disposed||rev!==this.rev){release(gltf.scene);return false;}
    if(this.model){this.scene.remove(this.model);release(this.model);}
    this.model=gltf.scene;this.scene.add(this.model);
    this.model.traverse(o=>{if(o.isMesh){o.castShadow=true;o.receiveShadow=true;}});
    this.model.updateMatrixWorld(true);
    const box=new THREE.Box3().setFromObject(this.model);
    const size=box.getSize(new THREE.Vector3());
    if(!Number.isFinite(size.length())||size.length()<.05||size.length()>.8)throw new Error('Metric bounding box unexpected');
    this.center=box.getCenter(new THREE.Vector3());
    this.size=Math.max(size.x,size.y,size.z);
    const centerCad=parts.find(p=>p.type==='base').bbox_mm;
    const cx=(centerCad[0]+centerCad[3])/2,cy=(centerCad[1]+centerCad[4])/2;
    this.nodes=parts.map(part=>{
      const mesh=this.model.getObjectByName(part.name);
      if(!mesh)throw new Error('Missing CAD part '+part.name);
      return {mesh,part,original:mesh.position.clone(),
        dx:((part.bbox_mm[0]+part.bbox_mm[3])/2-cx)*.18,
        dy:((part.bbox_mm[1]+part.bbox_mm[4])/2-cy)*.18};
    });
    this.iso();return true;
  }
  resize(){
    if(this.disposed)return;
    const w=this.host.clientWidth,h=this.host.clientHeight;
    if(!w||!h)return;
    this.renderer.setSize(w,h,false);this.camera.aspect=w/h;this.camera.updateProjectionMatrix();this.draw();
  }
  draw(){
    if(this.disposed||document.hidden||!this.host.clientWidth||!this.model)return;
    this.renderer.render(this.scene,this.camera);
  }
  frame(direction){
    if(!this.model)return;
    const box=new THREE.Box3().setFromObject(this.model);
    const center=box.getCenter(new THREE.Vector3());
    const size=box.getSize(new THREE.Vector3());
    const radius=size.length()/2;
    const halfY=THREE.MathUtils.degToRad(this.camera.fov/2);
    const halfX=Math.atan(Math.tan(halfY)*this.camera.aspect);
    const distance=radius/Math.sin(Math.min(halfX,halfY))*1.10;
    this.camera.position.copy(center).addScaledVector(direction.clone().normalize(),distance);
    this.controls.target.copy(center);
    this.controls.minDistance=radius*.48;
    this.controls.maxDistance=radius*9;
    this.controls.update();this.draw();
  }
  iso(){this.frame(new THREE.Vector3(1,.95,1.25));}
  top(){this.frame(new THREE.Vector3(0,1,.0001));}
  explode(t){
    if(!this.model)return;
    this.nodes.forEach(({mesh,part,original,dx,dy})=>{
      mesh.position.copy(original);
      if(part.type!=='base'){
        // OCCT mesh nodes use CAD mm and a metric, rotated root. Z here is insertion-up.
        mesh.position.x+=dx*t;mesh.position.y+=dy*t;
        mesh.position.z+=(38+(part.type==='divider'?30:0))*t;
      }
    });
    this.model.updateMatrixWorld(true);
    this.frame(this.camera.position.clone().sub(this.controls.target));
  }
  keyOrbit(e){
    if(this.disposed||!this.model)return;
    const orbit=new THREE.Spherical().setFromVector3(this.camera.position.clone().sub(this.controls.target));
    const a=THREE.MathUtils.degToRad(10);
    if(e.key==='ArrowLeft')orbit.theta-=a;else if(e.key==='ArrowRight')orbit.theta+=a;
    else if(e.key==='ArrowUp')orbit.phi-=a;else if(e.key==='ArrowDown')orbit.phi+=a;
    else if(e.key==='+'||e.key==='=')orbit.radius*=.9;else if(e.key==='-')orbit.radius*=1.1;
    else if(e.key==='Home'){e.preventDefault();this.iso();return;}else return;
    e.preventDefault();orbit.phi=THREE.MathUtils.clamp(orbit.phi,.05,Math.PI*.94);
    orbit.radius=THREE.MathUtils.clamp(orbit.radius,this.controls.minDistance,this.controls.maxDistance);
    this.camera.position.copy(this.controls.target).add(new THREE.Vector3().setFromSpherical(orbit));this.controls.update();this.draw();
  }
  dispose(){
    if(this.disposed)return;
    this.disposed=true;this.rev++;
    this.resizeObserver.disconnect();document.removeEventListener('visibilitychange',this.visibility);
    this.renderer.domElement.removeEventListener('webglcontextlost',this.contextLost);
    this.renderer.domElement.removeEventListener('keydown',this.keyHandler);
    this.controls.dispose();release(this.model);release(this.ground);
    this.scene.traverse(o=>{if(o.shadow)o.shadow.dispose();});
    const context=this.renderer.getContext();this.renderer.dispose();if(!context.isContextLost())this.renderer.forceContextLoss();
    this.renderer.domElement.remove();
  }
}

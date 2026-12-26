import * as THREE from 'three';
import {OrbitControls} from 'three/addons/controls/OrbitControls.js';
import {GLTFLoader} from 'three/addons/loaders/GLTFLoader.js';
import {RoomEnvironment} from 'three/addons/environments/RoomEnvironment.js';

export function createViewer(container,onLost){
  const scene=new THREE.Scene();
  scene.background=new THREE.Color(0xf0f1ef);
  const renderer=new THREE.WebGLRenderer({antialias:true,alpha:false,powerPreference:'low-power'});
  renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1,1.5));
  renderer.toneMapping=THREE.ACESFilmicToneMapping;
  renderer.toneMappingExposure=1.18;
  renderer.outputColorSpace=THREE.SRGBColorSpace;
  renderer.shadowMap.enabled=true;renderer.shadowMap.type=THREE.PCFShadowMap;
  container.replaceChildren(renderer.domElement);
  const camera=new THREE.PerspectiveCamera(33,1,.005,10);
  camera.position.set(.4,.3,.45);
  const controls=new OrbitControls(camera,renderer.domElement);
  controls.enableDamping=false;controls.enablePan=true;controls.zoomSpeed=.8;
  controls.minDistance=.05;controls.maxDistance=2;
  controls.addEventListener('change',draw);
  let disposed=false,frame=0;
  const contextLost=event=>{event.preventDefault();if(!disposed)onLost()};
  renderer.domElement.addEventListener('webglcontextlost',contextLost);
  const env=new RoomEnvironment();
  const pmrem=new THREE.PMREMGenerator(renderer);
  const environment=pmrem.fromScene(env,.04);scene.environment=environment.texture;
  env.dispose();pmrem.dispose();
  const hemi=new THREE.HemisphereLight(0xfffaf0,0x829193,1.35);scene.add(hemi);
  const key=new THREE.DirectionalLight(0xfff1dc,2.4);
  key.position.set(-.35,.55,.3);key.castShadow=true;
  key.shadow.mapSize.set(1024,1024);key.shadow.camera.left=-.6;key.shadow.camera.right=.6;key.shadow.camera.top=.55;key.shadow.camera.bottom=-.55;key.shadow.camera.near=.03;key.shadow.camera.far=2;key.shadow.bias=-.0002;
  scene.add(key);
  const rim=new THREE.DirectionalLight(0xc9e3ff,1.3);rim.position.set(.35,.34,-.25);scene.add(rim);
  const ground=new THREE.Mesh(new THREE.PlaneGeometry(3,3),new THREE.MeshStandardMaterial({color:0xcdd8d3,roughness:.8}));
  ground.rotation.x=-Math.PI/2;ground.position.y=-.0043;ground.receiveShadow=true;scene.add(ground);
  let holder=null,movable=[],scale=.2,visible=true,isIntersecting=true,request=0,amount=0;
  let desiredView='iso',redraw=true;
  function draw(){
    if(disposed||document.hidden||!visible||!isIntersecting||!container.clientWidth||!container.clientHeight)return;
    redraw=true;
    // Render on input/resize/load; no autonomous animation loop.
    if(!draw.pending){
      draw.pending=true;
      frame=requestAnimationFrame(()=>{
        draw.pending=false;frame=0;
        if(disposed||document.hidden||!visible||!isIntersecting||!redraw)return;
        redraw=false;renderer.render(scene,camera);
      });
    }
  }
  function resize(){
    const w=container.clientWidth,h=container.clientHeight;
    if(!w||!h)return;
    renderer.setSize(w,h,false);camera.aspect=w/h;camera.updateProjectionMatrix();draw();
  }
  const ro=new ResizeObserver(resize);ro.observe(container);
  const io=new IntersectionObserver(entries=>{
    isIntersecting=entries[0]?.isIntersecting??true;if(isIntersecting)draw();
  });io.observe(container);
  const visibility=()=>{if(!document.hidden)draw();};
  document.addEventListener('visibilitychange',visibility);
  function dispose(obj){
    if(!obj)return;
    obj.traverse(n=>{
      if(n.isMesh){
        n.geometry.dispose();
        for(const m of Array.isArray(n.material)?n.material:[n.material]){
          for(const v of Object.values(m))if(v?.isTexture)v.dispose();
          m.dispose();
        }
      }
    });
  }
  function setVisible(v){visible=v;if(v){resize();draw()}}
  function fit(direction=null){
    if(!holder)return;
    const b=new THREE.Box3().setFromObject(holder);
    const center=b.getCenter(new THREE.Vector3()),sphere=b.getBoundingSphere(new THREE.Sphere());
    const halfY=THREE.MathUtils.degToRad(camera.fov/2);
    const halfX=Math.atan(Math.tan(halfY)*camera.aspect);
    const distance=Math.max(.15,sphere.radius/Math.sin(Math.min(halfX,halfY))*1.06);
    const v=direction??camera.position.clone().sub(controls.target).normalize();
    controls.target.copy(center);
    camera.position.copy(center).addScaledVector(v,distance);
    camera.near=Math.max(.001,distance/120);camera.far=6;camera.updateProjectionMatrix();
    controls.minDistance=Math.max(.035,scale*.33);controls.maxDistance=Math.max(.9,scale*7);
    controls.update();draw();
  }
  function setView(view){
    desiredView=view;
    const d={iso:[1.15,.85,1.45],front:[0,.13,1],rear:[0,.13,-1]}[view]??[1,.9,1];
    fit(new THREE.Vector3(...d).normalize());
  }
  function explode(fraction){
    amount=Math.max(0,Math.min(1,fraction));
    for(const n of movable){
      n.obj.position.copy(n.base).addScaledVector(n.direction,amount*scale*.43);
    }
    ground.position.y=-.0043-amount*scale*.245;
    holder?.updateMatrixWorld(true);
    fit();draw();
  }
  async function load(url){
    const id=++request;
    const gltf=await new GLTFLoader().loadAsync(url);
    if(disposed||id!==request){dispose(gltf.scene);return null}
    if(holder){scene.remove(holder);dispose(holder)}
    holder=gltf.scene;scene.add(holder);
    movable=[];let triangles=0;
    holder.traverse(n=>{
      if(n.isMesh){
        n.castShadow=true;n.receiveShadow=true;
        const p=n.userData.explode;
        const direction=Array.isArray(p)?new THREE.Vector3(...p):new THREE.Vector3();
        movable.push({obj:n,base:n.position.clone(),direction});
        triangles+=(n.geometry.index?.count??n.geometry.attributes.position.count)/3;
      }
    });
    // The exported extras are directional vectors in Y-up scene coordinates.
    if(movable.filter(n=>n.direction.lengthSq()>0).length<20)throw new Error('Missing assembly part metadata');
    const size=new THREE.Box3().setFromObject(holder).getSize(new THREE.Vector3());
    scale=Math.max(size.x,size.y,size.z);amount=0;ground.position.y=-.0043;
    resize();setView(desiredView);draw();
    return {parts:movable.length,triangles};
  }
  function keyOrbit(e){
    if(disposed||e.target!==container||!holder)return;
    const orbit=new THREE.Spherical().setFromVector3(camera.position.clone().sub(controls.target));
    const a=THREE.MathUtils.degToRad(10);
    if(e.key==='ArrowLeft')orbit.theta-=a;else if(e.key==='ArrowRight')orbit.theta+=a;
    else if(e.key==='ArrowUp')orbit.phi-=a;else if(e.key==='ArrowDown')orbit.phi+=a;
    else if(e.key==='+'||e.key==='=')orbit.radius*=.9;else if(e.key==='-')orbit.radius*=1.1;
    else if(e.key==='Home'){e.preventDefault();setView('iso');return;}else return;
    e.preventDefault();orbit.phi=THREE.MathUtils.clamp(orbit.phi,.05,Math.PI-.05);
    orbit.radius=THREE.MathUtils.clamp(orbit.radius,controls.minDistance,controls.maxDistance);
    camera.position.copy(controls.target).add(new THREE.Vector3().setFromSpherical(orbit));controls.update();draw();
  }
  container.addEventListener('keydown',keyOrbit);
  function close(){
    if(disposed)return;
    disposed=true;request++;visible=false;
    if(frame)cancelAnimationFrame(frame);
    ro.disconnect();io.disconnect();document.removeEventListener('visibilitychange',visibility);
    container.removeEventListener('keydown',keyOrbit);
    renderer.domElement.removeEventListener('webglcontextlost',contextLost);
    controls.dispose();dispose(holder);holder=null;
    dispose(ground);environment.dispose();
    scene.traverse(n=>{if(n.shadow)n.shadow.dispose()});
    const context=renderer.getContext();
    renderer.dispose();
    if(!context.isContextLost())renderer.forceContextLoss();
    renderer.domElement.remove();
  }
  return {load,setVisible,setView,explode,dispose:close};
}

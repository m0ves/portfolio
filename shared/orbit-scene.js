import * as THREE from '../assets/vendor/three/build/three.module.js';
import { OrbitControls } from '../assets/vendor/three/addons/controls/OrbitControls.js';
import { GLTFLoader } from '../assets/vendor/three/addons/loaders/GLTFLoader.js';
import { RoomEnvironment } from '../assets/vendor/three/addons/environments/RoomEnvironment.js';
import { RoundedBoxGeometry } from '../assets/vendor/three/addons/geometries/RoundedBoxGeometry.js';

const BLUE = 0x638fff;
const BLACK = 0x050609;
const ASSET = name => new URL('../assets/' + name, import.meta.url).href;
const V = (x=0,y=0,z=0) => new THREE.Vector3(x,y,z);
const clamp = THREE.MathUtils.clamp;

function palette() {
  return {
    silver: new THREE.MeshStandardMaterial({color:0xbfc6ce,metalness:.94,roughness:.27}),
    bright: new THREE.MeshStandardMaterial({color:0xe2e6eb,metalness:.9,roughness:.19}),
    dark: new THREE.MeshStandardMaterial({color:0x15191f,metalness:.7,roughness:.28}),
    black: new THREE.MeshStandardMaterial({color:0x080a0e,metalness:.24,roughness:.38}),
    rubber: new THREE.MeshStandardMaterial({color:0x07090d,metalness:0,roughness:.74}),
    glass: new THREE.MeshPhysicalMaterial({color:0x0b121e,metalness:.25,roughness:.12,clearcoat:1,clearcoatRoughness:.06}),
    blue: new THREE.MeshStandardMaterial({color:BLUE,metalness:.3,roughness:.25,emissive:BLUE,emissiveIntensity:.75}),
    white: new THREE.MeshStandardMaterial({color:0xe5eaf2,metalness:.1,roughness:.35,emissive:0x94a2bb,emissiveIntensity:.12})
  };
}
function mesh(group, geometry, material, position=V(), rotation=null) {
  const m=new THREE.Mesh(geometry,material);m.position.copy(position);
  if(rotation)m.rotation.set(...rotation);
  m.castShadow=true;m.receiveShadow=true;group.add(m);return m;
}
function box(group,w,h,d,material,position=V(),radius=.015) {
  return mesh(group,new RoundedBoxGeometry(w,h,d,3,Math.min(radius,w/3,h/3,d/3)),material,position);
}
function cylinder(group,r,h,material,position=V(),rotation=null,r2=r,segments=40) {
  return mesh(group,new THREE.CylinderGeometry(r,r2,h,segments,1),material,position,rotation);
}
function tube(group,points,r,material,closed=false) {
  const curve=new THREE.CatmullRomCurve3(points,closed,'centripetal');
  return mesh(group,new THREE.TubeGeometry(curve,Math.max(28,points.length*7),r,10,closed),material);
}
function line(group,points,color=BLUE,opacity=.4,closed=false) {
  const g=new THREE.BufferGeometry().setFromPoints(points);
  const m=new THREE.LineBasicMaterial({color,transparent:true,opacity,depthWrite:false});
  const l=closed?new THREE.LineLoop(g,m):new THREE.Line(g,m);group.add(l);return l;
}
function explodePart(part,vector) {part.userData.orbitExplode=vector;return part;}
function screenTexture(draw,w=1024,h=640) {
  const canvas=document.createElement('canvas');canvas.width=w;canvas.height=h;
  const c=canvas.getContext('2d');draw(c,w,h);
  const t=new THREE.CanvasTexture(canvas);t.colorSpace=THREE.SRGBColorSpace;t.anisotropy=4;return t;
}
function screenMaterial(texture) {return new THREE.MeshBasicMaterial({map:texture,toneMapped:false});}
function drawChrome(c,w,h,title) {
  c.fillStyle='#080b10';c.fillRect(0,0,w,h);c.strokeStyle='#46515e';c.lineWidth=2;c.strokeRect(2,2,w-4,h-4);
  c.fillStyle='#121923';c.fillRect(2,2,w-4,56);c.fillStyle='#8190a4';
  for(let i=0;i<3;i++){c.beginPath();c.arc(28+i*21,28,5,0,Math.PI*2);c.fill();}
  c.font='18px Arial';c.fillText(title,120,35);
}
function createWeb() {
  const g=new THREE.Group(),p=palette();g.name='Web exhibit';
  const makePanel=(w,h,position,rotation,draw)=>{
    const panel=new THREE.Group();panel.position.copy(position);panel.rotation.set(...rotation);g.add(panel);
    box(panel,w,h,.065,p.silver,V(),.025);box(panel,w-.025,h-.025,.067,p.black,V(0,0,.008),.022);
    const material=screenMaterial(screenTexture(draw,1024,Math.round(1024*h/w)));
    mesh(panel,new THREE.PlaneGeometry(w-.07,h-.07),material,V(0,0,.045));
    for(const x of [-w/2+.055,w/2-.055])cylinder(panel,.009,.006,p.bright,V(x,-h/2+.035,.043),[Math.PI/2,0,0]);
    return panel;
  };
  const main=makePanel(1.45,.96,V(0,.05,.22),[0,-.08,-.035],(c,w,h)=>{
    drawChrome(c,w,h,'M / DIGITAL');c.fillStyle='#eef1f6';c.font='bold 104px Arial';c.fillText('FORM &',61,211);c.fillText('FUNCTION',61,320);
    c.strokeStyle='#35404d';c.lineWidth=2;for(let x=62;x<w;x+=96){c.beginPath();c.moveTo(x,383);c.lineTo(x,h-40);c.stroke();}
    for(let y=383;y<h-20;y+=69){c.beginPath();c.moveTo(62,y);c.lineTo(w-62,y);c.stroke();}
    c.fillStyle='#638fff';c.fillRect(62,383,280,130);c.fillStyle='#0a111d';c.font='bold 30px Arial';c.fillText('EXPLORE',86,433);
    c.strokeStyle='#dae5f7';c.lineWidth=4;c.beginPath();c.arc(630,450,69,0,Math.PI*2);c.stroke();
    c.fillStyle='#c2ccd9';c.font='21px Arial';c.fillText('INTERFACES / EXPERIENCES',62,h-29);
  });
  const left=makePanel(.61,1.05,V(-.84,-.08,-.06),[.04,.3,-.13],(c,w,h)=>{
    drawChrome(c,w,h,'M / MOBILE');c.fillStyle='#eef1f6';c.font='bold 110px Arial';c.fillText('LESS.',80,310);c.fillText('BETTER.',80,445);
    c.fillStyle='#1c293b';c.fillRect(80,560,w-160,430);c.strokeStyle='#638fff';c.lineWidth=10;c.strokeRect(140,650,w-280,230);
    c.fillStyle='#d6dfec';c.font='30px Arial';c.fillText('A considered interface.',80,1100);c.fillStyle='#638fff';c.fillRect(80,1200,w-160,100);
    for(let i=0;i<3;i++){c.fillStyle='#334052';c.fillRect(80,1380+i*70,w-160-i*90,14);}
  });
  const right=makePanel(.88,.63,V(.88,.15,-.13),[.04,-.33,.12],(c,w,h)=>{
    drawChrome(c,w,h,'M / SYSTEM');c.fillStyle='#e7edf7';c.font='bold 77px Arial';c.fillText('BUILD',60,168);c.fillText('WITH INTENT',60,255);
    for(let i=0;i<5;i++){c.fillStyle=i===2?'#638fff':'#29394c';c.fillRect(60+i*170,350,120,90+i%2*100);}
    c.fillStyle='#b8c5d6';c.font='20px Arial';c.fillText('TYPE / SPACE / INTERACTION',60,h-45);
  });
  explodePart(main,V(0,0,.28));explodePart(left,V(-.25,0,-.12));explodePart(right,V(.25,.05,-.12));
  g.rotation.y=-.12;return {model:g,source:'procedural',motion:(time)=>{left.rotation.z=-.13+Math.sin(time*.45)*.014;right.rotation.z=.12-Math.sin(time*.45)*.014;}};
}
function createAutomation() {
  const g=new THREE.Group(),p=palette();g.name='Automation exhibit';
  const body=new THREE.Group();g.add(body);box(body,.84,1.55,.105,p.silver,V(),.055);box(body,.815,1.525,.107,p.black,V(0,0,.008),.052);
  const texture=screenTexture((c,w,h)=>{
    c.fillStyle='#060b12';c.fillRect(0,0,w,h);c.fillStyle='#f0f3f8';c.font='bold 54px Arial';c.fillText('MESSAGE',70,175);c.fillText('BECOMES',70,244);c.fillStyle='#638fff';c.fillText('ACTION.',70,313);
    c.strokeStyle='#638fff';c.lineWidth=4;c.beginPath();c.moveTo(230,560);c.lineTo(230,750);c.lineTo(620,750);c.lineTo(620,1050);c.stroke();
    const rows=[[100,430,480,130,'INPUT'],[390,680,480,130,'ROUTE'],[390,1020,480,130,'RESULT']];
    for(const [x,y,a,b,text]of rows){c.fillStyle='#10213a';c.fillRect(x,y,a,b);c.strokeStyle='#7496c6';c.strokeRect(x,y,a,b);c.fillStyle='#e0e9f8';c.font='30px Arial';c.fillText(text,x+35,y+76);}
    c.fillStyle='#889aae';c.font='23px Arial';c.fillText('A FLOW, NOT A DEAD END.',70,h-150);
  },1024,1792);
  mesh(body,new THREE.PlaneGeometry(.745,1.40),screenMaterial(texture),V(0,0,.064));
  box(body,.16,.022,.006,p.black,V(0,.716,.068),.01);cylinder(body,.018,.006,p.glass,V(.17,.715,.068),[Math.PI/2,0,0]);
  box(body,.013,.18,.05,p.bright,V(.426,.25,0),.005);box(body,.013,.1,.05,p.bright,V(.426,-.05,0),.005);
  box(body,.11,.015,.013,p.black,V(0,-.776,0),.003);
  explodePart(body,V(0,0,.18));
  const pods=[];
  [[-.68,.4,-.08],[.68,.18,-.12],[.65,-.48,-.04]].forEach((a,i)=>{
    const pod=new THREE.Group();pod.position.set(...a);pod.rotation.set(.05,i?-.2:.2,i?-.08:.08);g.add(pod);
    box(pod,.34,.28,.13,p.dark,V(),.035);box(pod,.28,.22,.025,p.glass,V(0,0,.072),.02);
    for(let k=0;k<3;k++)box(pod,.16-k*.025,.012,.008,i===1?p.blue:p.silver,V(0,.05-k*.05,.091),.004);
    for(const y of [-.08,.08])for(const x of [-.13,.13])cylinder(pod,.007,.005,p.bright,V(x,y,.089),[Math.PI/2,0,0]);
    tube(g,[V(a[0],a[1]-.05,-.1),V(a[0]*.75,a[1]-.1,-.28),V(a[0]*.3,a[1]*.5,-.15)],.009,p.silver);
    explodePart(pod,V(a[0]*.45,a[1]*.15,.12));pods.push(pod);
  });
  g.rotation.set(-.04,-.25,-.06);return {model:g,source:'procedural',motion:time=>{pods.forEach((pod,i)=>{pod.rotation.y=(i?-.2:.2)+Math.sin(time*.4+i)*.04;});}};
}
function createHeadphones() {
  const g=new THREE.Group(),p=palette();g.name='Original headphone study';
  const band=new THREE.Group();g.add(band);
  const outer=[],inner=[];for(let i=0;i<=64;i++){const t=i/64*Math.PI;outer.push(V(Math.cos(t)*.67,Math.sin(t)*.91+.1,0));inner.push(V(Math.cos(t)*.63,Math.sin(t)*.86+.095,0));}
  tube(band,outer,.047,p.silver);tube(band,inner,.049,p.rubber);
  for(const z of [-.042,.042])tube(band,outer.map(v=>V(v.x,v.y,z)),.011,p.bright);
  const cups=[];
  for(const side of [-1,1]){
    const cup=new THREE.Group();cup.position.set(side*.64,-.27,0);cup.rotation.set(0,side*.13,side*-.07);g.add(cup);
    const profile=[V(0,-.075),V(.19,-.075),V(.255,-.058),V(.272,-.028),V(.276,.025),V(.255,.062),V(.2,.076),V(0,.076)].map(v=>new THREE.Vector2(v.x,v.y));
    const shell=mesh(cup,new THREE.LatheGeometry(profile,64),p.silver,V(),[0,0,Math.PI/2]);shell.scale.set(1,1.26,1);
    const cap=cylinder(cup,.235,.012,p.dark,V(side*.079,0,0),[0,0,Math.PI/2]);cap.scale.set(1,1,1.22);
    const cushion=mesh(cup,new THREE.TorusGeometry(.221,.059,20,64),p.rubber,V(-side*.108,0,0),[0,Math.PI/2,0]);cushion.scale.y=1.27;
    const fabric=cylinder(cup,.205,.01,p.black,V(-side*.105,0,0),[0,0,Math.PI/2]);fabric.scale.z=1.25;
    const ring=mesh(cup,new THREE.TorusGeometry(.25,.006,8,64),p.bright,V(side*.083,0,0),[0,Math.PI/2,0]);ring.scale.y=1.25;
    for(let j=0;j<20;j++){const a=j/20*Math.PI*2;cylinder(cup,.004,.006,p.black,V(side*.09,Math.cos(a)*.215,Math.sin(a)*.174),[0,0,Math.PI/2],.004,8);}
    tube(g,[V(side*.65,.22,0),V(side*.73,.07,.01),V(side*.74,-.08,.035)],.028,p.silver);
    cylinder(g,.047,.075,p.dark,V(side*.72,-.075,.035),[0,0,Math.PI/2]);
    if(side===1){box(cup,.014,.08,.019,p.bright,V(.09,-.13,.135),.005);box(cup,.014,.036,.016,p.blue,V(.09,-.21,.09),.005);}
    explodePart(cup,V(side*.28,0,.12));cups.push(cup);
  }
  explodePart(band,V(0,.18,0));g.rotation.set(.08,-.38,-.035);return {model:g,source:'procedural-fallback'};
}
function createRobot() {
  const g=new THREE.Group(),p=palette();g.name='Original manipulator concept';
  const base=new THREE.Group();base.position.y=-.8;g.add(base);
  cylinder(base,.31,.075,p.silver);cylinder(base,.24,.14,p.dark,V(0,.08,0));cylinder(base,.205,.035,p.bright,V(0,.16,0));
  for(let i=0;i<8;i++){const a=i/8*Math.PI*2;cylinder(base,.014,.012,p.bright,V(Math.cos(a)*.27,.045,Math.sin(a)*.27),null,.014,6);}
  const shoulder=new THREE.Group();shoulder.position.y=.2;base.add(shoulder);shoulder.rotation.z=-.45;
  const joint=(parent,position,r=.13)=>{
    const j=cylinder(parent,r,.19,p.dark,position,[Math.PI/2,0,0]);
    cylinder(parent,r*.8,.012,p.silver,position.clone().add(V(0,0,.103)),[Math.PI/2,0,0]);
    cylinder(parent,r*.35,.016,p.black,position.clone().add(V(0,0,.113)),[Math.PI/2,0,0]);
    for(let i=0;i<6;i++){const a=i/6*Math.PI*2;cylinder(parent,.008,.007,p.bright,position.clone().add(V(Math.cos(a)*r*.62,Math.sin(a)*r*.62,.114)),[Math.PI/2,0,0],.008,6);}return j;
  };
  joint(shoulder,V());box(shoulder,.18,.69,.15,p.silver,V(0,.37,0),.045);box(shoulder,.125,.45,.014,p.dark,V(0,.38,.085),.02);
  tube(shoulder,[V(-.1,.07,-.12),V(-.14,.32,-.13),V(-.1,.66,-.1)],.014,p.rubber);
  const elbow=new THREE.Group();elbow.position.y=.74;elbow.rotation.z=-1.05;shoulder.add(elbow);joint(elbow,V(),.12);
  box(elbow,.15,.6,.135,p.bright,V(0,.32,0),.035);box(elbow,.09,.38,.014,p.dark,V(0,.33,.079),.018);
  tube(elbow,[V(.095,.06,-.1),V(.115,.32,-.12),V(.08,.57,-.09)],.012,p.rubber);
  const wrist=new THREE.Group();wrist.position.y=.66;wrist.rotation.z=.65;elbow.add(wrist);joint(wrist,V(),.09);
  cylinder(wrist,.075,.15,p.silver,V(0,.12,0));cylinder(wrist,.078,.018,p.blue,V(0,.2,0));
  const tool=new THREE.Group();tool.position.y=.25;wrist.add(tool);box(tool,.15,.08,.11,p.dark,V(),.018);
  for(const side of [-1,1]){box(tool,.033,.15,.055,p.silver,V(side*.072,.095,0),.008);box(tool,.046,.026,.067,p.rubber,V(side*.058,.163,0),.007);}
  explodePart(base,V(0,-.16,0));explodePart(tool,V(0,.18,0));g.rotation.y=-.23;
  return {model:g,source:'procedural',motion:time=>{wrist.rotation.y=Math.sin(time*.4)*.1;}};
}
function createMedia() {
  const g=new THREE.Group(),p=palette();g.name='Motion study';
  const core=mesh(g,new THREE.SphereGeometry(.48,64,40),p.dark);core.scale.set(1,1,.95);
  const small=mesh(g,new THREE.SphereGeometry(.095,32,20),p.blue,V(.75,.35,.2));
  const rings=[];
  [[.72,.015,.6,-.45],[.93,.009,-.45,.7],[1.10,.006,1.12,-.2]].forEach(([radius,width,x,y],i)=>{
    const ring=mesh(g,new THREE.TorusGeometry(radius,width,12,128),i===1?p.bright:p.silver,V(),[x,y,.15*i]);explodePart(ring,V(0,(i-1)*.18,0));rings.push(ring);
  });
  for(let i=0;i<7;i++){
    const a=i/7*Math.PI*2;const slate=new THREE.Group();slate.position.set(Math.cos(a)*.9,Math.sin(a)*.35,Math.sin(a)*.6);slate.rotation.set(.13,-a,.16);g.add(slate);
    box(slate,.25,.16,.025,p.dark,V(),.012);box(slate,.22,.012,.006,p.bright,V(0,.051,.017),.002);
    for(let k=0;k<4;k++)box(slate,.022,.022,.005,k===i%4?p.blue:p.silver,V(-.075+k*.05,-.022,.018),.002);
    explodePart(slate,slate.position.clone().multiplyScalar(.35));
  }
  return {model:g,source:'procedural',motion:time=>{rings[0].rotation.z=time*.1;rings[1].rotation.z=-time*.07;small.position.set(Math.cos(time*.3)*.75,.35,Math.sin(time*.3)*.75);}};
}
const FACTORIES={web:createWeb,automation:createAutomation,visual:createHeadphones,robotics:createRobot,media:createMedia};

function disposeObject(object) {
  const geometries=new Set(),materials=new Set(),textures=new Set();
  object.traverse(node=>{if(node.geometry)geometries.add(node.geometry);for(const mat of (Array.isArray(node.material)?node.material:[node.material]))if(mat)materials.add(mat);});
  for(const mat of materials){for(const value of Object.values(mat))if(value?.isTexture)textures.add(value);mat.dispose();}
  for(const texture of textures){texture.dispose();if(texture.image?.close)texture.image.close();}
  for(const geometry of geometries)geometry.dispose();
}

/** Local, buildless Three.js exhibit. No external API or asset CDN is used. */
export async function createOrbitScene(container,{onReady,onError,onInteract}={}) {
  if(!container?.appendChild)throw new TypeError('An exhibit container is required.');
  let renderer;
  try {renderer=new THREE.WebGLRenderer({antialias:true,alpha:false,powerPreference:'high-performance'});}
  catch(error){onError?.({id:'space',error,fatal:true});throw error;}
  const canvas=renderer.domElement;canvas.setAttribute('aria-label','Интерактивный 3D-экспонат. Перетаскивайте для вращения, колесо или два пальца — масштаб.');canvas.tabIndex=0;
  Object.assign(canvas.style,{width:'100%',height:'100%',display:'block',outlineOffset:'-4px',touchAction:'none',opacity:'0'});container.appendChild(canvas);
  renderer.setPixelRatio(Math.min(window.devicePixelRatio||1,1.5));renderer.setClearColor(BLACK,1);renderer.outputColorSpace=THREE.SRGBColorSpace;
  renderer.toneMapping=THREE.ACESFilmicToneMapping;renderer.toneMappingExposure=1.12;renderer.shadowMap.enabled=true;renderer.shadowMap.type=THREE.PCFSoftShadowMap;renderer.shadowMap.autoUpdate=false;
  const scene=new THREE.Scene();scene.background=new THREE.Color(BLACK);scene.fog=new THREE.Fog(BLACK,12,25);
  const camera=new THREE.PerspectiveCamera(33,1,.02,50);camera.position.set(3,1.8,5);
  const controls=new OrbitControls(camera,canvas);controls.enablePan=false;controls.enableDamping=true;controls.dampingFactor=.075;controls.rotateSpeed=.55;controls.zoomSpeed=.6;controls.minPolarAngle=.13;controls.maxPolarAngle=Math.PI*.84;controls.autoRotateSpeed=.32;
  const stage=new THREE.Group();scene.add(stage);
  const environment=new RoomEnvironment();const pmrem=new THREE.PMREMGenerator(renderer);const envTarget=pmrem.fromScene(environment,.03,.1,100,{size:256});scene.environment=envTarget.texture;scene.environmentIntensity=1.4;environment.dispose();pmrem.dispose();
  const key=new THREE.DirectionalLight(0xf0f4ff,3.8);key.position.set(-3.5,5,4);key.castShadow=true;key.shadow.mapSize.set(1024,1024);key.shadow.camera.left=-4;key.shadow.camera.right=4;key.shadow.camera.top=4;key.shadow.camera.bottom=-4;key.shadow.camera.near=.1;key.shadow.camera.far=15;key.shadow.normalBias=.015;key.shadow.bias=-.0002;scene.add(key);
  const rim=new THREE.DirectionalLight(BLUE,2.1);rim.position.set(3,2,-4);scene.add(rim);
  const fill=new THREE.DirectionalLight(0xe4eaff,1.4);fill.position.set(3,.3,4);scene.add(fill);scene.add(new THREE.AmbientLight(0x75849b,.12));
  const floor=mesh(scene,new THREE.PlaneGeometry(35,35),new THREE.MeshStandardMaterial({color:BLACK,metalness:.05,roughness:1,envMapIntensity:.12}),V(0,-1.7,0),[-Math.PI/2,0,0]);floor.castShadow=false;floor.receiveShadow=true;
  const orbits=new THREE.Group();scene.add(orbits);
  for(let i=0;i<2;i++){const points=[];for(let j=0;j<128;j++){const a=j/128*Math.PI*2;points.push(V(Math.cos(a)*(1.85+i*.2),Math.sin(a)*(1.85+i*.2),0));}const ring=line(orbits,points,i?0x536178:BLUE,i?.08:.13,true);ring.rotation.set(1.15+i*.55,.25+i*.5,.1);}
  const loader=new GLTFLoader();const cache=new Map();const reduced=matchMedia('(prefers-reduced-motion: reduce)');
  let active=null,disposed=false,inView=true,raf=0,lastTime=0,time=0,selection=0,autoRotate=false,explodeTarget=0,explodeValue=0,enter=1,cameraMoving=false,width=1,height=1;
  const cameraGoal=new THREE.Vector3(),targetGoal=new THREE.Vector3();
  function report(error,id,fatal=false){onError?.({error,id,fatal});}
  function request(){if(!disposed&&!raf&&inView&&!document.hidden)raf=requestAnimationFrame(frame);}
  function applyExplosion(item,value){
    if(item.mixer){item.action.paused=false;item.action.enabled=true;item.mixer.setTime(value*Math.max(0,item.duration-.00001));}
    for(const part of item.parts)part.node.position.copy(part.base).addScaledVector(part.delta,value);
  }
  function goalFor(item,expanded=explodeTarget,snap=false){
    const previous=explodeValue;applyExplosion(item,expanded);const saved=stage.scale.x;stage.scale.setScalar(1);item.root.updateMatrixWorld(true);
    const bounds=new THREE.Box3().setFromObject(item.root),size=bounds.getSize(new THREE.Vector3()),center=bounds.getCenter(new THREE.Vector3());stage.scale.setScalar(saved);applyExplosion(item,previous);
    const mobile=width/height<.85;const vertical=mobile?.5:.67,horizontal=mobile?.82:.68;
    const vfov=THREE.MathUtils.degToRad(camera.fov),distance=Math.max(size.y/(2*Math.tan(vfov/2)*vertical),size.x/(2*Math.tan(vfov/2)*camera.aspect*horizontal))+size.z*.52;
    const direction=item.id==='space'?V(.7,.44,1):item.id==='engineering'?V(.7,.48,1):item.id==='visual'?V(.55,.35,1):V(.42,.27,1);
    cameraGoal.copy(center).add(direction.normalize().multiplyScalar(distance));targetGoal.copy(center);controls.minDistance=distance*.55;controls.maxDistance=distance*1.8;cameraMoving=true;
    floor.position.y=bounds.min.y-.14;renderer.shadowMap.needsUpdate=true;
    if(reduced.matches||snap){camera.position.copy(cameraGoal);controls.target.copy(targetGoal);controls.update();cameraMoving=false;}
  }
  function prepare(model,id,source,animations=[],motion=null){
    const root=new THREE.Group(),centerer=new THREE.Group();root.add(centerer);centerer.add(model);model.updateMatrixWorld(true);
    const raw=new THREE.Box3().setFromObject(model),center=raw.getCenter(new THREE.Vector3()),size=raw.getSize(new THREE.Vector3());
    centerer.position.copy(center).negate();root.scale.setScalar(2.6/Math.max(size.x,size.y,size.z,.01));
    model.traverse(node=>{if(node.isMesh){node.castShadow=true;node.receiveShadow=true;if(node.material){const mats=Array.isArray(node.material)?node.material:[node.material];for(const m of mats){if(m.isMeshStandardMaterial){m.envMapIntensity=id==='space'?1.1:1.0;}}}}});
    const item={id,source,root,model,parts:[],mixer:null,action:null,duration:0,motion};
    const clip=animations.find(a=>/explode/i.test(a.name));if(clip){item.mixer=new THREE.AnimationMixer(model);item.action=item.mixer.clipAction(clip);item.action.setLoop(THREE.LoopOnce,1);item.action.clampWhenFinished=true;item.action.play();item.duration=clip.duration;}
    model.traverse(node=>{if(node.userData.orbitExplode)item.parts.push({node,base:node.position.clone(),delta:node.userData.orbitExplode.clone()});});
    if(id==='space'&&!clip){for(const [name,delta]of [['solar-left',V(-.1,0,0)],['solar-right',V(.1,0,0)],['payload',V(0,.085,0)],['electronics',V(0,0,.075)]]){const node=model.getObjectByName(name);if(node)item.parts.push({node,base:node.position.clone(),delta});}}
    return item;
  }
  async function loadItem(id){
    if(cache.has(id))return cache.get(id);
    const promise=(async()=>{
      let data;
      if(['space','engineering','visual'].includes(id)){
        const file={space:'cubesat.glb',engineering:'tall.glb',visual:'camera.glb'}[id];
        try {const gltf=await loader.loadAsync(ASSET(file));data={model:gltf.scene,animations:gltf.animations,source:file};}
        catch(error){throw error;}
      }else data=FACTORIES[id]();
      const item=prepare(data.model,id,data.source,data.animations||[],data.motion||null);
      if(disposed){disposeObject(item.root);throw new Error('Exhibit disposed.');}return item;
    })();
    cache.set(id,promise);try{return await promise;}catch(error){cache.delete(id);throw error;}
  }
  async function select(rawId){
    const id=rawId==='ai'?'visual':rawId;if(!['space','engineering','web','automation','visual','robotics','media'].includes(id))throw new RangeError('Unknown exhibit: '+id);
    const ticket=++selection;
    try{
      const item=await loadItem(id);if(disposed||ticket!==selection)return {id,cancelled:true};
      if(active?.id===id){goalFor(active);request();return {id,source:item.source};}
      if(active)stage.remove(active.root);active=item;stage.add(item.root);explodeTarget=0;explodeValue=0;applyExplosion(item,0);stage.scale.setScalar(1);goalFor(item,0,true);
      enter=1;stage.scale.setScalar(1);canvas.style.opacity='1';if(!reduced.matches)canvas.animate([{opacity:0},{opacity:1}],{duration:480,easing:'ease-out'});orbits.visible=id==='space'||id==='media';request();
      onReady?.({id,source:item.source,canExplode:!!(item.mixer||item.parts.length)});return {id,source:item.source};
    }catch(error){if(!disposed&&ticket===selection)report(error,id);throw error;}
  }
  function setExploded(value){explodeTarget=value?1:0;if(active){goalFor(active,explodeTarget);if(reduced.matches){explodeValue=explodeTarget;applyExplosion(active,explodeValue);}request();}}
  function setAutoRotate(value){autoRotate=!!value;controls.autoRotate=autoRotate&&!reduced.matches;request();}
  function resetView(){if(active){goalFor(active,explodeTarget);request();}}
  function resize(){if(disposed)return;const rect=container.getBoundingClientRect();width=Math.max(1,rect.width);height=Math.max(1,rect.height);renderer.setSize(width,height,false);camera.aspect=width/height;camera.updateProjectionMatrix();if(active)goalFor(active,explodeTarget,true);request();}
  function frame(now){
    raf=0;if(disposed||!inView||document.hidden)return;
    const dt=lastTime?Math.min((now-lastTime)/1000,.25):.016;lastTime=now;time+=dt;
    let moving=false;
    if(enter<1){enter=Math.min(1,enter+dt/0.55);const e=1-Math.pow(1-enter,3);stage.scale.setScalar(.94+.06*e);canvas.style.opacity=String(e);moving=true;renderer.shadowMap.needsUpdate=true;}
    if(active&&Math.abs(explodeValue-explodeTarget)>.0005){explodeValue=THREE.MathUtils.damp(explodeValue,explodeTarget,6,dt);if(Math.abs(explodeValue-explodeTarget)<.0005)explodeValue=explodeTarget;applyExplosion(active,explodeValue);moving=true;renderer.shadowMap.needsUpdate=true;}
    if(cameraMoving){const factor=reduced.matches?1:1-Math.exp(-7*dt);camera.position.lerp(cameraGoal,factor);controls.target.lerp(targetGoal,factor);if(camera.position.distanceToSquared(cameraGoal)<.00002&&controls.target.distanceToSquared(targetGoal)<.00002){cameraMoving=false;}moving=true;}
    controls.autoRotate=autoRotate&&!reduced.matches&&!cameraMoving;controls.enableDamping=!reduced.matches;
    const controlsChanged=controls.update(dt);
    if(active?.motion&&autoRotate&&!reduced.matches){active.motion(time,dt);moving=true;renderer.shadowMap.needsUpdate=true;}
    renderer.render(scene,camera);
    if(moving||controlsChanged||controls.autoRotate)request();
  }
  function interact(){cameraMoving=false;onInteract?.({id:active?.id||'space',type:'orbit'});request();}
  function keyboard(event){
    if(!['ArrowLeft','ArrowRight','ArrowUp','ArrowDown','+','=','-','0'].includes(event.key))return;
    event.preventDefault();cameraMoving=false;const offset=camera.position.clone().sub(controls.target),spherical=new THREE.Spherical().setFromVector3(offset);
    if(event.key==='ArrowLeft')spherical.theta-=.08;if(event.key==='ArrowRight')spherical.theta+=.08;if(event.key==='ArrowUp')spherical.phi=clamp(spherical.phi-.07,controls.minPolarAngle,controls.maxPolarAngle);if(event.key==='ArrowDown')spherical.phi=clamp(spherical.phi+.07,controls.minPolarAngle,controls.maxPolarAngle);
    if(event.key==='+'||event.key==='=')spherical.radius=Math.max(controls.minDistance,spherical.radius*.92);if(event.key==='-')spherical.radius=Math.min(controls.maxDistance,spherical.radius*1.08);
    camera.position.copy(controls.target).add(new THREE.Vector3().setFromSpherical(spherical));controls.update();if(event.key==='0')resetView();onInteract?.({id:active?.id||'space',type:'keyboard'});request();
  }
  function visibility(){lastTime=0;if(document.hidden){cancelAnimationFrame(raf);raf=0;}else request();}
  function motionPreference(){controls.enableDamping=!reduced.matches;controls.autoRotate=autoRotate&&!reduced.matches;request();}
  function contextLost(event){event.preventDefault();cancelAnimationFrame(raf);raf=0;report(new Error('WebGL context lost'),'renderer',true);}
  function contextRestored(){renderer.shadowMap.needsUpdate=true;request();if(active)onReady?.({id:active.id,source:active.source,canExplode:!!(active.mixer||active.parts.length)});}
  controls.addEventListener('start',interact);controls.addEventListener('change',request);controls.addEventListener('end',request);canvas.addEventListener('keydown',keyboard);canvas.addEventListener('webglcontextlost',contextLost);canvas.addEventListener('webglcontextrestored',contextRestored);
  document.addEventListener('visibilitychange',visibility);reduced.addEventListener('change',motionPreference);
  const resizeObserver=new ResizeObserver(resize);resizeObserver.observe(container);
  const intersectionObserver=new IntersectionObserver(entries=>{inView=entries[0]?.isIntersecting??true;if(!inView){cancelAnimationFrame(raf);raf=0;lastTime=0;}else request();},{threshold:.01});intersectionObserver.observe(container);
  function dispose(){
    if(disposed)return;disposed=true;selection++;cancelAnimationFrame(raf);resizeObserver.disconnect();intersectionObserver.disconnect();controls.dispose();canvas.removeEventListener('keydown',keyboard);canvas.removeEventListener('webglcontextlost',contextLost);canvas.removeEventListener('webglcontextrestored',contextRestored);document.removeEventListener('visibilitychange',visibility);reduced.removeEventListener('change',motionPreference);
    for(const promise of cache.values())promise.then(item=>{item.mixer?.stopAllAction();disposeObject(item.root);}).catch(()=>{});cache.clear();disposeObject(orbits);floor.geometry.dispose();floor.material.dispose();key.shadow.map?.dispose();envTarget.dispose();renderer.dispose();canvas.remove();
  }
  resize();setAutoRotate(false);select('space').catch(()=>{});
  return {select,setExploded,setAutoRotate,resetView,dispose};
}

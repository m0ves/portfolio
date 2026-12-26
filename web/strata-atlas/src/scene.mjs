import * as THREE from "../../../assets/vendor/three/build/three.module.js";
import {LEVELS,TYPE_COLORS,wallSegments,terraceOf} from "./data.mjs";

const H=3.30, BASE=.48, clamp=(n,lo,hi)=>Math.max(lo,Math.min(hi,n));
const boxGeo=new THREE.BoxGeometry(1,1,1),sphereGeo=new THREE.SphereGeometry(1,10,7),cylGeo=new THREE.CylinderGeometry(1,1,1,12),coneGeo=new THREE.ConeGeometry(1,1,10);
const Y=new THREE.Vector3(0,1,0);
function seeded(seed=7){return()=>{seed=(1664525*seed+1013904223)|0;return(seed>>>0)/4294967296}}
function textured(kind,base){
 const c=document.createElement("canvas");c.width=c.height=128;
 const x=c.getContext("2d");x.fillStyle=base;x.fillRect(0,0,128,128);const rng=seeded(kind==="wood"?13:49);
 if(kind==="wood"){for(let y=0;y<128;y++){let n=rng();x.fillStyle=`rgba(${n>.5?"236,211,172":"73,53,35"},${rng()*.1})`;x.fillRect(0,y,128,1)}}
 else{for(let i=0;i<3200;i++){const a=rng()*.055;x.fillStyle=`rgba(${rng()>.52?"255,255,255":"44,52,43"},${a})`;x.fillRect(rng()*128,rng()*128,1+rng()*3,1+rng()*2)}}
 const t=new THREE.CanvasTexture(c);t.colorSpace=THREE.SRGBColorSpace;t.anisotropy=4;return t;
}
function materials(){
 const p=(color,roughness=.8,extra={})=>new THREE.MeshStandardMaterial({color,roughness,...extra});
 return {
  stone:p(0xffffff,.82,{map:textured("stone","#c5c6b8")}),plaster:p(0xf0e7d4,.94),
  slab:p(0x9fa397,.85),stoneLight:p(0xdcd9c9,.74),wood:p(0xffffff,.67,{map:textured("wood","#a07e58")}),
  dark:p(0x3e4b46,.62),black:p(0x28372f,.55),glass:p(0x829a96,.24,{metalness:.18,transparent:true,opacity:.43,depthWrite:false,side:THREE.DoubleSide}),
  grass:p(0x8c9980,.97),leaf:p(0x637b5d,.94),leafLight:p(0x9baa83,.91),leafDark:p(0x536b53,.95),trunk:p(0x746347,.94),
  earth:p(0x8b8b79,.94),walk:p(0xb9b9a7,.96),concrete:p(0xc8c8bc,.96),linen:p(0xe4ddca,.95),fabric:p(0x9ca99a,.9),rug:p(0xc6b49b,.97),metal:p(0x727d73,.37,{metalness:.62}),white:p(0xf1eee1,.63),tile:p(0xb4c5c5,.63),
  room:Object.fromEntries(Object.entries(TYPE_COLORS).map(([k,c])=>[k,p(c,.93)])),highlight:p(0xb46a50,.86)
 };
}
class Batches{
 constructor(parent){this.parent=parent;this.items=new Map()}
 put(geo,mat,x,y,z,sx,sy,sz,ry=0,rx=0){
  if(![x,y,z,sx,sy,sz].every(Number.isFinite)||Math.min(sx,sy,sz)<=0)return;
  const key=geo.uuid+mat.uuid;let b=this.items.get(key);if(!b){b={geo,mat,transforms:[]};this.items.set(key,b)}
  const m=new THREE.Matrix4().compose(new THREE.Vector3(x,y,z),new THREE.Quaternion().setFromEuler(new THREE.Euler(rx,ry,0)),new THREE.Vector3(sx,sy,sz));b.transforms.push(m)
 }
 box(mat,x,y,z,w,h,d,ry=0){this.put(boxGeo,mat,x,y,z,w,h,d,ry)}
 ball(mat,x,y,z,sx,sy,sz){this.put(sphereGeo,mat,x,y,z,sx,sy,sz)}
 cylinder(mat,x,y,z,r,h,rx=0){this.put(cylGeo,mat,x,y,z,r,h,r,0,rx)}
 cone(mat,x,y,z,r,h){this.put(coneGeo,mat,x,y,z,r,h,r)}
 flush(){
  for(const {geo,mat,transforms} of this.items.values()){
   const mesh=new THREE.InstancedMesh(geo,mat,transforms.length);
   transforms.forEach((m,i)=>mesh.setMatrixAt(i,m));mesh.instanceMatrix.needsUpdate=true;
   mesh.castShadow=!mat.transparent;mesh.receiveShadow=!mat.transparent;mesh.computeBoundingSphere();this.parent.add(mesh);
  }
  this.items.clear();
 }
}
const dims=r=>({w:r.x1-r.x0,d:r.z1-r.z0,cx:(r.x0+r.x1)/2,cz:(r.z0+r.z1)/2});
function living(b,m,r){
 const {w,d,cx,cz}=dims(r),x=r.x0+.55,z=r.z0+.5,sofaW=Math.min(3.2,w-1.1),sofaD=.92;
 b.box(m.fabric,x+sofaW/2,.32,z+sofaD/2,sofaW,.38,sofaD);
 b.box(m.fabric,x+sofaW/2,.75,z+.12,sofaW,.56,.24);
 for(const px of [x+.12,x+sofaW-.12])b.box(m.fabric,px,.58,z+sofaD/2,.22,.48,sofaD);
 for(let i=0;i<3;i++){let px=x+(i+.5)*sofaW/3;b.box(m.linen,px,.57,z+.54,sofaW/3-.055,.12,.58)}
 b.box(m.rug,cx,.017,cz,Math.min(w-1.05,3.8),.025,Math.min(d-1.05,2.4));
 b.box(m.wood,cx,.43,cz,1.35,.09,.7);
 for(const dx of [-.49,.49])for(const dz of [-.23,.23])b.box(m.dark,cx+dx,.23,cz+dz,.055,.4,.055);
 b.box(m.wood,r.x1-.67,.38,r.z1-.8,1.05,.48,.44);
 b.box(m.dark,r.x1-.67,.8,r.z1-.78,.80,.49,.055);
 b.box(m.linen,r.x1-1.04,.42,r.z0+1.15,.85,.39,.87);
 b.box(m.linen,r.x1-.65,.77,r.z0+1.15,.19,.54,.87);
}
function kitchen(b,m,r){
 const {w,d,cx,cz}=dims(r),front=r.z1-.32,run=Math.min(w-.35,4.4);
 b.box(m.wood,r.x0+run/2+.18,.45,front,run,.88,.62);
 b.box(m.stoneLight,r.x0+run/2+.18,.93,front,run+.04,.07,.68);
 for(let i=1;i<Math.floor(run/.65);i++)b.box(m.dark,r.x0+.18+i*.65,.47,front-.315,.012,.7,.018);
 b.box(m.dark,r.x0+run-1,.977,front,.6,.025,.47);
 b.box(m.metal,r.x0+1.05,.979,front,.56,.027,.42);
 b.cylinder(m.metal,r.x0+1.05,1.09,front+.18,.021,.22);
 const tw=Math.min(2.0,w*.45),td=Math.min(.85,d*.26);
 b.box(m.wood,cx,.77,cz,tw,.075,td);
 for(const dx of [-tw*.39,tw*.39])for(const dz of [-td*.32,td*.32])b.box(m.dark,cx+dx,.39,cz+dz,.055,.76,.055);
 // Chairs on table's short ends, clear of the counter; paired chair orientation.
 for(const side of [-1,1]){
  const xx=cx+side*(tw/2+.26);
  b.box(m.linen,xx,.45,cz,.43,.09,.45);
  b.box(m.wood,xx+side*.18,.73,cz,.055,.55,.44);
  for(const dx of [-.15,.15])for(const dz of [-.15,.15])b.box(m.dark,xx+dx,.22,cz+dz,.035,.43,.035)
 }
}
function bed(b,m,r){
 const {w,d,cx,cz}=dims(r);
 // Compact room with bed oriented along long axis.
 const bw=Math.min(1.7,(d>=2.6?w:d)-.45),bl=Math.min(2.1,(d>=2.6?d:w)-.5),rot=d>=2.6?0:Math.PI/2;
 const bx=d>=2.6?cx:r.x0+bl/2+.25,bz=d>=2.6?r.z0+bl/2+.30:cz;
 const part=(mat,dx,y,dz,sx,sy,sz)=>b.box(mat,bx+dx*Math.cos(rot)+dz*Math.sin(rot),y,bz-dx*Math.sin(rot)+dz*Math.cos(rot),sx,sy,sz,rot);
 part(m.wood,0,.24,0,bw+.12,.35,bl+.12);
 part(m.linen,0,.47,0,bw,.18,bl);
 part(m.fabric,0,.59,bl*.18,bw-.06,.075,bl*.57);
 for(const side of [-1,1])part(m.white,side*bw*.24,.61,-bl*.29,bw*.42,.13,.47);
 part(m.wood,0,.67,-bl/2-.06,bw+.17,.96,.12);
 if(w>3.1&&d>2.6){b.box(m.wood,r.x1-.34,.72,r.z1-.86,.62,1.44,1.4);b.box(m.dark,r.x1-.66,.84,r.z1-.86,.04,.12,.32)}
}
function bathroom(b,m,r){
 const {w,d,cx,cz}=dims(r); // furnishings oriented within even shallow bath
 const bathW=Math.min(w-.35,1.6),bathD=Math.min(d-.30,.68),bx=r.x0+bathW/2+.14,bz=r.z0+bathD/2+.12;
 b.box(m.white,bx,.29,bz,bathW,.55,bathD);
 b.box(m.tile,bx,.574,bz,bathW-.22,.022,bathD-.18);
 b.box(m.white,r.x1-.45,.47,cz,.75,.70,.47);
 b.box(m.wood,r.x1-.45,.25,cz,.69,.46,.43);
 b.ball(m.white,cx+.35,.34,r.z1-.34,.25,.30,.30);
 b.box(m.white,cx+.35,.55,r.z1-.15,.42,.55,.24)
}
function storage(b,m,r){const {w,d,cx}=dims(r);b.box(m.wood,r.x1-.31,.7,r.z0+d/2,.58,1.4,d-.25);for(let z=r.z0+.65;z<r.z1-.3;z+=.65)b.box(m.dark,r.x1-.62,.8,z,.03,.13,.045);b.box(m.linen,cx,.22,r.z1-.30,Math.min(w-.72,1.3),.40,.45)}
function hall(b,m,r){const {cx}=dims(r);b.box(m.rug,cx,.016,(r.z0+r.z1)/2,Math.min(.95,r.x1-r.x0-.22),.025,r.z1-r.z0-1.1)}
function railing(b,m,z,x0,x1,y=.0){
 b.box(m.dark,(x0+x1)/2,y+1.03,z,x1-x0,.055,.055);
 b.box(m.dark,(x0+x1)/2,y+.08,z,x1-x0,.04,.04);
 const n=Math.ceil((x1-x0)/1.25);
 for(let i=0;i<=n;i++)b.box(m.dark,x0+(x1-x0)*i/n,y+.53,z,.045,1.02,.045);
 // Clear glazed balustrade.
 for(let i=0;i<n;i++)b.box(m.glass,x0+(x1-x0)*(i+.5)/n,y+.51,z,(x1-x0)/n-.055,.88,.018)
}
function terrace(b,m,l){
 const t=terraceOf(l),d=t.depth,z=(t.z0+t.z1)/2,edge=t.z1;
 b.box(m.stoneLight,0,-.10,z,t.width,.2,d);
 // visible joints in large-format exterior paving.
 for(let x=-4.5;x<4.8;x+=.9)b.box(m.slab,x,.012,z,.012,.012,d-.08);
 if(l.level>1){
  railing(b,m,edge-.09,-4.95,4.95);
  for(const side of [-1,1]){
   const xx=side*4.95,dd=d-.16,zc=l.depth/2+dd/2;
   b.box(m.dark,xx,1.03,zc,.055,.055,dd);b.box(m.dark,xx,.08,zc,.04,.04,dd);
   b.box(m.glass,xx,.51,zc,.018,.88,dd-.07);
   b.box(m.dark,xx,.53,l.depth/2+.065,.045,1.02,.045);
  }
 }
 for(const side of [-1,1]){const x=side*4.25;b.box(m.earth,x,.30,z,.82,.59,Math.min(.62,d-.17));b.ball(m.leaf,x,.77,z,.49,.37,.38);b.ball(m.leafLight,x+.12,.87,z-.08,.30,.28,.24)}
 if(d>1.45){b.box(m.wood,-2.05,.45,z,.96,.10,.50);b.box(m.linen,-2.05,.66,z+.18,.9,.42,.16);for(const dx of [-.38,.38])b.box(m.dark,-2.05+dx,.23,z,.04,.43,.35)}
}
function wallBatch(b,m,l,height){for(const s of wallSegments(l)){const len=s.to-s.from,mid=(s.from+s.to)/2;if(s.axis==="x")b.box(m.plaster,mid,height/2,s.fixed,len,height,.13);else b.box(m.plaster,s.fixed,height/2,mid,.13,height,len)}}
function exterior(b,m,l){
 const w=l.width,d=l.depth,sh=H-.25;
 const z=d/2,x=w/2;
 // Sill, head and floor bands frame daylight glazing. Columns align vertically.
 for(const side of [-1,1]){
  const zz=side*z;
  b.box(m.stone,0,sh-.15,zz,w,.30,.30);
  const bays=Math.round(w/2);
  for(let i=0;i<=bays;i++)b.box(m.stoneLight,-w/2+w*i/bays,sh/2,zz,.24,sh,.34);
  for(let i=0;i<bays;i++){
   const px=-w/2+w*(i+.5)/bays,gap=w/bays-.24;
   const access=(side===1&&i===2)||(side===-1&&i===Math.floor(bays/2));
   const sill=access?.035:.44,head=sh-.30;
   b.box(m.stone,px,sill/2,zz,gap,sill,.28);
   b.box(m.glass,px,(sill+head)/2,zz,gap,head-sill,.029);
   b.box(m.dark,px,(sill+head)/2,zz,.037,head-sill,.062);
   if(access)b.box(m.metal,px+.12,1.05,zz+side*.046,.035,.16,.045);
   // Solar screen to the west front, varied but repeated throughout the stack.
   if(side===1&&i<2)for(let k=0;k<4;k++)b.box(m.wood,px-gap*.38+k*gap*.245,sh/2,zz+.20,.063,sh-.55,.16);
  }
  const xx=side*x;
  b.box(m.stone,xx,.22,0,.28,.44,d);
  b.box(m.stone,xx,sh-.15,0,.30,.30,d);
  const dbays=4;
  for(let j=0;j<=dbays;j++)b.box(m.stoneLight,xx,sh/2,-d/2+d*j/dbays,.35,sh,.24);
  for(let j=0;j<dbays;j++){
   const zz=-d/2+d*(j+.5)/dbays,gap=d/dbays-.24;
   b.box(m.glass,xx,(.44+sh-.3)/2,zz,.028,sh-.74,gap);
   b.box(m.dark,xx,(.44+sh-.3)/2,zz,.06,sh-.74,.037);
   if(j===0)b.box(m.stone,xx,sh/2,zz,.27,sh-.45,gap-.1);
  }
 }
 // Eaves + shadow line.
 b.box(m.stoneLight,0,H-.075,0,w+.28,.15,d+.28);
 b.box(m.dark,0,H-.19,0,w+.29,.04,d+.29);
}
function tree(b,m,x,z,h,seed){
 const rnd=seeded(seed);b.cylinder(m.trunk,x,h*.30,z,.095,h*.60);
 for(let i=0;i<8;i++){const ang=rnd()*Math.PI*2,r=rnd()*h*.21,hh=h*(.50+rnd()*.40);b.ball([m.leaf,m.leafLight,m.leafDark][i%3],x+Math.cos(ang)*r,hh,z+Math.sin(ang)*r,h*(.18+rnd()*.09),h*.20,h*.20)}
}
function makeEnvironment(scene,m){
 const group=new THREE.Group();scene.add(group);const b=new Batches(group);
 b.box(m.earth,0,-.24,.5,20.5,.48,15.2);
 b.box(m.grass,0,.025,.5,20.0,.07,14.7);
 b.box(m.walk,0,.08,6.85,18.6,.12,1.12);
 b.box(m.walk,8.35,.08,.2,.96,.12,12.4);
 b.box(m.slab,0,.22,0,15.65,.43,10.38);
 b.box(m.stoneLight,0,.445,0,15.85,.13,10.55);
 // Detached circulation volume on north side, a visual schematic core.
 b.box(m.stoneLight,.75,4.66,-5.43,2.45,8.9,1.83);
 b.box(m.wood,.75,4.67,-6.38,1.85,8.55,.09);
 for(let i=0;i<13;i++)b.box(m.dark,-.16+i*.147,4.67,-6.46,.045,8.55,.10);
 b.box(m.stoneLight,.75,9.12,-5.45,2.77,.16,2.10);
 b.box(m.stoneLight,.75,BASE+H*2-.08,-4.23,1.95,.16,.70);
 for(const [x,z,h,seed] of [[-8.5,-4.6,3.1,10],[-8.75,4.8,2.7,30],[8.65,-4.5,3.6,42],[8.5,4.9,3.4,88],[-5.7,6.9,1.82,91]])tree(b,m,x,z,h,seed);
 for(let i=0;i<8;i++){const x=-9.2+i*.61;b.ball(m.leaf,x,.35,-6.4,.33,.32,.4)}
 b.box(m.wood,6.5,.47,6.85,2.2,.09,.52);for(const xx of [5.65,7.35])b.box(m.dark,xx,.28,6.85,.12,.38,.42);
 b.flush();return group;
}
function makeLevel(scene,m,l){
 const root=new THREE.Group();root.name=l.id;root.position.y=BASE+(l.level-1)*H;scene.add(root);
 const makeGroup=()=>{const p=new THREE.Group();root.add(p);return p};
 const common=makeGroup(),facade=makeGroup(),fullWalls=makeGroup(),lowWalls=makeGroup(),rooms=makeGroup();
 const a=new Batches(common),f=new Batches(facade),fw=new Batches(fullWalls),lw=new Batches(lowWalls);
 a.box(m.stoneLight,0,-.11,0,l.width+.12,.22,l.depth+.12);
 a.box(m.slab,0,-.235,0,l.width+.03,.045,l.depth+.03);
 terrace(a,m,l);
 exterior(f,m,l);
 wallBatch(fw,m,l,H-.30);wallBatch(lw,m,l,.57);
 const picks=[];
 for(const r of l.rooms){
  const {w,d,cx,cz}=dims(r);
  const floor=new THREE.Mesh(boxGeo,m.room[r.type]);floor.name=r.id;floor.position.set(cx,.006,cz);floor.scale.set(w-.022,.022,d-.022);floor.userData.room=r.id;floor.receiveShadow=true;rooms.add(floor);picks.push(floor);
  ({living,kitchen,bed,bath:bathroom,utility:storage,hall}[r.type]||hall)(a,m,r);
 }
 // Cutaway perimeter outline supports reading of floor shape without hiding furniture.
 for(const s of [-1,1]){
  lw.box(m.stoneLight,0,.16,s*l.depth/2,l.width,.32,.20);
  lw.box(m.stoneLight,s*l.width/2,.16,0,.2,.32,l.depth);
 }
 for(const v of [a,f,fw,lw])v.flush();
 return {l,root,facade,fullWalls,lowWalls,picks};
}
export function createScene({host,stage,onRoom,onLevel,onFrame}){
 const renderer=new THREE.WebGLRenderer({antialias:true,alpha:false,powerPreference:"high-performance"});
 renderer.outputColorSpace=THREE.SRGBColorSpace;
 renderer.toneMapping=THREE.ACESFilmicToneMapping;renderer.toneMappingExposure=1.30;
 renderer.shadowMap.enabled=true;renderer.shadowMap.type=THREE.PCFShadowMap;
 renderer.setClearColor(0xd6d9cd,1);renderer.setPixelRatio(Math.min(window.devicePixelRatio||1,1.55));
 host.appendChild(renderer.domElement);
 const scene=new THREE.Scene();scene.background=new THREE.Color(0xd6d9cd);
 const m=materials(),environment=makeEnvironment(scene,m),floorGroups=LEVELS.map(l=>makeLevel(scene,m,l));
 const roof=new THREE.Group();scene.add(roof);const rb=new Batches(roof),top=LEVELS[2],ry=BASE+H*3;
 rb.box(m.stoneLight,0,ry+.07,0,top.width+.40,.25,top.depth+.40);
 rb.box(m.slab,0,ry+.22,0,top.width-.15,.09,top.depth-.15);
 for(const s of [-1,1]){rb.box(m.stoneLight,0,ry+.37,s*(top.depth/2-.09),top.width,.32,.19);rb.box(m.stoneLight,s*(top.width/2-.09),ry+.37,0,.19,.32,top.depth)}
 rb.box(m.stoneLight,2.9,ry+.65,-1.7,3.0,.83,1.25);
 for(let i=0;i<7;i++)rb.box(m.dark,1.68+i*.40,ry+.74,-1.055,.23,.26,.05);
 rb.flush();
 const ground=new THREE.Mesh(new THREE.PlaneGeometry(200,200),new THREE.MeshStandardMaterial({color:0xc2c7ba,roughness:1}));ground.rotation.x=-Math.PI/2;ground.position.y=-.49;ground.receiveShadow=true;scene.add(ground);
 const hemi=new THREE.HemisphereLight(0xfff3dc,0x899f90,1.7);scene.add(hemi);
 const sun=new THREE.DirectionalLight(0xffe6c6,3.2);sun.position.set(-14,28,20);sun.castShadow=true;
 sun.shadow.mapSize.set(1024,1024);sun.shadow.camera.left=-15;sun.shadow.camera.right=15;sun.shadow.camera.top=17;sun.shadow.camera.bottom=-17;sun.shadow.camera.near=1;sun.shadow.camera.far=70;sun.shadow.bias=-.00015;sun.shadow.normalBias=.035;scene.add(sun,sun.target);
 const fill=new THREE.DirectionalLight(0xc7d9e8,.75);fill.position.set(13,10,-16);scene.add(fill);
 const camera=new THREE.OrthographicCamera(-1,1,1,-1,.1,180),ray=new THREE.Raycaster(),ndc=new THREE.Vector2();
 let mode="building",level="garden",room="living",angle=.67,elevation=.62,zoom=1,frame=0,pending=0,disposed=false,sized=false;
 let target=new THREE.Vector3(),pointer=null,observer,oldW=0,oldH=0;
 const arrow=stage.querySelector(".compass svg");
 function layout(){
  const rect=stage.getBoundingClientRect();if(rect.width<2||rect.height<2){sized=false;return false}
  sized=true;const w=Math.round(rect.width),h=Math.round(rect.height),aspect=w/h;
  const baseHeight=(mode==="building"?22.5:15.5)/zoom;
  // A portrait viewport must retain the full width of the building/plan.
  const height=Math.max(baseHeight,(mode==="building"?27:16.5)/aspect/zoom);
  camera.left=-height*aspect/2;camera.right=height*aspect/2;camera.top=height/2;camera.bottom=-height/2;camera.updateProjectionMatrix();if(w!==oldW||h!==oldH){renderer.setSize(w,h,false);oldW=w;oldH=h}return true;
 }
 function positionCamera(){
  const y=mode==="building"?4.3:BASE+(LEVELS.find(x=>x.id===level).level-1)*H+.04;
  target.set(0,y,mode==="building"?.6:.35);
  const r=45,c=Math.cos(elevation);
  camera.position.set(target.x+Math.sin(angle)*c*r,target.y+Math.sin(elevation)*r,target.z+Math.cos(angle)*c*r);camera.lookAt(target);camera.updateMatrixWorld();
  const from=target.clone().project(camera),to=target.clone().add(new THREE.Vector3(0,0,-1)).project(camera);
  if(arrow)arrow.style.transform=`rotate(${Math.atan2((to.x-from.x)*oldW,(to.y-from.y)*oldH)*180/Math.PI}deg)`;
 }
 function draw(){
  pending=0;if(disposed||document.hidden||!sized)return;
  positionCamera();
  const t=performance.now();renderer.render(scene,camera);frame++;
  stage.dataset.frames=String(frame);stage.dataset.triangles=String(renderer.info.render.triangles);stage.dataset.drawCalls=String(renderer.info.render.calls);stage.dataset.submitMs=(performance.now()-t).toFixed(2);stage.dataset.mode=mode;stage.dataset.level=level;stage.dataset.room=room;
  if(frame===1)onFrame?.({triangles:renderer.info.render.triangles,drawCalls:renderer.info.render.calls});
 }
 function request(){if(!pending&&!disposed&&!document.hidden)pending=requestAnimationFrame(draw)}
 function setView(next){
  const change=mode!==next.mode,levelChange=level!==next.level;mode=next.mode;level=next.level;room=next.room;
  if(change||levelChange){angle=mode==="building"?.67:.46;elevation=mode==="building"?.62:.98;zoom=1}
  for(const g of floorGroups){
   const active=g.l.id===level;g.root.visible=mode==="building"||active;g.facade.visible=g.fullWalls.visible=mode==="building";g.lowWalls.visible=mode==="floor";g.picks.forEach(p=>{p.material=mode==="floor"&&active&&p.userData.room===room?m.highlight:m.room[g.l.rooms.find(x=>x.id===p.userData.room).type]})
  }
  roof.visible=environment.visible=ground.visible=mode==="building";
  if(layout())request();
 }
 function adjust(type){
  if(type==="in")zoom=clamp(zoom*1.14,.68,2.5);
  else if(type==="out")zoom=clamp(zoom/1.14,.68,2.5);
  else if(type==="reset"){zoom=1;angle=mode==="building"?.67:.46;elevation=mode==="building"?.62:.98}
  else if(type==="left")angle-=.20;
  else if(type==="right")angle+=.20;
  else if(type==="up")elevation=clamp(elevation+.15,.25,1.46);
  else if(type==="down")elevation=clamp(elevation-.15,.25,1.46);
  if(layout())request()
 }
 function pointerDown(e){
  if(e.target.closest("button")||e.button!==0||!e.isPrimary||pointer)return;pointer={id:e.pointerId,x:e.clientX,y:e.clientY,a:angle,b:elevation,moved:false};stage.setPointerCapture?.(e.pointerId)
 }
 function pointerMove(e){
  if(!pointer||e.pointerId!==pointer.id)return;const dx=e.clientX-pointer.x,dy=e.clientY-pointer.y;
  if(Math.abs(dx)+Math.abs(dy)>5){pointer.moved=true;stage.classList.add("dragging");angle=pointer.a-dx*.008;elevation=clamp(pointer.b+dy*.005,.25,1.46);request()}
 }
 function pointerUp(e){
  if(!pointer||e.pointerId!==pointer.id)return;const moved=pointer.moved;pointer=null;stage.classList.remove("dragging");
  if(moved)return;const r=renderer.domElement.getBoundingClientRect();ndc.set((e.clientX-r.left)/r.width*2-1,-((e.clientY-r.top)/r.height)*2+1);ray.setFromCamera(ndc,camera);
  if(mode==="floor"){const group=floorGroups.find(x=>x.l.id===level);const hit=ray.intersectObjects(group.picks,false)[0];if(hit)onRoom?.(hit.object.userData.room)}
 }
 function pointerCancel(e){if(pointer&&e.pointerId!==pointer.id)return;pointer=null;stage.classList.remove("dragging")}
 function key(e){if(e.target!==stage)return;const map={ArrowLeft:"left",ArrowRight:"right",ArrowUp:"up",ArrowDown:"down","+":"in","=":"in","-":"out",Home:"reset"};if(map[e.key]){e.preventDefault();adjust(map[e.key])}}
 function visible(){if(!document.hidden){if(layout())request()}}
 const eventMap=[["pointerdown",pointerDown],["pointermove",pointerMove],["pointerup",pointerUp],["pointercancel",pointerCancel],["lostpointercapture",pointerCancel],["keydown",key]];
 for(const [ev,fn] of eventMap)stage.addEventListener(ev,fn);
 document.addEventListener("visibilitychange",visible);
 const resize=()=>{if(layout())request()};if("ResizeObserver" in window){observer=new ResizeObserver(resize);observer.observe(stage)}else window.addEventListener("resize",resize);setView({mode,level,room});
 // Explicitly report context loss and restore fallback rather than pretending 3D works.
 renderer.domElement.addEventListener("webglcontextlost",e=>{e.preventDefault();if(disposed)return;disposed=true;stage.dispatchEvent(new CustomEvent("strata-context-lost"))});
 return {setView,adjust,dispose(){disposed=true;if(pending)cancelAnimationFrame(pending);observer?.disconnect();window.removeEventListener("resize",resize);document.removeEventListener("visibilitychange",visible);for(const [ev,fn] of eventMap)stage.removeEventListener(ev,fn);scene.traverse(o=>{if(o.isInstancedMesh)o.dispose?.()});
 for(const material of [...Object.values(m).filter(x=>x.isMaterial),...Object.values(m.room)]){material.map?.dispose();material.dispose()}
 ground.geometry.dispose();ground.material.dispose();
 renderer.dispose();renderer.forceContextLoss();renderer.domElement.remove()}};
}

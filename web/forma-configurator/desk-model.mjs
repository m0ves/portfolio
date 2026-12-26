import * as THREE from '../../assets/vendor/three/build/three.module.js';
import { RoundedBoxGeometry } from '../../assets/vendor/three/addons/geometries/RoundedBoxGeometry.js';
import { normalize, WOODS, FRAMES, HEIGHT, TOP_THICKNESS } from './config.mjs';

// Keep implementation references off serializable Three.js userData (GLTF extras).
const materialsByDesk=new WeakMap();
// World axes in metres: x = left/right, y = floor/up, z = back/front.
// All pieces are independent objects in an assembled group. Intended contact at joints
// is a visual approximation, not fit/strength or manufacturing validation.
export function createDesk(input, grain=null) {
  const c=normalize(input), w=c.width/1000,d=c.depth/1000,h=HEIGHT/1000, t=TOP_THICKNESS/1000;
  const root=new THREE.Group();root.name='FORMA_System01';
  const geometryCache=new Map();
  const mat=(color,roughness,metalness=0,texture=null)=>new THREE.MeshStandardMaterial({color,roughness,metalness,map:texture});
  const wood=WOODS[c.wood], frame=FRAMES[c.frame];
  const face=mat(wood.color,wood.roughness,0,grain);
  const edge=mat(wood.edge,wood.roughness+.04,0,grain);
  if(grain){face.bumpMap=grain;face.bumpScale=.00014;edge.bumpMap=grain;edge.bumpScale=.00010;}
  const woodMats=[edge,edge,face,edge,edge,edge];
  const metal=mat(frame.color,frame.roughness,.24);
  const accent=mat(new THREE.Color(frame.color).multiplyScalar(.7),.48,.3);
  const plastic=mat('#292c28',.69,.04);
  const boltMat=mat('#72756f',.28,.75);
  const slotMat=mat('#2a2e27',.65,0);
  materialsByDesk.set(root,{face,edge,metal,accent,all:[face,edge,metal,accent,plastic,boltMat,slotMat]});
  const groups={top:new THREE.Group(),supports:new THREE.Group(),beam:new THREE.Group(),hardware:new THREE.Group(),modules:new THREE.Group()};
  for(const [name,g] of Object.entries(groups)){g.name=name;root.add(g);}
  function box(group,name,sx,sy,sz,x,y,z,material,radius=0){
    const key=[sx,sy,sz,radius].join(':');
    if(!geometryCache.has(key))geometryCache.set(key,radius>0?new RoundedBoxGeometry(sx,sy,sz,2,radius):new THREE.BoxGeometry(sx,sy,sz));
    const o=new THREE.Mesh(geometryCache.get(key),material);o.name=name;o.position.set(x,y,z);o.castShadow=true;o.receiveShadow=true;group.add(o);return o;
  }
  function screw(group,name,x,y,z,axis='y'){
    const k='screw';
    if(!geometryCache.has(k))geometryCache.set(k,new THREE.CylinderGeometry(.0045,.0045,.0035,16));
    const o=new THREE.Mesh(geometryCache.get(k),boltMat);o.name=name;o.position.set(x,y,z);
    if(axis==='z')o.rotation.x=Math.PI/2;if(axis==='x')o.rotation.z=Math.PI/2;
    o.castShadow=true;o.receiveShadow=true;group.add(o);
    // small recessed slot graphic on screw head with proper normal orientation
    if(axis==='y')box(group,name+'_slot',.0045,.0006,.001,x,y-.002,z,slotMat);
    return o;
  }
  const xSupport=w/2-.105,zSupport=d/2-.105;
  const top=box(groups.top,'Desktop',w,t,d,0,h-t/2,0,woodMats,.006);
  const railHeight=h-t-.028;
  const yPad=.008;
  for (const [i,s] of [-1,1].entries()){
    const x=s*xSupport;
    const support=new THREE.Group();support.name=i===0?'Support_L':'Support_R';groups.supports.add(support);
    if(c.base==='portal'){
      for(const [j,zsign] of [-1,1].entries()){
        const z=zsign*zSupport;
        box(support,'Portal_leg_'+j,.048,railHeight-yPad,.048,x,(railHeight+yPad)/2,z,metal,.003);
        box(groups.hardware,`Foot_pad_${i}_${j}`,.054,.008,.054,x,.004,z,plastic,.002);
        box(support,'Leg_collar_'+j,.050,.016,.050,x,.020,z,accent,.002);
      }
      box(support,'Portal_upper_rail',.052,.049,d-.162,x,railHeight-.001,0,metal,.003);
    }else{
      box(support,'Central_column',.075,railHeight-.043,.063,x,(railHeight+.043)/2,0,metal,.004);
      box(support,'Foot_profile',.064,.041,d-.095,x,.031,0,metal,.006);
      box(support,'Foot_cap_front',.065,.039,.018,x,.031,(d-.095)/2-.007,accent,.003);
      box(support,'Foot_cap_back',.065,.039,.018,x,.031,-(d-.095)/2+.007,accent,.003);
      for(const z of [-1,1].map(s=>s*(d/2-.092)))box(groups.hardware,'Level_pad',.066,.011,.073,x,.0055,z,plastic,.003);
      box(support,'T_upper_rail',.072,.048,d-.16,x,railHeight-.001,0,metal,.004);
      box(support,'Column_flange',.108,.008,.100,x,.052,0,accent,.002);
    }
    for(const zsign of [-1,1]){
      const z=zsign*(d/2-.145);
      box(groups.hardware,'Desktop_mount_plate',.092,.006,.105,x,h-t-.003,z,accent,.0015);
      for(const xx of [-1,1])for(const zz of [-1,1])screw(groups.hardware,'Mount_screw',x+xx*.032,h-t-.008,z+zz*.038);
    }
  }
  box(groups.beam,'Tie_profile',2*xSupport-.046,.043,.043,0,railHeight-.049,-d*.13,metal,.003);
  for(const s of [-1,1]){
    box(groups.beam,'Tie_end_bracket',.009,.070,.075,s*(xSupport-.025),railHeight-.048,-d*.13,accent,.001);
  }
  if(c.modules.includes('riser')){
    const g=new THREE.Group();g.name='riser';groups.modules.add(g);
    const depth=.23, width=.76, z=-d/2+.172;
    box(g,'Riser_top',width,.022,depth,0,h+.100,z,woodMats,.005);
    for(const s of [-1,1]){
      const x=s*.307;
      box(g,'Riser_leg',.033,.087,.164,x,h+.044,z,metal,.003);
      box(g,'Riser_pad',.038,.003,.17,x,h+.0015,z,plastic,.001);
      box(g,'Riser_mount',.080,.004,.161,x,h+.087,z,accent,.001);
    }
  }
  if(c.modules.includes('tray')){
    const g=new THREE.Group();g.name='tray';groups.modules.add(g);
    const tw=Math.min(.91,w-.32),tz=-d*.31,ty=h-t-.100,td=.116;
    // Open wire-bottom folded tray, with visible rails/slots rather than fake texture perforations.
    for(const s of [-1,1])box(g,'Tray_lip',tw,.056,.008,0,ty+.023,tz+s*td/2,metal,.002);
    for(let i=0;i<Math.floor(tw/.035);i++){
      const tx=-tw/2+.0175+i*.035;
      box(g,'Tray_rib',.016,.005,td,tx,ty,tz,metal,.001);
    }
    for(const s of [-1,1]){
      box(g,'Tray_end_plate',.007,.056,td,s*(tw/2-.002),ty+.024,tz,metal,.002);
      const x=s*(tw/2-.055),rearLipZ=tz-td/2;
      // Nominal contact: hanger bottom meets rear lip top; hanger top meets
      // mounting plate underside, plate top meets the underside of the desktop.
      const hangerBottom=ty+.051,hangerTop=h-t-.005;
      box(g,'Tray_hanger',.023,hangerTop-hangerBottom,.009,x,(hangerTop+hangerBottom)/2,rearLipZ,accent,.001);
      box(g,'Tray_mount',.046,.005,.046,x,h-t-.0025,rearLipZ,metal,.001);
    }
  }
  if(c.modules.includes('drawer')){
    const g=new THREE.Group();g.name='drawer';groups.modules.add(g);
    const x=w*.225,z=d*.16,y=h-t-.061;
    box(g,'Drawer_body',.320,.073,.260,x,y,z,metal,.005);
    box(g,'Drawer_front',.326,.078,.012,x,y,z+.133,accent,.004);
    box(g,'Drawer_pull',.125,.012,.017,x,y-.014,z+.146,plastic,.004);
    for(const s of [-1,1]){
      // Side runners touch the drawer's nominal 320-mm body and the desktop
      // underside. Shorter than the box, so they do not intersect the front panel.
      box(g,'Drawer_shelf_runner',.012,.040,.248,x+s*.166,h-t-.020,z,accent,.001);
    }
  }
  // Bounds measured from actual geometry, used by verification and UI diagnostic attributes.
  root.updateMatrixWorld(true);
  const deskBox=new THREE.Box3().setFromObject(top);
  const wholeBox=new THREE.Box3().setFromObject(root);
  root.userData.dimensions={
    width:deskBox.max.x-deskBox.min.x,
    depth:deskBox.max.z-deskBox.min.z,
    floor:wholeBox.min.y,
    tableHeight:deskBox.max.y,
    topThickness:deskBox.max.y-deskBox.min.y,
    fullHeight:wholeBox.max.y
  };
  root.userData.options=[...c.modules];
  return root;
}
// Finish-only edits must preserve every mesh, geometry and texture reference.
// Geometry dimensions are controlled separately by createDesk.
export function applyDeskFinish(root,input) {
  const c=normalize(input),wood=WOODS[c.wood],frame=FRAMES[c.frame],m=materialsByDesk.get(root);
  if(!m)throw new Error('Desk materials are unavailable');
  m.face.color.set(wood.color);m.face.roughness=wood.roughness;
  m.edge.color.set(wood.edge);m.edge.roughness=wood.roughness+.04;
  m.metal.color.set(frame.color);m.metal.roughness=frame.roughness;
  m.accent.color.set(frame.color).multiplyScalar(.7);
  return root;
}
export function disposeDesk(root) {
  const geometries=new Set(),materials=new Set(materialsByDesk.get(root)?.all||[]);
  root.traverse(o=>{if(o.isMesh){geometries.add(o.geometry);for(const m of Array.isArray(o.material)?o.material:[o.material])materials.add(m);}});
  for(const g of geometries)g.dispose();
  for(const m of materials)m.dispose();
  materialsByDesk.delete(root);
}

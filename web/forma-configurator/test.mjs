import {test} from 'node:test';
import assert from 'node:assert/strict';
import * as THREE from '../../assets/vendor/three/build/three.module.js';
import { WIDTHS,DEPTHS,WOODS,FRAMES,BASES,MODULES,HEIGHT,createDefault,normalize,validate,derive,fromURL,toURL,billOfMaterials,exportConfiguration,importConfiguration,billCSV } from './config.mjs';
import {createDesk,disposeDesk} from './desk-model.mjs';
import {makeDiagram} from './preview.mjs';

const near=(a,b,tol=1e-5)=>assert.ok(Math.abs(a-b)<=tol,`${a} vs ${b}`);
const options=Object.keys(MODULES);
const configurations=[];
for(const width of WIDTHS)for(const depth of DEPTHS)for(const wood of Object.keys(WOODS))for(const frame of Object.keys(FRAMES))for(const base of Object.keys(BASES))for(let mask=0;mask<8;mask++){
  configurations.push({width,depth,wood,frame,base,modules:options.filter((_,i)=>mask&(1<<i))});
}
test('Every 1,440 supported combinations validate with integer nonnegative BOM and exact independent sum',()=>{
  assert.equal(configurations.length,1440);
  for(const c of configurations){
    assert.equal(validate(c),null);
    const b=billOfMaterials(c);
    assert.ok(b.items.every(x=>Number.isSafeInteger(x.unitPrice)&&x.unitPrice>=0&&x.quantity>=1));
    assert.equal(b.total,b.items.reduce((s,x)=>s+x.quantity*x.unitPrice,0));
    assert.equal(b.items.length,4+c.modules.length);
    assert.deepEqual(b.items.slice(4).map(x=>x.id),c.modules);
    assert.ok(b.demonstrationPrices);
  }
});
test('Every config round trips through export/import and URL; derived estimate not trusted',()=>{
  for(const c of configurations){
    const exported=exportConfiguration(c);exported.estimate.total=1;
    assert.deepEqual(importConfiguration(JSON.stringify(exported)),c);
    assert.deepEqual(fromURL(toURL(c,'https://example.invalid/portfolio/web/forma-configurator/')),c);
  }
});
test('Malformed and prototype keys rejected; normalization safe for invalid deep values',()=>{
  assert.ok(validate({width:1400}));
  for(const key of ['__proto__','toString','constructor','<script>']){
    const c={...createDefault(),wood:key};
    assert.ok(validate(c));
    assert.equal(normalize(c).wood,'walnut');
  }
  assert.throws(()=>importConfiguration('{'));
  assert.throws(()=>importConfiguration(JSON.stringify({schema:'forma-kit/v1',configuration:{...createDefault(),modules:['riser','riser']}})));
  assert.throws(()=>importConfiguration(JSON.stringify({schema:'wrong',configuration:createDefault()})));
  assert.throws(()=>importConfiguration(JSON.stringify({schema:'forma-kit/v1',configuration:{...createDefault(),extra:'x'}})));
  assert.throws(()=>importConfiguration(JSON.stringify({schema:'forma-kit/v1',configuration:{...createDefault(),width:1201}})));
  assert.throws(()=>importConfiguration('x'.repeat(65537)));
  const bad=fromURL('https://x.invalid/?w=NaN&d=3&surface=constructor&metal=toString&base=else&kit=bad');
  assert.equal(bad.width,1400);assert.equal(bad.depth,750);assert.equal(bad.wood,'walnut');assert.equal(bad.frame,'graphite');assert.equal(bad.base,'portal');assert.deepEqual(bad.modules,[]);
});
test('Independent price reference, area and total',()=>{
  const standard=derive(createDefault());
  // 1.05m² x 16900 = 17745 → 17700, 2x7250, beam 2100, hardware 1050, riser 4600, tray 2450.
  assert.equal(standard.bill.total,42400);near(standard.area,1.05);assert.equal(standard.size,'1400 × 750 × 740 мм');
  assert.equal(billOfMaterials({...createDefault(),modules:[]}).total,35350);
  assert.equal(billOfMaterials({...createDefault(),wood:'ash'}).total,35200);
});
test('Fifty-six representative actual Three.js assemblies have measured dimensions, distinct optional groups and floor contacts',()=>{
  const reps=[];
  for(const w of WIDTHS)for(const d of DEPTHS)for(const b of Object.keys(BASES))for(const mods of [[],options])reps.push({...createDefault(),width:w,depth:d,base:b,modules:mods});
  for(const wood of Object.keys(WOODS))for(const frame of Object.keys(FRAMES))reps.push({...createDefault(),wood,frame});
  for(let mask=0;mask<7;mask++)reps.push({...createDefault(),modules:options.filter((_,i)=>mask&(1<<i))});
  assert.equal(reps.length,56);
  let minTriangles=Infinity,maxTriangles=0;
  for(const c of reps){
    const g=createDesk(c);
    const top=g.getObjectByName('Desktop');const measured=new THREE.Box3().setFromObject(top);
    near(measured.max.x-measured.min.x,c.width/1000);near(measured.max.z-measured.min.z,c.depth/1000);near(measured.max.y,HEIGHT/1000);near(measured.max.y-measured.min.y,.03);
    const box=new THREE.Box3().setFromObject(g);
    near(box.min.y,0);assert.ok(box.max.y<=.86);
    assert.deepEqual(g.getObjectByName('modules').children.map(x=>x.name),c.modules);
    assert.ok(g.getObjectByName('Support_L')&&g.getObjectByName('Support_R'));
    const supportBox=new THREE.Box3().setFromObject(g.getObjectByName('supports'));
    assert.ok(supportBox.max.x<=measured.max.x&&supportBox.min.x>=measured.min.x);
    assert.ok(supportBox.max.z<=measured.max.z&&supportBox.min.z>=measured.min.z);
    const hardware=new THREE.Box3().setFromObject(g.getObjectByName('hardware'));near(hardware.min.y,0);
    if(c.modules.includes('riser')){
      const rb=new THREE.Box3().setFromObject(g.getObjectByName('riser'));near(rb.min.y,.74);
      assert.ok(rb.max.x<measured.max.x&&rb.min.x>measured.min.x&&rb.max.z<measured.max.z&&rb.min.z>measured.min.z);
    }
    if(c.modules.includes('drawer')){
      const db=new THREE.Box3().setFromObject(g.getObjectByName('drawer'));
      assert.ok(db.max.y<measured.min.y+.005 && db.min.x>=measured.min.x&&db.max.x<=measured.max.x&&db.min.z>=measured.min.z&&db.max.z<=measured.max.z);
    }
    let tris=0;g.traverse(o=>{if(o.isMesh){const a=o.geometry.getAttribute('position');assert.ok(a.count>0);for(const n of a.array)assert.ok(Number.isFinite(n));tris+=(o.geometry.index?.count||a.count)/3;}});
    minTriangles=Math.min(tris,minTriangles);maxTriangles=Math.max(tris,maxTriangles);
    disposeDesk(g);
  }
  console.log(`Geometry triangles per assembly: ${minTriangles}–${maxTriangles}.`);
});
test('Actual default geometry visual material and topology change; diagram keeps correct dimensions',()=>{
  const a=createDesk(createDefault());
  const b=createDesk({...createDefault(),width:2000,wood:'ash',frame:'chalk',base:'central',modules:['drawer']});
  assert.notEqual(a.getObjectByName('Desktop').material[2].color.getHex(),b.getObjectByName('Desktop').material[2].color.getHex());
  assert.ok(a.getObjectByName('Portal_leg_0'));assert.ok(b.getObjectByName('Central_column'));
  assert.ok(a.getObjectByName('riser')&&!b.getObjectByName('riser')&&b.getObjectByName('drawer'));
  assert.ok(makeDiagram({...createDefault(),width:2000,depth:650}).includes('2000 мм'));
  assert.ok(billCSV(createDefault()).startsWith('\uFEFF'));
  assert.ok(billCSV(createDefault()).includes('"42400"'));
  disposeDesk(a);disposeDesk(b);
});

test('All 160 distinct desk geometries have connected nominal module joints and bounded separations',()=>{
  const geometryOptions=[];
  for(const w of WIDTHS)for(const d of DEPTHS)for(const base of Object.keys(BASES))for(let mask=0;mask<8;mask++){
    geometryOptions.push({...createDefault(),width:w,depth:d,base,modules:options.filter((_,i)=>mask&(1<<i))});
  }
  assert.equal(geometryOptions.length,160);
  const aabb=o=>new THREE.Box3().setFromObject(o);
  const get=(g,name)=>{const a=[];g.traverse(x=>{if(x.name===name)a.push(x)});return a;};
  const overlaps=(a,b,k)=>Math.min(a.max[k],b.max[k])-Math.max(a.min[k],b.min[k]);
  const positive=(a,b,axes)=>axes.every(k=>overlaps(a,b,k)>1e-5);
  let minFrontGap=Infinity,minHardGap=Infinity;
  for(const c of geometryOptions){
    const g=createDesk(c),desktop=aabb(g.getObjectByName('Desktop')),outer=aabb(g);
    near(outer.min.y,0);near(outer.max.y,c.modules.includes('riser')?.851:.74);
    const modules=g.getObjectByName('modules');
    // Each distinct option must fit within desktop plan. The optional module solids
    // are visual parts, not a certified load, screw, or tolerance design.
    for(const m of modules.children){
      const b=aabb(m);
      assert.ok(b.min.x>=desktop.min.x-1e-5&&b.max.x<=desktop.max.x+1e-5&&b.min.z>=desktop.min.z-1e-5&&b.max.z<=desktop.max.z+1e-5,m.name);
    }
    for(let i=0;i<modules.children.length;i++)for(let j=i+1;j<modules.children.length;j++){
      const a=aabb(modules.children[i]),b=aabb(modules.children[j]);
      assert.ok(!positive(a,b,['x','y','z']),modules.children[i].name+' vs '+modules.children[j].name);
    }
    if(c.modules.includes('tray')){
      const halves=get(g,'Tray_lip').map(aabb).sort((a,b)=>a.min.z-b.min.z),rear=halves[0];
      const hangers=get(g,'Tray_hanger').map(aabb),mounts=get(g,'Tray_mount').map(aabb);
      assert.equal(hangers.length,2);assert.equal(mounts.length,2);
      for(let i=0;i<2;i++){
        const a=hangers[i],m=mounts[i];
        near(a.min.y,rear.max.y);assert.ok(positive(a,rear,['x','z']),'hanger touches rear lip');
        near(a.max.y,m.min.y);assert.ok(positive(a,m,['x','z']),'hanger touches mount');
        near(m.max.y,desktop.min.y);assert.ok(positive(m,desktop,['x','z']),'mount touches underside');
      }
    }
    if(c.modules.includes('drawer')){
      const body=aabb(g.getObjectByName('Drawer_body')),front=aabb(g.getObjectByName('Drawer_front'));
      const runners=get(g,'Drawer_shelf_runner').map(aabb);
      assert.equal(runners.length,2);
      for(const a of runners){
        near(a.max.y,desktop.min.y);
        near(a.max.x<=body.min.x+1e-5?a.max.x-body.min.x:a.min.x-body.max.x,0);
        assert.ok(positive(a,body,['y','z']),'side runner touches drawer');
        assert.ok(a.max.z<front.min.z,'runner clears front');minFrontGap=Math.min(minFrontGap,front.min.z-a.max.z);
        for(const supportName of ['supports','hardware','beam']){
          g.getObjectByName(supportName).traverse(m=>{
            if(!m.isMesh)return;const b=aabb(m);
            assert.ok(!positive(a,b,['x','y','z']),'drawer runner vs '+m.name+' at '+JSON.stringify(c));
            // Conservative disjoint AABB separating distance; not physical tolerance.
            minHardGap=Math.min(minHardGap,Math.max(...['x','y','z'].map(k=>Math.max(a.min[k]-b.max[k],b.min[k]-a.max[k]))));
          });
        }
      }
    }
    disposeDesk(g);
  }
  console.log('Nominal runner/front clearance mm:',(minFrontGap*1000).toFixed(3),'runner vs support/hardware/beam minimum separating AABB mm:',(minHardGap*1000).toFixed(3));
});

test('Finish-only updates preserve all mesh and geometry objects while changing actual PBR values',async()=>{
  const {applyDeskFinish}=await import('./desk-model.mjs');
  const g=createDesk(createDefault());
  const meshes=[];g.traverse(o=>{if(o.isMesh)meshes.push(o)});
  const ids=meshes.map(o=>o.geometry.uuid),colors=[];
  for(const wood of Object.keys(WOODS))for(const frame of Object.keys(FRAMES)){
    applyDeskFinish(g,{...createDefault(),wood,frame});
    const now=[];g.traverse(o=>{if(o.isMesh)now.push(o)});
    assert.equal(now.length,meshes.length);assert(now.every((o,i)=>o===meshes[i]&&o.geometry.uuid===ids[i]));
    const face=g.getObjectByName('Desktop').material[2],leg=g.getObjectByName('Portal_leg_0').material;
    near(face.roughness,WOODS[wood].roughness);near(leg.roughness,FRAMES[frame].roughness);
    assert.equal(face.color.getHexString(),WOODS[wood].color.slice(1));assert.equal(leg.color.getHexString(),FRAMES[frame].color.slice(1));
    colors.push(face.color.getHexString()+leg.color.getHexString());
  }
  assert.equal(new Set(colors).size,9);
  // Implementation references must not be embedded in exported GLTF userData extras.
  assert(!('finishMaterials' in g.userData)&&!('allMaterials' in g.userData));
  disposeDesk(g);
});

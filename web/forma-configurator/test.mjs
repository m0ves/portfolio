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

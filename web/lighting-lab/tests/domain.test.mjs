import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import {normalize,defaultFor,resolve,scale,total,lines,specification,csv,extractSpec,addSnapshot,restore,stateJSON,encodeURL,decodeURL,code} from '../domain.mjs';
const catalog=JSON.parse(fs.readFileSync(new URL('../assets/catalog.json',import.meta.url)));
test('three products with six sizes and valid unique closed part profiles',()=>{
  let sizes=0;assert.equal(catalog.products.length,3);
  for(const p of catalog.products){sizes+=p.sizes.length;assert.equal(new Set(p.parts.map(o=>o.name)).size,p.parts.length);assert.equal(p.parts.filter(o=>o.material==='diffuser').length,1);for(const o of p.parts){assert.deepEqual(o.points.at(-1),o.points[0]);assert(o.points.every(v=>v[0]>=0&&v[1]>=0&&v.every(Number.isFinite)));assert(o.points.length>=5);}}
  assert.equal(sizes,6);
});
test('all 29,088 permitted configurations normalize, resolve and recalculate',()=>{
  let n=0,codes=new Set();
  for(const p of catalog.products)for(const s of p.sizes)for(const shade of catalog.shades)for(const metal of catalog.metals)for(const l of catalog.light)for(let brightness=0;brightness<=100;brightness++){
    const c={product:p.id,size:s.id,shade:shade.id,metal:metal.id,kelvin:l.kelvin,brightness};
    assert.deepEqual(normalize(catalog,c),c);const v=p.basePrice+s.premium+shade.premium+metal.premium+l.premium;assert.equal(total(catalog,c),v);codes.add(code(catalog,c));n++;
  }
  assert.equal(n,29088);assert.equal(codes.size,n);
});
test('actual profile envelopes scale to each named diameter and height',()=>{
  for(const p of catalog.products)for(const s of p.sizes){
    const c={...defaultFor(catalog,p.id),size:s.id},f=scale(catalog,c),r=Math.max(...p.parts.flatMap(o=>o.points.map(x=>x[0]*f.radius))),h=Math.max(...p.parts.flatMap(o=>o.points.map(x=>x[1]*f.height)));
    assert(Math.abs(2*r*1000-s.diameter)<1e-8);assert(Math.abs(1000*h-s.height)<1e-8);
  }
});
test('independent default estimate and exact alternative estimate',()=>{
  assert.equal(total(catalog,defaultFor(catalog,'mira')),28400);
  const c={product:'terra',size:'m',shade:'graphite',metal:'nickel',kelvin:4000,brightness:25};assert.equal(total(catalog,c),57100);
  assert.equal(lines(catalog,c).reduce((a,b)=>a+b.price,0),57100);
});
test('brightness is visualization state, not price surcharge',()=>{
  const c=defaultFor(catalog,'vesper');assert.equal(total(catalog,{...c,brightness:0}),total(catalog,{...c,brightness:100}));assert.equal(resolve(catalog,{...c,brightness:42}).cfg.brightness,42);
});
test('strict import rejects invalid options and numbers, ignores extra keys',()=>{
  const c=defaultFor(catalog,'mira');
  for(const patch of [{product:'unknown'},{size:'xx'},{shade:'<script>'},{metal:'none'},{kelvin:'2700'},{brightness:101},{brightness:-1},{brightness:.5}])assert.throws(()=>normalize(catalog,{...c,...patch}),/каталоге/);
  assert.deepEqual(normalize(catalog,{...c,price:1}),c);
  assert.throws(()=>extractSpec(catalog,{schema:'OTHER',configuration:c}));
});
test('JSON import recomputes tampered estimate, retains config and comment bounded',()=>{
  const c=defaultFor(catalog,'terra'),p=specification(catalog,c,'x'.repeat(1500));assert.equal(p.demo,true);assert.equal(p.comment.length,1000);assert.equal(p.dimensions_mm.height_or_drop,1470);p.estimate.total=1;assert.deepEqual(extractSpec(catalog,p),c);assert.equal(total(catalog,extractSpec(catalog,p)),50100);
});
test('CSV UTF-8 BOM, semicolon fields, total and no external side effects',()=>{
  const c=defaultFor(catalog,'mira'),out=csv(catalog,c);assert(out.startsWith('\uFEFF'));assert(out.includes('"Итого";"28400"'));assert(out.includes('"Температура, К";"2700"'));assert(out.includes('Условные цены'));
});
test('comparison snapshots copied, deduplicated and bounded to 3',()=>{
  const c=defaultFor(catalog,'mira');
  const snapshot=addSnapshot(catalog,[],c);assert.equal(snapshot.status,'added');c.brightness=0;assert.equal(snapshot.list[0].brightness,75);
  assert.equal(addSnapshot(catalog,snapshot.list,defaultFor(catalog,'mira')).status,'duplicate');
  let l=addSnapshot(catalog,snapshot.list,c).list;l=addSnapshot(catalog,l,defaultFor(catalog,'terra')).list;
  assert.equal(l.length,3);assert.equal(addSnapshot(catalog,l,defaultFor(catalog,'vesper')).status,'full');
});
test('local persistence safe against corrupt schema and invalid entries',()=>{
  const c=defaultFor(catalog,'vesper'),l=[defaultFor(catalog,'mira'),defaultFor(catalog,'terra')];const restored=restore(catalog,stateJSON(catalog,c,l));assert.deepEqual(restored,{config:c,list:l});
  assert.deepEqual(restore(catalog,'...').config,defaultFor(catalog,'mira'));
  assert.equal(restore(catalog,JSON.stringify({schema:1,config:c,compare:[l[0],l[0],{...l[1],size:'err'}]})).list.length,1);
});
test('share URL preserves base path and config, invalid URL falls back',()=>{
  const c={...defaultFor(catalog,'mira'),kelvin:2200,brightness:9};
  const u=encodeURL(catalog,c,'https://example.test/portfolio/web/lighting-lab/?x=1');assert.equal(new URL(u).pathname,'/portfolio/web/lighting-lab/');assert.equal(new URL(u).hash,'#lab');assert.deepEqual(decodeURL(catalog,u),c);assert.equal(decodeURL(catalog,'https://example.test/?lumen=abc'),null);
});

test('Starting prices are exact minima for each product even when a catalog premium changes',async()=>{
  const {startingPrice}=await import('../domain.mjs');
  for(const p of catalog.products){
    let min=Infinity;
    for(const s of p.sizes)for(const shade of catalog.shades)for(const metal of catalog.metals)for(const l of catalog.light){
      min=Math.min(min,total(catalog,{product:p.id,size:s.id,shade:shade.id,metal:metal.id,kelvin:l.kelvin,brightness:0}));
    }
    assert.equal(startingPrice(catalog,p.id),min);
  }
  const edited=structuredClone(catalog);edited.shades.forEach(x=>x.premium+=777);
  assert.equal(startingPrice(edited,'mira'),24500+777);
});
test('Recover valid deduplicated comparisons even when current state is corrupted',()=>{
  const m=defaultFor(catalog,'mira'),t=defaultFor(catalog,'terra'),v=defaultFor(catalog,'vesper');
  const recovered=restore(catalog,JSON.stringify({schema:1,config:{...m,brightness:999},compare:[null,{bad:true},m,m,t,v]}));
  assert.deepEqual(recovered,{config:m,list:[m,t,v]});
});
test('Reject inherited fields and cap malformed shared payloads',()=>{
  const c=defaultFor(catalog,'mira');
  assert.throws(()=>normalize(catalog,Object.create(c)),/обязательными/);
  assert.deepEqual(defaultFor(catalog,'constructor'),c);
  assert.equal(decodeURL(catalog,'https://example.test/?lumen='+encodeURIComponent(JSON.stringify({...c,note:'x'.repeat(5000)}))),null);
});
test('CSV preserves the optional project comment without a spreadsheet formula injection',()=>{
  const c=defaultFor(catalog,'mira');
  const malicious=' =HYPERLINK("https://example.test","open")';
  const csvText=csv(catalog,c,malicious);
  const prefix='"Комментарий";"'+String.fromCharCode(39);
  assert.ok(csvText.includes(prefix+malicious.replaceAll('"','""')+'"'));
  for(const mark of ['=SUM(1;2)','+1+2','-1+2','@x','\t=1','\r=1','\n=1']){
    assert.ok(csv(catalog,c,mark).includes(prefix+mark.replaceAll('"','""')));
  }
  assert.ok(csv(catalog,c,'Спальня, тёплый свет').includes('"Комментарий";"Спальня, тёплый свет"'));
  assert.ok(!csv(catalog,c,'').includes('"Комментарий"'));
  assert.equal(specification(catalog,c,malicious).comment,malicious);
});

test('Actual Three.js geometry has finite normals, exact envelopes and no zero-area lathe faces in all six sizes',async()=>{
  const {geometryFor}=await import('../scene.mjs');
  const THREE=await import('../../../assets/vendor/three/build/three.module.js');
  const target={mira:11136,vesper:7680,terra:8640};let totalMeshes=0,totalFaces=0;
  for(const p of catalog.products)for(const s of p.sizes){
    const c={...defaultFor(catalog,p.id),size:s.id},g=geometryFor(catalog,c);
    const box=new THREE.Box3().setFromObject(g),size3=box.getSize(new THREE.Vector3());
    assert(Math.abs(Math.max(size3.x,size3.z)*1000-s.diameter)<.001);
    assert(Math.abs(size3.y*1000-s.height)<.001);assert(Math.abs(box.min.y)<1e-8);
    let faces=0;
    for(const mesh of g.children){
      totalMeshes++;
      const pos=mesh.geometry.getAttribute('position'),normal=mesh.geometry.getAttribute('normal'),index=mesh.geometry.getIndex();
      assert(pos.array.every(Number.isFinite));assert(normal.array.every(Number.isFinite));
      const a=new THREE.Vector3(),b=new THREE.Vector3(),c0=new THREE.Vector3();
      for(let i=0;i<index.count;i+=3){
        a.fromBufferAttribute(pos,index.getX(i));b.fromBufferAttribute(pos,index.getX(i+1));c0.fromBufferAttribute(pos,index.getX(i+2));
        assert(b.sub(a).cross(c0.sub(a)).lengthSq()>1e-22,'zero-area triangle');
        faces++;
      }
    }
    assert.equal(faces,target[p.id]);totalFaces+=faces;
    if(p.id==='mira'){
      const base=new THREE.Box3().setFromObject(g.getObjectByName('Основание'));
      const pad=new THREE.Box3().setFromObject(g.getObjectByName('Противоскользящая прокладка'));
      assert(Math.abs(pad.min.y)<1e-8&&Math.abs(base.min.y-pad.max.y)<1e-8);
      assert(pad.max.x<base.max.x&&pad.max.z<base.max.z,'annular pad within base footprint');
    }
    g.traverse(o=>{if(o.isMesh)o.geometry.dispose();});Object.values(g.userData.materials).forEach(m=>m.dispose());
  }
  console.log('Six-size geometry: '+totalMeshes+' meshes, '+totalFaces+' nondegenerate indexed faces.');
});

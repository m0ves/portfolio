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

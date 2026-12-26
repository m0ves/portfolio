import test from "node:test";
import assert from "node:assert/strict";
import {LEVELS,wallSegments,planSvg,levelOf,terraceOf} from "../src/data.mjs";
import {initialState,reduce,matchingLevels,makeBrief,viewQuery,viewFromQuery} from "../src/state.mjs";
for(const l of LEVELS){
 test(l.id+" schematic sections exactly tile interior envelope",()=>{
  assert.equal(l.rooms.length,6);
  assert.ok(Math.abs(l.area-(l.width-.5)*(l.depth-.5))<1e-8);
  assert.equal(new Set(l.rooms.map(r=>r.id)).size,l.rooms.length);
  for(let i=0;i<l.rooms.length;i++){
   const a=l.rooms[i];assert.ok(a.x0>=-l.width/2+.25-1e-7&&a.x1<=l.width/2-.25+1e-7);
   assert.ok(a.z0>=-l.depth/2+.25-1e-7&&a.z1<=l.depth/2-.25+1e-7);
   assert.ok(a.area>0);
   for(let j=i+1;j<l.rooms.length;j++){
    const b=l.rooms[j],overlapX=Math.min(a.x1,b.x1)-Math.max(a.x0,b.x0),overlapZ=Math.min(a.z1,b.z1)-Math.max(a.z0,b.z0);
    assert.ok(overlapX<=1e-7||overlapZ<=1e-7,`${a.id}/${b.id} overlap`)
   }
  }
 });
 test(l.id+" room adjacency and access graph",()=>{
  let adj=Object.fromEntries(l.rooms.map(r=>[r.id,[]]));
  for(const [a,b] of [...l.doors,...l.openPairs]){
   const r=l.rooms.find(x=>x.id===a),s=l.rooms.find(x=>x.id===b);
   const ex=Math.abs(r.x1-s.x0)<1e-7||Math.abs(s.x1-r.x0)<1e-7;
   const ez=Math.abs(r.z1-s.z0)<1e-7||Math.abs(s.z1-r.z0)<1e-7;
   assert.ok((ex&&Math.min(r.z1,s.z1)-Math.max(r.z0,s.z0)>1.1)||(ez&&Math.min(r.x1,s.x1)-Math.max(r.x0,s.x0)>1.1),`${a}/${b} no proper shared edge`);
   adj[a].push(b);adj[b].push(a)
  }
  let seen=new Set(["hall"]),todo=["hall"];while(todo.length){for(const x of adj[todo.pop()])if(!seen.has(x)){seen.add(x);todo.push(x)}}
  assert.equal(seen.size,l.rooms.length);
  assert.ok(wallSegments(l).every(w=>w.to>w.from));
  assert.ok(planSvg(l,l.rooms[0].id).includes("#a8674f"))
 })
}
test("initial state drops invalid and duplicated saved entries",()=>assert.deepEqual(initialState(["sky","bogus","sky"]).selection,["sky"]));
test("level and room events enter cutaway and select matching rooms",()=>{
 let s=reduce(initialState(),{type:"level",id:"canopy"});assert.equal(s.mode,"floor");assert.equal(s.level,"canopy");assert.equal(s.room,"living");
 s=reduce(s,{type:"room",id:"bedroom2"});assert.equal(s.room,"bedroom2");assert.equal(reduce(s,{type:"room",id:"invalid"}),s)
});
test("filters and selections are independent, brief derives exact data",()=>{
 let s=reduce(initialState(),{type:"toggle",id:"garden"});s=reduce(s,{type:"filter",filter:"2"});assert.equal(matchingLevels(s).length,2);assert.deepEqual(s.selection,["garden"]);
 s=reduce(s,{type:"toggle",id:"sky"});let b=makeBrief(s);assert.deepEqual(b.residences.map(r=>r.id),["garden","sky"]);assert.equal(b.residences[1].area,83.95);assert.equal(b.residences[0].rooms.length,6);
 s=reduce(s,{type:"toggle",id:"garden"});assert.deepEqual(s.selection,["sky"]);assert.equal(levelOf("sky").bedrooms,2);
});
test("unknown reducer events do not corrupt state",()=>{const s=initialState();assert.equal(reduce(s,{type:"mode",mode:"bad"}),s);assert.equal(reduce(s,{type:"level",id:"bad"}),s);assert.equal(reduce(s,{type:"filter",filter:"bad"}),s);assert.equal(reduce(s,{type:"toggle",id:"bad"}),s)});

test("query deep links restore exact canonical view and never expose local selection",()=>{
 let s=initialState(["sky"],"?level=canopy&room=bedroom2&mode=floor&bedrooms=2&other=keep");
 assert.deepEqual(s,{level:"canopy",room:"bedroom2",mode:"floor",filter:"2",selection:["sky"]});
 const query=viewQuery(s,"other=keep&selection=unrelated");
 const q=new URLSearchParams(query);
 assert.equal(q.get("other"),"keep");assert.equal(q.get("level"),"canopy");assert.equal(q.get("room"),"bedroom2");assert.equal(q.get("mode"),"floor");
 assert.equal(q.get("selection"),"unrelated"); // unrelated caller params preserved; never written by application.
 assert.deepEqual(viewFromQuery(s,query),s);
 assert.deepEqual(initialState(["sky"],"?level=constructor&room=bedroom2&mode=__proto__&bedrooms=3"),initialState(["sky"]));
});
test("default view removes owned query fields while preserving unrelated params",()=>{
 assert.equal(viewQuery(initialState(),"level=bad&room=bad&mode=x&bedrooms=banana&source=demo"),"source=demo");
});
for(const l of LEVELS)test(l.id+" terrace footprint agrees with the canonical area and both visual dimensions",()=>{
 const t=terraceOf(l);
 assert.equal(t.x1-t.x0,t.width);
 assert.ok(Math.abs((t.z1-t.z0)*t.width-l.terrace)<1e-8);
 assert.equal(t.z0,l.depth/2);
 const svg=planSvg(l,l.rooms[0].id,false);
 assert.equal([...svg.matchAll(/data-plan-room=/g)].length,l.rooms.length);
 assert.ok(svg.includes('Терраса · '));
 assert.ok(!planSvg(l,null,true).includes('data-plan-room='));
});

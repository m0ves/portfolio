#!/usr/bin/env python3
"""ALIGN — parameter-driven CAD for a low-force assembly fixture.
Units mm. +X right, +Y rear, +Z above underside of base (Z=0).
No thread surfaces, preload, tolerance class, load rating or fabrication approval.
"""
from __future__ import annotations
import argparse, csv, json, math, re, sys, struct, hashlib, zipfile, tempfile
from pathlib import Path
from dataclasses import dataclass, asdict
from itertools import combinations
import cadquery as cq
from OCP.BRepBndLib import BRepBndLib
from OCP.Bnd import Bnd_Box

TOL=0.01
COLORS={
 "base":(.12,.19,.22), "stop":(.24,.34,.37), "clamp":(.19,.28,.31),
 "shaft":(.62,.67,.68), "knob":(.90,.47,.12), "pad":(.065,.074,.075),
 "bolt":(.60,.65,.66), "washer":(.48,.52,.52), "nut":(.57,.61,.62),
 "foot":(.085,.096,.097), "footbolt":(.64,.68,.69)
}
MATERIAL={
 "base":"Aluminium, anodised finish (concept)", "stop":"Aluminium (concept)", "clamp":"Aluminium (concept)",
 "shaft":"Steel, nominal smooth envelope", "knob":"Polymer, grooved hand knob", "pad":"Elastomer contact pad",
 "bolt":"Steel M6 nominal, smooth envelope", "washer":"Steel", "nut":"Steel M6 nominal, smooth envelope",
 "foot":"Elastomer support", "footbolt":"Steel M5 nominal, smooth envelope"
}

class ConfigError(ValueError): pass
def number(x,name,lo,hi):
 if isinstance(x,bool) or not isinstance(x,(float,int)) or not lo<=x<=hi or not math.isfinite(x):
  raise ConfigError(f"{name}: require finite numeric {lo}..{hi}")
 return float(x)
@dataclass(frozen=True)
class Config:
 name:str
 base_width_mm:float
 base_depth_mm:float
 base_thickness_mm:float
 work_width_mm:float
 work_depth_mm:float
 work_height_mm:float
 reach_mm:float
 @property
 def row(self):return self.work_depth_mm*.32

def parse(d):
 fields=set(Config.__annotations__)
 if not isinstance(d,dict) or set(d)!=fields: raise ConfigError(f"Required fields: {sorted(fields)}")
 if not isinstance(d["name"],str) or not re.fullmatch(r"[a-z][a-z0-9_-]{0,31}",d["name"]): raise ConfigError("Invalid name")
 g=Config(d["name"],number(d["base_width_mm"],"base width",250,520),number(d["base_depth_mm"],"base depth",190,390),
  number(d["base_thickness_mm"],"base thickness",10,20),number(d["work_width_mm"],"work width",100,360),
  number(d["work_depth_mm"],"work depth",70,230),number(d["work_height_mm"],"work height",28,60),number(d["reach_mm"],"reach",25,34))
 # Anchor at stop: work/2 + 29; anchor at clamp: work/2 + reach + 11.
 # Track centerline outer end: half-base - 19; shoe envelope from clamp +18.
 for base,work,name in ((g.base_width_mm,g.work_width_mm,"X"),(g.base_depth_mm,g.work_depth_mm,"Y")):
  if base/2-19 < work/2+max(29,g.reach_mm+13)+.5:raise ConfigError(f"{name}: insufficient anchor travel")
  if base/2-8 < work/2+g.reach_mm+20:raise ConfigError(f"{name}: shoe exceeds base margin")
  if work/2+29<37:raise ConfigError(f"{name}: stop anchor below minimum track end")
 if g.row<22:raise ConfigError("X modules require at least 44 mm row separation")
 if g.base_depth_mm/2-g.row<46:raise ConfigError("X rows too close to outer feet")
 return g

@dataclass(frozen=True)
class Part:
 name:str
 kind:str
 group:str
 shape:cq.Shape

def one(s,name):
 q=s.Solids()
 if len(q)!=1 or not q[0].isValid() or q[0].Volume() <=1e-6:raise RuntimeError(f"{name}: not one valid solid")
 return q[0]
def box(cx,cy,z,w,d,h):
 return cq.Solid.makeBox(w,d,h,(cx-w/2,cy-d/2,z))
def rounded(cx,cy,z,w,d,h,r):
 return cq.Workplane("XY").box(w,d,h,centered=(True,True,False)).edges("|Z").fillet(r).val().translate((cx,cy,z))
def cyl(r,h,origin,axis=(0,0,1)):return cq.Solid.makeCylinder(r,h,origin,axis)
def hexagon(cx,cy,z,diam,h):
 return cq.Workplane("XY",origin=(cx,cy,z)).polygon(6,diam).extrude(h).val()
def slot(x1,y1,x2,y2,z,h,r=3.6):
 # Obround with axis-aligned endpoints.
 if x1==x2:
  mid=box(x1,(y1+y2)/2,z,2*r,abs(y2-y1),h)
 elif y1==y2:
  mid=box((x1+x2)/2,y1,z,abs(x2-x1),2*r,h)
 else:raise ValueError("axis-aligned slots only")
 return one(mid.fuse(cyl(r,h,(x1,y1,z)),cyl(r,h,(x2,y2,z))).clean(),"slot cutter")
def tracks(g):
 W,D=g.base_width_mm,g.base_depth_mm
 out=[]
 for label,y in (("front",-g.row),("rear",g.row)):
  out.extend([(f"x_left_{label}",-W/2+19,y,-37,y),(f"x_right_{label}",37,y+13,W/2-19,y+13)])
 out.extend([("y_front",0,-D/2+19,0,-37),("y_rear",-13,37,-13,D/2-19)])
 return out
def module_specs(g):
 specs=[]
 for n,y in (("front",-g.row),("rear",g.row)):
  specs.extend([(f"x_stop_{n}","stop",-g.work_width_mm/2-18,y,0),
                (f"x_clamp_{n}","clamp",g.work_width_mm/2+g.reach_mm,y,0)])
 specs.extend([("y_stop","stop",0,-g.work_depth_mm/2-18,90),
               ("y_clamp","clamp",0,g.work_depth_mm/2+g.reach_mm,90)])
 return specs
def foot_specs(g):
 return [(f"foot_{i+1}",sx*(g.base_width_mm/2-17),sy*(g.base_depth_mm/2-17))
 for i,(sx,sy) in enumerate(((-1,-1),(1,-1),(-1,1),(1,1)))]
def transform(s,x,y,theta):return s.rotate((0,0,0),(0,0,1),theta).translate((x,y,0))
def base_shape(g):
 t=g.base_thickness_mm
 s=rounded(0,0,0,g.base_width_mm,g.base_depth_mm,t,7)
 cut=[slot(a,b,c,d,-.5,t+1) for _,a,b,c,d in tracks(g)]
 cut += [cyl(2.75,t+1,(x,y,-.5)) for _,x,y in foot_specs(g)]
 return one(s.cut(*cut).clean(),"base")

def hardware(t,x,y=0):
 # Bolt head and shank are fused; washer and nut separate. Actual helical threads omitted.
 head=hexagon(x,y,t+8,12.5,4.0)
 bolt=one(cyl(3,t+16,(x,y,-8)).fuse(head).clean(),"M6 smooth mounting bolt")
 washer=one(cyl(7,1.5,(x,y,-1.5)).cut(cyl(3.3,1.8,(x,y,-1.65))),"washer")
 nut=one(hexagon(x,y,-6.5,11.4,5).cut(cyl(3.15,5.4,(x,y,-6.7))),"nut")
 return [("mount_bolt","bolt",bolt),("washer","washer",washer),("nut","nut",nut)]

def module(g,kind):
 t=g.base_thickness_mm
 shoe=rounded(0,0,t,36,28,8,2.4)
 if kind=="stop":
  # Full-height square locating shoulder, right contact face x=+18.
  shoulder=rounded(11.5,0,t+8,13,22,25,1.2)
  # Cut mounting bore behind the shoulder, full shoe thickness.
  body=one(shoe.fuse(shoulder).cut(cyl(3.35,8.4,(-11,0,t-.2))).clean(),"stop body")
  return [("body","stop",body),*hardware(t,-11)]
 # Upright through-bore is along X, with a web on a continuous mounting foot.
 shoe=rounded(0,0,t,40,42,8,2.4)
 upright=rounded(-2,0,t+8,12,24,24,1.5)
 bore=cyl(3.25,12.4,(-8.2,0,t+19),(1,0,0))
 body=one(shoe.fuse(upright).cut(cyl(3.35,8.4,(13,13,t-.2)),bore).clean(),"clamp body")
 start=-g.reach_mm
 # Screw envelope remains constant length; shift entire screw/pad/knob when releasing.
 pad=one(cyl(8,5,(start,0,t+19),(1,0,0)),"pad")
 shaft=one(cyl(3,53,(start+5,0,t+19),(1,0,0)),"shaft")
 knob=cyl(11,12,(start+58,0,t+19),(1,0,0))
 # 18 rounded finger grooves cut in an integral knob, axis X.
 scallops=[cyl(1.7,12.4,(start+57.8,11.8*math.cos(a),t+19+11.8*math.sin(a)),(1,0,0))
     for a in (2*math.pi*i/18 for i in range(18))]
 knob=one(knob.cut(*scallops).clean(),"grooved hand knob")
 return [("body","clamp",body),("pad","pad",pad),("lead_screw","shaft",shaft),("hand_knob","knob",knob),*hardware(t,13,13)]

def build(g):
 p=[Part("base","base","base",base_shape(g))]
 # Make each template once, transform every actual placement.
 tpl={k:module(g,k) for k in ("stop","clamp")}
 for name,k,x,y,a in module_specs(g):
  for suffix,kind,s in tpl[k]:
   p.append(Part(name+"_"+suffix,kind,name,one(transform(s,x,y,a),name+"_"+suffix)))
 t=g.base_thickness_mm
 for n,x,y in foot_specs(g):
  foot=one(cyl(13,16,(x,y,-16)).cut(cyl(2.7,8.2,(x,y,-8.1))),"foot")
  bolt=one(cyl(2.5,t+7.8,(x,y,-7.8)).fuse(cyl(4.6,2,(x,y,t))).clean(),"foot screw")
  p += [Part(n,"foot",n,foot),Part(n+"_screw","footbolt",n,bolt)]
 return p

def bb(s):
 b=Bnd_Box();BRepBndLib.AddOptimal_s(s.wrapped,b,False,False)
 return list(b.Get())
def intersects(a,b,epsilon=1e-6):
 return all(min(a[i+3],b[i+3])-max(a[i],b[i])>epsilon for i in range(3))
def pair_check(parts):
 bounds={p.name:bb(p.shape) for p in parts}; tested=0;bad=[];maxvol=0
 for a,b in combinations(parts,2):
  if not intersects(bounds[a.name],bounds[b.name]):continue
  tested+=1
  v=a.shape.intersect(b.shape).Volume()
  maxvol=max(maxvol,v)
  if v>TOL:bad.append([a.name,b.name,v])
 return dict(pairs=len(parts)*(len(parts)-1)//2,boolean_candidates=tested,max_overlap_mm3=maxvol,overlaps=bad,passed=not bad)

def make_reference(g):
 return box(0,0,g.base_thickness_mm,g.work_width_mm,g.work_depth_mm,g.work_height_mm)
def move_axis(s,group,delta):
 return s.translate((0,delta,0) if group=="y_clamp" else (delta,0,0))

def simultaneous_release(g,parts,distances=(0,4,8)):
 # The viewer opens all three screws together. Verify this same discrete motion,
 # in addition to the three independent screw sweeps; do not imply continuous clearance.
 moving=[p for p in parts if p.kind in {"shaft","knob","pad"}]
 fixed=[p for p in parts if p not in moving]+[Part("reference","reference","reference",make_reference(g))]
 result=[]
 for dx in distances:
  moved=[Part(p.name,p.kind,p.group,move_axis(p.shape,p.group,dx)) for p in moving]
  candidates=[(a,b) for a in moved for b in fixed]+list(combinations(moved,2))
  bounds={p.name:bb(p.shape) for p in moved+fixed}
  tested=0;bad=[];mx=0
  for a,b in candidates:
   if not intersects(bounds[a.name],bounds[b.name]):continue
   tested+=1
   v=a.shape.intersect(b.shape).Volume();mx=max(mx,v)
   if v>TOL:bad.append([a.name,b.name,v])
  result.append(dict(open_mm=dx,pair_checks=len(candidates),boolean_candidates=tested,
   max_overlap_mm3=mx,overlaps=bad,passed=not bad))
 return result

def verify(g,parts):
 bounds=bb(parts[0].shape); t=g.base_thickness_mm
 geom=all(p.shape.isValid() and len(p.shape.Solids())==1 and p.shape.Volume()>1e-5 for p in parts)
 base_bounds_ok=max(abs(a-b) for a,b in zip(bounds,[-g.base_width_mm/2,-g.base_depth_mm/2,0,g.base_width_mm/2,g.base_depth_mm/2,t]))<.001
 pair=pair_check(parts)
 reference=make_reference(g)
 # All nominal workpiece contact planes must be tangent; check actual OCCT overlap.
 work_overlap=max(p.shape.intersect(reference).Volume() for p in parts if intersects(bb(p.shape),bb(reference))) if any(intersects(bb(p.shape),bb(reference)) for p in parts) else 0
 # Verify actual through-slots at nominal anchor positions and all three clamp release samples.
 voids=[]
 for group,kind,x,y,a in module_specs(g):
  anchor=transform(cyl(3.01,t+.2,((-11 if kind=="stop" else 13),(0 if kind=="stop" else 13),-.1)),x,y,a)
  vol=anchor.intersect(parts[0].shape).Volume()
  voids.append(dict(group=group,base_bore_intersection_mm3=vol,passed=vol<TOL))
 for name,x,y in foot_specs(g):
  probe=cyl(2.51,t+.2,(x,y,-.1))
  v=probe.intersect(parts[0].shape).Volume()
  voids.append(dict(group=name,base_bore_intersection_mm3=v,passed=v<TOL))
 # Physical movement checks: 0, 4 and 8 mm opening. Move only lead screw, pad, knob.
 # Include nominal reference, all fixed components, and actual other modules. Not a continuous proof.
 motions=[]
 for group,k,_,_,_ in module_specs(g):
  if k!="clamp":continue
  moving=[p for p in parts if p.group==group and p.kind in {"shaft","knob","pad"}]
  static=[p for p in parts if p not in moving]+[Part("reference","reference","reference",reference)]
  for dx in (0,4,8):
   bad=[];checks=0;mx=0
   for p in moving:
    s=move_axis(p.shape,group,dx)
    for fixed in static:
     checks+=1
     if not intersects(bb(s),bb(fixed.shape)):continue
     ov=s.intersect(fixed.shape).Volume();mx=max(mx,ov)
     if ov>TOL:bad.append([p.name,fixed.name,ov])
   motions.append(dict(group=group,open_mm=dx,pair_checks=checks,max_overlap_mm3=mx,overlaps=bad,passed=not bad))
 simultaneous=simultaneous_release(g,parts)
 # Tool clearance envelope on the bolt heads (radius 8 mm around the 12.5-corner head).
 # Test upper 15 mm access cylinder, excluding own bolt & shoe (starts above shoe).
 access=[]
 for group,kind,x,y,theta in module_specs(g):
  local_x=-11 if kind=="stop" else 13
  tool=transform(cyl(8,15,(local_x,0 if kind=="stop" else 13,t+8.05)),x,y,theta)
  obs=[]
  for p in parts:
   if p.name==group+"_mount_bolt" or not intersects(bb(tool),bb(p.shape)):continue
   v=tool.intersect(p.shape).Volume()
   if v>TOL:obs.append([p.name,v])
  access.append(dict(group=group,upper_radius_mm=8,upper_height_mm=15,obstructions=obs,passed=not obs))
 # Feet below plate; 16mm free space, 8 mm bolt protrusion; check support and nut wrench clearance at 8mm radius.
 underside=[]
 for group,kind,x,y,a in module_specs(g):
  tool=transform(cyl(8,6.45,((-11 if kind=="stop" else 13),(0 if kind=="stop" else 13),-7.95)),x,y,a)
  obs=[]
  for p in parts:
   if p.name in {group+"_mount_bolt", group+"_nut"} or not intersects(bb(tool),bb(p.shape)):continue
   v=tool.intersect(p.shape).Volume()
   if v>TOL:obs.append([p.name,v])
  underside.append(dict(group=group,tool_radius_mm=8,obstructions=obs,passed=not obs))
 # Measure contact plane (bounding extrema of intended stop & pad) vs reference.
 contacts=[]
 for group,kind,x,y,a in module_specs(g):
  p=next(p for p in parts if p.name==group+("_body" if kind=="stop" else "_pad"))
  bounds=bb(p.shape)
  idx=(4 if kind=="stop" else 1) if a==90 else (3 if kind=="stop" else 0)
  goal=(g.work_depth_mm if a==90 else g.work_width_mm)/2*(-1 if kind=="stop" else 1)
  gap=abs(bounds[idx]-goal)
  contacts.append(dict(group=group,target_mm=goal,actual_mm=bounds[idx],abs_error_mm=gap,passed=gap<.001))
 all_pass=bool(geom and base_bounds_ok and pair["passed"] and work_overlap<TOL and all(v["passed"] for v in voids+motions+simultaneous+access+underside+contacts))
 return dict(all_pass=all_pass,valid_solids=len(parts) if geom else 0,base_bounds_mm=bb(parts[0].shape),base_bounds_passed=base_bounds_ok,
  pair_check=pair,reference_overlap_max_mm3=work_overlap,anchor_probes=voids,release_samples=motions,simultaneous_release_samples=simultaneous,upper_access=access,lower_access=underside,contact_planes=contacts,
  limitations=["Nominal B-rep only; no tolerances, physical clamp force, load, thread engagement, wear or manufacture.",
  "Individual and simultaneous release sampled only at 0/4/8 mm; not continuous collision validation. Mounting slots permit manual relocation only with bolts loose and unloaded.",
  "Tool envelope is a simplified cylinder; actual wrench, user's hands, and real access have not been tested."])

def glb_write(path,parts):
 # Mesh nodes use global source CAD placements in metric glTF Y-up:
 # [x,y,z] CAD mm -> [x,z,-y] m. Local base origins retained for exploded viewer.
 buf=bytearray();views=[];access=[];meshes=[];nodes=[];mat=[];matids={}
 def addblob(blob,target):
  while len(buf)%4:buf.append(0)
  a=len(buf);buf.extend(blob);n=len(views);views.append({"buffer":0,"byteOffset":a,"byteLength":len(blob),"target":target});return n
 triangles=0
 for p in parts:
  if p.kind not in matids:
   matids[p.kind]=len(mat); color=COLORS[p.kind]
   mat.append({"name":p.kind,"pbrMetallicRoughness":{"baseColorFactor":[*color,1],"metallicFactor":.5 if p.kind in {"base","stop","clamp","shaft","bolt","washer","nut","footbolt"} else 0,"roughnessFactor":.40 if p.kind not in {"foot","pad"} else .76}})
  # OCCT tessellation duplicates edge vertices where face boundaries are separate. Normals built from face-triangle contributions.
  vs,fs=p.shape.tessellate(.085,.16); triangles+=len(fs)
  coords=[(v.x/1000,v.z/1000,-v.y/1000) for v in vs]; flat=[x for q in coords for x in q]
  norms=[[0.,0.,0.] for v in vs]
  for a,b,c in fs:
   va,vb,vc=coords[a],coords[b],coords[c];u=[vb[i]-va[i] for i in range(3)];w=[vc[i]-va[i] for i in range(3)]
   n=[u[1]*w[2]-u[2]*w[1],u[2]*w[0]-u[0]*w[2],u[0]*w[1]-u[1]*w[0]]
   for idx in (a,b,c):
    for i in range(3):norms[idx][i]+=n[i]
  normflat=[]
  for n in norms:
   l=math.sqrt(sum(v*v for v in n));normflat.extend([v/l for v in n] if l>1e-15 else [0,1,0])
  pv=addblob(struct.pack("<"+"f"*len(flat),*flat),34962);pa=len(access);access.append({"bufferView":pv,"componentType":5126,"count":len(vs),"type":"VEC3","min":[min(c[i] for c in coords) for i in range(3)],"max":[max(c[i] for c in coords) for i in range(3)]})
  nv=addblob(struct.pack("<"+"f"*len(normflat),*normflat),34962);na=len(access);access.append({"bufferView":nv,"componentType":5126,"count":len(vs),"type":"VEC3"})
  idx=[x for q in fs for x in q];iv=addblob(struct.pack("<"+"I"*len(idx),*idx),34963);ia=len(access);access.append({"bufferView":iv,"componentType":5125,"count":len(idx),"type":"SCALAR","min":[min(idx)],"max":[max(idx)]})
  meshes.append({"name":p.name,"primitives":[{"attributes":{"POSITION":pa,"NORMAL":na},"indices":ia,"material":matids[p.kind]}]});nodes.append({"name":p.name,"mesh":len(meshes)-1})
 d={"asset":{"version":"2.0","generator":"ALIGN OCCT metric tessellation"}, "scene":0,"scenes":[{"nodes":list(range(len(nodes)))}],"nodes":nodes,"meshes":meshes,"materials":mat,"buffers":[{"byteLength":len(buf)}],"bufferViews":views,"accessors":access}
 j=json.dumps(d,separators=(",",":")).encode()
 while len(j)%4:j+=b" "
 while len(buf)%4:buf.append(0)
 payload=struct.pack("<4sII",b"glTF",2,12+8+len(j)+8+len(buf))+struct.pack("<I4s",len(j),b"JSON")+j+struct.pack("<I4s",len(buf),b"BIN\0")+buf
 path.write_bytes(payload)
 return triangles

def _export_into(g,parts,out,verification,skip_stl=False):
 out.mkdir(parents=True,exist_ok=True)
 assembly=cq.Assembly(name=g.name)
 for p in parts:assembly.add(p.shape,name=p.name,color=cq.Color(*COLORS[p.kind]))
 assembly.save(str(out/"assembly.step"),"STEP")
 # Named individual STL are in global CAD coords. The parts ZIP contains these meshes.
 if not skip_stl:
  stls=out/"stl";stls.mkdir(exist_ok=True)
  for p in parts:cq.exporters.export(p.shape,str(stls/(p.name+".stl")),tolerance=.085,angularTolerance=.16)
  with zipfile.ZipFile(out/"parts.zip","w",zipfile.ZIP_DEFLATED) as z:
   for file in sorted(stls.glob("*.stl")):z.write(file,"stl/"+file.name)
 glbtri=glb_write(out/"assembly.glb",parts)
 meta={"configuration":asdict(g),"coordinates":"CAD mm: X right, Y rear, Z up; origin base underside. Metric GLB Y-up.",
 "triangle_count":glbtri,"parts":[{"name":p.name,"kind":p.kind,"group":p.group,"volume_mm3":round(p.shape.Volume(),6),"bbox_mm":[round(v,6) for v in bb(p.shape)],"material":MATERIAL[p.kind]} for p in parts]}
 (out/"manifest.json").write_text(json.dumps(meta,indent=2,ensure_ascii=False))
 (out/"parameters.json").write_text(json.dumps(asdict(g),indent=2))
 with (out/"bom.csv").open("w",newline="",encoding="utf-8-sig") as file:
  w=csv.writer(file);w.writerow(["Part ID","Kind","Assembly group","Proposed material","CAD volume mm3"])
  for p in meta["parts"]:w.writerow([p["name"],p["kind"],p["group"],p["material"],p["volume_mm3"]])
 # CadQuery STEP round trip; independent FreeCAD check in verification script.
 imported=cq.importers.importStep(str(out/"assembly.step")).val().Solids()
 orig=sorted(p.shape.Volume() for p in parts); imp=sorted(s.Volume() for s in imported)
 deviation=max(abs(a-b)/a for a,b in zip(orig,imp)) if len(orig)==len(imp) else 1
 verification["cadquery_step_roundtrip"]={"solids":len(imp),"valid":sum(s.isValid() for s in imported),"max_relative_volume_error":deviation,"passed":len(orig)==len(imp) and all(s.isValid() for s in imported) and deviation<1e-6}
 verification["all_pass"]=verification["all_pass"] and verification["cadquery_step_roundtrip"]["passed"]
 (out/"verification.json").write_text(json.dumps(verification,indent=2))
 return meta

def ensure_empty_output(out):
 if out.is_symlink() or (out.exists() and (not out.is_dir() or any(out.iterdir()))):
  raise ConfigError("Output must be a new or empty directory (not a symbolic link).")

def export(g,parts,out,verification,skip_stl=False):
 # Stage in a sibling temporary directory. No mixed generations and no final
 # folder containing incomplete geometry if export or round-trip validation fails.
 out=Path(out)
 ensure_empty_output(out)
 if not verification["all_pass"]:raise ConfigError("Geometry checks failed")
 out.parent.mkdir(parents=True,exist_ok=True)
 with tempfile.TemporaryDirectory(prefix=".align-stage-",dir=out.parent) as temp:
  stage=Path(temp)/"payload"
  meta=_export_into(g,parts,stage,verification,skip_stl)
  if not verification["all_pass"]:raise ConfigError("STEP roundtrip failed")
  ensure_empty_output(out)
  was_empty=out.exists()
  if was_empty:out.rmdir()
  try:stage.rename(out)
  except OSError:
   if was_empty and not out.exists():out.mkdir()
   raise
 return meta

def main():
 ap=argparse.ArgumentParser(description=__doc__);ap.add_argument("configuration",type=Path);ap.add_argument("--out",type=Path,required=True);ap.add_argument("--skip-stl",action="store_true")
 args=ap.parse_args()
 try:
  ensure_empty_output(args.out)
  g=parse(json.loads(args.configuration.read_text()));parts=build(g);report=verify(g,parts)
  if not report["all_pass"]:
   print(json.dumps(report,indent=2),file=sys.stderr);raise ConfigError("Geometry checks failed")
  meta=export(g,parts,args.out,report,args.skip_stl)
  if not report["all_pass"]:raise ConfigError("STEP roundtrip failed")
  print(f"{g.name}: {len(parts)} verified solids, {meta['triangle_count']} GLB triangles")
 except (ConfigError,RuntimeError,ValueError,OSError) as exc:print(str(exc),file=sys.stderr);return 1
 return 0
if __name__=="__main__":sys.exit(main())

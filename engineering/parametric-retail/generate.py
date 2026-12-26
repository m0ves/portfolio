#!/usr/bin/env python3
"""TESSERA: editable metric CAD concept, not a certified display/furniture design.

Coordinate system: X width, Y back, Z up; origin at floor centre. All mm.
Components are separate analytic solids. Threads/weld beads intentionally omitted.
"""
from __future__ import annotations
import argparse, csv, hashlib, json, math, re, struct, time, zipfile, tempfile, sys
from collections import Counter
from dataclasses import dataclass
from itertools import combinations
from pathlib import Path
import cadquery as cq
from mesh_export import glb_write
from OCP.Bnd import Bnd_Box
from OCP.BRepBndLib import BRepBndLib

EPS=1e-5
OVERLAP=.01
POST=36.; WALL=2.2; RAIL_W=28.; RAIL_H=36.
PAD_H=13.; BASE_T=10.; PLATE_T=6.; DECK=22.
ZBASE=PAD_H+BASE_T; ZPOST=ZBASE+PLATE_T
Z0=250.; CAP=4.
COLORS={
 "pearl": {"steel":(.77,.74,.66),"wood":(.71,.49,.30)},
 "graphite": {"steel":(.20,.24,.25),"wood":(.74,.53,.34)},
 "moss": {"steel":(.36,.43,.38),"wood":(.72,.49,.29)},
}
VINYL=(.16,.17,.16); STEEL=(.54,.56,.57)

@dataclass(frozen=True)
class Config:
 name:str
 width:float
 depth:float
 height:float
 pitch:float
 slots:tuple[int,...]
 finish:str
 @property
 def maxslot(self): return int((self.height-140-Z0)//self.pitch)
 @property
 def zcentres(self): return tuple(Z0+i*self.pitch for i in self.slots)
 @property
 def holes(self): return tuple(Z0+i*self.pitch for i in range(self.maxslot+1))
 @property
 def footprint(self):return (self.width+74,self.depth+110,self.height)

def parse(data):
 if not isinstance(data,dict):raise ValueError("config must be an object")
 keys={"name","frame_width_mm","frame_depth_mm","height_mm","pitch_mm","shelf_slots","finish"}
 if set(data)!=keys:raise ValueError("config requires exactly "+", ".join(sorted(keys)))
 def num(k,min_,max_):
  x=data[k]
  if type(x) not in (int,float) or not min_<=x<=max_ or not math.isfinite(x):raise ValueError(f"{k}: {min_}..{max_} mm")
  return float(x)
 name=data["name"]
 if not isinstance(name,str) or not re.fullmatch(r"[a-z][a-z0-9_-]{0,24}",name):raise ValueError("invalid name")
 W,D,H,p=num("frame_width_mm",620,1240),num("frame_depth_mm",380,520),num("height_mm",1000,1900),num("pitch_mm",64,96)
 finish=data["finish"]
 if not isinstance(finish,str) or finish not in COLORS:raise ValueError("finish not in palette")
 s=data["shelf_slots"]
 if not isinstance(s,list) or not 2<=len(s)<=5 or any(type(i) not in (int,float) or not -(2**53-1)<=i<=2**53-1 or int(i)!=i for i in s):
  raise ValueError("2..5 unique strictly ordered integer slots")
 s=tuple(int(i) for i in s)
 if tuple(sorted(set(s)))!=s:raise ValueError("2..5 unique strictly ordered integer slots")
 g=Config(name,W,D,H,p,s,finish)
 if s[0]<0 or s[-1]>g.maxslot:raise ValueError(f"slots must lie in 0..{g.maxslot}")
 if any((b-a)*p < 180 for a,b in zip(s,s[1:])):raise ValueError("shelf pitch separation >=180 mm")
 if min(g.depth,g.width)<300:raise ValueError("insufficient room")
 return g

def V(p):return cq.Vector(*p)
def box(x,y,z,c):return cq.Solid.makeBox(x,y,z,V((c[0]-x/2,c[1]-y/2,c[2]-z/2)))
def cyl(r,L,p,d=(0,0,1)):return cq.Solid.makeCylinder(r,L,V(p),V(d))
def along(p,d,t):return tuple(p[i]+d[i]*t for i in range(3))
def bore(s,r,p,d,L):return s.cut(cyl(r,L,p,d))
def bb(s):
 b=Bnd_Box();BRepBndLib.AddOptimal_s(s.wrapped,b,False,False);return tuple(float(v) for v in b.Get())
def rounded_plate(x,y,z,c,r=3):
 return cq.Workplane("XY").box(x,y,z).edges("|Z").fillet(r).val().translate(V(c))

@dataclass
class Part:
 name:str
 kind:str
 sku:str
 shape:cq.Shape
 color:tuple
 material:str
 detail:str
 explode_mm:tuple[float,float,float]

@dataclass
class Joint:
 name:str
 body_ids:list[str]
 p:tuple
 d:tuple
 grip:float
 r_hole:float
 nominal:float
 head_recess:bool=False

def axis_local(s,p,d):
 # Native +Z to requested insertion direction. Rotations preserve handedness.
 if d==(1,0,0):s=s.rotate((0,0,0),(0,1,0),90)
 elif d==(-1,0,0):s=s.rotate((0,0,0),(0,1,0),-90)
 elif d==(0,1,0):s=s.rotate((0,0,0),(1,0,0),-90)
 elif d==(0,-1,0):s=s.rotate((0,0,0),(1,0,0),90)
 elif d==(0,0,-1):s=s.rotate((0,0,0),(1,0,0),180)
 elif d!=(0,0,1):raise ValueError("non-cardinal insertion direction")
 return s.translate(V(p))

def bolt_solid(n,grip,recess=False):
 # Bearing face is z=0. Head on negative side; shank enters +Z.
 r=n/2; nut_h=(7.5 if n==8 else 6.0)
 if recess:
  hd=11.8; h=4.8
  # Fully solid socket/counterbored simplified head; a real hex socket recess.
  base=cyl(hd/2,h,(0,0,-h))
  socket=cq.Workplane("XY").polygon(6,5.3).extrude(2.6).val().translate(V((0,0,-h-.06)))
  head=base.cut(socket)
 else:
  h=6.2 if n==8 else 4.8
  f=(16.2 if n==8 else 12.9)
  head=cyl(f/2,1.8,(0,0,-1.8))
  hex_=cq.Workplane("XY").polygon(6,(13 if n==8 else 10)/math.cos(math.pi/6)).extrude(h-1.8).val().translate(V((0,0,-h)))
  head=head.fuse(hex_)
 shaft=cyl(r,grip+nut_h+1.6,(0,0,0))
 return head.fuse(shaft).clean()

def nut_solid(n):
 h=7.5 if n==8 else 6.
 f=16.5 if n==8 else 13.
 sh=cyl(f/2,1.5,(0,0,0)).fuse(cq.Workplane("XY").polygon(6,(13 if n==8 else 10)/math.cos(math.pi/6)).extrude(h-1.5).val().translate(V((0,0,1.5))))
 # 0.12 mm radius visualization clearance: no explicit helical thread.
 return bore(sh,n/2+.12,(0,0,-1),(0,0,1),h+2).clean()

def build(g:Config):
 parts=[]; joints=[]
 def add(name,kind,sku,shape,color,material,detail,explode=(0,0,0)):
  shape=shape.clean()
  if not shape.isValid() or len(shape.Solids())!=1 or shape.Volume()<=0:raise ValueError("Invalid single solid: "+name)
  parts.append(Part(name,kind,sku,shape,color,material,detail,tuple(explode)))
  return name
 steel,wood=COLORS[g.finish]["steel"],COLORS[g.finish]["wood"]
 def fasten(jname,body_ids,p,d,grip,n=8,recess=False):
  out=tuple(-v*60 for v in d)
  bolt=axis_local(bolt_solid(n,grip,recess),p,d)
  nut=axis_local(nut_solid(n),along(p,d,grip),d)
  nu=tuple(v*60 for v in d)
  add(jname+"_bolt","fastener",f"m{n}-bolt-{grip:g}"+("-socket" if recess else "-flange"),
      bolt,STEEL,"steel hardware",f"M{n} nominal, grip {grip:g} mm; threads omitted",out)
  add(jname+"_nut","fastener",f"m{n}-flange-nut",nut,STEEL,"steel hardware",f"M{n} nominal flange nut; threads omitted",nu)
  joints.append(Joint(jname,body_ids,p,d,grip,n/2+.3,n,recess))
 # Stand's continuous steel base strips, with bonded elastomer pads under ends.
 for side,sx in (("l",-1),("r",1)):
  x=sx*(g.width/2-POST/2)
  runner=rounded_plate(110,g.depth+110,BASE_T,(x,0,PAD_H+BASE_T/2),5)
  for end,sy in (("f",-1),("b",1)):
   y=sy*(g.depth/2-POST/2)
   for dx in (-29,29):
    runner=bore(runner,4.3,(x+dx,y,PAD_H-1),(0,0,1),BASE_T+2)
  base=add(f"base_{side}","base","base-strip",runner,steel,"powder-coated steel",f"110 × {g.depth+110:g} × 10; 4 Ø8.6 holes",(sx*100,0,0))
  for end,sy in (("f",-1),("b",1)):
   y=sy*(g.depth/2-POST/2)
   pad=rounded_plate(100,48,PAD_H,(x,sy*(g.depth/2+30),PAD_H/2),6)
   add(f"pad_{side}{end}","pad","elastomer-pad",pad,VINYL,"elastomer","100 × 48 × 13, bonded concept",(sx*100,sy*25,-35))
   prefix=side+end
   plate=rounded_plate(88,66,PLATE_T,(x,y,ZBASE+PLATE_T/2),3)
   for dx in (-29,29):plate=bore(plate,4.3,(x+dx,y,ZBASE-1),(0,0,1),PLATE_T+2)
   plate_id=add(f"plate_{prefix}","plate","post-plate",plate,steel,"steel", "88 × 66 × 6; welded to post in concept; weld not modelled",(sx*120,sy*60,40))
   for j,dx in enumerate((-29,29)):
    fasten(f"floor_{prefix}{j}",[base,plate_id],(x+dx,y,ZPOST),(0,0,-1),BASE_T+PLATE_T)
   # Hollow post. X holes in all four posts; Y holes at rear only.
   h=g.height-CAP-ZPOST
   post=box(POST,POST,h,(x,y,ZPOST+h/2)).cut(box(POST-2*WALL,POST-2*WALL,h+2,(x,y,ZPOST+h/2)))
   for z in g.holes:post=bore(post,4.3,(x-POST/2-1,y,z),(1,0,0),POST+2)
   if sy==1:
    for z in (115,g.height-70):
     post=bore(post,4.3,(x,y-POST/2-1,z),(0,1,0),POST+2)
   add(f"post_{prefix}","post","rear-post" if sy==1 else "front-post",post,steel,"powder-coated steel",f"36 × 36 × 2.2 hollow; X hole pitch {g.pitch:g} mm",(sx*135,sy*110,55))
   cap=rounded_plate(36,36,CAP,(x,y,g.height-CAP/2),.9).fuse(box(31.2,31.2,12,(x,y,g.height-CAP-6)))
   add(f"cap_{prefix}","cap","post-cap",cap,VINYL,"polymer cap","31.2 mm plug; nominal 0.2 mm radial/side gap",(sx*135,sy*110,125))
 # Detached rear tie rails create transverse connections at reserved heights.
 for k,z in enumerate((115,g.height-70)):
  yc=g.depth/2+10
  rail=box(g.width,20,38,(0,yc,z)).cut(box(g.width+2,20-2*WALL,38-2*WALL,(0,yc,z)))
  for sx in (-1,1):
   x=sx*(g.width/2-POST/2);rail=bore(rail,4.3,(x,yc-11,z),(0,1,0),22)
  rid=add(f"rear_tie_{k}","tie","rear-tie",rail,steel,"powder-coated steel",f"{g.width:g} × 20 × 38, hollow, end-open",(0,180,(-1 if k==0 else 1)*55))
  for side,sx in (("l",-1),("r",1)):
   x=sx*(g.width/2-POST/2);y=g.depth/2-POST/2
   fasten(f"tie_{k}_{side}",[f"post_{side}b",rid],(x,y-POST/2,z),(0,1,0),POST+20)
 # Individual shelf rails, decks and recessed mechanical retention fasteners.
 for shelf,z in enumerate(g.zcentres):
  rail_ids={}
  for side,sx in (("l",-1),("r",1)):
   x=sx*(g.width/2-POST-RAIL_W/2)
   rail=box(RAIL_W,g.depth,RAIL_H,(x,0,z)).cut(box(RAIL_W-2*WALL,g.depth+2,RAIL_H-2*WALL,(x,0,z)))
   for sy in (-1,1):
    y=sy*(g.depth/2-POST/2);rail=bore(rail,4.3,(x-RAIL_W/2-1,y,z),(1,0,0),RAIL_W+2)
   for sy in (-1,1):
    y=sy*(g.depth/2-95);rail=bore(rail,3.3,(x,y,z-RAIL_H/2-1),(0,0,1),RAIL_H+2)
   rid=add(f"rail_{shelf}_{side}","rail","shelf-side-rail",rail,steel,"powder-coated steel",f"{RAIL_W:g} × {g.depth:g} × {RAIL_H:g}, 2.2 wall; two Ø8.6 + two Ø6.6 bores",(sx*110,0,40+24*shelf))
   rail_ids[side]=(rid,x)
   for end,sy in (("f",-1),("b",1)):
    y=sy*(g.depth/2-POST/2)
    fasten(f"rail_{shelf}_{side}{end}",[f"post_{side}{end}",rid],(sx*g.width/2,y,z),(-sx,0,0),POST+RAIL_W)
  dz=z+RAIL_H/2+DECK/2;top=dz+DECK/2
  deck=rounded_plate(g.width-2*POST-4,g.depth-4,DECK,(0,0,dz),4)
  for side,(rid,x) in rail_ids.items():
   for sy in (-1,1):
    y=sy*(g.depth/2-95)
    deck=bore(deck,3.3,(x,y,top-DECK-1),(0,0,1),DECK+2)
    deck=bore(deck,6.2,(x,y,top-5),(0,0,1),6)
  deck_id=add(f"deck_{shelf}","deck","deck-panel",deck,wood,"veneered wood concept",f"{g.width-2*POST-4:g} × {g.depth-4:g} × 22; 4 recessed holes",(0,-160,90+38*shelf))
  for side,(rid,x) in rail_ids.items():
   for end,sy in (("f",-1),("b",1)):
    y=sy*(g.depth/2-95)
    fasten(f"deck_{shelf}_{side}{end}",[deck_id,rid],(x,y,top-5),(0,0,-1),DECK-5+RAIL_H,6,True)
 # Exploded translations for hardware are relative to the mating component's
 # separation, not a motion proof. Move the entire hardware set with the first
 # bearing component, then offset along the fastener axis.
 lookup={p.name:p for p in parts}
 for j in joints:
  for suffix in ("_bolt","_nut"):
   part=lookup[j.name+suffix]
   component=lookup[j.body_ids[0 if suffix=="_bolt" else -1]]
   part.explode_mm=tuple(component.explode_mm[k]+part.explode_mm[k] for k in range(3))
 return parts,joints

def intersects(a,b):
 v=0.
 if min(min(a[1][k+3],b[1][k+3])-max(a[1][k],b[1][k]) for k in range(3))>EPS:
  v=max(0.,a[0].intersect(b[0]).Volume())
  return True,v
 return False,0.

def audit(g,parts,joints):
 start=time.time()
 lut={p.name:p for p in parts}
 records=[]; boxes={}
 for p in parts:
  b=bb(p.shape);boxes[p.name]=(p.shape,b)
  records.append(dict(name=p.name,kind=p.kind,sku=p.sku,material=p.material,color_srgb=p.color,
   bbox_mm=b,volume_mm3=p.shape.Volume(),explode_mm=p.explode_mm,detail=p.detail))
 collisions=[]; n=0; maxvol=0
 for a,b in combinations(parts,2):
  actual,v=intersects(boxes[a.name],boxes[b.name])
  n+=actual;maxvol=max(v,maxvol)
  if v>OVERLAP:collisions.append([a.name,b.name,v])
 probes=[]
 for j in joints:
  # Cylinder radius 0.02 mm below nominal bore. Use actual Boolean to verify
  # a continuous insertion envelope through the designated joined solids.
  test=cyl(j.r_hole-.02,j.grip+.04,along(j.p,j.d,-.02),j.d)
  # At the head seat, recess is wider; test additional cylinder in recess.
  v=max(max(0,lut[name].shape.intersect(test).Volume()) for name in j.body_ids)
  seat=0
  if j.head_recess:
   p=along(j.p,j.d,-4.98)
   h=cyl(6.18,4.98,p,j.d)
   seat=max(0,lut[j.body_ids[0]].shape.intersect(h).Volume())
  # Full clearance of shank, bearing positions from actual assembly geometry.
  probes.append(dict(joint=j.name,axis=j.d,centre_mm=j.p,nominal_mm=j.nominal,bore_mm=j.r_hole*2,grip_mm=j.grip,
   body_ids=j.body_ids,probe_overlap_mm3=v,head_recess_overlap_mm3=seat,passed=v<=OVERLAP and seat<=OVERLAP))
 gaps=[]
 for i,z in enumerate(g.zcentres):
  deck=boxes[f"deck_{i}"][1];l=boxes[f"rail_{i}_l"][1];r=boxes[f"rail_{i}_r"][1]
  leftpost=boxes["post_lf"][1];rightpost=boxes["post_rf"][1]
  a=deck[0]-leftpost[3];b=rightpost[0]-deck[3];c=deck[2]-l[5];d=deck[2]-r[5]
  gaps.append(dict(shelf=i,deck_height_mm=deck[5],left_clearance_mm=a,right_clearance_mm=b,
   rail_seat_left_mm=c,rail_seat_right_mm=d,pass_=abs(a-2)<EPS and abs(b-2)<EPS and abs(c)<EPS and abs(d)<EPS))
 # Nominal overall envelope compared to actual analytic bounding boxes.
 outer=tuple(min(x[1][k] for x in boxes.values()) for k in range(3))+tuple(max(x[1][k] for x in boxes.values()) for k in range(3,6))
 dims=tuple(outer[i+3]-outer[i] for i in range(3))
 bpass=max(abs(a-b) for a,b in zip(dims,g.footprint))<EPS
 return dict(case=g.name,units="mm",solid_count=len(parts),all_solids_valid=all(p.shape.isValid() and len(p.shape.Solids())==1 for p in parts),
   expected_envelope_mm=g.footprint,measured_envelope_mm=dims,envelope_bbox_mm=outer,envelope_pass=bpass,
   pair_candidates=len(parts)*(len(parts)-1)//2,exact_boolean_pairs=n,max_overlap_mm3=maxvol,overlaps=collisions,
   joint_count=len(joints),probes=probes,deck_gaps=gaps,part_manifest=records,
   pass_=not collisions and bpass and all(p["passed"] for p in probes) and all(a["pass_"] for a in gaps),seconds=round(time.time()-start,3))

def bom(parts):
 groups={}
 for p in parts:
  b=bb(p.shape);d=sorted(round(b[k+3]-b[k],4) for k in range(3));key=p.sku
  if key not in groups:groups[key]=dict(sku=p.sku,kind=p.kind,material=p.material,quantity=0,representative_part=p.name,dimensions_sorted_mm=" × ".join(str(x) for x in d),part_detail=p.detail,volume_each_mm3=round(p.shape.Volume(),3))
  row=groups[key];row["quantity"]+=1
  if abs(row["volume_each_mm3"]-p.shape.Volume())>.02:raise ValueError("Non-identical repeated SKU "+key)
 return list(groups.values())

def _export_into(g,parts,joints,out,config,skip_mesh=False):
 # Geometry and BOM validation precede serialization. The final destination
 # is published only after model and STEP round-trip checks succeed.
 report=audit(g,parts,joints)
 if not report["pass_"]:
  print(json.dumps({k:v for k,v in report.items() if k not in ("part_manifest","probes")},indent=2))
  print("failed probes",[x for x in report["probes"] if not x["passed"]])
  raise ValueError("geometry gate failed")
 rows=bom(parts)
 out.mkdir(parents=True,exist_ok=True)
 a=cq.Assembly(name="TESSERA_"+g.name)
 for p in parts:a.add(p.shape,name=p.name,color=cq.Color(*p.color))
 a.export(str(out/"assembly.step"),"STEP")
 mesh_stats=glb_write(out/"assembly.glb",parts,bb) if not skip_mesh else None
 report["web_mesh"]=mesh_stats
 if not skip_mesh:
  # Companion metadata uses the exact names/translations of the GLB meshes.
  # Web source is not required for CAD generation and no external fetch occurs.
  (out/"scene.json").write_text(json.dumps({"parts":[{"name":p.name,"kind":p.kind,
    "detail":p.detail,"explode":list(p.explode_mm),"bbox_mm":list(bb(p.shape))} for p in parts],
    "bbox_mm":report["envelope_bbox_mm"]},
    ensure_ascii=False,separators=(",",":"))+"\n",encoding="utf-8")
 (out/"config.json").write_text(json.dumps(config,indent=2)+"\n",encoding="utf-8")
 # Representative exact CAD part exports, oriented in assembly but translated
 # to min XYZ=0. Individual solids remain separate in assembly STEP.
 with (out/"bom.csv").open("w",newline="",encoding="utf-8") as f:
  wr=csv.DictWriter(f,fieldnames=list(rows[0]));wr.writeheader();wr.writerows(rows)
 if not skip_mesh:
  stls=out/"parts";stls.mkdir(exist_ok=True)
  lut={p.name:p for p in parts}
  for row in rows:
   p=lut[row["representative_part"]];b=bb(p.shape);local=p.shape.translate(V(tuple(-v for v in b[:3])))
   cq.exporters.export(local,str(stls/(row["sku"]+".stl")),exportType="STL",tolerance=.08,angularTolerance=.15,opt={"ascii":False})
  with zipfile.ZipFile(out/"parts.zip","w",zipfile.ZIP_DEFLATED) as z:
   for item in sorted(stls.glob("*.stl")):z.write(item,"parts/"+item.name)
   z.write(out/"bom.csv","bom.csv");z.write(out/"config.json","config.json")
  for item in stls.glob("*.stl"):item.unlink()
  stls.rmdir()
 # Verify neutral STEP parse in OCCT (independent FreeCAD check separate).
 imported=cq.importers.importStep(str(out/"assembly.step"))
 solids=imported.solids().vals();native=sorted(p.shape.Volume() for p in parts);loaded=sorted(s.Volume() for s in solids)
 diff=max((abs(x-y)/x for x,y in zip(native,loaded)),default=1)
 report["step_reimport"]={"solid_count":len(solids),"all_valid":all(s.isValid() for s in solids),"max_relative_volume_difference":diff}
 report["step_reimport"]["pass"]=len(solids)==len(parts) and report["step_reimport"]["all_valid"] and diff<1e-6
 report["unique_skus"]=len(rows)
 report["pass_"]=report["pass_"] and report["step_reimport"]["pass"]
 (out/"verification.json").write_text(json.dumps(report,indent=2)+"\n")
 print(g.name,json.dumps({k:report[k] for k in ("solid_count","unique_skus","measured_envelope_mm","pair_candidates","exact_boolean_pairs","max_overlap_mm3","joint_count","step_reimport","seconds","pass_")}),flush=True)
 if not report["pass_"]:raise ValueError("STEP reimport failed")
 return report

def ensure_empty_output(out):
 if out.is_symlink() or (out.exists() and (not out.is_dir() or any(out.iterdir()))):
  raise ValueError("Output must be a new or empty directory (not a symbolic link).")

def export_assembly(g,parts,joints,out,config,skip_mesh=False):
 out=Path(out)
 ensure_empty_output(out)
 out.parent.mkdir(parents=True,exist_ok=True)
 # Same-filesystem staging allows atomic publication after gate/roundtrip.
 with tempfile.TemporaryDirectory(prefix=".tessera-stage-",dir=out.parent) as temp:
  stage=Path(temp)/"payload"
  report=_export_into(g,parts,joints,stage,config,skip_mesh)
  ensure_empty_output(out)
  was_empty=out.exists()
  if was_empty:out.rmdir()
  try:stage.rename(out)
  except OSError:
   if was_empty and not out.exists():out.mkdir()
   raise
 return report

def cli():
 ap=argparse.ArgumentParser(description=__doc__);ap.add_argument("config",type=Path);ap.add_argument("--out",type=Path,required=True);ap.add_argument("--skip-mesh",action="store_true");args=ap.parse_args()
 try:
  ensure_empty_output(args.out)
  data=json.loads(args.config.read_text(encoding="utf-8"));g=parse(data);p,j=build(g);export_assembly(g,p,j,args.out,data,args.skip_mesh)
 except (ValueError,OSError,RuntimeError) as exc:
  print(str(exc),file=sys.stderr);return 1
 return 0
if __name__=="__main__":sys.exit(cli())

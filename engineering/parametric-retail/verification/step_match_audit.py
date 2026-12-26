"""Independent FreeCAD STEP world-position/volume/center-of-mass matching.

Run after both geometry stress scripts, in full portfolio checkout:
PYTHONPATH=/usr/lib/freecad/lib /usr/bin/python3 verification/step_match_audit.py --out result.json
This is native app reimport, not a second geometry kernel.
"""
import json,argparse
from pathlib import Path
import FreeCAD,Part
ROOT=Path(__file__).resolve().parents[3]
def box(s):
 b=s.optimalBoundingBox(False,False)
 return [b.XMin,b.YMin,b.ZMin,b.XMax,b.YMax,b.ZMax]
def com(s):
 v=s.CenterOfMass
 return [v.x,v.y,v.z]
def run():
 result={}
 for family in ("parametric-fixture","parametric-retail"):
  base=ROOT/"engineering"/family;stress=json.loads((base/"verification/geometry-stress.json").read_text())
  for path in sorted((base/"examples").glob("*/assembly.step")):
   case=path.parent.name;expected=stress["cases"][case]["manifests"]
   assert expected
   solids=list(Part.read(str(path)).Solids)
   observed=[dict(bbox_mm=box(s),center_of_mass_mm=com(s),volume_mm3=s.Volume,valid=s.isValid()) for s in solids]
   remaining=list(observed);errors=[];maxbbox=maxcom=maxvol=0.
   for p in expected:
    def diff(q):
     b=max(abs(a-b) for a,b in zip(p["bbox_mm"],q["bbox_mm"]))
     c=max(abs(a-b) for a,b in zip(p["center_of_mass_mm"],q["center_of_mass_mm"]))
     v=abs(p["volume_mm3"]-q["volume_mm3"])/p["volume_mm3"]
     return b,c,v
    if not remaining:errors.append(str(p["name"])+": missing");continue
    q=min(remaining,key=lambda q:sum(diff(q)));remaining.remove(q);b,c,v=diff(q)
    maxbbox=max(maxbbox,b);maxcom=max(maxcom,c);maxvol=max(maxvol,v)
    if b>.001 or c>.001 or v>1e-6 or not q["valid"]:errors.append(dict(part=p["name"],bbox_error_mm=b,center_error_mm=c,volume_error_fraction=v))
   key=family+"/"+case;result[key]=dict(expected=len(expected),reread=len(solids),valid=sum(q["valid"] for q in observed),max_bbox_error_mm=maxbbox,max_center_error_mm=maxcom,max_volume_error_fraction=maxvol,errors=errors,unmatched=len(remaining),pass_=not errors and not remaining and len(expected)==len(solids))
   print(key,result[key],flush=True)
 return dict(FreeCAD=FreeCAD.Version(),cases=result,all_pass=len(result)==6 and all(v["pass_"] for v in result.values()))
if __name__=="__main__":
 a=argparse.ArgumentParser(description=__doc__);a.add_argument("--out",type=Path,required=True);args=a.parse_args();r=run();args.out.write_text(json.dumps(r,indent=2)+"\n")
 raise SystemExit(0 if r["all_pass"] else 1)

"""Independent native STEP import (FreeCAD 0.20+, system Python)."""
import json
from itertools import combinations
from pathlib import Path
import FreeCAD, Part
root=Path(__file__).resolve().parents[1]
summary={"FreeCAD":FreeCAD.Version(),"cases":{}}
for file in sorted((root/"examples").glob("*/assembly.step")):
 exp=json.loads(file.with_name("manifest.json").read_text())["parts"]
 solids=list(Part.read(str(file)).Solids)
 unmatched=list(solids); volume_errors=[]; bbox_errors=[]
 def bounds(s):
  b=s.optimalBoundingBox(False,False);return [b.XMin,b.YMin,b.ZMin,b.XMax,b.YMax,b.ZMax]
 # Match full world bounds and volume; no assumption about STEP order.
 for p in exp:
  def dist(s):return max(abs(a-b) for a,b in zip(bounds(s),p["bbox_mm"]))
  if not unmatched:break
  q=min(unmatched,key=dist);unmatched.remove(q)
  bbox_errors.append(dist(q));volume_errors.append(abs(q.Volume-p["volume_mm3"])/p["volume_mm3"])
 overlaps=[];calls=0;mx=0
 for (i,a),(j,b) in combinations(enumerate(solids),2):
  aa,bb=bounds(a),bounds(b)
  if min(min(aa[k+3],bb[k+3])-max(aa[k],bb[k]) for k in range(3))<1e-6:continue
  calls+=1;v=a.common(b).Volume;mx=max(mx,v)
  if v>.01:overlaps.append([i,j,v])
 r={"native_solids":len(solids),"expected":len(exp),"valid":sum(s.isValid() for s in solids),"max_bbox_error_mm":max(bbox_errors),"max_relative_volume_error":max(volume_errors),"actual_boolean_calls":calls,"all_pairs":len(solids)*(len(solids)-1)//2,"max_overlap_mm3":mx,"overlaps":overlaps}
 r["passed"]=r["valid"]==r["expected"]==r["native_solids"] and not unmatched and r["max_bbox_error_mm"]<.001 and r["max_relative_volume_error"]<1e-6 and not overlaps
 summary["cases"][file.parent.name]=r
summary["all_pass"]=all(r["passed"] for r in summary["cases"].values()) and len(summary["cases"])==3
(root/"verification/freecad-results.json").write_text(json.dumps(summary,indent=2))
print(json.dumps(summary,indent=2));raise SystemExit(0 if summary["all_pass"] else 1)

"""Independent STEP verification with the system FreeCAD Python module (not CadQuery).
Linux example: PYTHONPATH=/usr/lib/freecad/lib /usr/bin/python3 verification/freecad_import.py
"""
from itertools import combinations
import json
from pathlib import Path
import FreeCAD
import Part
root=Path(__file__).resolve().parents[1]
summary={"freecad_version":FreeCAD.Version(),"cases":{}}
for case in sorted((root/"examples").glob("*/assembly.step")):
    source=json.loads(case.with_name("verification.json").read_text())
    shp=Part.read(str(case))
    solids=list(shp.Solids)
    native=sorted(p["volume_mm3"] for p in source["part_manifest"])
    reread=sorted(s.Volume for s in solids)
    max_relative=max((abs(a-b)/a for a,b in zip(native,reread)),default=0.)
    max_overlap=0.; actual=0; aabb_zero=0; bad=[]
    for (i,a),(j,b) in combinations(enumerate(solids),2):
        ab,bb=a.BoundBox,b.BoundBox
        delta=[min(getattr(ab,k+"Max"),getattr(bb,k+"Max"))-max(getattr(ab,k+"Min"),getattr(bb,k+"Min")) for k in "XYZ"]
        if min(delta)<=1e-5:
            aabb_zero+=1
            continue
        actual+=1
        v=max(0.,a.common(b).Volume)
        max_overlap=max(max_overlap,v)
        if v>.01: bad.append([i,j,v])
    valid=all(s.isValid() and not s.isNull() for s in solids)
    result={"step_bodies":len(solids),"expected":len(native),"all_solids_valid":valid,
            "max_relative_volume_difference":max_relative,"exact_boolean_pairs":actual,"aabb_zero":aabb_zero,
            "max_overlap_mm3":max_overlap,"bad":bad}
    result["pass"]=len(native)==len(solids) and valid and max_relative<1e-6 and not bad
    summary["cases"][case.parent.name]=result
summary["all_pass"]=set(summary["cases"])=={"compact","atelier","gallery"} and all(c["pass"] for c in summary["cases"].values())
(root/"verification/freecad-results.json").write_text(json.dumps(summary,indent=2)+"\n")
print(json.dumps(summary,indent=2))
raise SystemExit(0 if summary["all_pass"] else 1)

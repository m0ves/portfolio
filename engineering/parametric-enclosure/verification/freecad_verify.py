#!/usr/bin/env python3
"""Independent application-level STEP import audit using FreeCAD 1.0/Part.

Run with a Python interpreter that can import FreeCAD: see README.
"""
import json,sys,math,itertools
from pathlib import Path
if len(sys.argv)>2:
    sys.path.insert(0,sys.argv[2])
import FreeCAD,Part
root=Path(sys.argv[1]).resolve()
reports={}
for kind in ("compact","wide","service"):
    directory=root/"examples"/kind
    qa=json.loads((directory/"verification.json").read_text())
    source=Part.read(str(directory/"assembly.step"))
    solids=source.Solids
    def box(s):
        b=s.BoundBox
        return [b.XMin,b.YMin,b.ZMin,b.XMax,b.YMax,b.ZMax]
    loaded=sorted([(s.Volume,box(s)) for s in solids],key=lambda x:(round(x[0],4),*[round(k,4) for k in x[1]]))
    original=sorted([(x["volume_mm3"],x["bbox_mm"]) for x in qa["parts"]],key=lambda x:(round(x[0],4),*[round(k,4) for k in x[1]]))
    vdelta=max(abs(x[0]-y[0]) for x,y in zip(loaded,original))
    bdelta=max(abs(a-b) for x,y in zip(loaded,original) for a,b in zip(x[1],y[1]))
    clashes=[]; candidates=0; mx=0
    for (i,s),(j,t) in itertools.combinations(enumerate(solids),2):
        a,b=box(s),box(t)
        if all(min(a[k+3],b[k+3])-max(a[k],b[k])>1e-5 for k in range(3)):
            candidates+=1
            overlap=s.common(t).Volume
            mx=max(overlap,mx)
            if overlap>1e-4:clashes.append([i,j,overlap])
    passed=len(solids)==len(original) and source.isValid() and all(s.isValid() for s in solids) and not clashes and vdelta<.01 and bdelta<.002
    reports[kind]={"solids":len(solids),"expected":len(original),"valid":source.isValid(),
                   "all_valid":all(s.isValid() for s in solids),
                   "candidate_pairs":candidates,"all_pairs":len(solids)*(len(solids)-1)//2,
                   "max_overlap_mm3":mx,"clashes":clashes,"max_volume_delta_mm3":vdelta,
                   "max_bbox_delta_mm":bdelta,"full_assembly_bbox_mm":box(source),"passed":passed}
    print(kind,reports[kind])
output={"application":"FreeCAD","version":FreeCAD.Version(),"cases":reports,"passed":all(x["passed"] for x in reports.values()),
        "scope":"Actual STEP reader and solids. Same Open Cascade geometry family; not an independent manufacturing certificate."}
(root/"verification"/"freecad.json").write_text(json.dumps(output,indent=2)+"\n")
sys.exit(0 if output["passed"] else 1)

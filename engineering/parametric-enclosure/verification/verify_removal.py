"""Finite translation checks on the actual imported STEP solids.
Fasteners crossing a checked interface are assumed removed; not a process certificate.
"""
from pathlib import Path
import json,itertools,sys
import cadquery as cq
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from generate import bbox,vol,broad

def run(root):
    reports={}
    for kind in ("compact","wide","service"):
        base=root/"examples"/kind
        q=json.loads((base/"verification.json").read_text())
        imported=list(cq.importers.importStep(str(base/"assembly.step")).solids().vals())
        # Match independently imported solids to their measured source volume and pose.
        named={}
        for record in q["parts"]:
            candidates=[s for s in imported if abs(vol(s)-record["volume_mm3"])<.01 and
                        max(abs(a-b) for a,b in zip(bbox(s),record["bbox_mm"]))<.002]
            if len(candidates)!=1: raise RuntimeError(f"Unmatched part: {kind} {record['name']}")
            named[record["name"]]=candidates[0]
            imported.remove(candidates[0])
        assert not imported
        cfg=q["configuration"]
        W,D,H=map(cfg.get,("width","depth","height"))
        cases=[
            ("lid",(0,0,H+10), {f"lid_screw_{i:02d}" for i in range(1,5)}),
            ("front",(0,-D-10,0), {f"front_screw_{i:02d}" for i in range(1,5)}),
            ("rear",(0,D+10,0), {f"rear_screw_{i:02d}" for i in range(1,5)}),
            ("tray",(0,0,H+10), {"lid",*[f"lid_screw_{i:02d}" for i in range(1,5)],
                                 *[f"tray_screw_{i:02d}" for i in range(1,5)]})
        ]
        rows=[]
        for part,direction,removed in cases:
            others={k:s for k,s in named.items() if k!=part and k not in removed}
            bounds={k:bbox(s) for k,s in others.items()}
            clashes=[]; candidate_pairs=0; possible_pairs=0; mx=0
            for i in range(25):
                f=i/24
                moving=named[part].translate(tuple(f*x for x in direction))
                b=bbox(moving)
                for k,s in others.items():
                    possible_pairs+=1
                    if broad(b,bounds[k]):
                        candidate_pairs+=1;volume=vol(moving.intersect(s));mx=max(mx,volume)
                        if volume>1e-4:clashes.append({"step":i,"part":k,"overlap_mm3":volume})
            rows.append({"moving_part":part,"translation_mm":direction,"samples":25,
                         "assumed_removed":sorted(removed),"potential_pairs":possible_pairs,"boolean_candidate_pairs":candidate_pairs,
                         "max_overlap_mm3":mx,"clashes":clashes,"passed":not clashes})
        reports[kind]={"actions":rows,"passed":all(x["passed"] for x in rows)}
    return {"scope":"Actual STEP reader; finite samples of simple removal translations after explicitly listed fasteners/parts are removed, not continuous motion certification or assembly instructions.", "cases":reports,"passed":all(v["passed"] for v in reports.values())}

if __name__=="__main__":
    report=run(ROOT)
    (ROOT/"verification"/"removal.json").write_text(json.dumps(report,indent=2)+"\n")
    for kind,case in report["cases"].items():
        print(kind,case["passed"],sum(x["potential_pairs"] for x in case["actions"]),sum(x["boolean_candidate_pairs"] for x in case["actions"]))
    sys.exit(0 if report["passed"] else 1)

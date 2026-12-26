"""Independent boundary cases and sampled bolt/nut extraction from catalog CAD.
No actual mounting order, real wrench accessibility, force or stability claims.
"""
import json,sys,time,itertools,argparse
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from generate import parse,build,audit,bb,EPS,OVERLAP,V
INPUTS={
 "min":[620,380,1000,64,[0,3],"pearl"],
 "max":[1240,520,1900,96,[0,2,4,6,15],"moss"],
 "min_height_max_shelves":[620,380,1000,96,[0,2,4,6],"graphite"],
 "near_top":[1240,380,1900,64,[3,7,11,15,23],"pearl"],
 "exact_spacing":[620,520,1400,90,[0,2,4,6,8],"graphite"],
 "fractional":[723.7,419.3,1274.6,72.25,[0,3,7,12],"moss"],
 "fractional_boundary":[1200.1,380.5,1000.0001,64.0001,[0,9],"pearl"],
}
FIELDS=["frame_width_mm","frame_depth_mm","height_mm","pitch_mm","shelf_slots","finish"]
def bbox_overlap(a,b):return all(min(a[i+3],b[i+3])-max(a[i],b[i])>EPS for i in range(3))
def extract(parts,joints):
    lut={p.name:p for p in parts};bounds={p.name:bb(p.shape) for p in parts}
    samples=0;exact=0;pairs=0;mx=0.;violations=[];ground=[]
    for j in joints:
        nh=7.5 if j.nominal==8 else 6
        for suffix,sign,length in [("_bolt",-1,j.grip+nh+2.1),("_nut",1,nh+2.1)]:
            p=lut[j.name+suffix]
            for f in (0.,.25,.5,.75,1.):
                dx=tuple(sign*length*f*v for v in j.d)
                s=p.shape.translate(V(dx)); b=bb(s);samples+=1
                if b[2]<-EPS:
                    ground.append(dict(part=p.name,progress=f,under_floor_mm=-b[2]))
                for q in parts:
                    if q.name==p.name:continue
                    pairs+=1
                    if not bbox_overlap(b,bounds[q.name]):continue
                    exact+=1;v=s.intersect(q.shape).Volume();mx=max(mx,v)
                    if v>OVERLAP:violations.append(dict(part=p.name,against=q.name,progress=f,overlap_mm3=v))
    return dict(samples=samples,pair_checks=pairs,exact_boolean_calls=exact,max_overlap_mm3=mx,violations=violations,
        floor_blocked_samples=ground,pass_nominal=not violations,
        limitation="Floor is an external plane, not a component. Downward removal below z=0 is not physically accessible with the nominal floor in place.")
def run(out):
    configs={p.stem:json.loads(p.read_text()) for p in (ROOT/"configs").glob("*.json")}
    configs.update({key:dict(zip(FIELDS,values),name=key) for key,values in INPUTS.items()})
    results={}
    for name,c in configs.items():
        g=parse(c);parts,joints=build(g);r=audit(g,parts,joints)
        result=dict(config=c,solids=r["solid_count"],nominal_pairs=r["pair_candidates"],nominal_overlap_mm3=r["max_overlap_mm3"],
            exact_boolean_pairs=r["exact_boolean_pairs"],joint_count=r["joint_count"],passed_nominal=r["pass_"],
            bbox_mm=r["envelope_bbox_mm"],measured_mm=r["measured_envelope_mm"])
        if name not in INPUTS:
            result["extraction"]=extract(parts,joints)
            result["manifests"]=[dict(name=p.name,bbox_mm=bb(p.shape),volume_mm3=p.shape.Volume(),center_of_mass_mm=p.shape.Center().toTuple()) for p in parts]
        result["pass"]=r["pass_"] and result.get("extraction",{}).get("pass_nominal",True)
        results[name]=result
        print(name,result["pass"],"solids",result["solids"],"pairs",result["nominal_pairs"],"floor-blocked",len(result.get("extraction",{}).get("floor_blocked_samples",[])),flush=True)
        out.write_text(json.dumps({"cases":results,"all_pass":len(results)==len(configs) and all(v["pass"] for v in results.values()),
           "method":"Analytic nominal geometry; sampled extraction one item at a time (five sample positions), no continuous motion, tool, load or physical safety validation."},indent=2)+"\n")
    return all(r["pass"] for r in results.values())
if __name__=="__main__":
    a=argparse.ArgumentParser(description=__doc__);a.add_argument("--out",type=Path,default=ROOT/"verification/geometry-stress.json")
    raise SystemExit(0 if run(a.parse_args().out) else 1)

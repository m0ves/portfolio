"""Generate independent extreme cases and sample simultaneous/mixed release.
A sampled collision test, never a proof of continuous motion or physical function.
"""
import json,sys,time,itertools,argparse
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from generate import parse,build,verify,bb,intersects,move_axis,Part,make_reference,TOL
INPUTS={
 "min_all":[250,190,10,100,70,28,25],
 "max_all":[520,390,20,360,230,60,34],
 "minwork_maxreach":[250,203,20,100,70,60,34],
 "tall_narrow":[250,390,12,100,230,38,34],
 "wide_shallow":[520,190,16,360,70,40,25],
 "fractional_tight":[321.4,238.4,13.43,190.2,107.2,29.4,33.1],
 "half_symmetric":[369.4,269.8,16.3,207.5,118.4,49.5,30.2],
 "mid_extreme":[520,266.4,10,100,70,60,25],
}
FIELDS=["base_width_mm","base_depth_mm","base_thickness_mm","work_width_mm","work_depth_mm","work_height_mm","reach_mm"]
def run(out):
    configs={p.stem:json.loads(p.read_text()) for p in (ROOT/"examples").glob("*.json")}
    configs.update({key:dict(zip(FIELDS,values),name=key) for key,values in INPUTS.items()})
    results={};groups=("x_clamp_front","x_clamp_rear","y_clamp")
    distances=[i*.5 for i in range(17)]
    # Include independently positioned clamps and finer simultaneous motion.
    poses=sorted(set(itertools.product((0.,4.,8.),repeat=3))|{(d,d,d) for d in distances})
    assert len(poses)==41
    for name,c in configs.items():
        g=parse(c);parts=build(g);r=verify(g,parts)
        moving=[p for p in parts if p.kind in {"shaft","knob","pad"}]
        fixed=[p for p in parts if p not in moving]+[Part("reference","reference","reference",make_reference(g))]
        cache={}
        for p in moving:
            for d in distances:
                s=move_axis(p.shape,p.group,d);cache[p.name,d]=(s,bb(s))
        fixed_boxes=[(p,bb(p.shape)) for p in fixed]
        max_v=0.;call_count=0;pair_count=0;fails=[]
        for pose in poses:
            pos=dict(zip(groups,pose));mm=[(p,*cache[p.name,pos[p.group]]) for p in moving]
            candidates=[(a,b) for a in mm for b in [(p,p.shape,b) for p,b in fixed_boxes]]+list(itertools.combinations(mm,2))
            pair_count+=len(candidates)
            for (p,s,a),(q,t,b) in candidates:
                if not intersects(a,b):continue
                call_count+=1
                v=s.intersect(t).Volume();max_v=max(max_v,v)
                if v>TOL:fails.append(dict(pose=pose,first=p.name,second=q.name,overlap_mm3=v))
        result=dict(config=c,solids=r["valid_solids"],nominal_pairs=r["pair_check"]["pairs"],nominal_overlap_mm3=r["pair_check"]["max_overlap_mm3"],
           anchor_count=len(r["anchor_probes"]),tool_probe_count=len(r["upper_access"])+len(r["lower_access"]),
           upstream_verify_pass=r["all_pass"],poses=len(poses),moving_pair_checks=pair_count,exact_boolean_calls=call_count,
           sampled_max_overlap_mm3=max_v,violations=fails,
           manifests=[dict(name=p.name,bbox_mm=bb(p.shape),volume_mm3=p.shape.Volume(),center_of_mass_mm=p.shape.Center().toTuple()) for p in parts] if name not in INPUTS else [])
        result["pass"]=r["all_pass"] and not fails
        results[name]=result
        print(name,result["pass"],"solids",result["solids"],"release poses",len(poses),"max overlap",max_v,flush=True)
        out.write_text(json.dumps({"cases":results,"all_pass":len(results)==len(configs) and all(v["pass"] for v in results.values()),
           "method":"Analytic nominal CAD; 41 mixed/simultaneous sampled positions; no continuous-clearance, load or fabrication claim."},indent=2)+"\n")
    return all(r["pass"] for r in results.values())
if __name__=="__main__":
    a=argparse.ArgumentParser(description=__doc__);a.add_argument("--out",type=Path,default=ROOT/"verification/geometry-stress.json")
    raise SystemExit(0 if run(a.parse_args().out) else 1)

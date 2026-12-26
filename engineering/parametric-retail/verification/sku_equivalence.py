"""Rebuild catalog shapes and test repeated BOM SKU congruence under rigid
translations and 24 positive orthogonal rotations, by analytic common volume.
No manufacturing orientation or thread/strength approval."""
import sys,json,argparse,itertools,importlib.util
from pathlib import Path
from collections import defaultdict
ROOT=Path(__file__).resolve().parents[3]
def module(p,name):
 sys.path.insert(0,str(p.parent));sp=importlib.util.spec_from_file_location(name,p);m=importlib.util.module_from_spec(sp);sys.modules[name]=m;sp.loader.exec_module(m);sys.path.pop(0)
 return m
def norm(s,bb):
 b=bb(s);return s.translate(tuple(-v for v in b[:3]))
def dims(s,bb):
 b=bb(s);return tuple(b[i+3]-b[i] for i in range(3))
def orientations(rep,bb):
 # First local quarter-turn about Z, then map original Z into six directions.
 for yaw in (0,90,180,270):
  p=rep.rotate((0,0,0),(0,0,1),yaw)
  for axis,ang in [((1,0,0),0),((1,0,0),90),((1,0,0),180),((1,0,0),270),((0,1,0),90),((0,1,0),270)]:
   s=norm(p.rotate((0,0,0),axis,ang),bb)
   yield s,dims(s,bb),s.Center().toTuple()
def run():
 result={}
 for family,key in [('parametric-fixture','align_shape'),('parametric-retail','tess_shape')]:
  path=ROOT/'engineering'/family; m=module(path/'generate.py',key);a=family.endswith('fixture')
  for cfg in sorted((path/('examples' if a else 'configs')).glob('*.json')):
   g=m.parse(json.loads(cfg.read_text()));parts=m.build(g);parts=parts if a else parts[0]
   groups=defaultdict(list)
   for p in parts:groups[p.kind if a else p.sku].append(p)
   misses=[];matches=0;boolean_calls=0;mx=0
   for sku,arr in groups.items():
    first=arr[0];rep=first.shape
    if len(arr)==1:continue
    oriented=list(orientations(rep,m.bb))
    for p in arr[1:]:
     s=norm(p.shape,m.bb);dim=dims(s,m.bb);c=s.Center().toTuple()
     best=None
     for candidate,dd,cc in oriented:
      if max(abs(x-y) for x,y in zip(dim,dd))>.001 or max(abs(x-y) for x,y in zip(c,cc))>.001:continue
      boolean_calls+=1;dv=max(0.,candidate.Volume()+s.Volume()-2*candidate.intersect(s).Volume())
      if best is None or dv<best:best=dv
      if dv<.01:break
     if best is None or best>=.01:misses.append(dict(sku=sku,name=p.name,minimum_symdiff_mm3=best))
     else:matches+=1;mx=max(mx,best)
   k=family+"/"+cfg.stem;result[k]=dict(instances=len(parts),sku_count=len(groups),repeated_instances=len(parts)-len(groups),matched=matches,boolean_calls=boolean_calls,max_symdiff_mm3=mx,misses=misses,pass_=not misses)
   print(k,result[k],flush=True)
 return dict(cases=result,all_pass=len(result)==6 and all(q["pass_"] for q in result.values()),method="Analytic common volume after translation/min-normalization and one of 24 right-handed orthogonal rotations; repeated CAD parts correspond to a representative SKU.")
if __name__=="__main__":
 a=argparse.ArgumentParser(description=__doc__);a.add_argument("--out",type=Path,required=True);args=a.parse_args();r=run()
 args.out.write_text(json.dumps(r,indent=2)+"\n")
 raise SystemExit(0 if r["all_pass"] else 1)

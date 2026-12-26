from pathlib import Path
from itertools import combinations
import sys,json,hashlib,argparse
import FreeCAD,Part
parser=argparse.ArgumentParser(description='Read all eight published civilian CAD STEP assemblies using FreeCAD')
parser.add_argument('--out',type=Path,required=True,help='JSON report')
args=parser.parse_args()
R=Path(__file__).resolve().parents[2]
def bb(s):
 b=s.BoundBox
 return (b.XMin,b.YMin,b.ZMin,b.XMax,b.YMax,b.ZMax)
out={"FreeCAD":FreeCAD.Version(),"cases":{}}
for project in ("parametric-tank-generator","parametric-enclosure","parametric-workshop"):
 d=R/project
 files=(sorted((d/'examples/step').glob('*.step')) if project.endswith('tank-generator') else sorted((d/'examples').glob('*/assembly.step')))
 results={}
 for f in files:
  tank=project.endswith('tank-generator');kind=f.stem if tank else f.parent.name
  report=json.loads((f.with_suffix('.check.json') if tank else f.parent/'verification.json').read_text())
  shape=Part.read(str(f));solids=list(shape.Solids)
  pair_count=len(solids)*(len(solids)-1)//2; exact=0;worst=0.; clashes=[]
  bounds=[bb(s) for s in solids]
  for (i,s),(j,t) in combinations(enumerate(solids),2):
   a,b=bounds[i],bounds[j]
   if min(min(a[k+3],b[k+3])-max(a[k],b[k]) for k in range(3))<=1e-5:continue
   exact+=1;v=s.common(t).Volume;worst=max(v,worst)
   if v>(.0001 if project.endswith('enclosure') else .01):clashes.append([i,j,v])
  expected=report['solids'] if tank else len(report['parts'] if project.endswith('enclosure') else report['part_manifest'])
  result={'filename':f.relative_to(d).as_posix(),'sha256':hashlib.sha256(f.read_bytes()).hexdigest(),'expected_solids':expected,'solids':len(solids),'valid':shape.isValid() and all(s.isValid() and not s.isNull() for s in solids),'pair_count':pair_count,'boolean_candidates':exact,'max_overlap_mm3':worst,'clashes':clashes,'bbox_mm':bb(shape)}
  if tank:
   result['volume_delta_mm3']=abs(sum(s.Volume for s in solids)-report['total_volume_mm3'])
   shell=next((s for s in solids if max(abs(x-y) for x,y in zip((s.BoundBox.XLength,s.BoundBox.YLength,s.BoundBox.ZLength),report['body_mm']))<1e-4),None)
   result['shell_measured_body_mm']=[shell.BoundBox.XLength,shell.BoundBox.YLength,shell.BoundBox.ZLength] if shell else None
   okay=result['volume_delta_mm3']<=.05 and shell is not None
  else:
   parts=report['parts'] if project.endswith('enclosure') else report['part_manifest']
   observed=[(s.Volume,bb(s)) for s in solids]
   vmax=bmax=0.; unmatched=[]
   for p in parts:
    b=p['bbox_mm'];v=p['volume_mm3'];cands=[(i,abs(v-vi),max(abs(x-y) for x,y in zip(b,bi))) for i,(vi,bi) in enumerate(observed) if abs(v-vi)/max(v,1)<1e-6 and max(abs(x-y) for x,y in zip(b,bi))<.002]
    if len(cands)!=1:unmatched.append(p['name']);continue
    i,dv,db=cands[0];observed.pop(i);vmax=max(dv,vmax);bmax=max(db,bmax)
   result.update(max_body_volume_delta_mm3=vmax,max_body_bbox_delta_mm=bmax,unmatched=unmatched,remaining=len(observed))
   okay=not unmatched and not observed
  result['pass']=len(solids)==expected and result['valid'] and not clashes and okay
  results[kind]=result;print(project,kind,result['solids'],result['pass'],worst,flush=True)
 out['cases'][project]=results
 args.out.write_text(json.dumps(out,indent=2))
assert all(x['pass'] for v in out['cases'].values() for x in v.values())

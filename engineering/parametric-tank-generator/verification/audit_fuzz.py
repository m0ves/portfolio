"""Reproducible bounded variation, actual CAD builds on accepted inputs."""
from pathlib import Path
import random,json,sys,importlib.util,copy,time,argparse
parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--out',type=Path,required=True)
args=parser.parse_args();R=Path(__file__).resolve().parents[2]
def load(n,d):
 s=importlib.util.spec_from_file_location(n,R/d/'generate.py');m=importlib.util.module_from_spec(s);sys.modules[n]=m;s.loader.exec_module(m);return m
tank=load('tank','parametric-tank-generator');bc=load('bc','parametric-enclosure');gf=load('gf','parametric-workshop')
rng=random.Random(8261227);out={'seed':8261227,'cases':{}}
def f(a,b):return round(rng.uniform(a,b),3)
def tankcase(i):
 l,w,h=f(430,950),f(210,600),f(180,530);t=f(1.2,8)
 r=f(max(11,t+5.25),min(w,h)/2-12.5)
 c=dict(length=l,width=w,height=h,wall=t,corner_radius=r,mounts=bool(i%2),trim_rings=bool(i%3),end_plug=bool(i%4==0),top=[])
 if i%4==1 and h*.71-39>=r and h*.71+39<=h-r and (c['trim_rings'] or h*.71-39>=h*.46+2.4):c['side_cap']=True
 if w/2-r>28:
  kind=['port','lid','flange','cap','tower'][i%5]
  size=10 if kind=='port' else 24
  if kind in ('cap','tower') and w/2-r<34:kind='flange'
  c['top']=[dict(kind=kind,u=.5,y=0,size=size)]
 return c
def bcase(i):
 w,d=f(132,342),f(102,292);b,l,s,p,g=f(3,5.9),f(2.4,4.9),f(3,5.9),f(2.4,4.9),f(.15,.6);h=f(max(53,b+l+40.5),136)
 tx=f(50,min(w-55,w-2*(s+24)-.1));ty=f(35,min(d-60,d-2*(p+21)-.1))
 c=dict(name='sample-'+str(i),width=w,depth=d,height=h,base=b,lid=l,wall=s,panel=p,clearance=g,tray=dict(pitch_x=tx,pitch_y=ty,thickness=f(1.8,4),standoff=f(5,12)),vent=dict(banks=1 if i%2 else 0,slots=5 if i%2 else 0,length=18,width=3,pitch=6,bank_gap=7),front=[],rear=[])
 if i%3==0:c['front']=[dict(kind='circle',x=0,z=round(h/2,3),diameter=11)]
 if i%3==1:c['rear']=[dict(kind='rounded_rect',x=0,z=round(h/2,3),width=24,height=10,radius=2)]
 return c
def gcase(i):
 nx,ny=rng.randint(2,5),rng.randint(2,4);p=f(34,65);rim=f(4,12);bf=f(2.4,5.5);sd=f(1.8,4.3);fh=f(1.5,min(3.5,sd-.25));floor=f(max(4.4,sd+1.6),9);wall=f(1.9,3.8);gap=f(.7,2.4)
 c=dict(name='sample_'+str(i),grid=[nx,ny],pitch_mm=p,base_floor_mm=floor,rim_height_mm=rim,wall_mm=wall,bin_floor_mm=bf,module_gap_mm=gap,socket_fit_per_side_mm=f(.2,.75),foot_height_mm=fh,socket_depth_mm=sd,border_mm=f(8,15),divider_thickness_mm=f(1.4,3.2),divider_fit_per_side_mm=f(.18,.5),mount_holes=bool(i%2),modules=[])
 for j in range(min(ny,3)):
  width=nx if (j+i)%2 else max(1,nx-1)
  row=dict(name='bin_'+str(j),cell=[0,j],span=[width,1],height_mm=f(max(19,bf+rim+4.1),75),front_scoop=bool((j+i)%2))
  if width*p-gap-2*wall>28 and i%3==0: row['dividers']=[.5]
  c['modules'].append(row)
 return c
def evaluate(family,c):
 if family=='tank':
  tank.check_inputs(c);p=tank.build(c);r=tank.verify(p,c)
  return {'passed':True,'solids':len(p),'pairs_checked':r['pairs_tested'],'opening_probes':len(r['shell_opening_probes'])}
 if family=='benchcase':
  bc.validate(c);v,p=bc.build(c);r=bc.validate_geometry(v,p)
  return {'passed':r['passed'],'solids':len(p),'pairs_checked':r['all_pairs'],'invalid':r['invalid'],'clashes':r['clashes'],'failed_probes':[q for q in r['probes'] if not q['pass_']]}
 g=gf.parse(c);p=gf.build(g);r=gf.verify(g,p)
 return {'passed':r['pass'],'solids':len(p),'pairs_checked':r['assembled_overlap']['pairs'],'lift_checks':r['sampled_vertical_extraction']['pair_checks'],'failed':[x for x in r['measurements'] if not x['pass']],'clashes':r['assembled_overlap']['failures'],'extraction_failures':r['sampled_vertical_extraction']['failures']}
for name,fun,validator in [('tank',tankcase,tank.check_inputs),('benchcase',bcase,bc.validate),('gridform',gcase,gf.parse)]:
 cases=[]
 for i in range(10):
  c=fun(i)
  rec={'input':c}
  try:validator(c);rec['precheck_accepted']=True
  except (ValueError,TypeError) as err:rec['precheck_accepted']=False;rec['precheck_message']=str(err)
  if rec['precheck_accepted']:
   start=time.monotonic()
   try:rec['computed']=evaluate(name,c)
   except Exception as err:rec['computed']={'passed':False,'exception':type(err).__name__,'message':str(err)}
   rec['seconds']=round(time.monotonic()-start,3)
  cases.append(rec);print(name,i,json.dumps({k:v for k,v in rec.items() if k!='input'},ensure_ascii=False),flush=True)
 out['cases'][name]=cases;args.out.write_text(json.dumps(out,ensure_ascii=False,indent=2))

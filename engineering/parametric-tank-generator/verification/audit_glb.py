from pathlib import Path
import argparse
import numpy as np,sys,json,struct,hashlib,zipfile,importlib.util,types
parser=argparse.ArgumentParser(description='Compare published tank GLB buffers and animation transforms to fresh CAD geometry');parser.add_argument('--out',type=Path,required=True)
args=parser.parse_args();root=Path(__file__).resolve().parents[3];R=root/'engineering'
def load(n,p):
 spec=importlib.util.spec_from_file_location(n,p);m=importlib.util.module_from_spec(spec);sys.modules[n]=m;spec.loader.exec_module(m);return m
def read_glb(path):
 raw=path.read_bytes();assert struct.unpack_from('<4sII',raw)==(b'glTF',2,len(raw));length,kind=struct.unpack_from('<II',raw,12);assert kind==0x4e4f534a
 j=json.loads(raw[20:20+length]);off=20+length;n,kind=struct.unpack_from('<II',raw,off);assert kind==0x004e4942
 buf=raw[off+8:off+8+n]
 def acc(i):
  a=j['accessors'][i];v=j['bufferViews'][a['bufferView']];dtype=np.dtype({5121:'u1',5123:'<u2',5125:'<u4',5126:'<f4'}[a['componentType']]);d={'SCALAR':1,'VEC2':2,'VEC3':3,'VEC4':4}[a['type']]
  return np.ndarray((a['count'],d),dtype,buffer=buf,offset=v.get('byteOffset',0)+a.get('byteOffset',0),strides=(v.get('byteStride',dtype.itemsize*d),dtype.itemsize)).copy()
 return j,acc
tank=load('tankaudit',R/'parametric-tank-generator/generate.py');results={}
for key in ('tall','wide'):
 cfg=json.loads((R/'parametric-tank-generator/examples'/f'{key}.json').read_text());source={n:s for n,s,_ in tank.build(cfg)}
 filepath=root/'assets'/f'{key}.glb';j,acc=read_glb(filepath);r=j['nodes'][j['scenes'][j['scene']]['nodes'][0]];assert not any(k in r for k in ('matrix','rotation','scale','translation'))
 nodes={j['nodes'][i]['name']:j['nodes'][i] for i in r['children']};assert nodes.keys()==source.keys()
 bounds=[];max_error=0.;tri=0;bad=[];normdev=0.
 for name,node in nodes.items():
  assert not any(k in node for k in ('matrix','rotation','scale'))
  p=j['meshes'][node['mesh']]['primitives'][0];v=acc(p['attributes']['POSITION']).astype(float)+node.get('translation',[0,0,0]);nf=acc(p['attributes']['NORMAL']);f=acc(p['indices']).reshape(-1,3)
  assert f.min()>=0 and f.max()<len(v) and np.isfinite(v).all() and np.isfinite(nf).all()
  xyz=v[:,[0,2,1]]*1000;xyz[:,1]*=-1;xyz[:,2]-=r['extras']['cad_vertical_offset_m']*1000
  b=np.r_[xyz.min(axis=0),xyz.max(axis=0)];s=np.asarray(tank.bounds(source[name]));delta=float(np.abs(b-s).max());max_error=max(max_error,delta);tri+=len(f)
  norms=np.linalg.norm(nf,axis=1);normdev=max(normdev,float(abs(norms-1).max()))
  bounds.append(b)
  if delta>.3:bad.append([name,delta])
 assert not bad,bad
 anim=j['animations'][0];moved=0;max_start=0;durations=set();flange=None
 for c in anim['channels']:
  assert c['target']['path']=='translation';node=j['nodes'][c['target']['node']];s=anim['samplers'][c['sampler']];t=acc(s['input']).reshape(-1);v=acc(s['output'])
  assert t[0]==0 and all(t[i+1]>t[i] for i in range(len(t)-1))
  assert len(v)==len(t) and np.isfinite(v).all()
  max_start=max(max_start,float(np.abs(v[0]-node.get('translation',[0,0,0])).max()))
  durations.add(float(t[-1]));moved+=int(np.linalg.norm(v[-1]-v[0])>1e-5)
  if '-tower-flange' in node['name']:flange={'part':node['name'],'delta_m':(v[-1]-v[0]).tolist()}
 assert max_start<1e-6 and moved>0
 results[key]={'GLB_sha256':hashlib.sha256(filepath.read_bytes()).hexdigest(),'named_meshes':len(nodes),'triangles':tri,'max_mesh_bbox_error_mm':max_error,'assembly_bbox_mm':np.r_[np.min([b[:3] for b in bounds],axis=0),np.max([b[3:] for b in bounds],axis=0)].tolist(),'normal_length_max_delta':normdev,'animation_channels':len(anim['channels']),'moving_channels':moved,'animation_start_delta_m':max_start,'animation_duration_s':sorted(durations),'tower_flange_motion':flange,'pass':True}
 print('tank',key,results[key],flush=True)
args.out.write_text(json.dumps(results,indent=2))

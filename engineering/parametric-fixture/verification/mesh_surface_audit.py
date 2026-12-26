"""Audit signed GLB mesh volume/winding/manifold, each named CAD body.
Also proves scene.json bindings match the analytic TESSERA manifest.
Run against the full repository. This is tessellated geometry, not certification.
"""
import argparse,json,struct
from collections import Counter
from pathlib import Path
import numpy as np
ROOT=Path(__file__).resolve().parents[3]
def read(path):
 raw=path.read_bytes();assert struct.unpack_from("<4sII",raw)==(b"glTF",2,len(raw))
 n,t=struct.unpack_from("<I4s",raw,12);assert t==b"JSON";doc=json.loads(raw[20:20+n])
 size,k=struct.unpack_from("<I4s",raw,20+n);assert k==b"BIN\0" and size==len(raw)-28-n
 buf=raw[28+n:]
 def arr(i):
  a=doc["accessors"][i];v=doc["bufferViews"][a["bufferView"]];start=v.get("byteOffset",0)+a.get("byteOffset",0)
  dt={5126:"<f4",5123:"<u2",5125:"<u4"}[a["componentType"]];w=3 if a["type"]=="VEC3" else 1
  assert start+a["count"]*w*np.dtype(dt).itemsize<=len(buf)
  return np.frombuffer(buf,dtype=dt,offset=start,count=a["count"]*w).reshape(-1,w)
 return doc,arr
def topology(v,ix):
 # local glTF units m -> millimetres. Weld by a 0.0001 mm grid for seam analysis only.
 native=v[:,[0,2,1]]*[1000,-1000,1000]
 center=native.mean(0);local=native-center
 tri=local[ix]
 volume=float(np.einsum("ij,ij->i",tri[:,0],np.cross(tri[:,1],tri[:,2])).sum()/6)
 area=np.linalg.norm(np.cross(tri[:,1]-tri[:,0],tri[:,2]-tri[:,0]),axis=1)
 _,weld=np.unique(np.rint(native*10000).astype("i8"),axis=0,return_inverse=True)
 f=weld[ix];ed=Counter();dir=Counter()
 for a,b,c in f:
  for i,j in [(a,b),(b,c),(c,a)]:
   ed[min(i,j),max(i,j)]+=1;dir[i,j]+=1
 return dict(signed_volume_mm3=volume,degenerate=int((area<1e-8).sum()),nonmanifold=sum(q!=2 for q in ed.values()),
             winding=sum(dir[i,j]!=1 or dir[j,i]!=1 for i,j in ed),triangles=len(ix))
def run(portfolio):
 results={}
 for family in ["parametric-fixture","parametric-retail"]:
  for path in sorted((portfolio/"engineering"/family/"examples").glob("*/assembly.glb")):
   case=path.parent
   expected=(json.loads((case/"manifest.json").read_text())["parts"] if family.endswith("fixture")
      else json.loads((case/"verification.json").read_text())["part_manifest"])
   doc,arr=read(path);nodes=doc["nodes"];names={n["name"]:n for n in nodes}
   assert len(names)==len(nodes)==len(expected) and set(names)=={p["name"] for p in expected}
   cache={};rows=[]
   for p in expected:
    n=names[p["name"]];mi=n["mesh"]
    if mi not in cache:
     prim=doc["meshes"][mi]["primitives"];assert len(prim)==1
     prim=prim[0];v=arr(prim["attributes"]["POSITION"]).astype(float)
     normals=arr(prim["attributes"]["NORMAL"]).astype(float)
     ix=arr(prim["indices"]).reshape(-1,3)
     assert np.isfinite(v).all() and np.isfinite(normals).all() and ix.max()<len(v)
     t=topology(v,ix);t["max_normal_error"]=float(np.abs(np.linalg.norm(normals,axis=1)-1).max());cache[mi]=(v,t)
    v,t=cache[mi];pos=v+np.array(n.get("translation",[0,0,0]),dtype=float)
    native=pos[:,[0,2,1]]*[1000,-1000,1000]
    bounds=np.r_[native.min(0),native.max(0)];bbox_error=float(np.abs(bounds-np.asarray(p["bbox_mm"])).max())
    rel=abs(t["signed_volume_mm3"]-p["volume_mm3"])/p["volume_mm3"]
    result=dict(name=p["name"],bbox_error_mm=bbox_error,volume_error_fraction=rel,**t)
    result["pass"]=bbox_error<.13 and rel<.018 and t["signed_volume_mm3"]>0 and not t["degenerate"] and not t["nonmanifold"] and not t["winding"] and t["max_normal_error"]<.0005
    rows.append(result)
   scene_match=True
   if family.endswith("retail"):
    scene=json.loads((case/"scene.json").read_text());q={p["name"]:p for p in scene["parts"]}
    scene_match=set(q)==set(names) and len(q)==len(scene["parts"]) and all(q[p["name"]]["bbox_mm"]==p["bbox_mm"] and q[p["name"]]["explode"]==p["explode_mm"] and q[p["name"]]["detail"]==p["detail"] for p in expected)
   key=family+"/"+case.name
   results[key]=dict(nodes=len(rows),actual_meshes=len(cache),sum_triangles=sum(x["triangles"] for x in rows),max_bbox_error_mm=max(x["bbox_error_mm"] for x in rows),
     max_volume_error_fraction=max(x["volume_error_fraction"] for x in rows),max_normal_error=max(x["max_normal_error"] for x in rows),
     nonmanifold_edges=sum(x["nonmanifold"] for x in rows),winding_errors=sum(x["winding"] for x in rows),degenerate_triangles=sum(x["degenerate"] for x in rows),
     scene_match=scene_match,failed_parts=[r for r in rows if not r["pass"]],pass_=scene_match and all(r["pass"] for r in rows))
   print(key,results[key],flush=True)
 return dict(cases=results,all_pass=len(results)==6 and all(v["pass_"] for v in results.values()),
             limitations="GLB mesh numeric checks: signed volume, seam-weld topology, finite unit normals and world bounds; not full B-rep surface-distance certification.")
if __name__=="__main__":
 a=argparse.ArgumentParser(description=__doc__);a.add_argument("--out",type=Path,required=True);args=a.parse_args();result=run(ROOT)
 args.out.write_text(json.dumps(result,indent=2)+"\n")
 raise SystemExit(0 if result["all_pass"] else 1)

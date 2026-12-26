"""Audit actual GLB and zipped STL payloads without CAD API.
GLB positions use metres, Y-up. STL is per-SKU, mm, local min=0.
"""
import json,csv,struct,io,zipfile,math
from collections import Counter
from pathlib import Path
import numpy as np
ROOT=Path(__file__).resolve().parents[1]
def stl(raw):
 assert len(raw)>=84
 num=struct.unpack_from("<I",raw,80)[0]
 assert len(raw)==84+50*num
 dt=np.dtype([("n","<f4",(3,)),("v","<f4",(3,3)),("flag","<u2")])
 p=np.frombuffer(raw,dt,offset=84,count=num)["v"].astype(float)
 # Quantized weld only to identify seam duplication; no changes to deliverable.
 V=np.round(p.reshape(-1,3),4);_,iv=np.unique(V,axis=0,return_inverse=True)
 f=iv.reshape(-1,3);edges=np.sort(np.concatenate([f[:,[0,1]],f[:,[1,2]],f[:,[0,2]]]),axis=1)
 _,cnt=np.unique(edges,axis=0,return_counts=True)
 area=np.linalg.norm(np.cross(p[:,1]-p[:,0],p[:,2]-p[:,0]),axis=1)
 vol=np.einsum("ij,ij->i",p[:,0],np.cross(p[:,1],p[:,2])).sum()/6
 return dict(triangles=num,edges_not_two=int((cnt!=2).sum()),area_zero=int((area<1e-8).sum()),signed_volume_mm3=float(vol),bbox_mm=[*p.min(axis=(0,1)),*p.max(axis=(0,1))],all_finite=bool(np.isfinite(p).all()))
def readglb(path):
 raw=path.read_bytes();m,v,l=struct.unpack_from("<4sII",raw)
 assert m==b"glTF" and v==2 and l==len(raw)
 n,t=struct.unpack_from("<I4s",raw,12);assert t==b"JSON";d=json.loads(raw[20:20+n])
 size,k=struct.unpack_from("<I4s",raw,20+n);assert k==b"BIN\0" and size==len(raw)-(28+n)
 binary=raw[28+n:]
 def arr(i):
  a=d["accessors"][i];view=d["bufferViews"][a["bufferView"]];start=view.get("byteOffset",0)+a.get("byteOffset",0);dt={5126:"<f4",5123:"<u2",5125:"<u4"}[a["componentType"]]
  width=3 if a["type"]=="VEC3" else 1;an=np.frombuffer(binary,dt,count=a["count"]*width,offset=start)
  return an.reshape(-1,width) if width>1 else an
 return d,arr
def main():
 results={}
 for f in sorted((ROOT/"examples").glob("*/verification.json")):
  r=json.loads(f.read_text());manifest={p["name"]:p for p in r["part_manifest"]};folder=f.parent
  d,arr=readglb(folder/"assembly.glb");nodes=d["nodes"]
  assert set(n["name"] for n in nodes)==set(manifest) and len(nodes)==len(manifest)
  max_err=0.;tri=0;bad=0;normal_err=0.
  for n in nodes:
   prim=d["meshes"][n["mesh"]]["primitives"];assert len(prim)==1
   p=prim[0];pos=arr(p["attributes"]["POSITION"]).astype(float)+n["translation"]
   idx=arr(p["indices"]);assert (idx<len(pos)).all() and len(idx)%3==0
   normals=arr(p["attributes"]["NORMAL"]);normal_err=max(normal_err,float(np.abs(np.linalg.norm(normals,axis=1)-1).max()))
   tri+=len(idx)//3
   assert np.isfinite(pos).all()
   native=pos[:,[0,2,1]]*1000;native[:,1]*=-1
   observed=np.r_[native.min(axis=0),native.max(axis=0)]
   actual=manifest[n["name"]]["bbox_mm"];err=float(np.max(np.abs(observed-actual)));max_err=max(err,max_err)
   if err>.13:bad+=1
  stls={}
  rows={row["sku"]:row for row in csv.DictReader((folder/"bom.csv").read_text().splitlines())}
  with zipfile.ZipFile(folder/"parts.zip") as z:
   assert z.testzip() is None
   assert z.read("bom.csv")== (folder/"bom.csv").read_bytes()
   assert z.read("config.json")== (folder/"config.json").read_bytes()
   assert len([n for n in z.namelist() if n.endswith(".stl")])==len(rows)
   for sku,row in rows.items():
    record=stl(z.read("parts/"+sku+".stl"));native=manifest[row["representative_part"]]
    record["native_volume_mm3"]=native["volume_mm3"];record["relative_volume_error"]=abs(record["signed_volume_mm3"]-native["volume_mm3"])/native["volume_mm3"]
    expected=np.array(native["bbox_mm"])[3:]-np.array(native["bbox_mm"])[:3]
    b=record["bbox_mm"];record["bbox_error_mm"]=float(max(np.max(np.abs(np.array(b[3:])-expected)),np.max(np.abs(np.array(b[:3])))))
    record["pass"]=record["all_finite"] and record["edges_not_two"]==0 and record["area_zero"]==0 and record["signed_volume_mm3"]>0 and record["relative_volume_error"]<.015 and record["bbox_error_mm"]<.13
    stls[sku]=record
  results[folder.name]={"glb":{"nodes":len(nodes),"meshes":len(d["meshes"]),"instance_triangles":tri,"max_bbox_error_mm":max_err,"max_normal_length_error":normal_err,"bad_nodes":bad,"pass":bad==0 and normal_err<.00001},"stl":stls}
  results[folder.name]["pass"]=results[folder.name]["glb"]["pass"] and all(s["pass"] for s in stls.values())
 out={"cases":results,"all_pass":set(results)=={"compact","atelier","gallery"} and all(x["pass"] for x in results.values())}
 (ROOT/"verification/mesh-results.json").write_text(json.dumps(out,indent=2)+"\n")
 print(json.dumps({k:{"glb":x["glb"],"stl_count":len(x["stl"]),"worst_stl_error":max(s["relative_volume_error"] for s in x["stl"].values()),"failed":[(sku,v) for sku,v in x["stl"].items() if not v["pass"]],"pass":x["pass"]} for k,x in results.items()},indent=2))
 raise SystemExit(0 if out["all_pass"] else 1)
if __name__=="__main__":main()

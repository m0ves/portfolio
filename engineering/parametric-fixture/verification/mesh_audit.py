"""Read final mesh buffers, validate actual metric bounds, winding and topology."""
import json, struct, zipfile, hashlib
from pathlib import Path
from collections import Counter
import numpy as np
root=Path(__file__).resolve().parents[1]
summary={"cases":{}}
for f in sorted((root/"examples").glob("*/manifest.json")):
 data=json.loads(f.read_text()); specs=data["parts"]; D={}; case=f.parent
 with zipfile.ZipFile(case/"parts.zip") as z:
  assert z.testzip() is None and set(z.namelist())=={"stl/"+p["name"]+".stl" for p in specs}
  for p in specs:
   b=z.read("stl/"+p["name"]+".stl")
   n=struct.unpack_from("<I",b,80)[0];assert len(b)==84+50*n
   a=np.frombuffer(b,dtype=np.dtype([("n","<f4",(3,)),("v","<f4",(3,3)),("a","<u2")]),offset=84,count=n);v=a["v"].astype(float)
   vol=float(np.einsum("ij,ij->i",v[:,0],np.cross(v[:,1],v[:,2])).sum()/6)
   dec=np.linalg.norm(np.cross(v[:,1]-v[:,0],v[:,2]-v[:,0]),axis=1)<1e-9
   _,weld=np.unique(np.rint(v.reshape(-1,3)*10000).astype("i8"),axis=0,return_inverse=True)
   oriented=Counter();edges=Counter()
   for i,j,k in weld.reshape(-1,3):
    for x,y in [(i,j),(j,k),(k,i)]:oriented[x,y]+=1;edges[min(x,y),max(x,y)]+=1
   non=sum(c!=2 for c in edges.values());wind=sum(oriented[i,j]!=1 or oriented[j,i]!=1 for i,j in edges)
   pts=v.reshape(-1,3);err=float(np.max(np.abs(np.r_[pts.min(0),pts.max(0)]-p["bbox_mm"])))
   reld=abs(vol-p["volume_mm3"])/p["volume_mm3"]
   r={"triangles":n,"degenerate":int(dec.sum()),"nonmanifold_edges":non,"winding_errors":wind,"bbox_error_mm":err,"volume_error_fraction":reld,
   "zip_matches_individual": b==(case/"stl"/(p["name"]+".stl")).read_bytes() if (case/"stl").exists() else None}
   r["passed"]=np.isfinite(v).all().item() and vol>0 and not non and not wind and not dec.any() and err<.1 and reld<.018 and r["zip_matches_individual"] is not False
   D[p["name"]]=r
 glb=(case/"assembly.glb").read_bytes()
 assert struct.unpack_from("<4sII",glb)==(b"glTF",2,len(glb))
 l=struct.unpack_from("<I",glb,12)[0];j=json.loads(glb[20:20+l]);buf=glb[28+l:];byname={n["name"]:n for n in j["nodes"]};assert len(byname)==len(specs)
 def arr(i,width):
  a=j["accessors"][i]; v=j["bufferViews"][a["bufferView"]];dtype="<u4" if a["componentType"]==5125 else "<f4"
  return np.frombuffer(buf,dtype=dtype,offset=v["byteOffset"],count=a["count"]*width).reshape(-1,width)
 G={}
 for p in specs:
  node=byname[p["name"]];pr=j["meshes"][node["mesh"]]["primitives"][0]; xyz=arr(pr["attributes"]["POSITION"],3).astype(float); normals=arr(pr["attributes"]["NORMAL"],3); ix=arr(pr["indices"],1).reshape(-1,3)
  assert ix.min()>=0 and ix.max()<len(xyz)
  pts=xyz[:,[0,2,1]]*[1000,-1000,1000]
  err=float(np.max(np.abs(np.r_[pts.min(0),pts.max(0)]-p["bbox_mm"])))
  tri=xyz[ix];deg=int((np.linalg.norm(np.cross(tri[:,1]-tri[:,0],tri[:,2]-tri[:,0]),axis=1)<1e-14).sum())
  r={"triangles":len(ix),"bbox_error_mm":err,"degenerate":deg,"finite":bool(np.isfinite(xyz).all() and np.isfinite(normals).all())}
  r["passed"]=r["finite"] and err<.1 and deg==0;G[p["name"]]=r
 out={"stl":D,"glb":G,"triangle_count":sum(v["triangles"] for v in G.values()),"passed":all(v["passed"] for v in list(D.values())+list(G.values()))}
 summary["cases"][case.name]=out
 print(case.name,"STLs",len(D),"tri",out["triangle_count"],"passed",out["passed"])
 for p,v in list(D.items())+list(G.items()):
  if not v["passed"]:print(p,v)
summary["all_pass"]=len(summary["cases"])==3 and all(c["passed"] for c in summary["cases"].values())
(root/"verification/mesh-results.json").write_text(json.dumps(summary,indent=2));raise SystemExit(0 if summary["all_pass"] else 1)

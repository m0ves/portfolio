"""Reopen unique-SKU zip, assert counts, world-origin normalization, and mesh integrity."""
import json,zipfile,io,csv,struct
from collections import Counter
from pathlib import Path
import numpy as np
root=Path(__file__).resolve().parents[1]
summary={"cases":{}}
for file in sorted((root/"examples").glob("*/manifest.json")):
 data=json.loads(file.read_text())["parts"];counts=Counter(p["kind"] for p in data);first={}
 for p in data:first.setdefault(p["kind"],p)
 results={}
 with zipfile.ZipFile(file.with_name("unique-parts.zip")) as z:
  assert z.testzip() is None
  assert set(z.namelist())=={"SKU-quantity.csv",*["sku/"+k+".stl" for k in counts]}
  rows=list(csv.DictReader(io.StringIO(z.read("SKU-quantity.csv").decode())))
  assert {r["SKU"]:int(r["Quantity"]) for r in rows}==counts
  for k,p in first.items():
   b=z.read("sku/"+k+".stl");n=struct.unpack_from("<I",b,80)[0];assert len(b)==84+50*n
   ar=np.frombuffer(b,dtype=np.dtype([("n","<f4",(3,)),("v","<f4",(3,3)),("a","<u2")]),offset=84,count=n);v=ar["v"].astype(float)
   pts=v.reshape(-1,3)
   err=float(np.abs(pts.min(0)).max())
   target=np.array(p["bbox_mm"][3:])-np.array(p["bbox_mm"][:3]);dim=float(np.abs(pts.max(0)-pts.min(0)-target).max())
   vol=float(np.einsum("ij,ij->i",v[:,0],np.cross(v[:,1],v[:,2])).sum()/6);reld=abs(vol-p["volume_mm3"])/p["volume_mm3"]
   _,weld=np.unique(np.rint(pts*10000).astype("i8"),axis=0,return_inverse=True)
   edges=Counter();directions=Counter()
   for tri in weld.reshape(-1,3):
    for i,j in zip(tri,np.roll(tri,-1)):edges[min(i,j),max(i,j)]+=1;directions[i,j]+=1
   non=sum(c!=2 for c in edges.values());wind=sum(directions[i,j]!=1 or directions[j,i]!=1 for i,j in edges)
   r={"quantity":counts[k],"minimum_origin_error_mm":err,"max_extent_error_mm":dim,"volume_error_fraction":reld,"nonmanifold":non,"winding_errors":wind}
   r["passed"]=err<.1 and dim<.1 and reld<.018 and vol>0 and not non and not wind;results[k]=r
 summary["cases"][file.parent.name]={"unique":len(results),"quantity":sum(counts.values()),"results":results,"passed":all(v["passed"] for v in results.values())}
summary["all_pass"]=len(summary["cases"])==3 and all(c["passed"] for c in summary["cases"].values())
(root/"verification/sku-results.json").write_text(json.dumps(summary,indent=2));print(json.dumps(summary,indent=2));raise SystemExit(0 if summary["all_pass"] else 1)

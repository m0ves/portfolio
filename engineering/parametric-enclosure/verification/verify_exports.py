#!/usr/bin/env python3
"""Read the actual exported binary mesh and candidate part archives."""
import json,struct,zipfile,math,hashlib,re
from pathlib import Path
import numpy as np

def load_glb(path):
    raw=path.read_bytes()
    magic,version,length=struct.unpack_from("<4sII",raw)
    assert (magic,version,length)==(b"glTF",2,len(raw))
    js_len,tag=struct.unpack_from("<I4s",raw,12);assert tag==b"JSON"
    doc=json.loads(raw[20:20+js_len].decode())
    n,tag=struct.unpack_from("<I4s",raw,20+js_len);assert tag==b"BIN\0"
    data=raw[28+js_len:]
    assert n==len(data)==doc["buffers"][0]["byteLength"]
    def arr(index):
        a=doc["accessors"][index];b=doc["bufferViews"][a["bufferView"]]
        dtype={5126:"<f4",5125:"<u4"}[a["componentType"]]
        width={"SCALAR":1,"VEC3":3}[a["type"]]
        offset=b.get("byteOffset",0)+a.get("byteOffset",0)
        assert offset+a["count"]*width*np.dtype(dtype).itemsize<=len(data)
        return np.frombuffer(data,dtype=dtype,offset=offset,count=a["count"]*width).reshape(-1,width)
    return doc,arr

def verify(root):
    results={}
    for variant in ["compact","wide","service"]:
        d=root/"examples"/variant
        qa=json.loads((d/"verification.json").read_text())
        doc,arr=load_glb(d/"assembly.glb")
        errors=[]; counts=0; max_bbox=0; max_norm=0
        source={x["name"]:x for x in qa["parts"]}
        products=re.findall(r"PRODUCT\('([^']+)',",(d/"assembly.step").read_text(encoding="ascii"))
        assert set(products)==set(source)|{"BENCHCASE"} and len(products)==len(source)+1
        assert set(source)=={x["name"] for x in doc["nodes"]} and len(source)==len(doc["nodes"])
        for node in doc["nodes"]:
            p=doc["meshes"][node["mesh"]]["primitives"][0]
            n=node["name"]; v=arr(p["attributes"]["POSITION"]).astype(float)+node["translation"]
            nn=arr(p["attributes"]["NORMAL"]).astype(float);f=arr(p["indices"]).reshape(-1,3)
            assert np.isfinite(v).all() and np.isfinite(nn).all() and f.max()<len(v)
            a,b,c=(v[f[:,i]] for i in range(3))
            assert (np.linalg.norm(np.cross(b-a,c-a),axis=1)>1e-14).all(),n
            max_norm=max(max_norm,float(np.max(abs(np.linalg.norm(nn,axis=1)-1))))
            # Exact inverse axis transform and mm conversion.
            xyz=v[:,[0,2,1]]*1000;xyz[:,1]*=-1
            measured=np.r_[xyz.min(axis=0),xyz.max(axis=0)]
            max_bbox=max(max_bbox,float(np.max(abs(measured-source[n]["bbox_mm"]))))
            counts+=len(f)
        assert max_bbox<.15 and max_norm<1e-5 and counts==qa["glb"]["triangles"]
        stl_records=[]
        with zipfile.ZipFile(d/"candidate_parts_mm.zip") as z:
            assert z.testzip() is None
            expected={"chassis","lid","front","rear","tray",*(f"spacer_{i:02d}" for i in range(1,5))}
            assert {Path(x).stem for x in z.namelist()}==expected
            for name in z.namelist():
                raw=z.read(name); count=struct.unpack_from("<I",raw,80)[0]
                assert len(raw)==84+50*count and count>0
                dtype=np.dtype([("n","<f4",3),("p","<f4",(3,3)),("extra","<u2")])
                mesh=np.frombuffer(raw,dtype=dtype,offset=84,count=count)
                assert np.isfinite(mesh["p"]).all()
                pts=mesh["p"].astype(float)
                # Weld for adjacency at 0.0001 mm grid; do not modify the source STL.
                _,idx=np.unique(np.round(pts.reshape(-1,3)*10000).astype("i8"),axis=0,return_inverse=True)
                tris=idx.reshape(-1,3)
                assert np.all((tris[:,0]!=tris[:,1])&(tris[:,1]!=tris[:,2])&(tris[:,2]!=tris[:,0]))
                e=np.concatenate([tris[:,[0,1]],tris[:,[1,2]],tris[:,[2,0]]])
                _,ec=np.unique(np.sort(e,axis=1),axis=0,return_counts=True)
                nonmanifold=int(np.sum(ec!=2));assert nonmanifold==0
                signed=float(np.sum(np.einsum("ij,ij->i",pts[:,0],np.cross(pts[:,1],pts[:,2])))/6)
                assert signed>0
                orig=source[Path(name).stem]["volume_mm3"]
                rel=abs(signed-orig)/orig
                assert rel<.003
                stl_records.append({"name":name,"triangles":count,"nonmanifold_edges_after_weld":nonmanifold,
                                    "signed_volume_mm3":signed,"relative_volume_error":rel})
        results[variant]={"step_named_products":len(products),"nodes":len(doc["nodes"]),"triangles":counts,
                          "max_glb_bounds_delta_mm":max_bbox,"max_normal_length_delta":max_norm,
                          "stl_members":len(expected),"stl_records":stl_records,"stl_edge_weld_grid_mm":.0001,"step_sha256":hashlib.sha256((d/"assembly.step").read_bytes()).hexdigest(),
                          "glb_sha256":hashlib.sha256((d/"assembly.glb").read_bytes()).hexdigest()}
    return results

if __name__=="__main__":
    root=Path(__file__).resolve().parents[1]
    result=verify(root)
    (root/"verification"/"mesh_exports.json").write_text(json.dumps({"passed":True,"cases":result},indent=2)+"\n")
    print(json.dumps(result,indent=2))

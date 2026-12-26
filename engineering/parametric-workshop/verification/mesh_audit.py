"""Inspect final binary STL and glTF buffers independently of CAD exporter.
Numpy is already a CadQuery dependency. Does not certify printed fit.
"""
import json
import struct
from pathlib import Path
import numpy as np
from hashlib import sha256
from collections import Counter
import zipfile

ROOT=Path(__file__).resolve().parents[1]

def stl_audit(p, part):
    n=struct.unpack_from("<I",p,80)[0]
    assert 84+50*n==len(p)
    a=np.frombuffer(p,dtype=np.dtype([("n","<f4",(3,)),("v","<f4",(3,3)),("attr","<u2")]),offset=84,count=n)
    v=a["v"].astype(np.float64)
    cross=np.cross(v[:,1]-v[:,0],v[:,2]-v[:,0])
    degenerate=int((np.linalg.norm(cross,axis=1)<1e-10).sum())
    volume=float(np.einsum("ij,ij->i",v[:,0],np.cross(v[:,1],v[:,2])).sum()/6)
    unique,idx=np.unique(np.rint(v.reshape(-1,3)*10000).astype(np.int64),axis=0,return_inverse=True)
    faces=idx.reshape(-1,3)
    directed=Counter()
    unoriented=Counter()
    for x,y,z in faces.tolist():
        for i,j in [(x,y),(y,z),(z,x)]:
            directed[i,j]+=1
            unoriented[min(i,j),max(i,j)]+=1
    nonmanifold=sum(count!=2 for count in unoriented.values())
    orientation=sum(directed[i,j]!=1 or directed[j,i]!=1 for i,j in unoriented)
    lo=v.reshape(-1,3).min(axis=0); hi=v.reshape(-1,3).max(axis=0)
    target=np.subtract(part["bbox_mm"][3:],part["bbox_mm"][:3])
    maxdim=float(np.abs(hi-lo-target).max())
    rel=abs(volume-part["volume_mm3"])/part["volume_mm3"]
    result={"triangles":int(n),"vertices_welded_0.0001mm":len(unique),"degenerate":degenerate,
            "nonmanifold_edges":nonmanifold,"inconsistent_orientations":orientation,
            "max_extent_delta_mm":maxdim,"mesh_min_z_mm":float(lo[2]),"relative_volume_delta":float(rel),
            "sha256":sha256(p).hexdigest()}
    result["pass"]=not degenerate and not nonmanifold and not orientation and bool(np.isfinite(v).all()) and volume>0 and maxdim<.15 and abs(lo[2])<.0002 and rel<.012
    return result

def glb_audit(path,parts):
    p=path.read_bytes()
    magic,ver,size=struct.unpack_from("<4sII",p)
    assert (magic,ver,size)==(b"glTF",2,len(p))
    length,kind=struct.unpack_from("<II",p,12)
    assert kind==0x4e4f534a
    j=json.loads(p[20:20+length])
    off=20+length
    binlen,kind=struct.unpack_from("<II",p,off)
    assert kind==0x004e4942
    buf=p[off+8:off+8+binlen]
    types={5121:"u1",5123:"<u2",5125:"<u4",5126:"<f4"}
    dims={"SCALAR":1,"VEC3":3,"VEC2":2,"VEC4":4}
    def accessor(i):
        a=j["accessors"][i]; v=j["bufferViews"][a["bufferView"]]
        dtype=np.dtype(types[a["componentType"]]); width=dims[a["type"]]
        offset=v.get("byteOffset",0)+a.get("byteOffset",0)
        stride=v.get("byteStride",dtype.itemsize*width)
        return np.ndarray((a["count"],width),dtype,buffer=buf,offset=offset,strides=(stride,dtype.itemsize)).copy()
    from numpy.linalg import norm
    material_ok=all(m["pbrMetallicRoughness"].get("metallicFactor")==0.0 and
                    m["pbrMetallicRoughness"].get("roughnessFactor")==.45
                    for m in j["materials"])
    root=j["nodes"][j["scenes"][j.get("scene",0)]["nodes"][0]]
    assert np.allclose(root["scale"],[.001]*3)
    assert np.allclose(root["rotation"],[-2**-.5,0,0,2**-.5])
    byname={j["nodes"][i]["name"]:j["nodes"][i] for i in root["children"]}
    assert sorted(byname)==sorted(part["name"] for part in parts)
    results={}
    for part in parts:
        name=part["name"]; node=byname[name]
        assert not any(key in node for key in ["matrix","rotation","scale","translation"])
        mesh=j["meshes"][node["mesh"]]
        positions=[]; tris=degenerate=0; finite=True
        for primitive in mesh["primitives"]:
            pos=accessor(primitive["attributes"]["POSITION"]).astype(float)
            positions.append(pos)
            ids=accessor(primitive["indices"]).reshape(-1).astype(int)
            assert len(ids)%3==0 and ids.min()>=0 and ids.max()<len(pos)
            triangle=pos[ids.reshape(-1,3)]
            cross=np.cross(triangle[:,1]-triangle[:,0],triangle[:,2]-triangle[:,0])
            degenerate+=int((norm(cross,axis=1)<1e-10).sum())
            tris+=len(ids)//3
            finite &= bool(np.isfinite(pos).all())
            if "NORMAL" in primitive["attributes"]:
                finite &= bool(np.isfinite(accessor(primitive["attributes"]["NORMAL"])).all())
        pts=np.concatenate(positions)
        # Inspect actual buffer, compare physically relevant world scale (not just JSON extrema).
        world=pts[:,[0,2,1]]*[.001,.001,-.001]
        bb=part["bbox_mm"]
        expected=np.array([bb[0],bb[2],-bb[4],bb[3],bb[5],-bb[1]])*.001
        actual=np.r_[world.min(axis=0),world.max(axis=0)]
        delta=float(np.abs(expected-actual).max()*1000)
        results[name]={"triangles":tris,"degenerate":degenerate,"max_world_bbox_delta_mm":delta,
                       "all_finite":finite,"pass":finite and degenerate==0 and delta<.15}
    return {"nodes":len(results),"triangles":sum(r["triangles"] for r in results.values()),
            "parts":results,"sha256":sha256(p).hexdigest(),"matte_polymer_materials":material_ok,
            "pass":material_ok and all(r["pass"] for r in results.values())}

result={"cases":{}}
for file in sorted((ROOT/"examples").glob("*/verification.json")):
    report=json.loads(file.read_text())
    if (file.parent/"parts-stl.zip").is_file():
        with zipfile.ZipFile(file.parent/"parts-stl.zip") as z:
            assert z.testzip() is None
            expected={"stl/"+a["name"]+".stl" for a in report["part_manifest"]}
            assert set(z.namelist())==expected
            sts={part["name"]:stl_audit(z.read("stl/"+part["name"]+".stl"),part) for part in report["part_manifest"]}
    else:
        sts={part["name"]:stl_audit((file.parent/"stl"/(part["name"]+".stl")).read_bytes(),part) for part in report["part_manifest"]}
    glb=glb_audit(file.parent/"assembly.glb",report["part_manifest"])
    result["cases"][file.parent.name]={"stl":sts,"glb":glb,
        "pass":all(s["pass"] for s in sts.values()) and glb["pass"]}
result["all_pass"]=bool(result["cases"]) and all(c["pass"] for c in result["cases"].values())
(ROOT/"verification/mesh-results.json").write_text(json.dumps(result,indent=2)+"\n")
for name,c in result["cases"].items():
    print(name,"STL",len(c["stl"]),"GLB triangles",c["glb"]["triangles"],"pass",c["pass"])
    for kind,rr in [("stl",c["stl"]),("glb",c["glb"]["parts"])]:
        for p,r in rr.items():
            if not r["pass"]: print(kind,p,r)
raise SystemExit(0 if result["all_pass"] else 1)

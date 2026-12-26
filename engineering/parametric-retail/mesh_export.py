"""One draw per named CAD body; reuse identical centered mesh payloads.
glTF Y-up, metres; mapping native mm [X,Y,Z] -> [X,Z,-Y]/1000.
Mesh is an analytic B-rep tessellation, not a second model.
"""
from __future__ import annotations
import json, struct, hashlib
import numpy as np

def linear(x):return x/12.92 if x<=.04045 else ((x+.055)/1.055)**2.4
def glb_write(path,parts,bb):
 data=bytearray();views=[];acc=[];meshes=[];nodes=[];materials=[];material_map={};cache={};stats={"nodes":len(parts),"max_bbox_error_mm":0.,"instance_triangles":0,"unique_triangles":0,"zero_area_triangles":0}
 def append(arr,target,component,kind,mm=False):
  ln=len(data);raw=arr.tobytes();data.extend(raw);data.extend(b"\0"*((-len(data))%4))
  i=len(views);views.append({"buffer":0,"byteOffset":ln,"byteLength":len(raw),"target":target})
  a={"bufferView":i,"componentType":component,"count":len(arr) if kind=="VEC3" else arr.size,"type":kind}
  if mm:a.update(min=[float(x) for x in arr.min(axis=0)],max=[float(x) for x in arr.max(axis=0)])
  ix=len(acc);acc.append(a);return ix
 for p in parts:
  b=np.asarray(bb(p.shape));c=(b[:3]+b[3:])/2
  verts,tris=p.shape.tessellate(.12,.28)
  world=np.array([(v.x,v.y,v.z) for v in verts],dtype=np.float64)
  t=np.array(tris,dtype=np.int64)
  if min(t.flatten())<0 or max(t.flatten())>=len(world):raise ValueError("invalid index")
  err=max(np.max(np.abs(world.min(axis=0)-b[:3])),np.max(np.abs(world.max(axis=0)-b[3:])))
  stats["max_bbox_error_mm"]=max(stats["max_bbox_error_mm"],float(err))
  # Rotate CAD coordinates; quantize local coordinates at 0.001 mm to permit
  # repeated component instances to reference the identical buffer.
  coords=np.round((world-c)[:,[0,2,1]],3);coords[:,2]*=-1;coords[np.abs(coords)<1e-8]=0
  face=np.cross(coords[t[:,1]]-coords[t[:,0]],coords[t[:,2]]-coords[t[:,0]])
  valid=np.linalg.norm(face,axis=1)>1e-9;stats["zero_area_triangles"]+=int((~valid).sum());face=face[valid];t=t[valid]
  n=np.zeros_like(coords)
  for k in range(3):np.add.at(n,t[:,k],face)
  magn=np.linalg.norm(n,axis=1);good=magn>1e-10;n[good]/=magn[good,None];n[~good]=[0,1,0]
  coords=(coords*.001).astype("<f4")
  n=np.round(n,4).astype("<f4")
  # Ensure glTF normals unit length after quantization.
  n/=np.linalg.norm(n,axis=1,keepdims=True)
  n[np.abs(n)<1e-9]=0
  t=t.astype("<u2" if len(coords)<65536 else "<u4")
  material_key=(p.kind if p.kind in ("deck","fastener","pad","cap") else "steel",p.color)
  if material_key not in material_map:
   metallic=.68 if p.kind=="fastener" else .13 if p.kind not in ("deck","pad","cap") else 0
   rough=.36 if p.kind=="fastener" else .53 if p.kind=="deck" else .6
   material_map[material_key]=len(materials)
   materials.append({"name":material_key[0],"pbrMetallicRoughness":{"baseColorFactor":[*[linear(x) for x in p.color],1],"metallicFactor":metallic,"roughnessFactor":rough}})
  mat=material_map[material_key]
  stats["instance_triangles"]+=int(len(t))
  key=(mat,hashlib.sha256(coords.tobytes()+n.tobytes()+t.tobytes()).hexdigest())
  if key not in cache:
   pos=append(coords,34962,5126,"VEC3",True)
   nor=append(n,34962,5126,"VEC3")
   idx=append(t,34963,5123 if t.dtype.itemsize==2 else 5125,"SCALAR")
   cache[key]=len(meshes);meshes.append({"name":p.sku,"primitives":[{"attributes":{"POSITION":pos,"NORMAL":nor},"indices":idx,"material":mat,"mode":4}]})
   stats["unique_triangles"]+=int(len(t))
  nodes.append({"name":p.name,"mesh":cache[key],"translation":[float(c[0]*.001),float(c[2]*.001),float(-c[1]*.001)]})
 stats["unique_meshes"]=len(meshes)
 if stats["max_bbox_error_mm"]>.13:raise ValueError(f"Tessellation bbox {stats}")
 doc={"asset":{"version":"2.0","generator":"TESSERA CAD tessellator"},"scene":0,"scenes":[{"nodes":list(range(len(nodes)))}],
      "nodes":nodes,"meshes":meshes,"materials":materials,"buffers":[{"byteLength":len(data)}],"bufferViews":views,"accessors":acc}
 j=json.dumps(doc,separators=(",",":")).encode();j+=b" "*((-len(j))%4)
 with open(path,"wb") as out:
  out.write(struct.pack("<4sII",b"glTF",2,12+8+len(j)+8+len(data)));out.write(struct.pack("<I4s",len(j),b"JSON"));out.write(j);out.write(struct.pack("<I4s",len(data),b"BIN\0"));out.write(data)
 stats["glb_bytes"]=path.stat().st_size
 return stats

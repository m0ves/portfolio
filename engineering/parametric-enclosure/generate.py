#!/usr/bin/env python3
"""BenchCase: reproducible geometry for a modular desktop laboratory enclosure.

All dimensions are millimetres. This is a geometric demo; thread details,
electrical/thermal/structural design and manufacturing are not certified.
"""
from __future__ import annotations

import argparse
import csv
from dataclasses import dataclass
import itertools
import json
import math
import os
import shutil
import tempfile
from pathlib import Path
import struct
import sys
import time
import zipfile

import cadquery as cq
import numpy as np


class ConfigError(ValueError):
    """Input is outside the documented geometric contract."""


@dataclass(frozen=True)
class Part:
    name: str
    group: str
    shape: cq.Shape
    material: str
    qty_key: str
    explode: tuple[float, float, float]


# Colors are linear-space PBR factors, not specified real coatings.
MATERIALS = {
    "chassis": ([.085, .105, .118, 1], .60, .34),
    "lid": ([.13, .155, .17, 1], .58, .38),
    "panel": ([.33, .39, .42, 1], .66, .32),
    "tray": ([.51, .54, .56, 1], .70, .38),
    "spacer": ([.58, .30, .11, 1], .80, .30),
    "fastener": ([.38, .41, .43, 1], .82, .25),
    "foot": ([.027, .032, .036, 1], 0, .74),
}
LABELS = {
    "chassis": "Основание с боковинами и бобышками",
    "lid": "Крышка с прорезями",
    "front": "Передняя сменная панель",
    "rear": "Задняя сменная панель",
    "tray": "Монтажная пластина",
    "spacer": "Монтажная втулка",
    "screw_lid": "Винт крышки (условная геометрия)",
    "screw_panel": "Винт панели (условная геометрия)",
    "screw_tray": "Винт пластины (условная геометрия)",
    "foot": "Опора (условная накладка)",
}


def require(ok, msg):
    if not ok:
        raise ConfigError(msg)


def obj(d, keys, label):
    require(isinstance(d, dict), f"{label}: expected object")
    require(set(d) == set(keys), f"{label}: missing {sorted(set(keys)-set(d))}; unexpected {sorted(set(d)-set(keys))}")
    return d


def number(d, key, lo, hi, label="config"):
    value = d[key]
    require(type(value) in (float, int) and lo <= value <= hi and math.isfinite(value),
            f"{label}.{key}: expected number in [{lo}, {hi}]")
    return float(value)


def integer(d, key, lo, hi, label):
    value = d[key]
    require(type(value) is int and lo <= value <= hi, f"{label}.{key}: expected integer in [{lo}, {hi}]")
    return value


def validate(cfg):
    obj(cfg, ["name","width","depth","height","base","wall","lid","panel","clearance","tray","vent","front","rear"], "config")
    require(isinstance(cfg["name"],str) and 1 <= len(cfg["name"]) <= 64, "name: expected 1–64 characters")
    W = number(cfg,"width",130,350)
    D = number(cfg,"depth",100,300)
    H = number(cfg,"height",48,140)
    B = number(cfg,"base",3,6)
    S = number(cfg,"wall",3,6)
    L = number(cfg,"lid",2.4,5)
    P = number(cfg,"panel",2.4,5)
    G = number(cfg,"clearance",.15,.6)
    require(H-B-L >= 40, "free internal height must be at least 40 mm")
    # Datum locations shared by chassis/holes/panels; seat clearance G each edge.
    mx = W/2-S-7
    my = D/2-24
    zlo = B+11
    zhi = H-L-11
    panel_halfwidth = W/2-S-G
    panel_z0, panel_z1 = B+G, H-L-G
    require(zhi-zlo >= 17, "panel fastener bosses cannot overlap")
    mounts = [(sx*mx,sy*my) for sx,sy in itertools.product((-1,1), repeat=2)]
    tray = obj(cfg["tray"], ["pitch_x","pitch_y","thickness","standoff"], "tray")
    TX = number(tray,"pitch_x",50,W-55,"tray")
    TY = number(tray,"pitch_y",35,D-60,"tray")
    TT = number(tray,"thickness",1.8,4,"tray")
    ST = number(tray,"standoff",5,15,"tray")
    require(B+ST+TT+4 < H-L-8, "tray plus headroom exceeds cavity")
    require(W/2-(TX/2+9) >= S+15, "tray too close to side bosses")
    require(D/2-(TY/2+9) >= P+12, "tray too close to front/rear bosses")
    tray_mounts=[(sx*TX/2, sy*TY/2) for sx,sy in itertools.product((-1,1), repeat=2)]
    vent=obj(cfg["vent"], ["banks","slots","length","width","pitch","bank_gap"], "vent")
    VB=integer(vent,"banks",0,3,"vent")
    VS=integer(vent,"slots",0,22,"vent")
    VL=number(vent,"length",12,65,"vent")
    VW=number(vent,"width",3,7,"vent")
    VP=number(vent,"pitch",5,16,"vent")
    VG=number(vent,"bank_gap",4,24,"vent")
    require((VB==0)==(VS==0), "vent.banks and vent.slots both zero or both positive")
    require(VL>=VW+3 and VP>=VW+2, "vent requires rounded ends and at least 2 mm between slots")
    vents=[((i-(VS-1)/2)*VP, (j-(VB-1)/2)*(VL+VG)) for i in range(VS) for j in range(VB)]
    for x,y in vents:
        require(abs(x)+VW/2 <= W/2-S-5, "vent lies too close to side edge")
        require(abs(y)+VL/2 <= D/2-6, "vent lies too close to end edge")
        for a,b in mounts:
            # Conservative rectangle/boss keep-out, more than the drill radius.
            dx=max(0,abs(x-a)-VW/2); dy=max(0,abs(y-b)-VL/2)
            require(math.hypot(dx,dy) >= 9.5, "vent overlaps top boss keep-out")
    ports={}
    for side in ("front", "rear"):
        raw=cfg[side]
        require(isinstance(raw,list) and len(raw)<=18, f"{side}: expected at most 18 ports")
        parsed=[]
        for i,p in enumerate(raw):
            label=f"{side}[{i}]"
            require(isinstance(p,dict) and p.get("kind") in ("circle","rounded_rect"), f"{label}: unknown kind")
            if p["kind"]=="circle":
                obj(p,["kind","x","z","diameter"],label)
                w=h=number(p,"diameter",3,45,label); rad=w/2
            else:
                obj(p,["kind","x","z","width","height","radius"],label)
                w=number(p,"width",5,160,label); h=number(p,"height",5,85,label)
                rad=number(p,"radius",.6,min(w,h)/2-.5,label)
            x=number(p,"x",-W/2,W/2,label)
            z=number(p,"z",0,H,label)
            box=(x-w/2,x+w/2,z-h/2,z+h/2)
            require(box[0] >= -panel_halfwidth+3 and box[1] <= panel_halfwidth-3
                    and box[2] >= panel_z0+3 and box[3] <= panel_z1-3, f"{label}: 3 mm panel border required")
            for a,b in itertools.product((-mx,mx),(zlo,zhi)):
                dx=max(box[0]-a,a-box[1],0); dz=max(box[2]-b,b-box[3],0)
                require(math.hypot(dx,dz)>=9.5, f"{label}: port touches a fastener/boss keep-out")
            for q in parsed:
                u=q["bbox"]
                dx=max(box[0]-u[1],u[0]-box[1],0); dz=max(box[2]-u[3],u[2]-box[3],0)
                require(math.hypot(dx,dz)>=3, f"{label}: less than 3 mm material between openings")
            parsed.append({"kind":p["kind"],"x":x,"z":z,"w":w,"h":h,"radius":rad,"bbox":box})
        ports[side]=parsed
    return dict(W=W,D=D,H=H,B=B,S=S,L=L,P=P,G=G,mx=mx,my=my,zlo=zlo,zhi=zhi,
                panel_halfwidth=panel_halfwidth,panel_z0=panel_z0,panel_z1=panel_z1,
                mounts=mounts,TX=TX,TY=TY,TT=TT,ST=ST,tray_mounts=tray_mounts,
                vents=vents,VL=VL,VW=VW,ports=ports)


def box(x0,y0,z0, dx,dy,dz):
    return cq.Solid.makeBox(dx,dy,dz,cq.Vector(x0,y0,z0))


def cyl(r,h,p,axis=(0,0,1)):
    return cq.Solid.makeCylinder(r,h,cq.Vector(*p),cq.Vector(*axis))


def round_prism(w,h,r,length,center):
    """Rounded rectangle in XY plane, extending along +Z from center."""
    x,y,z=center
    part=cq.Workplane("XY").center(x,y).rect(w,h).extrude(length).edges("|Z").fillet(r).val()
    return part.translate((0,0,z))


def port_tool(p,y_start,length):
    if p["kind"]=="circle":
        return cyl(p["w"]/2,length,(p["x"],y_start,p["z"]),(0,1,0))
    # Local XY cross-section -> XZ plane, extrusion in +Y.
    return round_prism(p["w"],p["h"],p["radius"],length,(0,0,0)).rotate((0,0,0),(1,0,0),-90).translate((p["x"],y_start,p["z"]))


def slot_xy(length,width,x,y,z,height,angle=0):
    return (cq.Workplane("XY").workplane(offset=z).center(x,y)
            .slot2D(length,width,angle).extrude(height).val())


def cuts(shape, tools):
    # A single boolean operation per logical feature family.
    return shape.cut(*tools).clean() if tools else shape


def top_chamfer(shape,size,side=">Z"):
    return cq.Workplane(obj=shape).faces(side).edges().chamfer(size).val()


def screw(x,y,z, embed, axis, head_height=1.5):
    """Simplified unthreaded M3-like fastener, with a real head slot.
    z etc define outside seating surface; axis points out of assembly.
    """
    a=np.asarray(axis,dtype=float); origin=np.asarray((x,y,z),dtype=float)
    shaft=cyl(1.38,embed,tuple(origin-embed*a),axis)
    head=cyl(2.85,head_height,tuple(origin),axis)
    # Construct head slot in +Z local coordinates then rotate to the fastener direction.
    slot=box(-2.2,-.4,head_height-.55,4.4,.8,.8)
    if axis==(0,1,0): slot=slot.rotate((0,0,0),(1,0,0),-90)
    elif axis==(0,-1,0): slot=slot.rotate((0,0,0),(1,0,0),90)
    slot=slot.translate(tuple(origin))
    return shaft.fuse(head).cut(slot).clean()


def build(cfg):
    v=validate(cfg)
    W,D,H,B,S,L,P,G,mx,my,zlo,zhi=(v[k] for k in ("W","D","H","B","S","L","P","G","mx","my","zlo","zhi"))
    parts=[]
    def add(name,group,shape,material,qty_key,ex):
        parts.append(Part(name,group,shape,material,qty_key,ex))
    # Full depth side walls form the side datum. Panels fit between them.
    base=top_chamfer(box(-W/2,-D/2,0,W,D,B),.6,"<Z")
    walls=[box(-W/2,-D/2,B,S,D,H-L-B),
           box(W/2-S,-D/2,B,S,D,H-L-B)]
    top_bosses=[cyl(8.5,10,(x,y,H-L-10)) for x,y in v["mounts"]]
    end_bosses=[cyl(8.5,10,(x,sgn*(D/2-P),z),(0,-sgn,0))
                for sgn,x,z in itertools.product((-1,1),(-mx,mx),(zlo,zhi))]
    base=base.fuse(*walls,*top_bosses,*end_bosses).clean()
    base_tools=[cyl(1.60,8.2,(x,y,H-L-8)) for x,y in v["mounts"]]
    base_tools += [cyl(1.60,8.2,(x,sgn*(D/2-P+.2),z),(0,-sgn,0))
                   for sgn,x,z in itertools.product((-1,1),(-mx,mx),(zlo,zhi))]
    # Blind floor bores behind the removable spacer assembly.
    base_tools += [cyl(1.60,2.2,(x,y,B-2)) for x,y in v["tray_mounts"]]
    # Three shallow continuous reliefs per side; wall remains at least 2.45 mm.
    for sign in (-1,1):
        for j in range(3):
            z=B+4+j*2.7
            x0= W/2-.55 if sign==1 else -W/2-.2
            width=.75 if sign==1 else .75
            base_tools.append(box(x0,-D/2+6,z,width,D-12,1.15))
    base=cuts(base,base_tools)
    add("chassis","chassis",base,"chassis","chassis",(0,0,0))
    lid=top_chamfer(box(-W/2,-D/2,H-L,W,D,L),.65)
    lid=cuts(lid,[cyl(1.75,L+.4,(x,y,H-L-.2)) for x,y in v["mounts"]]
                  +[slot_xy(v["VL"],v["VW"],x,y,H-L-.2,L+.4,90) for x,y in v["vents"]])
    add("lid","lid",lid,"lid","lid",(0,0,1))
    # Replaceable distinct end panels, no glued interfaces.
    x0=-v["panel_halfwidth"]; dz=v["panel_z1"]-v["panel_z0"]
    for sgn,side in ((-1,"front"),(1,"rear")):
        y0=-D/2 if sgn==-1 else D/2-P
        panel=top_chamfer(box(x0,y0,v["panel_z0"],-2*x0,P,dz),.38,"<Y" if sgn==-1 else ">Y")
        panel=cuts(panel,[cyl(1.75,P+.4,(x,y0-.2,z),(0,1,0)) for x,z in itertools.product((-mx,mx),(zlo,zhi))]
                   +[port_tool(p,y0-.2,P+.4) for p in v["ports"][side]])
        add(side,side,panel,"panel",side,(0,sgn,0))
    # Generic perforated removable plate; no assumed electronics.
    TX,TY,TT,ST=(v[k] for k in ("TX","TY","TT","ST"))
    TZ=B+ST
    tray=round_prism(TX+18,TY+18,4,TT,(0,0,TZ))
    tray=cuts(tray,[cyl(1.75,TT+.4,(x,y,TZ-.2)) for x,y in v["tray_mounts"]]
              +[slot_xy(min(30,TX/3),4.4,sx*TX/4,sy*TY/4,TZ-.2,TT+.4)
                for sx,sy in itertools.product((-1,1),repeat=2)])
    add("tray","tray",tray,"tray","tray",(0,0,.60))
    for k,(x,y) in enumerate(v["tray_mounts"],1):
        ring=cyl(4,ST,(x,y,B)).cut(cyl(1.75,ST+.4,(x,y,B-.2))).clean()
        add(f"spacer_{k:02d}","tray",ring,"spacer","spacer",(0,0,.28))
        f=screw(x,y,TZ+TT,TT+ST+1.6,(0,0,1))
        add(f"tray_screw_{k:02d}","tray",f,"fastener","screw_tray",(0,0,.86))
    for k,(x,y) in enumerate(v["mounts"],1):
        add(f"lid_screw_{k:02d}","lid",screw(x,y,H,L+6,(0,0,1)),"fastener","screw_lid",(0,0,1.24))
    for sgn,side in ((-1,"front"),(1,"rear")):
        for k,(x,z) in enumerate(itertools.product((-mx,mx),(zlo,zhi)),1):
            add(f"{side}_screw_{k:02d}",side,screw(x,sgn*D/2,z,P+6,(0,sgn,0)),"fastener","screw_panel",(0,sgn*1.25,0))
    for k,(x,y) in enumerate(itertools.product((-W/2+13,W/2-13),(-D/2+13,D/2-13)),1):
        foot=top_chamfer(cyl(7.5,3.8,(x,y,-3.8)),.65,"<Z")
        add(f"foot_{k:02d}","feet",foot,"foot","foot",(0,0,-.55))
    return v,parts


def bbox(shape):
    b=shape.BoundingBox()
    return [b.xmin,b.ymin,b.zmin,b.xmax,b.ymax,b.zmax]


def vol(shape):
    return sum(s.Volume() for s in shape.Solids())


def broad(a,b,tol=1e-5):
    return all(min(a[k+3],b[k+3])-max(a[k],b[k])>tol for k in range(3))


def validate_geometry(v,parts):
    shapes={p.name:p.shape for p in parts}; records=[]
    for p in parts:
        s=p.shape
        records.append(dict(name=p.name,group=p.group,solids=len(s.Solids()),valid=s.isValid(),
                            volume_mm3=vol(s),bbox_mm=bbox(s)))
    bad=[x["name"] for x in records if not(x["valid"] and x["solids"]==1 and x["volume_mm3"]>0)]
    clash=[]; candidates=0; pairs=0; max_overlap=0
    for a,b in itertools.combinations(records,2):
        pairs+=1
        if not broad(a["bbox_mm"],b["bbox_mm"]): continue
        candidates+=1
        overlap=vol(shapes[a["name"]].intersect(shapes[b["name"]]))
        max_overlap=max(max_overlap,overlap)
        if overlap>1e-4: clash.append(dict(a=a["name"],b=b["name"],overlap_mm3=overlap))
    W,D,H,B,L,P,G=(v[k] for k in ("W","D","H","B","L","P","G"))
    dims=[]
    def measure(name,actual,expected):
        dims.append({"name":name,"actual_mm":actual,"target_mm":expected,"error_mm":abs(actual-expected)})
    a=bbox(shapes["chassis"]); b=bbox(shapes["lid"])
    measure("body width",a[3]-a[0],W)
    measure("body depth",a[4]-a[1],D)
    measure("body height with lid",b[5]-a[2],H)
    for side in ("front","rear"):
        x=bbox(shapes[side])
        measure(side+" width",x[3]-x[0],2*v["panel_halfwidth"])
        measure(side+" thickness",x[4]-x[1],P)
        measure(side+" height",x[5]-x[2],v["panel_z1"]-v["panel_z0"])
        measure(side+" seat clearance x", v["W"]/2-v["S"]-x[3],G)
        measure(side+" seat clearance z",x[2]-B,G)
    x=bbox(shapes["tray"])
    measure("tray width",x[3]-x[0],v["TX"]+18)
    measure("tray depth",x[4]-x[1],v["TY"]+18)
    measure("tray elevation",x[2]-B,v["ST"])
    measure("tray thickness",x[5]-x[2],v["TT"])
    # Actual solid/cutter intersections probe the as-built through-holes, not a count from input.
    probes=[]
    def probe(name,shape,tool):
        obstruction=vol(shape.intersect(tool))
        probes.append(dict(name=name,obstruction_mm3=obstruction,pass_=obstruction<1e-5))
    for k,(x,y) in enumerate(v["vents"],1):
        # A reduced-width slot, not just a point at its center.
        probe(f"lid_vent_{k:02d}",shapes["lid"],
              slot_xy(v["VL"]-.5,v["VW"]-.5,x,y,H-L-.2,L+.4,90))
    for k,(x,y) in enumerate(v["mounts"],1):
        probe(f"lid_fastener_{k:02d}",shapes["lid"],cyl(1.50,L+.4,(x,y,H-L-.2)))
        probe(f"lid_boss_{k:02d}",shapes["chassis"],cyl(1.38,5.9,(x,y,H-L-6)))
    for sgn,side in ((-1,"front"),(1,"rear")):
        y0=-D/2 if sgn==-1 else D/2-P
        for k,p in enumerate(v["ports"][side],1):
            reduced=p.copy(); reduced["w"]-=.4;reduced["h"]-=.4
            if p["kind"]=="rounded_rect": reduced["radius"]-=.2
            probe(f"{side}_port_{k:02d}",shapes[side],port_tool(reduced,y0-.2,P+.4))
            # Also prove there is a clear cavity entrance beyond the panel and rear of its bosses.
            entry_y=-D/2+P if sgn==-1 else D/2-P-10
            probe(f"{side}_port_entry_{k:02d}",shapes["chassis"],port_tool(reduced,entry_y,10))
        for k,(x,z) in enumerate(itertools.product((-v["mx"],v["mx"]),(v["zlo"],v["zhi"])),1):
            probe(f"{side}_fastener_{k:02d}",shapes[side],cyl(1.50,P+.4,(x,y0-.2,z),(0,1,0)))
            probe(f"{side}_boss_{k:02d}",shapes["chassis"],cyl(1.38,5.9,(x,sgn*(D/2-P-.05),z),(0,-sgn,0)))
    for k,(x,y) in enumerate(v["tray_mounts"],1):
        probe(f"tray_fastener_{k:02d}",shapes["tray"],cyl(1.50,v["TT"]+.4,(x,y,B+v["ST"]-.2)))
        probe(f"spacer_bore_{k:02d}",shapes[f"spacer_{k:02d}"],cyl(1.50,v["ST"]+.4,(x,y,B-.2)))
        probe(f"floor_blind_{k:02d}",shapes["chassis"],cyl(1.38,1.55,(x,y,B-1.6)))
    return dict(parts=records,invalid=bad,all_pairs=pairs,bbox_candidate_pairs=candidates,
                clashes=clash,max_overlap_mm3=max_overlap,dimensions=dims,probes=probes,
                passed=not bad and not clash and all(d["error_mm"]<.001 for d in dims) and all(p["pass_"] for p in probes))


def reimport_step(path,parts):
    # The complete exported assembly is re-read through OCP's STEP reader.
    solids=cq.importers.importStep(str(path)).solids().vals()
    source=sorted([(vol(p.shape), bbox(p.shape)) for p in parts], key=lambda x:(round(x[0],4), *[round(k,4) for k in x[1]]))
    loaded=sorted([(vol(s),bbox(s)) for s in solids], key=lambda x:(round(x[0],4),*[round(k,4) for k in x[1]]))
    volume_error=max((abs(a[0]-b[0]) for a,b in zip(source,loaded)), default=0)
    bbox_error=max((abs(x-y) for a,b in zip(source,loaded) for x,y in zip(a[1],b[1])),default=0)
    return dict(solids=len(solids),expected=len(parts),all_valid=all(s.isValid() for s in solids),
                max_volume_delta_mm3=volume_error,max_bbox_delta_mm=bbox_error,
                passed=len(solids)==len(parts) and all(s.isValid() for s in solids) and volume_error<.01 and bbox_error<.002)


def write_glb(path,parts):
    """Tessellate the actual CAD solids into per-part static meshes.
    CAD millimetres +Z-up -> GLB metres +Y-up. No fictitious proxy geometry.
    """
    doc={"asset":{"version":"2.0","generator":"BenchCase CAD tessellation"},
         "scene":0,"scenes":[{"nodes":[]}],"nodes":[],"meshes":[],"materials":[],
         "accessors":[],"bufferViews":[],"buffers":[{"byteLength":0}]}
    buf=bytearray()
    def accessor(data,typ,component,target,limits=False):
        while len(buf)%4:buf.append(0)
        raw=np.ascontiguousarray(data).tobytes(); offset=len(buf);buf.extend(raw)
        idx=len(doc["bufferViews"])
        doc["bufferViews"].append({"buffer":0,"byteOffset":offset,"byteLength":len(raw),"target":target})
        entry={"bufferView":idx,"componentType":component,"count":len(data),"type":typ}
        if limits:entry.update(min=np.min(data,axis=0).astype(float).tolist(),max=np.max(data,axis=0).astype(float).tolist())
        doc["accessors"].append(entry); return len(doc["accessors"])-1
    mats={}
    for name,(color,metal,rough) in MATERIALS.items():
        mats[name]=len(doc["materials"])
        doc["materials"].append({"name":name,"pbrMetallicRoughness":{"baseColorFactor":color,"metallicFactor":metal,"roughnessFactor":rough}})
    counts=[]
    for p in parts:
        verts,tri=p.shape.tessellate(.10,.18)
        vs=np.array([v.toTuple() for v in verts],dtype=np.float64)
        fs=np.array(tri,dtype=np.int64)
        center=(vs.min(axis=0)+vs.max(axis=0))/2
        trans=np.array([center[0],center[2],-center[1]])/1000
        vs=vs-center
        vs=vs[:,[0,2,1]]/1000;vs[:,2]*=-1
        a,b,c=(vs[fs[:,i]] for i in range(3))
        normal=np.cross(b-a,c-a)
        good=np.linalg.norm(normal,axis=1)>1e-14
        require(np.any(good),f"{p.name}: tessellation has no valid triangles")
        fs=fs[good];normal=normal[good]
        ns=np.zeros_like(vs)
        for k in range(3):np.add.at(ns,fs[:,k],normal)
        lens=np.linalg.norm(ns,axis=1)
        ns[lens>1e-14]/=lens[lens>1e-14,None]
        ns[lens<=1e-14]=[0,1,0]
        ai=accessor(vs.astype("<f4"),"VEC3",5126,34962,True)
        ni=accessor(ns.astype("<f4"),"VEC3",5126,34962)
        ind=accessor(fs.reshape(-1).astype("<u4"),"SCALAR",5125,34963)
        mesh=len(doc["meshes"])
        doc["meshes"].append({"name":p.name,"primitives":[{"attributes":{"POSITION":ai,"NORMAL":ni},"indices":ind,"material":mats[p.material]}]})
        ex=[p.explode[0],p.explode[2],-p.explode[1]]
        node=len(doc["nodes"])
        doc["nodes"].append({"name":p.name,"mesh":mesh,"translation":trans.tolist(),"extras":{"group":p.group,"explode":ex}})
        doc["scenes"][0]["nodes"].append(node)
        counts.append(dict(name=p.name,vertices=len(vs),triangles=len(fs),discarded_degenerate=int((~good).sum())))
    while len(buf)%4:buf.append(0)
    doc["buffers"][0]["byteLength"]=len(buf)
    enc=json.dumps(doc,separators=(",",":"),ensure_ascii=True).encode()
    enc += b" "*((-len(enc))%4)
    header=struct.pack("<4sII",b"glTF",2,12+8+len(enc)+8+len(buf))
    path.write_bytes(header+struct.pack("<I4s",len(enc),b"JSON")+enc+struct.pack("<I4s",len(buf),b"BIN\0")+buf)
    return dict(parts=len(counts),triangles=sum(p["triangles"] for p in counts),vertices=sum(p["vertices"] for p in counts),counts=counts,bytes=path.stat().st_size)


def output_available(path):
    if os.path.lexists(path) and (path.is_symlink() or not path.is_dir() or any(path.iterdir())):
        raise ConfigError("Refusing to overwrite an existing file, symlink or non-empty output directory.")


def write_deliverables(cfg,v,parts,qa,out,stl,t):
    name=cfg["name"]
    assy=cq.Assembly(name="BENCHCASE")
    for p in parts:
        rgb=MATERIALS[p.material][0][:3]
        assy.add(p.shape,name=p.name,color=cq.Color(*rgb))
    step=out/"assembly.step"
    assy.save(str(step),mode="default")
    qa["step_reimport"]=reimport_step(step,parts)
    if not qa["step_reimport"]["passed"]:
        raise RuntimeError("STEP reimport failed; no deliverable published.")
    qa["glb"]=write_glb(out/"assembly.glb",parts)
    qa.update(configuration=cfg,units="mm",cadquery_version=cq.__version__,
              validation_seconds=round(time.monotonic()-t,3),precision_notes="0.001 mm numerical dimension threshold, 0.0001 mm3 overlap; not manufacturing tolerances",
              scope="Geometric demonstration only. No mass, load, thread/insert, thermal, electrical, ingress or production certification.")
    qa["passed"] &= qa["step_reimport"]["passed"]
    (out/"verification.json").write_text(json.dumps(qa,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
    (out/"config.json").write_text(json.dumps(cfg,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
    with (out/"bom.csv").open("w",encoding="utf-8-sig",newline="") as f:
        writer=csv.writer(f);writer.writerow(["id","designation_ru","quantity","total_geometric_volume_mm3","note"])
        for key in LABELS:
            ps=[p for p in parts if p.qty_key==key]
            if ps:
                note="Концепт; резьба и крепление не специфицированы" if key.startswith("screw") or key=="foot" else "Геометрическая модель"
                writer.writerow([key,LABELS[key],len(ps),round(sum(vol(p.shape) for p in ps),3),note])
    if stl:
        with tempfile.TemporaryDirectory(dir=out) as temp,zipfile.ZipFile(out/"candidate_parts_mm.zip","w",zipfile.ZIP_DEFLATED) as z:
            for p in parts:
                if p.qty_key.startswith("screw") or p.qty_key=="foot": continue
                dest=Path(temp)/f"{p.name}.stl"
                # Preserve native common datum. Do not prescribe machine orientation or slicer settings.
                require(p.shape.exportStl(str(dest),tolerance=.10,angularTolerance=.18,relative=False),"STL export failed")
                z.write(dest,dest.name)
    return qa


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("config",type=Path)
    parser.add_argument("--out",type=Path,required=True,help="new output directory")
    parser.add_argument("--stl",action="store_true",help="also create a ZIP of individual printable candidate solids, excluding hardware")
    args=parser.parse_args()
    t=time.monotonic()
    try:
        # Fail before expensive CAD work, and never write into an existing file.
        output_available(args.out)
    except (OSError,ValueError) as err:
        print(str(err),file=sys.stderr);return 4
    try:
        cfg=json.loads(args.config.read_text(encoding="utf-8-sig"))
        v,parts=build(cfg)
    except Exception as err:
        print(f"Configuration rejected: {type(err).__name__}: {err}",file=sys.stderr);return 2
    stage=None
    try:
        qa=validate_geometry(v,parts)
        if not qa["passed"]:
            print(json.dumps(qa,indent=2,ensure_ascii=False),file=sys.stderr)
            print("Geometry validation failed; no deliverable exported.",file=sys.stderr);return 3
        args.out.parent.mkdir(parents=True,exist_ok=True)
        stage=Path(tempfile.mkdtemp(prefix=".benchcase-",dir=args.out.parent))
        write_deliverables(cfg,v,parts,qa,stage,args.stl,t)
        # Promote one complete directory only after all exports and reimport
        # succeed. Failed exports never appear as an apparently usable kit.
        output_available(args.out)
        was_empty=args.out.exists()
        if was_empty: args.out.rmdir()
        try:
            stage.rename(args.out);stage=None
        except Exception:
            if was_empty and not os.path.lexists(args.out): args.out.mkdir()
            raise
        print(f"{cfg['name']}: {len(parts)} bodies, {qa['all_pairs']} pair checks, {len(qa['probes'])} aperture/bore probes, STEP reimport PASS, {qa['glb']['triangles']} GLB triangles; {qa['validation_seconds']} s")
        return 0
    except Exception as err:
        print(f"Export rejected: {type(err).__name__}: {err}",file=sys.stderr);return 5
    finally:
        if stage is not None: shutil.rmtree(stage,ignore_errors=True)


if __name__=="__main__":
    sys.exit(main())

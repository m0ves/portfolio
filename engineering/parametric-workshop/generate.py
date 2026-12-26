#!/usr/bin/env python3
"""GRIDFORM — reproducible, metric parametric workshop storage assemblies.
All geometry in millimetres. Generates actual OCCT solids, not scaled meshes.
The copyright-free demo does not represent a physical manufacturing approval.
"""
from __future__ import annotations

import argparse
import csv
from dataclasses import dataclass
import hashlib
import json
import math
import os
import shutil
import tempfile
from pathlib import Path
import re
import sys
import struct
import time
from itertools import combinations
from typing import Any

import cadquery as cq
from OCP.Bnd import Bnd_Box
from OCP.BRepBndLib import BRepBndLib

EPS = 1e-5
OVERLAP_TOL_MM3 = 0.01
COLORS = {
    "graphite": (0.13, 0.17, 0.19),
    "ochre": (0.88, 0.43, 0.13),
    "sage": (0.29, 0.48, 0.42),
    "ivory": (0.79, 0.76, 0.67),
    "blue": (0.20, 0.36, 0.52),
    "divider": (0.52, 0.57, 0.57),
}

class ConfigError(ValueError):
    """Invalid engineering inputs. No geometry should be generated."""

def number(v: Any, name: str, lo: float, hi: float) -> float:
    if isinstance(v, bool) or not isinstance(v, (int, float)):
        raise ConfigError(f"{name}: numeric value required")
    # Bound before float conversion: a huge JSON integer otherwise overflows.
    if not lo <= v <= hi:
        raise ConfigError(f"{name}: require {lo} <= value <= {hi}")
    return float(v)

def integer(v: Any, name: str, lo: int, hi: int) -> int:
    if type(v) is not int or not lo <= v <= hi:
        raise ConfigError(f"{name}: integer {lo}..{hi} required")
    return v

def slug(v: Any, name: str) -> str:
    if not isinstance(v, str) or not re.fullmatch(r"[a-z][a-z0-9_-]{0,31}", v):
        raise ConfigError(f"{name}: lowercase ASCII identifier, maximum 32 characters")
    return v

def fields(obj: Any, name: str, required: set[str], optional: set[str]) -> None:
    if not isinstance(obj, dict):
        raise ConfigError(f"{name}: object required")
    missing, extra = required-set(obj), set(obj)-required-optional
    if missing or extra:
        raise ConfigError(f"{name}: missing={sorted(missing)}, unexpected={sorted(extra)}")

def boolean(v: Any, name: str) -> bool:
    if type(v) is not bool:
        raise ConfigError(f"{name}: boolean required")
    return v

@dataclass(frozen=True)
class Module:
    name: str
    x: int
    y: int
    nx: int
    ny: int
    height: float
    color: str
    dividers: tuple[float, ...]
    front_scoop: bool

@dataclass(frozen=True)
class Layout:
    name: str
    nx: int
    ny: int
    pitch: float
    border: float
    base_floor: float
    rim_height: float
    wall: float
    bin_floor: float
    gap: float
    side_fit: float
    foot_height: float
    socket_depth: float
    divider_thickness: float
    divider_fit: float
    mount_holes: bool
    modules: tuple[Module, ...]

    @property
    def width(self): return self.nx*self.pitch+2*self.border
    @property
    def depth(self): return self.ny*self.pitch+2*self.border
    @property
    def socket_side(self): return self.pitch*.51
    @property
    def cavity_radius(self): return max(1.0, 4-self.wall)

def parse(data: dict[str, Any]) -> Layout:
    fields(data, "layout", {"name", "grid", "modules"}, {
        "pitch_mm", "border_mm", "base_floor_mm", "rim_height_mm", "wall_mm",
        "bin_floor_mm", "module_gap_mm", "socket_fit_per_side_mm",
        "foot_height_mm", "socket_depth_mm", "divider_thickness_mm",
        "divider_fit_per_side_mm", "mount_holes"
    })
    name = slug(data["name"],"name")
    grid = data["grid"]
    if not isinstance(grid,list) or len(grid)!=2:
        raise ConfigError("grid: [columns,rows] expected")
    nx,ny = integer(grid[0],"grid columns",2,6),integer(grid[1],"grid rows",2,5)
    if nx*ny>24:
        raise ConfigError("grid: maximum 24 cells")
    p=number(data.get("pitch_mm",44),"pitch",34,65)
    border=number(data.get("border_mm",9),"border",8,15)
    floor=number(data.get("base_floor_mm",5.2),"base floor",4.4,9)
    rim=number(data.get("rim_height_mm",7),"rim height",4,12)
    wall=number(data.get("wall_mm",2.4),"wall",1.9,3.8)
    bf=number(data.get("bin_floor_mm",3),"bin floor",2.4,5.5)
    gap=number(data.get("module_gap_mm",1.2),"gap",.7,2.4)
    fit=number(data.get("socket_fit_per_side_mm",.30),"socket side fit",.20,.75)
    fh=number(data.get("foot_height_mm",2.2),"foot height",1.5,3.5)
    sd=number(data.get("socket_depth_mm",2.7),"socket depth",1.8,5.5)
    if sd-fh<.25:
        raise ConfigError("socket depth must exceed foot height by at least 0.25 mm")
    if floor-sd<1.6:
        raise ConfigError("at least 1.6 mm material must remain below sockets")
    dt=number(data.get("divider_thickness_mm",1.8),"divider thickness",1.4,3.2)
    df=number(data.get("divider_fit_per_side_mm",.25),"divider fit",.18,.5)
    mount=boolean(data.get("mount_holes",True),"mount_holes")
    if not isinstance(data["modules"],list) or not 1<=len(data["modules"])<=24:
        raise ConfigError("modules: nonempty array of at most 24 placements")
    occupied=set()
    names={"base"}
    modules=[]
    for i, item in enumerate(data["modules"]):
        label=f"modules[{i}]"
        fields(item,label,{"name","cell","span","height_mm"},{"color","dividers","front_scoop"})
        mname=slug(item["name"],label+".name")
        if mname in names: raise ConfigError(f"{label}: duplicate/reserved name {mname}")
        names.add(mname)
        cell,item_span=item["cell"],item["span"]
        if not isinstance(cell,list) or len(cell)!=2 or not isinstance(item_span,list) or len(item_span)!=2:
            raise ConfigError(f"{label}: cell and span must be 2-element arrays")
        x,y=integer(cell[0],label+".cell[0]",0,nx-1),integer(cell[1],label+".cell[1]",0,ny-1)
        sx,sy=integer(item_span[0],label+".span[0]",1,nx),integer(item_span[1],label+".span[1]",1,ny)
        if x+sx>nx or y+sy>ny: raise ConfigError(f"{mname}: outside grid")
        cells={(u,v) for u in range(x,x+sx) for v in range(y,y+sy)}
        overlap=occupied&cells
        if overlap: raise ConfigError(f"{mname}: occupied cells {sorted(overlap)}")
        occupied|=cells
        h=number(item["height_mm"],label+".height_mm",19,75)
        if h<=bf+rim+4: raise ConfigError(f"{mname}: height insufficient above base rim")
        color=item.get("color","ochre")
        if not isinstance(color,str) or color not in COLORS or color=="divider": raise ConfigError(f"{mname}: unknown module color")
        divs=item.get("dividers",[])
        if not isinstance(divs,list) or len(divs)>5: raise ConfigError(f"{mname}: dividers must be array of at most five fractions")
        ds=tuple(sorted(number(v,label+".divider",0.0,1.0) for v in divs))
        iw=sx*p-gap-2*wall
        segments=[b-a for a,b in zip((0,)+ds,ds+(1,))]
        if ds and min(segments)*iw < max(12,dt+2*df+5):
            raise ConfigError(f"{mname}: divider spacing / corner inset is too small")
        scoop=boolean(item.get("front_scoop",True),label+".front_scoop")
        for j in range(len(ds)):
            dname=f"{mname}_divider_{j+1:02d}"
            if dname in names: raise ConfigError(f"{mname}: generated divider name collides")
            names.add(dname)
        modules.append(Module(mname,x,y,sx,sy,h,color,ds,scoop))
    return Layout(name,nx,ny,p,border,floor,rim,wall,bf,gap,fit,fh,sd,dt,df,mount,tuple(modules))

@dataclass(frozen=True)
class Part:
    name: str
    kind: str
    owner: str
    shape: cq.Solid
    color: tuple[float,float,float]

def one(shape: cq.Shape, label: str) -> cq.Solid:
    ss=shape.Solids()
    if len(ss)!=1 or not ss[0].isValid() or ss[0].Volume() <= EPS:
        raise RuntimeError(f"{label}: expected exactly one valid positive-volume solid (got {len(ss)})")
    return ss[0]

def box(cx,cy,z,w,d,h):
    return cq.Solid.makeBox(w,d,h,(cx-w/2,cy-d/2,z))

def roundbox(cx,cy,z,w,d,h,r):
    q=(cq.Workplane("XY").box(w,d,h,centered=(True,True,False))
       .edges("|Z").fillet(r).val().translate((cx,cy,z)))
    return one(q,"rounded solid")

def cells(m: Module):
    return ((x,y) for y in range(m.y,m.y+m.ny) for x in range(m.x,m.x+m.nx))

def socket(g:Layout, x:int, y:int):
    return roundbox((x+.5)*g.pitch,(y+.5)*g.pitch,g.base_floor-g.socket_depth,
                    g.socket_side+2*g.side_fit,g.socket_side+2*g.side_fit,g.socket_depth+.1,2.25+g.side_fit)

def base(g:Layout) -> Part:
    cx,cy=g.nx*g.pitch/2,g.ny*g.pitch/2
    z=g.base_floor
    shell=roundbox(cx,cy,0,g.width,g.depth,z+g.rim_height,4)
    opening=roundbox(cx,cy,z,g.nx*g.pitch+2,g.ny*g.pitch+2,g.rim_height+.1,2)
    cutouts=[opening]
    for y in range(g.ny):
        for x in range(g.nx):
            cutouts.append(socket(g,x,y))
    # Opposite access scallops remove the upper rim only: base floor stays continuous.
    # A shallow rectangular window with a rounded bottom corner is made from the same
    # CAD section as the tray, not a decal.
    notch=min(g.ny*g.pitch*.40,48.0)
    for x in (-g.border/2, g.nx*g.pitch+g.border/2):
        cutouts.append(roundbox(x,cy,z+max(1.1,g.rim_height*.32),g.border+3,notch,
                                 g.rim_height+1,2))
    if g.mount_holes:
        # Nominal 3.4 mm through bore and 6.8 mm CSK mouth, no fasteners supplied.
        for x in (-g.border/2,g.nx*g.pitch+g.border/2):
            for y in (-g.border/2,g.ny*g.pitch+g.border/2):
                cutouts.append(cq.Solid.makeCylinder(1.7,z+g.rim_height+1,(x,y,-.5)))
                cutouts.append(cq.Solid.makeCone(1.7,3.4,1.7,(x,y,z+g.rim_height-1.7)))
    shape=one(shell.cut(*cutouts).clean(),"base")
    return Part("base","base","base",shape,COLORS["graphite"])

def module_bounds(g,m):
    cx=(m.x+m.nx/2)*g.pitch
    cy=(m.y+m.ny/2)*g.pitch
    return cx,cy,m.nx*g.pitch-g.gap,m.ny*g.pitch-g.gap

def insert(g:Layout,m:Module) -> list[Part]:
    cx,cy,w,d=module_bounds(g,m)
    z=g.base_floor
    w_in=w-2*g.wall
    d_in=d-2*g.wall
    cavity_bottom=z+g.bin_floor
    top=z+m.height
    outer=roundbox(cx,cy,z,w,d,m.height,4)
    # Deliberate designed 0.6mm edge break on the outer top before the cavity cut.
    outer=one(cq.Workplane(obj=outer).faces(">Z").edges().chamfer(.55).val(),m.name+" top chamfer")
    cavity=roundbox(cx,cy,cavity_bottom,w_in,d_in,m.height-g.bin_floor+.1,g.cavity_radius)
    # Rounded lead-in chamfer on the foot is fully below the bin contact plane.
    feet=[]
    for x,y in cells(m):
        foot=roundbox((x+.5)*g.pitch,(y+.5)*g.pitch,z-g.foot_height,
                      g.socket_side,g.socket_side,g.foot_height+.25,2.25)
        foot=one(cq.Workplane(obj=foot).faces("<Z").edges().chamfer(.45).val(),m.name+" foot lead-in")
        feet.append(foot)
    body=outer.fuse(*feet).cut(cavity)
    inner_left,inner_front,inner_back = cx-w_in/2,cy-d_in/2,cy+d_in/2
    if m.front_scoop:
        # Locate the thumb scallop in the widest clear compartment, away from rails.
        bounds=(0,)+m.dividers+(1,)
        a,b=max(zip(bounds,bounds[1:]),key=lambda ab:ab[1]-ab[0])
        radius=min(11,(b-a)*w_in/2-3.5,m.height*.30)
        scoop_x=inner_left+(a+b)*w_in/2
        cutter=cq.Solid.makeCylinder(radius,g.wall+2,(scoop_x,cy-d/2-.75,top),(0,1,0))
        body=body.cut(cutter)
    dividers=[]
    if m.dividers:
        ribs=[]
        slot=g.divider_thickness+2*g.divider_fit
        ribw=1.55
        ribd=2.7
        rh=top-4-(cavity_bottom-.2)
        for i, frac in enumerate(m.dividers,1):
            px=inner_left+frac*w_in
            for sign in (-1,1):
                rx=px+sign*(slot+ribw)/2
                ribs.append(box(rx,inner_front+ribd/2-.25,cavity_bottom-.2,ribw,ribd,rh))
                ribs.append(box(rx,inner_back-ribd/2+.25,cavity_bottom-.2,ribw,ribd,rh))
            # Divider touches floor; 0.25 mm clearance at each end from inner wall.
            dz=top-2-cavity_bottom
            plate=box(px,cy,cavity_bottom,g.divider_thickness,d_in-2*g.divider_fit,dz)
            plate=one(cq.Workplane(obj=plate).faces(">Z").edges().chamfer(.30).val(),m.name+" divider")
            dividers.append(Part(f"{m.name}_divider_{i:02d}","divider",m.name,plate,COLORS["divider"]))
        body=body.fuse(*ribs)
    body=one(body.clean(),m.name)
    return [Part(m.name,"bin",m.name,body,COLORS[m.color]),*dividers]

def build(g:Layout) -> list[Part]:
    parts=[base(g)]
    for m in g.modules:
        parts.extend(insert(g,m))
    if len({p.name for p in parts})!=len(parts):
        raise RuntimeError("internal part identity conflict")
    return parts

def bbox(shape):
    b=Bnd_Box()
    # Analytic B-rep bounds, independent of subsequent display meshing.
    BRepBndLib.AddOptimal_s(shape.wrapped,b,False,False)
    return list(b.Get())
def dims(shape):
    b=bbox(shape)
    return [b[i+3]-b[i] for i in range(3)]
def near(a,b,t=2e-5): return abs(a-b)<=t

def overlap(a:cq.Shape,b:cq.Shape):
    ba,bb=bbox(a),bbox(b)
    if any(min(ba[i+3],bb[i+3])-max(ba[i],bb[i])<=EPS for i in range(3)):
        return None  # provable absence of positive-volume overlap by enclosing boxes
    return max(0.0,a.intersect(b).Volume())

def pairs(named_shapes:list[tuple[str,cq.Shape]]):
    count=exact=skip=0
    worst=0.
    failures=[]
    for (na,a),(nb,b) in combinations(named_shapes,2):
        count+=1
        ov=overlap(a,b)
        if ov is None: skip+=1
        else:
            exact+=1
            worst=max(worst,ov)
            if ov>OVERLAP_TOL_MM3: failures.append({"parts":[na,nb],"volume_mm3":ov})
    return {"pairs":count,"aabb_zero":skip,"exact_boolean_pairs":exact,
            "max_overlap_mm3":worst,"failures":failures,"pass":not failures}

def verify(g:Layout, parts:list[Part]):
    """Native solid checks, measured as opposed to nominal analytic-only checks."""
    lookup={p.name:p for p in parts}
    b=parts[0].shape
    observations=[]
    def record(label, ok, **details):
        observations.append({"check":label,"pass":bool(ok),**details})
    expected=[g.width,g.depth,g.base_floor+g.rim_height]
    actual=dims(b)
    record("base envelope",all(near(a,e) for a,e in zip(actual,expected)),target_mm=expected,actual_mm=actual)
    # Derive each actual socket negative from a bounded sample slab cut out of base.
    measured_sockets={}
    for y in range(g.ny):
        for x in range(g.nx):
            cx,cy=(x+.5)*g.pitch,(y+.5)*g.pitch
            # Slab lies inside continuous base floor, terminates just below seat.
            slab=box(cx,cy,g.base_floor-g.socket_depth-.40,g.pitch*.80,g.pitch*.80,g.socket_depth+.35)
            void=slab.cut(b)
            vd=dims(void)
            s=g.socket_side+2*g.side_fit
            floor_z=g.base_floor-g.socket_depth
            observed_z=bbox(void)[2]
            valid=all(near(vd[i],s) for i in [0,1]) and near(observed_z,floor_z)
            # Direct solid occupancy at a point 0.25 mm below pocket bottom.
            valid &= b.isInside((cx,cy,floor_z-.25),EPS)
            measured_sockets[x,y]=(vd[0],vd[1],observed_z)
            record(f"socket {x},{y}",valid,width_depth_mm=vd[:2],bottom_z_mm=observed_z,
                   bottom_material_verified=True if b.isInside((cx,cy,floor_z-.25),EPS) else False)
    if g.mount_holes:
        for x in (-g.border/2,g.nx*g.pitch+g.border/2):
            for y in (-g.border/2,g.ny*g.pitch+g.border/2):
                h=g.base_floor+g.rim_height
                drill_open=all(not b.isInside((x,y,z),EPS) for z in (.1,h/2,h-.1))
                cone_larger=not b.isInside((x+2.6,y,h-.1),EPS) and b.isInside((x+2.6,y,h-2),EPS)
                record(f"mount hole {x},{y}",drill_open and cone_larger)
    for m in g.modules:
        body=lookup[m.name].shape
        cx,cy,w,d=module_bounds(g,m)
        actual=dims(body)
        expected=[w,d,m.height+g.foot_height]
        record(f"{m.name} envelope",all(near(a,e) for a,e in zip(actual,expected)),actual_mm=actual,expected_mm=expected)
        for x,y in cells(m):
            fx,fy=(x+.5)*g.pitch,(y+.5)*g.pitch
            lower=box(fx,fy,g.base_floor-g.foot_height-.1,g.pitch*.8,g.pitch*.8,g.foot_height-.02)
            plug=lower.intersect(body)
            pd=dims(plug)
            plug_bottom=bbox(plug)[2]
            sw,sd,sbottom=measured_sockets[x,y]
            clr=[(sw-pd[0])/2,(sd-pd[1])/2,plug_bottom-sbottom]
            valid=len(plug.Solids())==1 and near(pd[0],g.socket_side) and near(pd[1],g.socket_side) and near(clr[0],g.side_fit) and near(clr[1],g.side_fit) and near(clr[2],g.socket_depth-g.foot_height)
            record(f"{m.name} foot {x},{y}",valid,actual_fit_mm=clr)
        # Measure the actual void between the two fused guide ribs at both ends.
        # Probe lies entirely in the region occupied by the rail pair.
        iw,idp=w-2*g.wall,d-2*g.wall
        slot=g.divider_thickness+2*g.divider_fit
        for i,frac in enumerate(m.dividers,1):
            px=cx-iw/2+frac*iw
            plate=lookup[f"{m.name}_divider_{i:02d}"].shape
            for side,py in (("front",cy-idp/2+1.0),("rear",cy+idp/2-1.0)):
                probe=box(px,py,g.base_floor+g.bin_floor+1.0,slot+2*1.55,.4,.4)
                slot_void=probe.cut(body)
                slot_measured=dims(slot_void)[0]
                plate_measured=dims(plate)[0]
                clearance=(slot_measured-plate_measured)/2
                record(f"{m.name} divider {i} {side} slot",len(slot_void.Solids())==1 and near(slot_measured,slot) and near(plate_measured,g.divider_thickness) and near(clearance,g.divider_fit),
                       slot_actual_mm=slot_measured,plate_actual_mm=plate_measured,actual_fit_per_side_mm=clearance)
    pair_report=pairs([(p.name,p.shape) for p in parts])
    # Extraction of each bin, including its installed dividers, at four actual CAD poses.
    # This supplements the straight footprint/lead-in design; it is not a continuous
    # collision sweep certification or a force/friction model.
    extract_checks=extract_exact=0
    extraction_failures=[]
    extraction_max=0.
    for m in g.modules:
        group=[p for p in parts if p.owner==m.name]
        outside=[p for p in parts if p.owner!=m.name]
        for lift in [0.,g.foot_height/2,g.foot_height+.10,g.rim_height+g.foot_height+.10]:
            for p in group:
                moved=p.shape.translate((0,0,lift))
                for q in outside:
                    extract_checks+=1
                    ov=overlap(moved,q.shape)
                    if ov is not None:
                        extract_exact+=1
                        extraction_max=max(extraction_max,ov)
                        if ov>OVERLAP_TOL_MM3: extraction_failures.append({"lift_mm":lift,"parts":[p.name,q.name],"mm3":ov})
        for p in group:
            if p.kind!="divider": continue
            for lift in (0.,(m.height-g.bin_floor)/2,m.height):
                for q in parts:
                    if q.name==p.name: continue
                    extract_checks+=1
                    ov=overlap(p.shape.translate((0,0,lift)),q.shape)
                    if ov is not None:
                        extract_exact+=1
                        extraction_max=max(extraction_max,ov)
                        if ov>OVERLAP_TOL_MM3: extraction_failures.append({"lift_mm":lift,"parts":[p.name,q.name],"mm3":ov})
    return {"valid_native_solids":sum(p.shape.isValid() and len(p.shape.Solids())==1 for p in parts),
            "solid_count":len(parts),"measurements":observations,
            "assembled_overlap":pair_report,
            "sampled_vertical_extraction":{"pair_checks":extract_checks,"exact_boolean_pairs":extract_exact,
                "max_overlap_mm3":extraction_max,"failures":extraction_failures,"pass":not extraction_failures},
            "pass":all(o["pass"] for o in observations) and pair_report["pass"] and not extraction_failures}

def reimport(path:Path,parts:list[Part]):
    imported=cq.importers.importStep(str(path)).solids().vals()
    source=sorted(p.shape.Volume() for p in parts)
    target=sorted(p.Volume() for p in imported)
    same_count=len(source)==len(target)
    max_delta=max((abs(a-b) for a,b in zip(source,target)),default=0.)
    max_rel=max((abs(a-b)/a for a,b in zip(source,target) if a>0),default=0.)
    valid=all(p.isValid() for p in imported)
    src_bbox=bbox(cq.Compound.makeCompound([p.shape for p in parts]))
    dst_bbox=bbox(cq.Compound.makeCompound(imported))
    bb_error=max(abs(a-b) for a,b in zip(src_bbox,dst_bbox))
    pair_report=pairs([(f"step_solid_{i}",p) for i,p in enumerate(imported)])
    # STEP PRODUCT labels are checked on the actual emitted STEP text, separately
    # from the OCC importer which flattens the shape for measurement.
    names=set(re.findall(r"PRODUCT\('([^']+)'",path.read_text(encoding="utf-8")))
    expected_names={p.name for p in parts}
    names_match=expected_names<=names
    return {"body_count":len(imported),"valid":valid,"max_volume_delta_mm3":max_delta,
            "max_relative_body_volume_delta":max_rel,"bounding_box_max_deviation_mm":bb_error,
            "all_expected_step_product_names_present":names_match,
            "overlap":pair_report,"pass":same_count and valid and names_match and max_rel<1e-6 and bb_error<1e-4 and pair_report["pass"]}

def sha(path): return hashlib.sha256(path.read_bytes()).hexdigest()

def glb_units_to_metres(path:Path):
    # CadQuery 2.7's OCCT output has mm-valued positions and a Z-to-Y rotation.
    # Preserve all mesh bytes and apply one world-level 1e-3 scale for glTF metres.
    payload=path.read_bytes()
    magic,version,total=struct.unpack_from("<4sII",payload)
    n,kind=struct.unpack_from("<II",payload,12)
    if (magic,version,total,kind)!=(b"glTF",2,len(payload),0x4e4f534a):
        raise RuntimeError("unexpected GLB encoding")
    data=json.loads(payload[20:20+n])
    roots=data["scenes"][data.get("scene",0)]["nodes"]
    if len(roots)!=1 or "matrix" in data["nodes"][roots[0]]:
        raise RuntimeError("unexpected glTF root transform")
    root=data["nodes"][roots[0]]
    root["scale"]=[v*.001 for v in root.get("scale",[1,1,1])]
    # OCCT omits explicit metalness, whose glTF default is metallic (1).
    # All modeled components are visualised as non-metallic polymer.
    for mat in data.get("materials",[]):
        pbr=mat.setdefault("pbrMetallicRoughness",{})
        pbr.update(metallicFactor=0.0,roughnessFactor=0.45)
    raw=json.dumps(data,ensure_ascii=False,separators=(",",":")).encode()
    raw+=b" "*((-len(raw))%4)
    remaining=payload[20+n:]
    path.write_bytes(struct.pack("<4sII",b"glTF",2,20+len(raw)+len(remaining))
                     +struct.pack("<II",len(raw),0x4e4f534a)+raw+remaining)

def export(g,parts,source_path,outdir,skip_stl=False,skip_glb=False):
    outdir.mkdir(parents=True,exist_ok=True)
    layout=outdir / "assembly.step"
    asy=cq.Assembly(name=g.name)
    for pt in parts:
        asy.add(pt.shape,name=pt.name,color=cq.Color(*pt.color))
    asy.save(str(layout),exportType="STEP")
    if not skip_glb:
        asy.save(str(outdir / "assembly.glb"),exportType="GLTF",tolerance=.08,angularTolerance=.15)
        glb_units_to_metres(outdir/"assembly.glb")
    with (outdir/"bom.csv").open("w",encoding="utf-8-sig",newline="") as f:
        writer=csv.writer(f)
        writer.writerow(["part","type","owner","qty","width_mm","depth_mm","height_mm","solid_volume_mm3","part_stl"])
        for p in parts:
            file=f"stl/{p.name}.stl" if not skip_stl else ""
            if file:
                loc=outdir/file; loc.parent.mkdir(exist_ok=True)
                b=bbox(p.shape)
                printable=p.shape.translate((-(b[0]+b[3])/2,-(b[1]+b[4])/2,-b[2]))
                cq.exporters.export(printable,str(loc),exportType="STL",tolerance=.08,angularTolerance=.15,opt={"ascii":False})
            writer.writerow([p.name,p.kind,p.owner,1,*[round(d,5) for d in dims(p.shape)],round(p.shape.Volume(),5),file])
    return {"step":str(layout.name),"step_sha256":sha(layout),"config_sha256":sha(source_path)}

def output_available(path:Path):
    if os.path.lexists(path) and (path.is_symlink() or not path.is_dir() or any(path.iterdir())):
        raise ConfigError("--out must be a new or empty directory (protects previous artifacts)")


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("config",type=Path)
    parser.add_argument("--out",type=Path,required=True)
    parser.add_argument("--skip-stl",action="store_true",help="omit individual STL")
    parser.add_argument("--skip-glb",action="store_true",help="omit visual GLB")
    args=parser.parse_args()
    start=time.monotonic()
    stage=None
    try:
        output_available(args.out)
        g=parse(json.loads(args.config.read_text(encoding="utf-8-sig")))
        parts=build(g)
        report=verify(g,parts)
        if not report["pass"]:
            raise RuntimeError(json.dumps(report,indent=2))
        args.out.parent.mkdir(parents=True,exist_ok=True)
        stage=Path(tempfile.mkdtemp(prefix=".gridform-",dir=args.out.parent))
        exports=export(g,parts,args.config,stage,args.skip_stl,args.skip_glb)
        imp=reimport(stage/"assembly.step",parts)
        report.update({"layout":g.name,"units":"mm","cadquery":cq.__version__,"reimported_step":imp,
                       "files":exports,"all_pass":report["pass"] and imp["pass"],
                       "part_manifest":[{"name":p.name,"owner":p.owner,"type":p.kind,"bbox_mm":bbox(p.shape),
                                         "volume_mm3":p.shape.Volume(),"color_srgb":p.color} for p in parts],
                       "runtime_seconds":round(time.monotonic()-start,3)})
        if not report["all_pass"]:
            raise RuntimeError("STEP round-trip verification failed; no deliverable published")
        (stage/"verification.json").write_text(json.dumps(report,indent=2,ensure_ascii=False)+"\n",encoding="utf-8")
        output_available(args.out)
        was_empty=args.out.exists()
        if was_empty: args.out.rmdir()
        try:
            stage.rename(args.out);stage=None
        except Exception:
            if was_empty and not os.path.lexists(args.out): args.out.mkdir()
            raise
        print(f"{g.name}: {len(parts)} native solids; STEP reimport PASS, "
              f"extraction {report['sampled_vertical_extraction']['pair_checks']} pair checks in "
              f"{report['runtime_seconds']} s")
        return 0
    except Exception as err:
        print(f"GRIDFORM: {type(err).__name__}: {err}",file=sys.stderr)
        return 1
    finally:
        if stage is not None: shutil.rmtree(stage,ignore_errors=True)
if __name__=="__main__":
    raise SystemExit(main())

"""Generate named solids and STEP for a demonstration family of reservoirs."""
import argparse, itertools, json, math, sys
from pathlib import Path
import cadquery as cq

COAT=(0.105,0.154,0.186)
PANEL=(0.142,0.196,0.231)
STEEL=(0.47,0.55,0.60)
DARK=(0.084,0.108,0.124)
BOLT=(0.65,0.72,0.76)
GASKET=(0.044,0.065,0.073)
ACCENT=(0.69,0.39,0.115)
V=cq.Vector

def box(l,w,h,x=0,y=0,z=0):
    return cq.Workplane("XY").box(l,w,h,centered=(True,True,False)).val().translate((x,y,z))

def rr(l,w,h,r,x=0,y=0,z=0):
    return cq.Workplane("XY").box(l,w,h,centered=(True,True,False)).edges("|X").fillet(r).val().translate((x,y,z))

def cyl(r,h,x,y,z,axis=(0,0,1)):
    return cq.Solid.makeCylinder(r,h,V(x,y,z),V(*axis))

def hexhead(d,h,x,y,z):
    return cq.Workplane("XY").polygon(6,d).extrude(h).val().translate((x,y,z))

def plate(l,w,h,r,x,y,z):
    return cq.Workplane("XY").box(l,w,h,centered=(True,True,False)).edges("|Z").fillet(r).val().translate((x,y,z))

def outline(port):
    k,r=port["kind"],port["size"]
    return math.hypot(r/2,r*.46) if k=="lid" else (r+8 if k in {"tower","cap"} else r)

def check_inputs(p):
    for k in ("length","width","height","corner_radius","wall"):
        if type(p[k]) not in (int,float) or not math.isfinite(p[k]) or p[k]<=0:
            raise ValueError(f"{k}: нужно положительное число")
    L,W,H,R,t=(p[k] for k in ("length","width","height","corner_radius","wall"))
    if not (L>=420 and W>=200 and H>=150 and 1<=t<=10 and t+5<R<min(W,H)/2-12):
        raise ValueError("Габариты вне диапазона демонстрационного шаблона")
    for k in ("trim_rings","mounts","side_cap","end_plug"):
        if type(p.get(k,False)) is not bool: raise ValueError(f"{k}: ожидается true/false")
    if len(p.get("top",[]))>24: raise ValueError("Не более 24 верхних узлов")
    zones=[]
    for i,port in enumerate(p.get("top",[]),1):
        for k in ("u","y","size"):
            if type(port[k]) not in (int,float) or not math.isfinite(port[k]):
                raise ValueError(f"Верхний узел {i}: неверное число {k}")
        k,s=port["kind"],port["size"]
        if k not in {"lid","flange","tower","cap","port"}: raise ValueError(f"Неизвестный узел {k}")
        if not (8 if k=="port" else 24)<=s<=83: raise ValueError(f"Неверный размер узла {i}")
        x,y=(port["u"]-.5)*L,port["y"]
        a,b=((s/2,s*.46) if k=="lid" else (outline(port),outline(port)))
        if abs(x)+a>L/2-(46 if p.get("trim_rings") else 8) or abs(y)+b>W/2-R-2:
            raise ValueError(f"Узел {i} не помещается на плоской части крышки")
        for j,xx,yy,aa,bb in zones:
            if abs(x-xx)<a+aa+2 and abs(y-yy)<b+bb+2:
                raise ValueError(f"Узлы {j} и {i} слишком близко")
        zones.append((i,x,y,a,b))

def build(p):
    check_inputs(p)
    L,W,H,R,t=(p[k] for k in ("length","width","height","corner_radius","wall"))
    parts=[]
    def add(name,s,color): parts.append((name,s,color))
    shell=rr(L,W,H,R).cut(rr(L+4,W-2*t,H-2*t,R-t,z=t))
    def bolt(name,x,y,z,diam=9):
        add(name+"-washer",cyl(diam*.66,1.3,x,y,z),STEEL)
        add(name+"-hex",hexhead(diam,3.8,x,y,z+1.3),BOLT)
    for i,port in enumerate(p.get("top",[]),1):
        k,s=port["kind"],port["size"]
        x,y=(port["u"]-.5)*L,port["y"]
        key=f"top-{i:02d}-{k}"
        if k=="lid":
            aperture=plate(s*.62,s*.55,t+2,3,x,y,H-t-1)
            shell=shell.cut(aperture)
            add(key+"-gasket",plate(s-1,s*.92-1,2,4,x,y,H).cut(plate(s*.62,s*.55,4,3,x,y,H-1)),GASKET)
            add(key+"-cover",plate(s,s*.92,5,4,x,y,H+2),STEEL)
            for j,(a,b) in enumerate(itertools.product((-1,1),repeat=2),1):
                bolt(f"{key}-bolt-{j}",x+a*s*.34,y+b*s*.31,H+7, min(10,s*.17))
            continue
        if k=="port":
            bore=s*.39
            shell=shell.cut(cyl(bore,t+2,x,y,H-t-1))
            add(key+"-socket",cyl(s,7,x,y,H).cut(cyl(bore,9,x,y,H-1)),DARK)
            add(key+"-rim",cyl(s*.89,3,x,y,H+7).cut(cyl(bore,5,x,y,H+6)),STEEL)
            continue
        bore=s*(.61 if k=="flange" else .50)
        shell=shell.cut(cyl(bore,t+2,x,y,H-t-1))
        foot=s if k=="flange" else s+8
        add(key+"-seal",cyl(foot,1.5,x,y,H).cut(cyl(bore,4,x,y,H-1)),GASKET)
        add(key+"-flange",cyl(foot,5.5,x,y,H+1.5).cut(cyl(bore,8,x,y,H)),STEEL)
        for j in range(6):
            a=math.tau*j/6
            rad=foot*(.85 if k=="flange" else .81)
            diameter=min(9,foot*(.17 if k=="flange" else .27))
            bolt(f"{key}-bolt-{j+1}",x+rad*math.cos(a),y+rad*math.sin(a),H+7,diameter)
        if k=="flange":
            add(key+"-neck-ring",cyl(bore+2,3,x,y,H+7).cut(cyl(bore,5,x,y,H+6)),PANEL)
        else:
            body_r=max(bore+2,s*.64)
            neck_h=27 if k=="tower" else 9
            add(key+"-neck",cyl(body_r,neck_h,x,y,H+7).cut(cyl(bore,neck_h+2,x,y,H+6)),DARK)
            z=H+7+neck_h
            cap_r=s*.76
            add(key+"-bonnet",cyl(cap_r,7,x,y,z),STEEL)
            add(key+"-face",cyl(cap_r*.88,2,x,y,z+7),PANEL)
            if k=="tower":
                for j in range(3):
                    a=math.tau*j/3
                    bolt(f"{key}-face-{j+1}",x+cap_r*.64*math.cos(a),y+cap_r*.64*math.sin(a),z+9,7)
                add(key+"-centre",cyl(7,3,x,y,z+9),STEEL)
    if p.get("side_cap"):
        x,y,z=L*.15,-W/2,H*.71
        shell=shell.cut(cyl(20,t+2,x,y-1,z,(0,1,0)))
        def sidec(r,h,o): return cyl(r,h,x,y-o,z,(0,-1,0))
        add("side-cap-flange",sidec(39,5,0),STEEL)
        add("side-cap-body",sidec(33,14,5),DARK)
        add("side-cap-disc",sidec(29,3,19),STEEL)
        for j in range(6):
            rib=box(20,4,2,x+15,y,z).rotate((x,y,z),(x,y+1,z),j*60)
            add(f"side-grip-{j+1}",rib.translate((0,-24,0)),PANEL)
    add("reservoir-shell",shell,COAT)
    if not p.get("trim_rings"):
        for side in (-1,1):
            add(f"longitudinal-seam-{side}",box(L-3,1.3,2.4,0,side*(W/2+.65),H*.46),PANEL)
    span=W-2*t
    for side in (-1,1):
        tag="positive" if side==1 else "negative"
        add("end-"+tag+"-plate",rr(t,span,H-2*t,R-t,side*(L-t)/2,z=t),PANEL)
        # Thin raised frame and recessed-looking centre panel; distinct solids.
        outer=rr(2,W-3,H-3,R-1.5,side*(L/2+1),z=1.5)
        inner=rr(4,W-16,H-16,R-8,side*(L/2+1),z=8)
        add("end-"+tag+"-bead",outer.cut(inner),STEEL if p.get("trim_rings") else PANEL)
        add("end-"+tag+"-inset",rr(2,W-21,H-21,R-10.5,side*(L/2+1),z=10.5),DARK)
    if p.get("end_plug"):
        x,y,z=L/2+2,W*.22,H*.78
        add("end-plug-base",cyl(13,3,x,y,z,(1,0,0)),STEEL)
        plug=hexhead(19,5,0,0,0).rotate((0,0,0),(0,1,0),90).translate((x+3,y,z))
        add("end-plug-hex",plug,BOLT)
    if p.get("trim_rings"):
        for i,x in enumerate((-L/2+33,L/2-33),1):
            ring=rr(21,W+8,H+8,R+4,x,z=-4).cut(rr(25,W,H,R,x))
            add(f"band-{i}-strap",ring,STEEL)
            ring2=rr(3,W+10,H+10,R+5,x-8,z=-5).cut(rr(5,W+8,H+8,R+4,x-8,z=-4))
            add(f"band-{i}-edge",ring2,PANEL)
    if p.get("mounts"):
        for i,x in enumerate((-L/2+61,L/2-61),1):
            # Two formed crossmembers with visible end blocks and mounting bolts.
            support=box(27,W+68,5,x,0,-13)
            for sign in (-1,1):
                support=support.fuse(box(27,5,8,x,sign*(W/2+31.5),-8))
            add(f"support-{i}-beam",support,STEEL)
            add(f"support-{i}-saddle",box(27,W*.57,8,x,0,-8),DARK)
            for j,y in enumerate((-(W/2+21),W/2+21),1):
                add(f"support-{i}-foot-{j}",cyl(12,9,x,y,-22),GASKET)
                bolt(f"support-{i}-mount-{j}",x,y,-8,10)
    return parts

def aabb_overlap(a,b,tol=1e-5):
    return all(min(getattr(a,k+"max"),getattr(b,k+"max"))-
               max(getattr(a,k+"min"),getattr(b,k+"min"))>tol for k in "xyz")

def verify(parts, p):
    b=[(n,s,s.BoundingBox()) for n,s,_ in parts]
    for n,s,_ in b:
        if len(s.Solids())!=1 or not s.isValid() or s.Volume()<=0:
            raise ValueError(f"Некорректное тело: {n}")
    pairs=[(n,s,m,t) for (n,s,a),(m,t,bx) in itertools.combinations(b,2) if aabb_overlap(a,bx)]
    collisions=[]
    for a,s,b,t in pairs:
        iv=abs(s.intersect(t).Volume())
        if iv>0.01: collisions.append([a,b,round(iv,4)])
    if collisions: raise ValueError(f"Пересечения тел, мм³: {collisions}")
    body=next(s for n,s,_ in parts if n=="reservoir-shell")
    bb=body.BoundingBox()
    dims=[bb.xlen,bb.ylen,bb.zlen]
    if any(abs(a-p[k])>1e-4 for a,k in zip(dims,("length","width","height"))):
        raise ValueError("Не совпадают габариты корпуса")
    return {"solids":len(parts),"body_mm":[round(v,5) for v in dims],
            "pairs_tested":len(pairs),"collisions":collisions,
            "total_volume_mm3":round(sum(s.Volume() for _,s,_ in parts),3)}

def write_mesh(parts,path):
    out=[]
    for name,s,c in parts:
        vs,ts=s.tessellate(.24,.18)
        out.append({"name":name,"color":c,"vertices":[v.toTuple() for v in vs],"triangles":ts})
    path.write_text(json.dumps(out,separators=(",",":")))

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("config",type=Path);parser.add_argument("output",type=Path)
    parser.add_argument("--mesh",type=Path,help="optional tessellation for the demonstration render")
    args=parser.parse_args()
    try:
        p=json.loads(args.config.read_text(encoding="utf-8-sig"))
        parts=build(p)
        report=verify(parts,p)
        args.output.parent.mkdir(parents=True,exist_ok=True)
        a=cq.Assembly(name=args.output.stem)
        for n,s,c in parts: a.add(s,name=n,color=cq.Color(*c))
        a.export(str(args.output),exportType="STEP")
        solids=cq.importers.importStep(str(args.output)).solids().vals()
        if len(solids)!=len(parts) or not all(s.isValid() for s in solids): raise ValueError("Проверка импорта STEP не пройдена")
        dv=abs(sum(s.Volume() for s in solids)-report["total_volume_mm3"])
        if dv>0.05: raise ValueError(f"Изменилась суммарная геометрия STEP: {dv:.3f} мм³")
        report["step_reopened_valid"]=len(solids)
        report["step_volume_delta_mm3"]=round(dv,4)
        args.output.with_suffix(".check.json").write_text(json.dumps(report,indent=2),encoding="utf-8")
        if args.mesh: write_mesh(parts,args.mesh)
        print(json.dumps(report,ensure_ascii=False))
    except (ValueError,TypeError,KeyError,AttributeError) as exc:
        print(f"Ошибка: {exc}",file=sys.stderr);return 2
    return 0
if __name__=="__main__": raise SystemExit(main())

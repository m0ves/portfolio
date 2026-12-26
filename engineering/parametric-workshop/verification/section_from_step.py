"""Drawing from the actual imported STEP section at Y=22 mm, not a conceptual sketch."""
from pathlib import Path
import math
import json
import cadquery as cq
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.collections import PolyCollection

ROOT=Path(__file__).resolve().parents[1]
case=ROOT/"examples/bench44"
r=json.loads((case/"verification.json").read_text())
solids=cq.importers.importStep(str(case/"assembly.step")).solids().vals()
parts={p["name"]:p for p in r["part_manifest"]}
plane=cq.Face.makePlane(basePnt=(0,22,0),dir=(0,1,0))
colors={"base":"#294d42","long_tools":"#ca6e3a"}
fig,ax=plt.subplots(figsize=(11,4.7),dpi=140)
fig.patch.set_facecolor("#f4f1e8");ax.set_facecolor("#f4f1e8")
for k in ["base","long_tools"]:
    match=min(solids,key=lambda s:abs(s.Volume()-parts[k]["volume_mm3"]))
    assert math.isclose(match.Volume(),parts[k]["volume_mm3"],rel_tol=1e-8)
    sec=match.intersect(plane)
    tris=[]
    for f in sec.Faces():
        v,t=f.tessellate(.015,.1)
        tris.extend([[(v[i].x,v[i].z) for i in tri] for tri in t])
    assert tris, k
    ax.add_collection(PolyCollection(tris,facecolor=colors[k],edgecolor="none",antialiased=False,alpha=.92))
    for e in sec.Edges():
        points,_=e.sample(30)
        ax.plot([v.x for v in points],[v.z for v in points],color="#17201f",linewidth=.65)
socket=next(o for o in r["measurements"] if o["check"]=="socket 0,0")
fit=next(o for o in r["measurements"] if o["check"]=="long_tools foot 0,0")["actual_fit_mm"]
x_socket=22+socket["width_depth_mm"][0]/2
x_foot=x_socket-fit[0]
socket_bottom=socket["bottom_z_mm"]
foot_bottom=socket_bottom+fit[2]
# Two actual measured clearances, with enlarged projection and external labels.
ax.annotate("",xy=(x_foot,4.2),xytext=(x_socket,4.2),
            arrowprops=dict(arrowstyle="|-|",color="#143229",lw=1.5,shrinkA=0,shrinkB=0))
ax.annotate(f"{fit[0]:.2f}".replace(".",",")+" мм / сторона",xy=((x_foot+x_socket)/2,4.2),xytext=(36.5,9.3),
            fontsize=12,color="#17372e",ha="right",va="bottom",
            arrowprops=dict(arrowstyle="->",color="#17372e",lw=1.2,connectionstyle="angle3,angleA=0,angleB=90"))
ax.annotate("",xy=(22,socket_bottom),xytext=(22,foot_bottom),
            arrowprops=dict(arrowstyle="|-|",color="#143229",lw=1.5,shrinkA=0,shrinkB=0))
ax.annotate(f"{fit[2]:.2f}".replace(".",",")+" мм / под ножкой",xy=(22,(socket_bottom+foot_bottom)/2),xytext=(12.7,-1.7),
            fontsize=12,color="#17372e",ha="left",va="top",
            arrowprops=dict(arrowstyle="->",color="#17372e",lw=1.2,connectionstyle="angle3,angleA=0,angleB=90"))
ax.text(8.7,6.65,"ЛОТОК",color="#fff4e8",fontsize=10,fontweight="medium")
ax.text(30.8,1.05,"ОСНОВАНИЕ",color="#ecf1e4",fontsize=10,fontweight="medium",ha="right")
ax.set_xlim(7,37);ax.set_ylim(-2.7,12.4);ax.set_aspect("equal")
ax.set_xlabel("X, мм");ax.set_ylabel("Z, мм")
ax.set_title("BENCH44 / сечение Y = 22 мм",loc="left",fontfamily="DejaVu Sans",fontsize=14,fontweight="bold",pad=12,color="#17372e")
ax.spines[["top","right"]].set_visible(False)
ax.spines[["left","bottom"]].set_color("#818b7e")
ax.tick_params(colors="#536459",labelsize=9)
fig.tight_layout()
fig.savefig(ROOT/"assets/bench44_section.svg",bbox_inches="tight")
print("Section",len(solids),"STEP bodies, measured fit",fit)

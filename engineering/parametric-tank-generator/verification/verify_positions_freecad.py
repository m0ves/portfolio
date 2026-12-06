"""Measure the body and tower on two imported STEP variants using FreeCAD."""
from pathlib import Path
import math
import FreeCAD
import Part
from FreeCAD import Vector

def eq(a,b): return abs(a-b)<1e-4
BASE = Path(__file__).resolve().parents[1] / "examples" / "step"
cases=[(str(BASE / 'tall.step'),(740,345,470),(-22.2,0),51,3.2),
       (str(BASE / 'wide.step'),(880,500,245),(-220,70),50,4.5)]
for path,dims,xy,r,t in cases:
    solids=Part.read(path).Solids
    L,W,H=dims
    shell=next(s for s in solids if all(eq(m,n) for m,n in zip(
        (s.BoundBox.XLength,s.BoundBox.YLength,s.BoundBox.ZLength),dims)))
    flange=[]
    for s in solids:
        b=s.BoundBox
        if eq(b.XLength,2*(r+8)) and eq(b.YLength,2*(r+8)) and eq(b.ZMin,H+1.5) and eq(b.ZLength,5.5):
            flange.append(s)
    assert len(flange)==1,(path,len(flange))
    b=flange[0].BoundBox
    x,y=(b.XMin+b.XMax)/2,(b.YMin+b.YMax)/2
    assert eq(x,xy[0]) and eq(y,xy[1])
    # Straight cylindrical probe verifies a through-opening in the top shell.
    bore=Part.makeCylinder(r*.48,t+2,Vector(x,y,H-t-1))
    assert abs(shell.common(bore).Volume)<0.001
    # Probe outside the hole and away from any other upper features.
    witness=Part.makeCylinder(0.5,t+2,Vector(x+r*.60,y,H-t-1))
    measured=shell.common(witness).Volume/(math.pi*.5**2)
    assert eq(measured,t)
    print(f'{Path(path).name}: body {L} x {W} x {H} mm; tower X={x:.1f}, Y={y:.1f} mm; wall={measured:.1f} mm; opening clear')

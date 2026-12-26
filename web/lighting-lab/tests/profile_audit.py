"""Independent nominal-profile check, not an electrical/mechanical validation.
Requires optional CadQuery 2.x; the browser application has no extra dependency.
Each radius/height polygon is extruded 1 mm to obtain the exact intersection
area and radial centroid. Pappus's theorem gives the volume on revolution.
"""
from itertools import combinations
from pathlib import Path
import argparse,json,math
import cadquery as cq

ap=argparse.ArgumentParser(description=__doc__)
ap.add_argument('--catalog',type=Path,default=Path(__file__).resolve().parents[1]/'assets/catalog.json')
ap.add_argument('--baseline-catalog',type=Path)
ap.add_argument('--output',type=Path)
a=ap.parse_args()

def scan(path):
    report={}
    for p in json.loads(path.read_text())['products']:
        shapes=[]; bounds={};bad=[];overlap=[]
        for part in p['parts']:
            pts=[tuple(1000*v for v in x) for x in part['points']]
            if pts[0]==pts[-1]:pts.pop()
            shape=cq.Workplane('XY').polyline(pts).close().extrude(1).val()
            if not shape.isValid():bad.append(part['name'])
            b=shape.BoundingBox();bounds[part['name']]=[b.ymin,b.ymax]
            shapes.append((part['name'],shape))
        for (na,sa),(nb,sb) in combinations(shapes,2):
            solid=sa.intersect(sb)
            if solid.Volume()>1e-8:
                volume=sum(2*math.pi*x.Center().x*x.Volume() for x in solid.Solids())
                overlap.append({'parts':[na,nb],'nominal_revolved_mm3':round(volume,6)})
        report[p['id']]={'parts':len(shapes),'invalid':bad,'axial_intervals_mm':bounds,'nominal_profile_intersections':overlap}
    return report

report={'method':'CadQuery intersection of 1 mm extruded radial profile polygons; Pappus theorem for nominal rotational volume', 'current':scan(a.catalog), 'limitations':'Catalog nominal dimensions before per-size scaling; intentional component overlap is still possible. No manufacturing, tolerancing, electrical or optical safety assessment.'}
if a.baseline_catalog:report['baseline']=scan(a.baseline_catalog)
current=report['current'];gasket='Противоскользящая прокладка';base='Основание';mira=current['mira']
assert all(not x['invalid'] for x in current.values())
assert not any({base,gasket}==set(x['parts']) for x in mira['nominal_profile_intersections'])
assert abs(mira['axial_intervals_mm'][gasket][1]-mira['axial_intervals_mm'][base][0])<1e-8
payload=json.dumps(report,ensure_ascii=False,indent=2)
if a.output:a.output.write_text(payload+'\n')
else:print(payload)

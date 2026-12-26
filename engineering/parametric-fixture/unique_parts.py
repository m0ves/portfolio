"""Generate one origin-normalized reference STL per geometric kind and quantity table."""
from pathlib import Path
import tempfile, zipfile, csv, io, argparse
import cadquery as cq
from generate import parse,build,bb,MATERIAL
import json
from collections import Counter
def export_unique(cfg,out):
 g=parse(json.loads(Path(cfg).read_text()));parts=build(g);kinds={};count=Counter()
 for p in parts:
  kinds.setdefault(p.kind,p);count[p.kind]+=1
 with tempfile.TemporaryDirectory() as td,zipfile.ZipFile(out,"w",zipfile.ZIP_DEFLATED) as z:
  index=io.StringIO();w=csv.writer(index);w.writerow(["SKU","Quantity","Coordinate convention","Material assumption"])
  for kind,p in sorted(kinds.items()):
   # Use one actual model geometry from exported assembly, shift to origin. No manufacturing orientation/certification.
   b=bb(p.shape);s=p.shape.translate(tuple(-v for v in b[:3]))
   path=Path(td)/(kind+".stl");cq.exporters.export(s,str(path),tolerance=.085,angularTolerance=.16)
   z.write(path,"sku/"+path.name);w.writerow([kind,count[kind],"min XYZ approximately 0 mm; choose process orientation",MATERIAL[kind]])
  z.writestr("SKU-quantity.csv",index.getvalue())
if __name__=="__main__":
 cli=argparse.ArgumentParser(description=__doc__);cli.add_argument("configuration",type=Path);cli.add_argument("out",type=Path);a=cli.parse_args();export_unique(a.configuration,a.out)

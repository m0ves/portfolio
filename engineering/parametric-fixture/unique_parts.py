"""Generate one origin-normalized reference STL per geometric kind and quantity table."""
from pathlib import Path
import tempfile, zipfile, csv, io, argparse
import cadquery as cq
from generate import parse,build,verify,bb,MATERIAL
import json,os,sys
from collections import Counter
def export_unique(cfg,out):
 out=Path(out)
 if out.exists() or out.is_symlink():raise ValueError("SKU output must be a new file.")
 g=parse(json.loads(Path(cfg).read_text(encoding="utf-8")));parts=build(g);kinds={};count=Counter()
 if not verify(g,parts)["all_pass"]:raise ValueError("Geometry checks failed.")
 for p in parts:
  kinds.setdefault(p.kind,p);count[p.kind]+=1
 out.parent.mkdir(parents=True,exist_ok=True)
 with tempfile.TemporaryDirectory(prefix=".align-sku-stage-",dir=out.parent) as td:
  archive=Path(td)/"complete.zip"
  with zipfile.ZipFile(archive,"w",zipfile.ZIP_DEFLATED) as z:
   index=io.StringIO();w=csv.writer(index);w.writerow(["SKU","Quantity","Coordinate convention","Material assumption"])
   for kind,p in sorted(kinds.items()):
    # Use one actual model geometry from exported assembly, shift to origin.
    # No manufacturing orientation/certification.
    b=bb(p.shape);s=p.shape.translate(tuple(-v for v in b[:3]))
    path=Path(td)/(kind+".stl");cq.exporters.export(s,str(path),tolerance=.085,angularTolerance=.16)
    z.write(path,"sku/"+path.name);w.writerow([kind,count[kind],"min XYZ approximately 0 mm; choose process orientation",MATERIAL[kind]])
   z.writestr("SKU-quantity.csv",index.getvalue())
  with zipfile.ZipFile(archive) as check:
   if check.testzip() is not None:raise ValueError("STL ZIP integrity failed")
  # Link complete file without replacing an existing path, also on Windows NTFS.
  os.link(archive,out)
if __name__=="__main__":
 cli=argparse.ArgumentParser(description=__doc__);cli.add_argument("configuration",type=Path);cli.add_argument("out",type=Path);a=cli.parse_args()
 try:export_unique(a.configuration,a.out)
 except (ValueError,OSError,RuntimeError) as exc:print(str(exc),file=sys.stderr);sys.exit(1)

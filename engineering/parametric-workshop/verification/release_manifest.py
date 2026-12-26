"""Generate checksums of the checked public tree; run after visual/browser review."""
from pathlib import Path
from hashlib import sha256
import json
from PIL import Image,ImageStat
R=Path(__file__).resolve().parents[1]
def sha(p): return sha256(p.read_bytes()).hexdigest()
views={"bench44":("bench44","assembled",11),"drawer38":("drawer38","assembled",10),
       "service50":("service50","assembled",9),"bench44_exploded":("bench44","illustrative exploded layout",11),
       "bench44_seat":("bench44","base, long_tools bin and its divider displayed",3)}
r={"renderer":"Blender 4.3.2 / Cycles CPU / 72 spp / AgX Medium High Contrast / -1.25 exposure",
   "geometry_source":"real assembly.glb imported; color and light choices deliberately studio-specific",
   "denoiser":"disabled: available Blender build lacks OIDN",
   "views":{}}
for name,(case,description,visible_meshes) in views.items():
    p=R/"assets"/(name+".webp")
    with Image.open(p) as im:
        im.load()
        assert im.size==(1200,900)
        st=ImageStat.Stat(im.convert("RGB"))
        assert max(st.stddev)>10
        r["views"][name]={"source_glb_sha256":sha(R/"examples"/case/"assembly.glb"),
            "image_sha256":sha(p),"size_px":list(im.size),"visible_meshes":visible_meshes,"description":description}
(R/"verification/render-results.json").write_text(json.dumps(r,indent=2)+"\n")
files=[p for p in R.rglob("*") if p.is_file() and "__pycache__" not in p.parts and p.name!="SHA256SUMS"]
(R/"SHA256SUMS").write_text("".join(f"{sha(p)}  {p.relative_to(R).as_posix()}\n" for p in sorted(files)))
print("Release files",len(files),"bytes",sum(p.stat().st_size for p in files))

"""Lossy WebP compression of the actual Cycles inspection renders.
Requires Pillow. No synthetic image elements or geometry retouch.
"""
import json,hashlib
from pathlib import Path
from PIL import Image
root=Path(__file__).resolve().parents[1]
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
views={}
for stem,variant,output in [
    ("compact","compact","compact"),("wide","wide","wide"),
    ("wide_exploded","wide","wide_exploded"),("service_rear","service","service")]:
    source=root/"assets"/(stem+".png");target=root/"assets"/(output+".webp")
    image=Image.open(source).convert("RGB")
    assert image.size==(1280,920),source
    image.save(target,quality=90,method=6)
    views[output]={"input_glb_sha256":sha(root/"examples"/variant/"assembly.glb"),
                   "raw_render_sha256":sha(source),"webp_sha256":sha(target),
                   "resolution_px":list(image.size),"bytes":target.stat().st_size,
                   "pose":"exploded inspection" if stem.endswith("exploded") else "rear assembled" if stem.endswith("rear") else "front assembled"}
(root/"verification"/"render_provenance.json").write_text(json.dumps({
    "renderer":"Blender 4.3.2 Cycles CPU, 76 samples, two threads",
    "lighting":"Three area lights and studio world; exposure -0.25, AgX",
    "processing":"Only RGB conversion and lossy WebP compression, quality 90. No denoising, geometric edits or compositing.",
    "views":views},indent=2)+"\n")

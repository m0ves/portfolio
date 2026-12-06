"""Convert completed Blender PNG renders and record asset provenance."""
from pathlib import Path
import hashlib
import json
import struct
from PIL import Image

HERE = Path(__file__).resolve().parent
ASSETS = HERE.parent / "assets"
provenance = json.loads((HERE / "mesh-provenance.json").read_text())
manifest = {
    "source_generator_sha256": provenance["source_generator_sha256"],
    "geometry": "Unchanged CadQuery build(config); tessellated B-Rep solids",
    "customer_photographs_used": False,
    "glb_units": "metres",
    "glb_up_axis": "Y",
    "display_vertical_offset_m": 0.022,
    "tessellation": {
        "linear_deflection_mm": provenance["linear_deflection_mm"],
        "angular_deflection_rad": provenance["angular_deflection_rad"],
        "decimation": False,
    },
    "rendering": {
        "application": "Blender 4.3.2",
        "engine": "Cycles",
        "samples_max": 192,
        "view_transform": "AgX",
        "materials": "Visual PBR finishes; not engineering material assignments",
        "webp_quality": 92,
    },
    "animation": {
        "name": "Explode",
        "duration_s": 2.0,
        "interpolation": "LINEAR",
        "assembled_time_s": 0.0,
        "purpose": "Illustrative exploded view, not a physical assembly sequence",
    },
    "models": {},
    "images": {},
}
for name in ("tall", "wide"):
    path = ASSETS / (name + ".glb")
    data = path.read_bytes()
    magic, version, byte_length = struct.unpack_from("<III", data)
    assert magic == 0x46546C67 and version == 2 and byte_length == len(data)
    chunk_length, _ = struct.unpack_from("<II", data, 12)
    gltf = json.loads(data[20:20 + chunk_length])
    triangles = sum(gltf["accessors"][p["indices"]]["count"] // 3
                    for m in gltf["meshes"] for p in m["primitives"])
    assert len(gltf["meshes"]) == provenance["cases"][name]["objects"]
    assert triangles == provenance["cases"][name]["triangles"]
    assert all("uri" not in buffer for buffer in gltf.get("buffers", []))
    assert len(gltf.get("animations", [])) == 1 and gltf["animations"][0]["name"] == "Explode"
    manifest["models"][name] = {
        **provenance["cases"][name],
        "file": path.name,
        "bytes": len(data),
        "sha256": hashlib.sha256(data).hexdigest(),
        "materials": len(gltf["materials"]),
        "animated_nodes": len(gltf["animations"][0]["channels"]),
    }
for name in ("tall-studio", "wide-studio", "tall-light", "wide-light"):
    source = HERE / (name + ".png")
    destination = ASSETS / (name + ".webp")
    with Image.open(source) as image:
        assert image.size == (1600, 1000), (name, image.size)
        image.convert("RGB").save(destination, "WEBP", quality=92, method=6)
    data = destination.read_bytes()
    with Image.open(destination) as image:
        manifest["images"][name] = {
            "file": destination.name,
            "width": image.width,
            "height": image.height,
            "bytes": len(data),
            "sha256": hashlib.sha256(data).hexdigest(),
        }
(ASSETS / "cad-assets.json").write_text(json.dumps(manifest, indent=2) + "\n")
print(json.dumps(manifest, indent=2))

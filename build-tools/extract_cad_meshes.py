"""Tessellate the unchanged CadQuery generator; no replacement geometry.

Run with the same Python environment as generate.py. Output is an intermediate
mesh payload used by Blender, not a manufacturing or interchange CAD model.
"""
from pathlib import Path
import argparse
import hashlib
import importlib.util
import json

HERE = Path(__file__).resolve().parent
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument(
    "--source",
    type=Path,
    default=HERE.parent / "engineering" / "parametric-tank-generator",
    help="Generator directory; defaults to engineering/parametric-tank-generator in this repository",
)
args = parser.parse_args()
SOURCE = args.source.resolve()
config_paths = {
    "tall": SOURCE / "examples" / "tall.json",
    "wide": SOURCE / "examples" / "wide.json",
}
if not config_paths["wide"].is_file():
    # Compatibility with the layout of the original evidence ZIP.
    config_paths["wide"] = SOURCE / "parameter_proof" / "wide.json"
for path in (SOURCE / "generate.py", *config_paths.values()):
    if not path.is_file():
        parser.error(f"Required source file not found: {path}")
spec = importlib.util.spec_from_file_location("tank_generator", SOURCE / "generate.py")
generator = importlib.util.module_from_spec(spec)
spec.loader.exec_module(generator)

manifest = {
    "source_generator_sha256": hashlib.sha256((SOURCE / "generate.py").read_bytes()).hexdigest(),
    "linear_deflection_mm": 0.18,
    "angular_deflection_rad": 0.12,
    "visual_scale_m_per_mm": 0.001,
    "visual_vertical_offset_m": 0.022,
    "cases": {},
}
for name, config_path in config_paths.items():
    filename = config_path.relative_to(SOURCE).as_posix()
    config = json.loads(config_path.read_text())
    parts = generator.build(config)
    payload = []
    for label, shape, color in parts:
        vertices, triangles = shape.tessellate(0.18, 0.12)
        payload.append({
            "name": label,
            "source_color": color,
            "vertices": [[round(float(c) * 0.001, 10) for c in v.toTuple()] for v in vertices],
            "triangles": triangles,
        })
    (HERE / f"{name}-mesh.json").write_text(json.dumps(payload, separators=(",", ":")))
    manifest["cases"][name] = {
        "source_config": filename,
        "source_config_sha256": hashlib.sha256(config_path.read_bytes()).hexdigest(),
        "body_dimensions_mm": [config[k] for k in ("length", "width", "height")],
        "objects": len(parts),
        "vertices": sum(len(p["vertices"]) for p in payload),
        "triangles": sum(len(p["triangles"]) for p in payload),
    }
(HERE / "mesh-provenance.json").write_text(json.dumps(manifest, indent=2) + "\n")
print(json.dumps(manifest, indent=2))

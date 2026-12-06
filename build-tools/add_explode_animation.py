"""Append a reversible illustrative explode animation to CAD-derived GLBs.

No mesh vertices, normals, materials, or assembled transforms are changed.
The animation only translates named components away from the unchanged shell.
The static source exports are retained beside this script for reproducibility.
"""
from pathlib import Path
import json
import struct

HERE = Path(__file__).resolve().parent
ASSETS = HERE.parent / "assets"
DURATION = 2.0

def offset(name):
    # glTF coordinates: X = CAD X, Y = CAD Z, Z = -CAD Y.
    if name == "reservoir-shell":
        return (0, 0, 0)
    if name.startswith("top-"):
        if "-face-" in name:
            dy = 0.36 if name.endswith("-hex") else 0.335
        elif name.endswith("-centre"):
            dy = 0.34
        elif name.endswith("-face"):
            dy = 0.30
        elif name.endswith("-bonnet"):
            dy = 0.26
        elif name.endswith("-neck"):
            dy = 0.20
        elif name.endswith("-neck-ring") or name.endswith("-rim"):
            dy = 0.18
        elif name.endswith("-gasket") or name.endswith("-seal"):
            dy = 0.095
        elif name.endswith("-hex"):
            dy = 0.22
        elif name.endswith("-washer"):
            dy = 0.19
        else:
            dy = 0.14
        return (0, dy, 0)
    if name.startswith("end-positive-") or name.startswith("end-negative-"):
        sign = 1 if name.startswith("end-positive-") else -1
        return (sign * (0.14 if name.endswith("-plate") else 0.24), 0, 0)
    if name.startswith("end-plug-"):
        return (0.30 + (0.025 if name.endswith("-hex") else 0), 0, 0)
    if name.startswith("band-"):
        return (-0.065 if name.startswith("band-1-") else 0.065, 0, 0)
    if name.startswith("support-"):
        if name.endswith("-saddle"):
            dy = -0.09
        elif "-foot-" in name:
            dy = -0.17
        elif name.endswith("-hex"):
            dy = -0.095
        elif name.endswith("-washer"):
            dy = -0.105
        else:
            dy = -0.12
        return (0, dy, 0)
    return (0, 0, 0)

def read_glb(path):
    data = path.read_bytes()
    magic, version, length = struct.unpack_from("<III", data)
    assert magic == 0x46546C67 and version == 2 and length == len(data)
    chunks = []
    cursor = 12
    while cursor < len(data):
        size, kind = struct.unpack_from("<II", data, cursor)
        chunks.append((kind, data[cursor + 8:cursor + 8 + size]))
        cursor += 8 + size
    doc = json.loads(next(payload for kind, payload in chunks if kind == 0x4E4F534A))
    binary = bytearray(next(payload for kind, payload in chunks if kind == 0x004E4942))
    return doc, binary

results = {}
for variant in ("tall", "wide"):
    target = ASSETS / (variant + ".glb")
    backup = HERE / (variant + "-static.glb")
    current_doc, _ = read_glb(target)
    if not current_doc.get("animations"):
        backup.write_bytes(target.read_bytes())
    elif not backup.exists():
        raise ValueError("An animated file requires its original static GLB backup")
    doc, binary = read_glb(backup)
    assert not doc.get("animations"), "Expected the original static GLB"
    original_binary = bytes(binary)
    original_nodes = json.loads(json.dumps(doc["nodes"]))

    def add_accessor(values, dimension, kind):
        while len(binary) % 4:
            binary.append(0)
        start = len(binary)
        flat = [v for row in values for v in row]
        packed = struct.pack("<" + "f" * len(flat), *flat)
        binary.extend(packed)
        stored = struct.unpack("<" + "f" * len(flat), packed)
        stored_rows = [stored[i:i + dimension] for i in range(0, len(stored), dimension)]
        bv = len(doc.setdefault("bufferViews", []))
        doc["bufferViews"].append({"buffer": 0, "byteOffset": start, "byteLength": len(flat) * 4})
        acc = len(doc.setdefault("accessors", []))
        doc["accessors"].append({
            "bufferView": bv,
            "componentType": 5126,
            "count": len(values),
            "type": kind,
            "min": [min(row[i] for row in stored_rows) for i in range(dimension)],
            "max": [max(row[i] for row in stored_rows) for i in range(dimension)],
        })
        return acc

    time_accessor = add_accessor([(0,), (DURATION,)], 1, "SCALAR")
    animation = {"name": "Explode", "samplers": [], "channels": [],
                 "extras": {"purpose": "Illustrative exploded view, not a physical assembly sequence"}}
    for index, node in enumerate(doc["nodes"]):
        delta = offset(node.get("name", ""))
        if not any(delta):
            continue
        base = node.get("translation", [0, 0, 0])
        end = [a + b for a, b in zip(base, delta)]
        output = add_accessor([base, end], 3, "VEC3")
        sampler = len(animation["samplers"])
        animation["samplers"].append({"input": time_accessor, "output": output, "interpolation": "LINEAR"})
        animation["channels"].append({"sampler": sampler, "target": {"node": index, "path": "translation"}})
    doc["animations"] = [animation]
    doc["buffers"][0]["byteLength"] = len(binary)
    assert doc["nodes"] == original_nodes, "Default assembled transforms must remain unchanged"
    assert bytes(binary[:len(original_binary)]) == original_binary, "Mesh payload must remain unchanged"

    # Check every first keyframe against the static assembled translation.
    for channel in animation["channels"]:
        sampler = animation["samplers"][channel["sampler"]]
        accessor = doc["accessors"][sampler["output"]]
        view = doc["bufferViews"][accessor["bufferView"]]
        value = struct.unpack_from("<3f", binary, view["byteOffset"])
        base = doc["nodes"][channel["target"]["node"]].get("translation", [0, 0, 0])
        assert all(abs(a - b) < 1e-8 for a, b in zip(value, base))

    json_bytes = json.dumps(doc, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
    json_bytes += b" " * ((-len(json_bytes)) % 4)
    binary += b"\x00" * ((-len(binary)) % 4)
    length = 12 + 8 + len(json_bytes) + 8 + len(binary)
    target.write_bytes(struct.pack("<III", 0x46546C67, 2, length)
                       + struct.pack("<II", len(json_bytes), 0x4E4F534A) + json_bytes
                       + struct.pack("<II", len(binary), 0x004E4942) + binary)
    results[variant] = {"file": target.name, "bytes": target.stat().st_size,
                        "animation": "Explode", "duration_s": DURATION,
                        "animated_nodes": len(animation["channels"]),
                        "default_assembled_transform_unchanged": True,
                        "mesh_binary_unchanged": True}
(HERE / "animation-verification.json").write_text(json.dumps(results, indent=2) + "\n")
print(json.dumps(results, indent=2))

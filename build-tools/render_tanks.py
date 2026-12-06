"""Build named CAD-derived meshes, export GLB, and render a product studio.

Usage: blender -b --python render_tanks.py -- --variant tall --look dark
Meshes originate exclusively from extract_cad_meshes.py and the unchanged
generator. The floor, camera and studio lights are excluded from GLB exports.
"""
from pathlib import Path
import argparse
import json
import math
import sys
import bpy
from mathutils import Vector

HERE = Path(__file__).resolve().parent
ASSETS = HERE.parent / "assets"
parser = argparse.ArgumentParser()
parser.add_argument("--variant", choices=("tall", "wide"), default="tall")
parser.add_argument("--look", choices=("dark", "light"), default="dark")
parser.add_argument("--preview", action="store_true")
parser.add_argument("--export-only", action="store_true")
args = parser.parse_args(sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else [])
name = args.variant
light_look = args.look == "light"
label = name + ("-light" if light_look else "-studio")

bpy.ops.object.select_all(action="SELECT")
bpy.ops.object.delete(use_global=False)
for material in bpy.data.materials:
    bpy.data.materials.remove(material)

def material(name, color, metallic, roughness, coat=0):
    m = bpy.data.materials.new(name)
    m.diffuse_color = (*color, 1)
    m.use_nodes = True
    bsdf = m.node_tree.nodes.get("Principled BSDF")
    bsdf.inputs["Base Color"].default_value = (*color, 1)
    bsdf.inputs["Metallic"].default_value = metallic
    bsdf.inputs["Roughness"].default_value = roughness
    bsdf.inputs["Coat Weight"].default_value = coat
    bsdf.inputs["Coat Roughness"].default_value = 0.32
    return m

materials = {
    "coat": material("Powder coat · graphite blue", (0.02, 0.035, 0.046), 0.18, 0.34, 0.12),
    "panel": material("Inset panels · deep graphite", (0.016, 0.024, 0.032), 0.20, 0.38, 0.08),
    "steel": material("Satin aluminium", (0.58, 0.64, 0.68), 0.9, 0.29),
    "bolt": material("Machined steel fasteners", (0.73, 0.77, 0.8), 0.95, 0.24),
    "dark": material("Dark metal necks", (0.036, 0.046, 0.05), 0.48, 0.29),
    "rubber": material("Rubber seals and feet", (0.012, 0.015, 0.016), 0, 0.76),
}

def choose_material(n):
    if n == "reservoir-shell":
        return materials["coat"]
    if "gasket" in n or n.endswith("-seal") or "-foot-" in n or "-saddle" in n:
        return materials["rubber"]
    if n.endswith("-hex"):
        return materials["bolt"]
    if any(v in n for v in ("-inset", "-plate", "-face", "-edge", "neck-ring")):
        return materials["panel"]
    if any(v in n for v in ("-neck", "-socket", "-body")):
        return materials["dark"]
    return materials["steel"]

root = bpy.data.objects.new("tank_" + name, None)
bpy.context.collection.objects.link(root)
root["source"] = "Unchanged Python/CadQuery build(config); tessellated B-Rep solids"
root["millimetres_per_metre"] = 1000
root["cad_vertical_offset_m"] = 0.022
root["variant"] = name
payload = json.loads((HERE / (name + "-mesh.json")).read_text())
objects = []
for item in payload:
    mesh = bpy.data.meshes.new(item["name"])
    mesh.from_pydata(item["vertices"], [], item["triangles"])
    mesh.update()
    obj = bpy.data.objects.new(item["name"], mesh)
    bpy.context.collection.objects.link(obj)
    obj.parent = root
    obj.location.z = 0.022
    obj["cad_part_name"] = item["name"]
    obj.data.materials.append(choose_material(item["name"]))
    # CAD tessellation duplicates vertices at face boundaries. Smoothing within
    # each triangulated face keeps cylinders smooth and planar face edges sharp.
    for polygon in mesh.polygons:
        polygon.use_smooth = True
    objects.append(obj)

# Export the exact tessellation without the studio. No decimation or geometric
# modifiers are applied. glTF converts Blender Z-up to the standard Y-up.
bpy.ops.object.select_all(action="DESELECT")
root.select_set(True)
for obj in objects:
    obj.select_set(True)
bpy.context.view_layer.objects.active = root
if not light_look:
    bpy.ops.export_scene.gltf(
        filepath=str(ASSETS / (name + ".glb")),
        export_format="GLB",
        use_selection=True,
        export_yup=True,
        export_apply=False,
        export_extras=True,
        export_cameras=False,
        export_lights=False,
        export_texcoords=False,
        export_normals=True,
        export_materials="EXPORT",
    )
if args.export_only:
    print("GLB_EXPORT_COMPLETE", ASSETS / (name + ".glb"))
    raise SystemExit(0)

scene = bpy.context.scene
scene.render.engine = "CYCLES"
scene.cycles.samples = 32 if args.preview else 192
# The installed Blender build has no OpenImageDenoise support.
scene.cycles.use_denoising = False
scene.cycles.adaptive_threshold = 0.035 if args.preview else 0.018
scene.cycles.max_bounces = 6
scene.cycles.diffuse_bounces = 3
scene.cycles.glossy_bounces = 4
scene.render.resolution_x = 960 if args.preview else 1600
scene.render.resolution_y = 600 if args.preview else 1000
scene.render.resolution_percentage = 100
scene.render.image_settings.file_format = "PNG"
scene.render.image_settings.color_mode = "RGB"
scene.render.film_transparent = False
scene.view_settings.view_transform = "AgX"
scene.view_settings.look = "AgX - Medium High Contrast"
scene.view_settings.exposure = -0.15 if light_look else -0.05

world = bpy.data.worlds.new("Studio world")
scene.world = world
world.use_nodes = True
background = world.node_tree.nodes.get("Background")
background.inputs["Color"].default_value = ((0.75, 0.8, 0.84, 1) if light_look else (0.065, 0.08, 0.1, 1))
background.inputs["Strength"].default_value = 0.42 if light_look else 0.24

floor_mat = material("Studio floor", ((0.72, 0.75, 0.76) if light_look else (0.006, 0.009, 0.013)), 0.05, 0.65)
bpy.ops.mesh.primitive_plane_add(size=200, location=(0, 0, -0.0004))
floor = bpy.context.object
floor.name = "STUDIO · floor"
floor.data.materials.append(floor_mat)

def aim(obj, point):
    obj.rotation_euler = (Vector(point) - obj.location).to_track_quat("-Z", "Y").to_euler()

def area(n, location, energy, size, target, color=(1, 1, 1), size_y=None):
    light = bpy.data.lights.new(n, "AREA")
    light.energy = energy
    light.color = color
    light.shape = "RECTANGLE"
    light.size = size
    light.size_y = size_y if size_y is not None else size
    obj = bpy.data.objects.new(n, light)
    bpy.context.collection.objects.link(obj)
    obj.location = location
    aim(obj, target)
    return obj

z = 0.29 if name == "tall" else 0.18
area("STUDIO · large key", (-0.65, -0.7, 1.7), 100 if light_look else 55, 1.15, (0, 0, z), (1, 0.955, 0.9), 1.5)
area("STUDIO · cool rim", (0.55, 0.8, 1.45), 115, 1.05, (0, 0, z), (0.86, 0.93, 1), 0.45)
area("STUDIO · side reflection", (1.3, -0.05, 0.7), 30, 0.35, (0, 0, z), (1, 1, 1), 1.15)
area("STUDIO · front fill", (-1.0, -1.35, 0.55), 12 if not light_look else 45, 0.85, (0, 0, z), (0.83, 0.9, 1), 0.8)

cam_data = bpy.data.cameras.new("Studio camera")
camera = bpy.data.objects.new("Studio camera", cam_data)
bpy.context.collection.objects.link(camera)
camera.location = ((1.12, -1.6, 1.24) if name == "tall" else (1.22, -1.65, 1.2))
aim(camera, (0, 0, z))
cam_data.type = "ORTHO"
cam_data.ortho_scale = 1.34 if name == "tall" else 1.42
cam_data.shift_x = -0.105
cam_data.shift_y = -0.04
cam_data.lens = 60
scene.camera = camera

suffix = "-preview" if args.preview else ""
scene.render.filepath = str(HERE / (label + suffix + ".png"))
bpy.ops.wm.save_as_mainfile(filepath=str(HERE / (label + ".blend")))
bpy.ops.render.render(write_still=True)
print("RENDER_COMPLETE", scene.render.filepath)

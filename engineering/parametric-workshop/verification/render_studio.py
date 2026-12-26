"""Render exact assembly GLB exports in Blender 4.3.2, not replacement geometry."""
import bpy
import json
from pathlib import Path
import math
import os
from mathutils import Vector

ROOT=Path(__file__).resolve().parents[1]
def bbox(objects):
    points=[o.matrix_world@Vector(c) for o in objects for c in o.bound_box]
    return (Vector(tuple(min(v[i] for v in points) for i in range(3))),
            Vector(tuple(max(v[i] for v in points) for i in range(3))))

def aim(obj,target):
    obj.rotation_euler=(Vector(target)-obj.location).to_track_quat("-Z","Y").to_euler()
def area(name,xyz,target,power,size,size_y=None,temperature=None):
    data=bpy.data.lights.new(name,"AREA")
    ob=bpy.data.objects.new(name,data);bpy.context.collection.objects.link(ob)
    ob.location=xyz;aim(ob,target);data.energy=power
    if size_y is not None:
        data.shape="RECTANGLE";data.size=size;data.size_y=size_y
    else: data.shape="DISK";data.size=size
    if temperature: data.color=temperature

def matte(name,color,roughness=.47,texture=False):
    m=bpy.data.materials.new(name);m.use_nodes=True
    p=m.node_tree.nodes.get("Principled BSDF")
    p.inputs["Base Color"].default_value=(*color,1)
    p.inputs["Roughness"].default_value=roughness
    if texture:
        # Very fine physical scale surface variation, no fake manufactured geometry.
        n=m.node_tree.nodes.new("ShaderNodeTexNoise")
        n.inputs["Scale"].default_value=1250;n.inputs["Detail"].default_value=2
        tc=m.node_tree.nodes.new("ShaderNodeTexCoord")
        m.node_tree.links.new(tc.outputs["Geometry"] if "Geometry" in tc.outputs else tc.outputs["Generated"],n.inputs["Vector"])
        bump=m.node_tree.nodes.new("ShaderNodeBump")
        bump.inputs["Strength"].default_value=.10;bump.inputs["Distance"].default_value=.000045
        m.node_tree.links.new(n.outputs["Fac"],bump.inputs["Height"])
        m.node_tree.links.new(bump.outputs["Normal"],p.inputs["Normal"])
    return m

def main(case,explode=False,detail=False):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    src=ROOT/"examples"/case
    r=json.loads((src/"verification.json").read_text())
    bpy.ops.import_scene.gltf(filepath=str(src/"assembly.glb"))
    objects=[o for o in bpy.context.scene.objects if o.type=="MESH"]
    bpy.context.view_layer.update()
    before_lo,before_hi=bbox(objects)
    parts={p["name"]:p for p in r["part_manifest"]}
    # Imported node hierarchy may have separate primitive children; identify owner
    # by its named ancestor. Use actual world-space translations, preserving scale.
    def part_of(o):
        while o:
            if o.name in parts:return parts[o.name]
            o=o.parent
        raise RuntimeError("unmapped imported mesh")
    center=(before_lo+before_hi)/2
    for o in objects:
        part=part_of(o)
        name=part["name"]
        # OCCT glTF materials are interpreted linearly by engine. Set explicit
        # physically-inspired scene palette, preserving one color per part.
        rgb=tuple((c/12.92 if c<=.04045 else ((c+.055)/1.055)**2.4) for c in part["color_srgb"])
        m=matte("PETG / "+name,rgb,.38 if part["type"]=="divider" else .45,False)
        o.data.materials.clear();o.data.materials.append(m)
        if explode and part["type"]!="base":
            # Diagram only. Separation is not a continuous assembly path.
            if detail:
                if part["owner"]!="long_tools":
                    o.hide_render=True
                    continue
                lift=.042+(.030 if part["type"]=="divider" else 0)
                tm=o.matrix_world.copy()
                tm.translation+=Vector((0,0,lift));o.matrix_world=tm
            else:
                pcenter=Vector(tuple((part["bbox_mm"][i]+part["bbox_mm"][i+3])*.0005 for i in range(3)))
                x=(pcenter.x-center.x)*.18
                y=(pcenter.y-center.y)*.18
                z=.036+(.028 if part["type"]=="divider" else 0)
                tm=o.matrix_world.copy();tm.translation+=Vector((x,y,z));o.matrix_world=tm
    bpy.context.view_layer.update()
    active=[o for o in objects if not o.hide_render]
    lo,hi=bbox(active)
    target=(lo+hi)/2
    span=max(hi.x-lo.x,hi.y-lo.y)
    # Large neutral seamless table and controlled lighting; soft shadows settle all
    # assembled objects and reveal the seats in the exploded view.
    bpy.ops.mesh.primitive_plane_add(size=200,location=(target.x,target.y,-.00015))
    plane=bpy.context.object
    plane.name="Studio table";plane.data.materials.append(matte("Warm ceramic studio",(.53,.49,.43),.79))
    cam=bpy.data.cameras.new("Product orthographic")
    ob=bpy.data.objects.new("Camera",cam);bpy.context.collection.objects.link(ob)
    ob.location=target+Vector((.35,-.48,.46))
    aim(ob,target);cam.type="ORTHO";cam.ortho_scale=span*(1.64 if explode else 1.53)
    if detail: 
        # The complete base and lifted two-cell module stay in frame.
        cam.ortho_scale=span*1.70
    scene=bpy.context.scene
    scene.camera=ob
    scene.world=bpy.data.worlds.new("Soft studio")
    scene.world.use_nodes=True
    scene.world.node_tree.nodes["Background"].inputs[0].default_value=(.24,.24,.24,1)
    scene.world.node_tree.nodes["Background"].inputs[1].default_value=.26
    area("Large key",target+Vector((-.20,-.26,.36)),target,28,.28,.20,(1,.91,.80))
    area("Soft right fill",target+Vector((.32,-.05,.26)),target,12,.23,.20,(.86,.94,1))
    area("Top edge",target+Vector((0,.24,.34)),target,22,.20,.16,(1,.97,.90))
    scene.render.engine="CYCLES"
    scene.cycles.device="CPU"
    scene.cycles.samples=int(os.getenv("GRIDFORM_SAMPLES","72"))
    scene.cycles.use_denoising=False
    scene.cycles.max_bounces=4
    scene.render.threads_mode="FIXED";scene.render.threads=2
    scene.render.resolution_x=1200;scene.render.resolution_y=900;scene.render.resolution_percentage=int(os.getenv("GRIDFORM_RESOLUTION_PERCENT","100"))
    scene.view_settings.view_transform="AgX"
    scene.view_settings.look="AgX - Medium High Contrast"
    scene.view_settings.exposure=-1.25
    scene.render.image_settings.file_format="WEBP"
    scene.render.image_settings.quality=91
    suffix="_seat" if detail else ("_exploded" if explode else "")
    output=Path(os.getenv("GRIDFORM_RENDER_OUT",str(ROOT/"assets")));output.mkdir(parents=True,exist_ok=True)
    scene.render.filepath=str(output/(case+suffix+".webp"))
    print("GRIDFORM IMPORT",case,"mesh objects",len(objects),"source bbox metres",list(before_lo),list(before_hi),"render bbox",list(lo),list(hi),flush=True)
    bpy.ops.render.render(write_still=True)

if os.getenv("GRIDFORM_TEST_FRAME")=="1":
    main("bench44")
elif os.getenv("GRIDFORM_DETAIL_FRAME")=="1":
    main("bench44",True,True)
else:
    for case in ("bench44","drawer38","service50"):
        main(case)
    main("bench44",True)
    main("bench44",True,True)

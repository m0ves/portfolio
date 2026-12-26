"""Blender 4.x offline product images sourced from exported metric GLBs."""
import bpy, math, sys, json
from pathlib import Path
from mathutils import Vector
args=sys.argv[sys.argv.index("--")+1:]
root=Path(args[0]); name=args[1]; shot=args[2]
bpy.ops.object.select_all(action="SELECT"); bpy.ops.object.delete(use_global=False)
bpy.ops.import_scene.gltf(filepath=str(root/"examples"/name/"assembly.glb"))
meta=json.loads((root/"examples"/name/"manifest.json").read_text())
g=meta["configuration"]; W=g["base_width_mm"]/1000; D=g["base_depth_mm"]/1000;t=g["base_thickness_mm"]/1000
mats={}
def material(name,color,metallic,roughness,noise=0):
 m=bpy.data.materials.new(name);m.use_nodes=True
 n=m.node_tree.nodes; p=n.get("Principled BSDF")
 p.inputs["Base Color"].default_value=(*color,1);p.inputs["Metallic"].default_value=metallic;p.inputs["Roughness"].default_value=roughness
 if noise:
  tc=n.new("ShaderNodeTexNoise");tc.inputs["Scale"].default_value=260;tc.inputs["Detail"].default_value=2
  bump=n.new("ShaderNodeBump");bump.inputs["Strength"].default_value=noise;bump.inputs["Distance"].default_value=.00012
  m.node_tree.links.new(tc.outputs["Fac"],bump.inputs["Height"]);m.node_tree.links.new(bump.outputs["Normal"],p.inputs["Normal"])
 return m
palette={"base":((.055,.10,.118),.68,.37,.11),"stop":((.095,.15,.17),.66,.35,.08),"clamp":((.083,.13,.14),.66,.34,.08),
"knob":((.81,.26,.043),.25,.33,.06),"shaft":((.56,.60,.63),.92,.26,.02),"bolt":((.50,.54,.56),.88,.27,.03),
"washer":((.44,.47,.49),.86,.31,.03),"nut":((.52,.55,.57),.88,.30,.03),"footbolt":((.53,.56,.58),.88,.28,.03),
"pad":((.035,.04,.043),0,.76,.05),"foot":((.027,.031,.034),0,.75,.05)}
for kind,vals in palette.items():mats[kind]=material(kind,*vals)
for p in meta["parts"]:
 obj=bpy.data.objects.get(p["name"])
 if not obj or obj.type!="MESH":raise RuntimeError("GLB import missing "+p["name"])
 obj.data.materials.clear();obj.data.materials.append(mats[p["kind"]])
 # Imported metric model is already converted to Z-up in Blender.
 if shot=="explode" and p["kind"]!="base":
  b=p["bbox_mm"]; cx=(b[0]+b[3])*.0005; cy=(b[1]+b[4])*.0005
  dz={"stop":.043,"clamp":.043,"shaft":.066,"knob":.074,"pad":.062,"bolt":.09,"washer":-.031,"nut":-.047,"foot":-.038,"footbolt":.021}[p["kind"]]
  obj.location+=Vector((cx*.25,cy*.25,dz))
# neutral studio plane with subtle satin surface
floor_z=-.016 if shot!="explode" else -.070
bpy.ops.mesh.primitive_plane_add(size=200, location=(0,0,floor_z-.0001)); floor=bpy.context.object
floor.data.materials.append(material("Warm studio stone",(.45,.44,.40),0,.63))
if shot=="work":
 bpy.ops.mesh.primitive_cube_add(size=1,location=(0,0,t+g["work_height_mm"]/2000)); ref=bpy.context.object
 ref.dimensions=(g["work_width_mm"]/1000,g["work_depth_mm"]/1000,g["work_height_mm"]/1000)
 bpy.ops.object.transform_apply(location=False,rotation=False,scale=True)
 mod=ref.modifiers.new("edge softening","BEVEL");mod.width=.0013;mod.segments=4
 mod=ref.modifiers.new("normal","WEIGHTED_NORMAL")
 m=material("Reference blank - pale ash",(.56,.39,.22),0,.43)
 # Fine wood grain driven by local object coordinates (illustrative blank only).
 n=m.node_tree.nodes; l=m.node_tree.links
 tex=n.new("ShaderNodeTexCoord");mapping=n.new("ShaderNodeVectorMath");mapping.operation="MULTIPLY";mapping.inputs[1].default_value=(12,240,240)
 l.new(tex.outputs["Generated"],mapping.inputs[0]);no=n.new("ShaderNodeTexNoise");no.inputs["Scale"].default_value=3.0;no.inputs["Roughness"].default_value=.6;l.new(mapping.outputs[0],no.inputs["Vector"])
 ramp=n.new("ShaderNodeValToRGB");ramp.color_ramp.elements[0].position=.15;ramp.color_ramp.elements[0].color=(.13,.062,.025,1);ramp.color_ramp.elements[1].position=.86;ramp.color_ramp.elements[1].color=(.36,.20,.087,1)
 l.new(no.outputs["Fac"],ramp.inputs["Fac"]);l.new(ramp.outputs["Color"],n.get("Principled BSDF").inputs["Base Color"]);ref.data.materials.append(m)
def point(obj,target):obj.rotation_euler=(Vector(target)-obj.location).to_track_quat("-Z","Y").to_euler()
def lamp(name,loc,watts,size,color,target=(0,0,0)):
 d=bpy.data.lights.new(name,"AREA");o=bpy.data.objects.new(name,d);bpy.context.collection.objects.link(o);o.location=loc;d.energy=watts;d.shape="DISK";d.size=size;d.color=color;point(o,target)
lamp("Key",(-.4,-.48,.58),45,.5,(1,.91,.80))
lamp("Fill",(.55,-.03,.31),24,.45,(.77,.86,1))
lamp("Rim",(.18,.48,.56),60,.34,(1,.95,.83))
lamp("Softbox",(-.45,.42,.31),20,.30,(.85,.94,1))
scene=bpy.context.scene
scene.world.color=(.11,.11,.11)
scene.render.engine="CYCLES";scene.cycles.samples=80;scene.cycles.use_denoising=False
scene.render.threads_mode="FIXED";scene.render.threads=2
scene.render.resolution_x=1000;scene.render.resolution_y=760;scene.render.resolution_percentage=100
camdata=bpy.data.cameras.new("Product camera");cam=bpy.data.objects.new("Product camera",camdata);bpy.context.collection.objects.link(cam);scene.camera=cam
camdata.type="ORTHO";camdata.ortho_scale=max(W,D)*1.46 if shot!="explode" else max(W,D)*1.65
target=(0,0,.020 if shot!="explode" else .040)
cam.location=(W*1.35,-W*1.65,W*1.40 if shot!="explode" else W*1.56)
point(cam,target)
scene.render.image_settings.file_format="PNG";scene.render.filepath=str(root/"assets"/f"{name}-{shot}.png")
scene.render.film_transparent=False
scene.view_settings.view_transform="AgX"
scene.view_settings.exposure=-1.55
try:scene.view_settings.look="AgX - Medium High Contrast"
except Exception:pass
bpy.ops.render.render(write_still=True)

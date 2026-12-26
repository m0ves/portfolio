"""Blender Cycles studio photographs of the actual web CAD mesh.
No fabricated shelf geometry; only floor, lighting and cameras added.
CLI: blender -b -t 2 -P verification/render_studio.py -- atelier hero
"""
import bpy,json,sys,math,os
from pathlib import Path
from mathutils import Vector
ROOT=Path(__file__).resolve().parents[1]
def lin(x):return x/12.92 if x<=.04045 else ((x+.055)/1.055)**2.4
def color(v):return tuple(lin(x) for x in v)
def mat(name,rgb,kind):
 m=bpy.data.materials.new(name);m.use_nodes=True;nt=m.node_tree;p=nt.nodes.get("Principled BSDF")
 p.inputs["Base Color"].default_value=(*rgb,1)
 p.inputs["Roughness"].default_value=.36 if kind=="steel" else .25 if kind=="fastener" else .51 if kind=="deck" else .76
 p.inputs["Metallic"].default_value=.77 if kind=="fastener" else .15 if kind=="steel" else 0
 if kind=="deck":
  p.inputs["Coat Weight"].default_value=.14;p.inputs["Coat Roughness"].default_value=.47
  geo=nt.nodes.new("ShaderNodeNewGeometry")
  stretch=nt.nodes.new("ShaderNodeVectorMath");stretch.operation="MULTIPLY";stretch.inputs[1].default_value=(12,310,180)
  noise=nt.nodes.new("ShaderNodeTexNoise");noise.inputs["Scale"].default_value=1;noise.inputs["Detail"].default_value=3.0;noise.inputs["Roughness"].default_value=.6
  nt.links.new(geo.outputs["Position"],stretch.inputs[0]);nt.links.new(stretch.outputs[0],noise.inputs["Vector"])
  ramp=nt.nodes.new("ShaderNodeValToRGB")
  ramp.color_ramp.elements[0].position=.16; ramp.color_ramp.elements[0].color=(*[x*.63 for x in rgb],1)
  mid=ramp.color_ramp.elements.new(.50);mid.color=(*rgb,1)
  ramp.color_ramp.elements[-1].position=.84;ramp.color_ramp.elements[-1].color=(*[min(1,x*1.39) for x in rgb],1)
  nt.links.new(noise.outputs["Fac"],ramp.inputs["Fac"]);nt.links.new(ramp.outputs["Color"],p.inputs["Base Color"])
  bump=nt.nodes.new("ShaderNodeBump");bump.inputs["Strength"].default_value=.14;bump.inputs["Distance"].default_value=.00011
  nt.links.new(noise.outputs["Fac"],bump.inputs["Height"]);nt.links.new(bump.outputs["Normal"],p.inputs["Normal"])
 elif kind in ("steel","fastener","pad","cap"):
  geo=nt.nodes.new("ShaderNodeNewGeometry");noise=nt.nodes.new("ShaderNodeTexNoise");noise.inputs["Scale"].default_value=1700;noise.inputs["Detail"].default_value=1.5
  nt.links.new(geo.outputs["Position"],noise.inputs["Vector"])
  bump=nt.nodes.new("ShaderNodeBump");bump.inputs["Strength"].default_value=.13 if kind=="steel" else .06;bump.inputs["Distance"].default_value=.00008
  nt.links.new(noise.outputs["Fac"],bump.inputs["Height"]);nt.links.new(bump.outputs["Normal"],p.inputs["Normal"])
 return m
def aim(o,t):o.rotation_euler=(Vector(t)-o.location).to_track_quat("-Z","Y").to_euler()
def area(n,pos,target,power,size,size_y,c):
 d=bpy.data.lights.new(n,"AREA");o=bpy.data.objects.new(n,d);bpy.context.collection.objects.link(o);o.location=pos;aim(o,target);d.energy=power;d.shape="RECTANGLE";d.size=size;d.size_y=size_y;d.color=c
def bounds(objs):
 pts=[o.matrix_world@Vector(v) for o in objs for v in o.bound_box]
 return Vector(tuple(min(x[i] for x in pts) for i in range(3))),Vector(tuple(max(x[i] for x in pts) for i in range(3)))

def main(case,mode):
 bpy.ops.wm.read_factory_settings(use_empty=True)
 folder=ROOT/"examples"/case
 report=json.loads((folder/"verification.json").read_text())
 manifest={x["name"]:x for x in report["part_manifest"]}
 bpy.ops.import_scene.gltf(filepath=str(folder/"assembly.glb"))
 objs=[o for o in bpy.context.scene.objects if o.type=="MESH"]
 assert len(objs)==len(manifest),(len(objs),len(manifest))
 bpy.context.view_layer.update()
 lo0,hi0=bounds(objs)
 materials={}
 for o in objs:
  p=manifest[o.name];kind=p["kind"] if p["kind"] in ("deck","fastener","pad","cap") else "steel"
  key=(kind,tuple(p["color_srgb"]))
  if key not in materials:materials[key]=mat(kind,color(p["color_srgb"]),kind)
  o.data.materials.clear();o.data.materials.append(materials[key])
  if mode=="exploded":
   o.location+=Vector(p["explode_mm"])*.001
 bpy.context.view_layer.update()
 lo,hi=bounds(objs);c=(lo+hi)/2
 bpy.ops.mesh.primitive_plane_add(size=200,location=(0,0,(lo.z-.005 if mode=="exploded" else -.0002)))
 floor=bpy.context.object
 floor.data.materials.append(mat("Warm limestone cyclorama",(.33,.31,.277),"studio"))
 scene=bpy.context.scene
 scene.world=bpy.data.worlds.new("Neutral studio");scene.world.use_nodes=True
 bg=scene.world.node_tree.nodes["Background"];bg.inputs[0].default_value=(.43,.46,.49,1);bg.inputs[1].default_value=.38
 # One key, fill and strip rim with actual shadows.
 area("Tall softbox",(-2.2,-2.8,3.8),(0,0,c.z),240,2.4,3.5,(1,.91,.80))
 area("North fill",(2.3,-1.0,2.5),(0,0,c.z),100,1.8,2.7,(.83,.91,1))
 area("Rear strip",(0.7,1.8,3.7),(0,0,c.z),170,1.4,2.5,(1,.95,.85))
 cam_d=bpy.data.cameras.new("Product camera");cam=bpy.data.objects.new("Camera",cam_d);bpy.context.collection.objects.link(cam);scene.camera=cam
 scene.render.resolution_x=1120;scene.render.resolution_y=840;cam_d.type="ORTHO"
 if mode=="detail":
  cp=next(x for x in report["part_manifest"] if x["name"]=="rail_1_l")["bbox_mm"]
  # Front-left upright/side-rail junction and recessed panel bolt.
  c=Vector(((cp[0]+cp[3])*.0005,cp[1]*.001+.06,(cp[2]+cp[5])*.0005+.024))
  cam.location=c+Vector((-.38,-.58,.27));cam_d.ortho_scale=.34
  area("Detail card",(-.65,-.55,c.z+.38),c,22,.55,.42,(1,.94,.87))
  scene.render.resolution_x=1000;scene.render.resolution_y=750
 else:
  cam.location=c+Vector((2.3,-3.6,1.18 if mode=="hero" else 1.55))
  cam_d.ortho_scale=max((hi.z-lo.z)*1.62,(hi.x-lo.x)*1.39)
  if mode=="exploded":cam_d.ortho_scale*=1.06
 aim(cam,c)
 scene.render.engine="CYCLES";scene.cycles.device="CPU";scene.cycles.samples=int(os.getenv("TESSERA_SAMPLES","80"))
 scene.cycles.use_denoising=False;scene.cycles.max_bounces=5;scene.render.threads_mode="FIXED";scene.render.threads=2
 scene.render.resolution_percentage=int(os.getenv("TESSERA_RES","100"));scene.view_settings.view_transform="AgX";scene.view_settings.look="AgX - Medium High Contrast";scene.view_settings.exposure=-.25
 scene.render.image_settings.file_format="WEBP";scene.render.image_settings.quality=91
 out=Path(os.getenv("TESSERA_RENDER_OUT",str(ROOT/"assets")));out.mkdir(parents=True,exist_ok=True)
 scene.render.filepath=str(out/(case+("" if mode=="hero" else "_"+mode)+".webp"))
 print("TESSERA",case,mode,len(objs),"CAD source bbox metres",list(lo0),list(hi0),"active bbox",list(lo),list(hi),flush=True)
 bpy.ops.render.render(write_still=True)
 args=sys.argv
if __name__=="__main__":
 i=sys.argv.index("--");case=sys.argv[i+1];mode=sys.argv[i+2];main(case,mode)

"""Generate studio inspection images from the actual exported GLB meshes.
Run: blender -b -t 2 -P verification/render_preview.py -- .
No stock photos or generated proxy geometry.
"""
import bpy,sys,math,json
from mathutils import Vector
from pathlib import Path
root=Path(sys.argv[sys.argv.index("--")+1]).resolve()
quick="--quick" in sys.argv
select= next((a.split("=",1)[1] for a in sys.argv if a.startswith("--select=")),None)
OUTPUT=root/"assets"
OUTPUT.mkdir(exist_ok=True)
def point(obj,target):
    obj.rotation_euler=(Vector(target)-obj.location).to_track_quat("-Z","Y").to_euler()
def mat(name,color,roughness,metal=0):
    m=bpy.data.materials.new(name);m.use_nodes=True
    p=m.node_tree.nodes.get("Principled BSDF")
    p.inputs["Base Color"].default_value=(*color,1)
    p.inputs["Roughness"].default_value=roughness
    p.inputs["Metallic"].default_value=metal
    return m
def area(name,loc,energy,size,target,color=(1,1,1)):
    d=bpy.data.lights.new(name,"AREA");d.energy=energy;d.shape="DISK";d.size=size;d.color=color
    obj=bpy.data.objects.new(name,d);bpy.context.collection.objects.link(obj)
    obj.location=loc;point(obj,target)
def render(kind,exploded=False,back=False):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    s=bpy.context.scene
    cfg=json.loads((root/"examples"/kind/"config.json").read_text())
    W,D,H=[cfg[k]/1000 for k in ("width","depth","height")]
    scale=max(W,D)
    bpy.ops.import_scene.gltf(filepath=str(root/"examples"/kind/"assembly.glb"))
    objects=[o for o in bpy.context.scene.objects if o.type=="MESH"]
    assert len(objects)==29
    # GLTF importer preserves node extras in mesh object custom properties.
    if exploded:
        for obj in objects:
            n=obj.name
            # Deliberately move actual independent assembly pieces, not resize them.
            if n=="lid": obj.location.z+=scale*.33
            elif n.startswith("lid_screw"): obj.location.z+=scale*.44
            elif n=="tray": obj.location.z+=scale*.17
            elif n.startswith("tray_screw"): obj.location.z+=scale*.22
            elif n.startswith("spacer"): obj.location.z+=scale*.08
            elif n=="front":obj.location.y-=scale*.27
            elif n.startswith("front_screw"):obj.location.y-=scale*.34
            elif n=="rear":obj.location.y+=scale*.18
            elif n.startswith("rear_screw"):obj.location.y+=scale*.25
            elif n.startswith("foot"):obj.location.z-=scale*.055
    # Plane rests just under the actual rubber pads, with orthographic studio lighting.
    floor_z=-.004 if not exploded else -.004-scale*.055
    bpy.ops.mesh.primitive_plane_add(size=scale*20,location=(0,0,floor_z))
    f=bpy.context.object;f.name="Studio ground"
    f.data.materials.append(mat("Porcelain studio",(.52,.56,.58),.56))
    s.world=bpy.data.worlds.new("Studio world")
    s.world.color=(.20,.20,.20)
    s.world.use_nodes=True
    s.world.node_tree.nodes["Background"].inputs[0].default_value=(.51,.59,.65,1)
    s.world.node_tree.nodes["Background"].inputs[1].default_value=.32
    target=(0,0,H*.52+(scale*.12 if exploded else 0))
    def L(x,y,z): return (x*scale,y*scale,z*scale+H*.5)
    area("Large key",L(-1.6,-1.7,2.4),scale*scale*240,scale*2.7,target,(1,.91,.78))
    area("Cool rim",L(1.0,1.3,1.8),scale*scale*350,scale*1.6,target,(.74,.84,1))
    area("Face fill",L(2.0,-2.0,.95),scale*scale*75,scale*1.8,target,(.9,.95,1))
    cam=bpy.data.cameras.new("Camera");camera=bpy.data.objects.new("Camera",cam)
    bpy.context.collection.objects.link(camera);s.camera=camera
    camera.location=L(2.15,2.55 if back else -2.55,2.1 if not exploded else 2.45)
    point(camera,target)
    cam.type="ORTHO";cam.ortho_scale=scale*(2.0 if exploded else 1.83 if kind=="service" else 1.53)
    s.render.engine="CYCLES";s.cycles.samples=18 if quick else 76
    s.cycles.use_denoising=False
    s.render.threads_mode="FIXED";s.render.threads=2
    s.render.resolution_x=1280;s.render.resolution_y=920;s.render.resolution_percentage=50 if quick else 100
    s.render.image_settings.file_format="PNG"
    s.view_settings.view_transform="AgX"
    s.view_settings.exposure=-.25
    s.render.filepath=str(OUTPUT/(kind+("_exploded" if exploded else "_rear" if back else "")+("_quick" if quick else "")+".png"))
    bpy.ops.render.render(write_still=True)
    print("RENDER_DONE",s.render.filepath,len(objects),flush=True)
for kind,explode,back in [("compact",False,False),("wide",False,False),("wide",True,False),("service",False,True)]:
    if select is None or select == kind+("_exploded" if explode else "_rear" if back else ""): render(kind,explode,back)

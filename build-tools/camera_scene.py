"""FORM 01 — original Blender product study for m0ves portfolio.

Run with Blender 4.3+: blender -b --python build-tools/camera_scene.py
Geometry only: blender -b --python build-tools/camera_scene.py -- --no-render

Outputs: assets/camera.glb, assets/camera-studio.webp,
assets/camera-provenance.json, and build-tools/camera-source.blend.
The full-resolution PNG is placed outside the repository in a sibling
<repository-name>-render-output directory. Set FORM_RENDER_OUTPUT to override.
The WebP is saved natively by Blender; no image-generation service is used.

No imported geometry, customer photographs, textures or commercial product model.
This is a visual design study, not a mechanically/electronically validated camera.
"""
import bpy, math, json, os, sys, struct, hashlib
import numpy as np
from mathutils import Vector
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'assets'
OUT.mkdir(exist_ok=True)
RENDER_OUT = Path(os.environ.get('FORM_RENDER_OUTPUT', str(ROOT.parent / (ROOT.name+'-render-output'))))
RENDER_OUT.mkdir(parents=True,exist_ok=True)
PNG_OUT = RENDER_OUT / 'camera-studio.png'
BLEND_OUT = ROOT / 'build-tools' / 'camera-source.blend'

def quantize_web_glb(path):
    """KHR_mesh_quantization: 16-bit positions/normals, no decoder required.

    Geometry is not decimated. Identical quantized position/normal pairs are
    welded; hard normals remain separate. Uniform decode scale preserves normal
    directions. The original editable Blender geometry is left untouched.
    """
    raw=path.read_bytes(); json_length=struct.unpack_from('<I',raw,12)[0]
    doc=json.loads(raw[20:20+json_length]); binary=raw[28+json_length:]
    old_accessors=doc['accessors']; old_views=doc['bufferViews']
    sizes={'SCALAR':1,'VEC2':2,'VEC3':3,'VEC4':4}
    dtypes={5120:'<i1',5121:'<u1',5122:'<i2',5123:'<u2',5125:'<u4',5126:'<f4'}
    def read(index):
        a=old_accessors[index];v=old_views[a['bufferView']];dt=np.dtype(dtypes[a['componentType']]);n=sizes[a['type']]
        return np.ndarray((a['count'],n),dtype=dt,buffer=binary,offset=v.get('byteOffset',0)+a.get('byteOffset',0),strides=(v.get('byteStride',dt.itemsize*n),dt.itemsize)).copy()
    all_positions=np.concatenate([read(p['attributes']['POSITION']) for m in doc['meshes'] for p in m['primitives']])
    lo=all_positions.min(axis=0).astype(np.float64);hi=all_positions.max(axis=0).astype(np.float64)
    center=(lo+hi)/2;scale=float(max(hi-lo)/2/32767)
    payload=bytearray();views=[];accessors=[];vertex_count=0;triangle_count=0
    def add(data,component,kind,normalized=False,bounds=False,target=34962):
        while len(payload)%4:payload.append(0)
        offset=len(payload);components=sizes[kind]
        if target==34962 and data.dtype.itemsize*components%4:
            stride=((data.dtype.itemsize*components+3)//4)*4
            padded=np.zeros((len(data),stride//data.dtype.itemsize),dtype=data.dtype);padded[:,:components]=data
            chunk=padded.tobytes()
        else:stride=None;chunk=data.tobytes()
        payload.extend(chunk);view={'buffer':0,'byteOffset':offset,'byteLength':len(chunk),'target':target}
        if stride:view['byteStride']=stride
        views.append(view);a={'bufferView':len(views)-1,'componentType':component,'count':len(data),'type':kind}
        if normalized:a['normalized']=True
        if bounds:a.update(min=data.min(axis=0).tolist(),max=data.max(axis=0).tolist())
        accessors.append(a);return len(accessors)-1
    for model in doc['meshes']:
        for primitive in model['primitives']:
            assert set(primitive['attributes'])<= {'POSITION','NORMAL'}, 'Unexpected textured attributes'
            positions=np.rint((read(primitive['attributes']['POSITION'])-center)/scale).clip(-32767,32767).astype('<i2')
            normals=np.rint(read(primitive['attributes']['NORMAL'])*32767).clip(-32767,32767).astype('<i2')
            packed,reverse=np.unique(np.concatenate((positions,normals),axis=1),axis=0,return_inverse=True)
            indices=reverse[read(primitive['indices']).reshape(-1)]
            index_type=5123 if len(packed)<65536 else 5125
            indices=indices.astype('<u2' if index_type==5123 else '<u4').reshape(-1,1)
            primitive['attributes']={'POSITION':add(packed[:,:3].copy(),5122,'VEC3',bounds=True),'NORMAL':add(packed[:,3:].copy(),5122,'VEC3',normalized=True)}
            primitive['indices']=add(indices,index_type,'SCALAR',target=34963)
            vertex_count+=len(packed);triangle_count+=len(indices)//3
    for node in doc['nodes']:
        if 'mesh' in node:
            assert not any(key in node for key in ['matrix','translation','rotation','scale']), 'Export nodes must be in world coordinates'
            node['translation']=center.tolist();node['scale']=[scale]*3
    # A coated opaque optical surface keeps the interactive view inexpensive.
    # Physical transmission stays in the editable scene and Cycles render.
    for material in doc.get('materials',[]):
        if material.get('name')=='Coated optical glass':
            material.setdefault('extensions',{}).pop('KHR_materials_transmission',None)
            material['pbrMetallicRoughness'].update(baseColorFactor=[.028,.055,.12,1],metallicFactor=.82,roughnessFactor=.115)
            material['extensions']['KHR_materials_clearcoat']={'clearcoatFactor':1,'clearcoatRoughnessFactor':.055}
    for key in ['extensionsUsed','extensionsRequired']:
        if 'KHR_materials_transmission' in doc.get(key,[]):doc[key].remove('KHR_materials_transmission')
    doc['bufferViews']=views;doc['accessors']=accessors;doc['buffers']=[{'byteLength':len(payload)}]
    for key in ['extensionsUsed','extensionsRequired']:
        doc.setdefault(key,[])
        if 'KHR_mesh_quantization' not in doc[key]:doc[key].append('KHR_mesh_quantization')
    encoded=json.dumps(doc,separators=(',',':'),ensure_ascii=False).encode();encoded+=b' '*((-len(encoded))%4);payload+=b'\0'*((-len(payload))%4)
    output=struct.pack('<4sII',b'glTF',2,28+len(encoded)+len(payload))+struct.pack('<I4s',len(encoded),b'JSON')+encoded+struct.pack('<I4s',len(payload),b'BIN\0')+payload
    path.write_bytes(output)
    return {'meshes':len(doc['meshes']),'materials':len(doc['materials']),'primitives':sum(len(m['primitives']) for m in doc['meshes']),'vertices':vertex_count,'triangles':triangle_count,'bytes':len(output),'position_max_error_mm_per_axis':scale*500,'quantization':'KHR_mesh_quantization: signed 16-bit positions, normalized signed 16-bit normals; standard GPU decoding, no external decoder','geometry_decimated':False,'optics':'Opaque coated optics in the web model; physical transmission in the Cycles render'}

def export_web_model(objects):
    """Evaluate modifiers/text on copies, then join by material for 12 drawcalls."""
    bpy.ops.object.select_all(action='DESELECT');depsgraph=bpy.context.evaluated_depsgraph_get();groups={};copies=[]
    for original in objects:
        evaluated=original.evaluated_get(depsgraph)
        data=bpy.data.meshes.new_from_object(evaluated,preserve_all_data_layers=True,depsgraph=depsgraph)
        copy=bpy.data.objects.new('Web / '+original.name,data);bpy.context.collection.objects.link(copy);copy.matrix_world=original.matrix_world.copy()
        groups.setdefault(data.materials[0].name,[]).append(copy)
    for material_name,group in groups.items():
        bpy.ops.object.select_all(action='DESELECT')
        for copy in group:copy.select_set(True)
        bpy.context.view_layer.objects.active=group[0]
        if len(group)>1:bpy.ops.object.join()
        copy=bpy.context.object;copy.name='FORM 01 / '+material_name
        bpy.ops.object.transform_apply(location=True,rotation=True,scale=True)
        for uv in list(copy.data.uv_layers):copy.data.uv_layers.remove(uv)
        copies.append(copy)
    bpy.ops.object.select_all(action='DESELECT')
    for copy in copies:copy.select_set(True)
    bpy.context.view_layer.objects.active=copies[0]
    path=OUT/'camera.glb'
    bpy.ops.export_scene.gltf(filepath=str(path),export_format='GLB',use_selection=True,export_yup=True,export_apply=True,export_materials='EXPORT',export_cameras=False,export_lights=False,export_animations=False,export_texcoords=False)
    for copy in copies:
        data=copy.data;bpy.data.objects.remove(copy,do_unlink=True);bpy.data.meshes.remove(data)
    return quantize_web_glb(path)

bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete(use_global=False)
for block in bpy.data.materials: bpy.data.materials.remove(block)

def mat(name, color, metallic=0, rough=.35, transmission=0, coat=0):
    m=bpy.data.materials.new(name); m.use_nodes=True
    b=m.node_tree.nodes.get('Principled BSDF')
    b.inputs['Base Color'].default_value=(*color,1)
    b.inputs['Metallic'].default_value=metallic
    b.inputs['Roughness'].default_value=rough
    b.inputs['Transmission Weight'].default_value=transmission
    b.inputs['Coat Weight'].default_value=coat
    return m

graphite=mat('Graphite ceramic / satin',(.043,.047,.055),.78,.28)
black=mat('Anodised black aluminium',(.009,.011,.016),.8,.24)
silver=mat('Bead blasted titanium',(.42,.46,.51),.94,.27)
bright=mat('Polished stainless edge',(.66,.7,.76),1,.17)
rubber=mat('Technical elastomer',(.008,.009,.012),0,.68)
white=mat('Laser etched markings',(.78,.82,.9),.3,.33)
blue=mat('Cerulean enamel',(.04,.18,.62),.65,.23,coat=.5)
glass=mat('Coated optical glass',(.2,.3,.43),.12,.025,1,.6)
glass.node_tree.nodes.get('Principled BSDF').inputs['IOR'].default_value=1.46
sensor=mat('Optical coating / inner reflections',(.025,.075,.22),.95,.13)
iris=mat('Blackened aperture blades',(.019,.023,.032),.8,.22)
screen=mat('Display glass',(.004,.01,.02),.3,.12,coat=1)
glow=mat('Display blue phosphor',(.14,.36,1),.2,.3)
pbs=glow.node_tree.nodes.get('Principled BSDF'); pbs.inputs['Emission Color'].default_value=(.06,.22,.85,1); pbs.inputs['Emission Strength'].default_value=.9

parts=[]
def finish(obj,name,material,bevel=0,smooth=False):
    obj.name=name; obj.data.materials.append(material); parts.append(obj)
    if bevel:
        mod=obj.modifiers.new('Machined edge radius','BEVEL'); mod.width=bevel; mod.segments=3; mod.harden_normals=True
        mod=obj.modifiers.new('Weighted corner normals','WEIGHTED_NORMAL'); mod.keep_sharp=True
    if smooth or bevel:
        for p in obj.data.polygons: p.use_smooth=True
    return obj
def box(name,loc,dim,material,bevel=.001):
    bpy.ops.mesh.primitive_cube_add(size=1,location=loc); o=bpy.context.object; o.dimensions=dim
    bpy.ops.object.transform_apply(location=False,rotation=False,scale=True)
    return finish(o,name,material,bevel)
def cyl(name,loc,r,depth,material,axis='Y',vertices=64,bevel=.0005):
    rot=(math.pi/2,0,0) if axis=='Y' else ((0,math.pi/2,0) if axis=='X' else (0,0,0))
    bpy.ops.mesh.primitive_cylinder_add(vertices=vertices,radius=r,depth=depth,location=loc,rotation=rot)
    return finish(bpy.context.object,name,material,bevel,True)
def ring(name,loc,major,minor,material,axis='Y',segments=96):
    rot=(math.pi/2,0,0) if axis=='Y' else ((0,math.pi/2,0) if axis=='X' else (0,0,0))
    bpy.ops.mesh.primitive_torus_add(major_radius=major,minor_radius=minor,major_segments=segments,minor_segments=8,location=loc,rotation=rot)
    return finish(bpy.context.object,name,material,0,True)
def text3(name,body,loc,size,material,rot=(math.pi/2,0,0),align='LEFT'):
    curve=bpy.data.curves.new(name,'FONT');curve.body=body;curve.size=size;curve.align_x=align;curve.extrude=.00001;curve.resolution_u=3
    o=bpy.data.objects.new(name,curve);bpy.context.collection.objects.link(o);o.location=loc;o.rotation_euler=rot;curve.materials.append(material);parts.append(o)
    return o
def screw(name,loc,axis='Y',r=.0026):
    o=cyl(name+' / head',loc,r,.0014,bright,axis,24,.00025)
    x,y,z=loc
    if axis=='Y':
        for ang in [0,math.pi/2]:
            slot=box(name+' / recess',(x,y-.00073,z),(r*1.35,.00016,r*.23),black,.00005);slot.rotation_euler[1]=ang
    elif axis=='Z':
        for ang in [0,math.pi/2]:
            slot=box(name+' / recess',(x,y,z+.00073),(r*1.35,r*.23,.00016),black,.00005);slot.rotation_euler[2]=ang
    else:
        slot=box(name+' / recess',(x+.00073,y,z),(.00016,r*1.35,r*.23),black,.00005)
    return o

# Main chassis: several offset shells reveal seam, gasket and bevel treatments.
box('Main chassis',(0,0,.115),(.186,.079,.13),graphite,.008)
box('Rear polymer gasket',(0,.041,.115),(.174,.002,.117),rubber,.006)
box('Rear shell',(0,.046,.115),(.178,.012,.121),black,.006)
box('Front cage',(-.008,-.042,.115),(.176,.01,.123),silver,.005)
box('Front ceramic insert',(-.008,-.048,.115),(.164,.004,.111),graphite,.004)
box('Lower mounting plate',(0,0,.044),(.166,.075,.009),black,.002)
box('Tripod dovetail',(0,.004,.036),(.107,.067,.009),silver,.002)
for x in [-.071,.066]:
    for z in [.068,.166]: screw('Front captive fastener',(x,-.051,z))
for x in [-.065,-.028,.028,.065]:
    screw('Top cage bolt',(x,.004,.183),axis='Z',r=.0021)
for x in [-.074,.074]:
    box('Top accessory rail',(x,0,.185),(.012,.065,.01),silver,.0015)
    for y in [-.02,-.01,0,.01,.02]: box('Rail notch',(x,y,.191),(.014,.003,.0015),black,.0002)

# Grip with separately modelled grooves and a blue shutter control.
box('Hand grip',(.091,.003,.112),(.035,.075,.121),rubber,.012)
for z in [.065+i*.004 for i in range(25)]:
    box('Grip micro rib',(.108,.001,z),(.0018,.055,.0013),graphite,.00055)
cyl('Shutter bezel',(.094,-.023,.179),.012,.004,silver,'Z',64)
cyl('Shutter enamel',(.094,-.023,.182),.009,.003,blue,'Z',64)
for y in [-.022,.025]: screw('Grip retention',(.11,y,.066),'X',.0021)

# Lens barrel. Multiple nested sections, metal seam rings and knurled controls.
cx,cz=-.025,.116
for i,(y,r,d,m) in enumerate([
    (-.052,.051,.008,bright),(-.061,.049,.012,black),(-.072,.053,.011,graphite),
    (-.087,.0535,.02,black),(-.102,.050,.009,silver),(-.115,.0515,.019,black),
    (-.131,.048,.011,graphite),(-.139,.049,.006,black)]):
    cyl('Optical barrel %02d'%i,(cx,y,cz),r,d,m)
for y,r in [(-.055,.052),(-.077,.054),(-.098,.054),(-.107,.052),(-.126,.052),(-.141,.049)]:
    ring('Precision ring',(cx,y,cz),r,.0006,bright)
for center,width,r,count in [(-.087,.017,.0541,120),(-.116,.016,.0521,112)]:
    for i in range(count):
        a=i*math.tau/count
        o=box('Focus ring machined flute',(cx+r*math.cos(a),center,cz+r*math.sin(a)),(.0012,width,.00115),graphite,.0003)
        o.rotation_euler[1]=-a

# Hollow front rim constructed from annular geometry so optics remain visible.
def annulus(name,y,outer,inner,material,depth=.001):
    n=128;verts=[]
    for yy in [y-depth/2,y+depth/2]:
        for rad in [outer,inner]:
            verts.extend([(cx+rad*math.cos(i*math.tau/n),yy,cz+rad*math.sin(i*math.tau/n)) for i in range(n)])
    faces=[]
    for i in range(n):
        j=(i+1)%n
        faces.extend([(i,j,n+j,n+i),(2*n+i,3*n+i,3*n+j,2*n+j),(i,2*n+i,2*n+j,j),(n+i,n+j,3*n+j,3*n+i)])
    mesh=bpy.data.meshes.new(name);mesh.from_pydata(verts,[],faces);mesh.update();o=bpy.data.objects.new(name,mesh);bpy.context.collection.objects.link(o);return finish(o,name,material)

# Remove front disks only from the last barrel sections, leaving real inner walls.
for o in list(parts):
    if o.name.startswith('Optical barrel'):
        index=int(o.name.split()[-1])
        if index>=5:
            loc=o.location.copy();rad=max(v.co.length for v in o.data.vertices);depth={5:.019,6:.011,7:.006}[index]
            material=o.data.materials[0]
            parts.remove(o);bpy.data.objects.remove(o,do_unlink=True)
            annulus('Hollow optical barrel %02d'%index,loc.y,.0515 if index==5 else .049,.039,material,depth)
annulus('Front engraved optical rim',-.144,.049,.040,black,.003)
ring('Blue lens seal',(cx,-.1458,cz),.0402,.00052,blue)
ring('Front polished lip',(cx,-.146,cz),.0488,.00065,bright)

# Coated glass front, internal lens elements and iris; shallow geometry keeps the surface plausible.
for y,r,scale_z,material in [(-.146,.0397,.09,glass),(-.137,.036,.08,glass),(-.129,.032,.06,sensor)]:
    bpy.ops.mesh.primitive_uv_sphere_add(segments=64,ring_count=24,radius=r,location=(cx,y,cz))
    o=bpy.context.object;o.scale=(1,scale_z,1);finish(o,'Aspherical coated element',material,0,True)
for i in range(9):
    a=i*math.tau/9
    verts=[]
    for rad,aa in [(.008,a+.18),(.028,a-.14),(.031,a+.62),(.011,a+.77)]:
        verts.append((cx+rad*math.cos(aa),-.1285,cz+rad*math.sin(aa)))
    mesh=bpy.data.meshes.new('Iris blade');mesh.from_pydata(verts,[],[(0,1,2,3)]);mesh.update()
    o=bpy.data.objects.new('Nine-blade iris',mesh);bpy.context.collection.objects.link(o);finish(o,o.name,iris)
for i in range(48):
    a=i*math.tau/48
    if i%4==0:
        tick=box('Lens scale engraving',(cx+.048*math.cos(a),-.146,cz+.048*math.sin(a)),(.0006,.0001,.0018),white,.00002);tick.rotation_euler[1]=math.pi/2-a
for label,angle in [('FORM',.93),('OPTICAL',2.24),('01',4.72)]:
    for j,ch in enumerate(label):
        a=angle-(j-(len(label)-1)/2)*.064
        o=text3('Lens rim typography',ch,(cx+.0443*math.cos(a),-.1468,cz+.0443*math.sin(a)),.0025,white,align='CENTER')
        o.rotation_euler=(math.pi/2,0,a-math.pi/2)

# Top handle with open spacing, mounts, screw threads and precision controls.
for x in [-.063,.054]:
    box('Handle stanchion',(x,.014,.206),(.012,.022,.045),silver,.003)
    screw('Handle mount',(x,.014,.231),'Z',.0024)
box('Handle bridge',(-.005,.014,.233),(.135,.024,.014),graphite,.006)
for x in [-.055+i*.005 for i in range(22)]:
    box('Handle grip ridge',(x,.013,.24),(.0012,.017,.0018),rubber,.0004)
cyl('Control dial',(.04,-.023,.184),.016,.009,black,'Z',64)
for i in range(60):
    a=i*math.tau/60
    cyl('Dial knurl',(.04+.016*math.cos(a),-.023+.016*math.sin(a),.184),.00065,.007,silver,'Z',8,0)
text3('Dial marker','I',(.039,-.026,.189),.005,white,rot=(0,0,0),align='CENTER')

# Side I/O panel. Individual port bezels, plugs, vent fins, latch and markings.
box('I/O side panel',(-.096,.008,.113),(.006,.061,.096),black,.003)
for z in [.084,.106,.133]:
    cyl('Connector outer',(-.101,-.008,z),.008,.005,silver,'X',48)
    cyl('Connector insert',(-.104,-.008,z),.0058,.001,rubber,'X',40)
    for i in range(5):
        a=i*math.tau/5
        cyl('Contact pin',(-.105,-.008+.003*math.cos(a),z+.003*math.sin(a)),.00055,.0017,bright,'X',12,0)
for y in [-.018+i*.005 for i in range(10)]:
    box('Rear heat-sink fin',(0,.055+y*.2,.154+y*.15),(.135,.0018,.03),graphite,.0003)
for z in [.079+i*.005 for i in range(13)]:
    box('Right ventilation slot',(.111,.025,z),(.001,.017,.0016),black,.0004)

# Rear display and sculpted controls, visible when the interactive object rotates.
box('Rear display housing',(-.018,.055,.12),(.119,.01,.071),silver,.004)
box('Display gasket',(-.018,.061,.12),(.111,.002,.063),rubber,.003)
box('Display glass',(-.018,.0625,.12),(.104,.001,.056),screen,.002)
text3('Screen upper label','FORM / 01',(-.063,.0633,.139),.006,white,rot=(math.pi/2,0,math.pi))
for x in [-.058+i*.005 for i in range(16)]:
    box('Screen waveform',(x,.0635,.111),(.002,.00015,.006+.018*(.5+.5*math.sin(x*180))),glow,.0001)
for z in [.091,.116,.142]:
    cyl('Rear programmable button',(.06,.06,z),.006,.004,graphite,'Y',40)
for z,label in [(.159,'MENU'),(.072,'PLAY')]:text3('Rear legend',label,(.054,.064,z),.003,white,rot=(math.pi/2,0,math.pi))
text3('Front brand','FORM',(.037,-.051,.15),.012,white)
text3('Front index','01',(.042,-.051,.132),.006,white)
text3('Front series','OPTICAL STUDY',(.033,-.051,.078),.0025,white)

# Asset export: model only, Y-up. Originals remain editable in the saved Blender file.
web_stats=export_web_model(parts)

# Photographic stage, physically based softbox reflections and fine contact shadow.
ground=mat('Studio charcoal',(.0025,.0035,.0055),.12,.52)
floor=box('Studio ground',(0,0,.027), (200,200,.005),ground,0)
scene=bpy.context.scene
scene.world.color=(.06,.06,.06)
scene.world.use_nodes=True
scene.world.node_tree.nodes['Background'].inputs['Color'].default_value=(.06,.075,.11,1)
scene.world.node_tree.nodes['Background'].inputs['Strength'].default_value=.14
def area(name,loc,power,color,size,target=(0,-.015,.12),size_y=None):
    bpy.ops.object.light_add(type='AREA',location=loc);o=bpy.context.object;o.name=name;o.data.energy=power;o.data.color=color;o.data.shape='RECTANGLE';o.data.size=size;o.data.size_y=size_y or size
    o.rotation_euler=(Vector(target)-o.location).to_track_quat('-Z','Y').to_euler()
area('Large key / left',(-.35,-.3,.53),19,(.88,.94,1),.35,size_y=.5)
area('Silver strip / right',(.33,.04,.32),13,(1,1,1),.1,size_y=.4)
area('Soft frontal fill',(.06,-.55,.19),4,(.8,.88,1),.28,size_y=.14)
area('Blue edge strip',(-.28,.2,.26),7,(.24,.42,1),.12,size_y=.3)
area('Top reflection card',(.01,.08,.56),9,(1,1,1),.25,size_y=.12)
bpy.ops.object.camera_add(location=(.43,-.65,.37));camera=bpy.context.object;camera.name='Hero / 70 mm product';camera.rotation_euler=(Vector((0,-.025,.131))-camera.location).to_track_quat('-Z','Y').to_euler();camera.data.lens=64
scene.camera=camera;camera.data.dof.use_dof=True;camera.data.dof.focus_distance=(camera.location-Vector((-.015,-.07,.125))).length;camera.data.dof.aperture_fstop=11
scene.render.engine='CYCLES';scene.cycles.samples=256;scene.cycles.use_denoising=False;scene.cycles.max_bounces=10;scene.cycles.transmission_bounces=8
scene.cycles.adaptive_threshold=.012;scene.cycles.adaptive_min_samples=64
scene.render.resolution_x=2400;scene.render.resolution_y=1700;scene.render.resolution_percentage=100
scene.view_settings.view_transform='AgX';scene.view_settings.look='AgX - Medium High Contrast';scene.view_settings.exposure=-.15
scene.render.image_settings.file_format='PNG';scene.render.filepath=str(PNG_OUT)
scene.render.film_transparent=False
bpy.context.preferences.filepaths.save_version=0
bpy.ops.wm.save_as_mainfile(filepath=str(BLEND_OUT))
manifest={'title':'FORM 01 — Optical Study','status':'Original visual design study, not a validated physical camera','software':'Blender 4.3.2 / Cycles','geometry':'Procedurally authored original mesh; no third-party model or photograph','materials':'PBR metals, ceramic, optical glass, rubber; no external textures','render':{'resolution':[2400,1700],'samples':256,'adaptive_min_samples':64,'adaptive_threshold':.012,'denoising':False,'color_management':'AgX / Medium High Contrast','web_format':'WebP / quality 94','png_output':'FORM_RENDER_OUTPUT/camera-studio.png; default sibling folder <repository-name>-render-output'},'model':{'units':'metres','gltf_up_axis':'Y','authored_objects':len(parts),'web':web_stats},'editable_source':'build-tools/camera-source.blend','reproduce':'blender -b -t 8 --python build-tools/camera_scene.py; add -- --no-render to regenerate geometry only','references':['https://docs.blender.org/api/4.3/bpy.types.BlendDataMeshes.html','https://docs.blender.org/manual/en/4.3/scene_layout/object/editing/join.html','https://github.com/KhronosGroup/glTF/tree/main/extensions/2.0/Khronos/KHR_mesh_quantization']}
(OUT/'camera-provenance.json').write_text(json.dumps(manifest,ensure_ascii=False,indent=2)+'\n')
if '--no-render' not in sys.argv:
    bpy.ops.render.render(write_still=True)
    scene.render.image_settings.file_format='WEBP';scene.render.image_settings.quality=94
    bpy.data.images['Render Result'].save_render(str(OUT/'camera-studio.webp'),scene=scene)
manifest['sha256']={name:hashlib.sha256((ROOT/name).read_bytes()).hexdigest() for name in ['assets/camera.glb','assets/camera-studio.webp','build-tools/camera-source.blend','build-tools/camera_scene.py'] if (ROOT/name).exists()}
(OUT/'camera-provenance.json').write_text(json.dumps(manifest,ensure_ascii=False,indent=2)+'\n')
print('FORM_CAMERA_COMPLETE',len(parts),(OUT/'camera.glb').stat().st_size)

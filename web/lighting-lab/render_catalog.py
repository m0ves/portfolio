"""Reproduce the original product and editorial renders in Blender 4.x.
blender -b -t 3 -P render_catalog.py -- /path/to/lighting-lab/assets
"""
import bpy,json,math,sys,os,time,bmesh
from mathutils import Vector
from pathlib import Path
ROOT=Path(__file__).resolve().parent
CAT=json.loads((ROOT/'assets/catalog.json').read_text())
OUT=Path(sys.argv[sys.argv.index('--')+1]) if '--' in sys.argv else ROOT/'assets'
OUT.mkdir(parents=True,exist_ok=True)
def srgb(h):
    x=[int(h[i:i+2],16)/255 for i in (1,3,5)]
    return (*[(q/12.92 if q<=.04045 else ((q+.055)/1.055)**2.4) for q in x],1)
def mat(name,hex,metal=0,rough=.5,noise=None,em=0):
    m=bpy.data.materials.new(name);m.use_nodes=True;m.diffuse_color=srgb(hex)
    n=m.node_tree.nodes; l=m.node_tree.links;p=n.get('Principled BSDF');p.inputs['Base Color'].default_value=srgb(hex);p.inputs['Metallic'].default_value=metal;p.inputs['Roughness'].default_value=rough
    p.inputs['Emission Color'].default_value=srgb(hex);p.inputs['Emission Strength'].default_value=em
    if noise:
        tex=n.new('ShaderNodeTexNoise');tex.inputs['Scale'].default_value=noise[0];tex.inputs['Detail'].default_value=2.5
        bump=n.new('ShaderNodeBump');bump.inputs['Strength'].default_value=noise[1];bump.inputs['Distance'].default_value=noise[2];l.new(tex.outputs['Fac'],bump.inputs['Height']);l.new(bump.outputs['Normal'],p.inputs['Normal'])
        coord=n.new('ShaderNodeTexCoord');l.new(coord.outputs['Object'],tex.inputs['Vector'])
    return m
def lathe(name,points,sx,sz,loc,material,sides=128):
    p=list(points)
    if p[0]==p[-1]:p.pop()
    vertices=[];rings=[]
    for rad,z in p:
        rad*=sx;z*=sz
        ring=[]
        if rad<1e-8:
            ring.append(len(vertices));vertices.append((0,0,z))
        else:
            for i in range(sides):
                a=math.tau*i/sides;ring.append(len(vertices));vertices.append((rad*math.cos(a),rad*math.sin(a),z))
        rings.append(ring)
    faces=[]
    for x,y in zip(rings,rings[1:]+rings[:1]):
        if len(x)==len(y)==1:continue
        for i in range(sides):
            j=(i+1)%sides
            if len(x)==1:faces.append((x[0],y[j],y[i]))
            elif len(y)==1:faces.append((x[i],x[j],y[0]))
            else:faces.append((x[i],x[j],y[j],y[i]))
    mesh=bpy.data.meshes.new(name);mesh.from_pydata(vertices,[],faces);mesh.update()
    bm=bmesh.new();bm.from_mesh(mesh);bmesh.ops.recalc_face_normals(bm,faces=bm.faces);bm.to_mesh(mesh);bm.free()
    ob=bpy.data.objects.new(name,mesh);bpy.context.collection.objects.link(ob);ob.location=loc
    for polygon in mesh.polygons:polygon.use_smooth=True
    mesh.materials.append(material)
    return ob
def area(name,loc,target,power,size,color='#FFF4E4',shape='DISK',size_y=None):
    ld=bpy.data.lights.new(name,'AREA');ld.energy=power;ld.shape=shape;ld.size=size
    if shape=='RECTANGLE':ld.size_y=size_y or size
    ld.color=srgb(color)[:3];o=bpy.data.objects.new(name,ld);bpy.context.collection.objects.link(o);o.location=loc;o.rotation_euler=(Vector(target)-o.location).to_track_quat('-Z','Y').to_euler();return o
def cube(name,loc,dim,material,bevel=.004):
    bpy.ops.mesh.primitive_cube_add(size=1,location=loc);ob=bpy.context.object;ob.name=name;ob.dimensions=dim;bpy.ops.object.transform_apply(location=False,rotation=False,scale=True);ob.data.materials.append(material)
    if bevel:
        be=ob.modifiers.new('Soft stone edge','BEVEL');be.width=bevel;be.segments=3
        ob.modifiers.new('Weighted normals','WEIGHTED_NORMAL')
    return ob
def product(pid,loc,override=None,light=True):
    p=next(x for x in CAT['products'] if x['id']==pid);c={**CAT['defaults'][pid],**(override or {})};size=next(x for x in p['sizes'] if x['id']==c['size']);shade=next(x for x in CAT['shades'] if x['id']==c['shade']);metal=next(x for x in CAT['metals'] if x['id']==c['metal']);led=next(x for x in CAT['light'] if x['kelvin']==c['kelvin'])
    maxr=max(a[0] for x in p['parts'] for a in x['points']);maxh=max(a[1] for x in p['parts'] for a in x['points']);sx=(size['diameter']/1000)/(2*maxr);sz=(size['height']/1000)/maxh
    mats={'shade':mat(pid+' / fine powder coating',shade['hex'],.08,shade['roughness'],(500,.18,.00009)),
          'metal':mat(pid+' / brushed finish',metal['hex'],metal['metalness'],metal['roughness'],(850,.13,.00003)),
          'diffuser':mat(pid+' / satin opal',led['hex'] if light else '#E7E1D2',0,.52,(180,.055,.00003),2.0*c['brightness']/100 if light else 0),
          'black':mat(pid+' / cable rubber','#292726',0,.72)}
    obs=[lathe(pid+' / '+x['name'],x['points'],sx,sz,loc,mats[x['material']]) for x in p['parts']]
    diff=next(x for x in p['parts'] if x['material']=='diffuser');bottom=min(a[1] for a in diff['points'])*sz
    if light:
        # Cinematic approximation, not photometry. Emit from a disk just below opal.
        dr=max(a[0] for a in diff['points'])*sx*1.6
        area(pid+' / reflected pool', (loc[0],loc[1],loc[2]+bottom-.002),(loc[0],loc[1],loc[2]+bottom-.5), (2.4 if pid=='mira' else 10 if pid=='vesper' else 7)*c['brightness']/75, dr,led['hex'])
    return obs
def setup():
    bpy.ops.object.select_all(action='SELECT');bpy.ops.object.delete(use_global=False)
    for m in bpy.data.materials:
        if not m.users:bpy.data.materials.remove(m)
    scene=bpy.context.scene
    scene.render.engine='CYCLES';scene.cycles.samples=64;scene.cycles.use_denoising=False;scene.cycles.max_bounces=6;scene.cycles.diffuse_bounces=4;scene.cycles.glossy_bounces=3
    scene.render.threads_mode='FIXED';scene.render.threads=3;scene.render.resolution_percentage=100
    scene.world.use_nodes=True;scene.world.node_tree.nodes['Background'].inputs[0].default_value=(.24,.23,.21,1);scene.world.node_tree.nodes['Background'].inputs[1].default_value=.28
    scene.view_settings.view_transform='AgX';scene.view_settings.look='AgX - Medium High Contrast';scene.view_settings.exposure=-.25
    return scene
def camera(loc,target,ortho,w,h):
    scene=bpy.context.scene;d=bpy.data.cameras.new('Studio camera');d.type='ORTHO';d.ortho_scale=ortho;o=bpy.data.objects.new('Studio camera',d);bpy.context.collection.objects.link(o);o.location=loc;o.rotation_euler=(Vector(target)-o.location).to_track_quat('-Z','Y').to_euler();scene.camera=o;scene.render.resolution_x=w;scene.render.resolution_y=h
def render(file):
    s=bpy.context.scene;s.render.image_settings.file_format='PNG';s.render.filepath=str(OUT/(file+'.png'));bpy.ops.render.render(write_still=True)
    print('RENDERED',file,flush=True)
def hero():
    setup()
    floor=mat('Warm mineral plaster','#8C7A66',0,.85,(18,.22,.006));wall=mat('Silt wall','#827463',0,.78,(12,.22,.006));stone=mat('Monolithic travertine','#B4A18A',0,.65,(28,.3,.003)); dark=mat('Bronze wall recess','#463D32',.15,.85,(10,.12,.004))
    cube('Floor',(0,0,-.045),(12,12,.09),floor,0)
    cube('Backdrop',(0,1.08,1.6),(10,.075,4),wall,0)
    cube('Inset left wall',(-1.37,.9,1.1),(1.2,.19,2.4),dark,.002)
    cube('Stone plinth',(-.76,.10,.39),(.55,.53,.78),stone,.006)
    product('mira',(-.76,.10,.78))
    product('vesper',(.02,.24,1.27))
    product('terra',(.76,.11,0))
    # A quiet architectural ceiling beam supports the pendant canopy.
    cube('Upper slab',(0,.36,2.085),(3.8,1.0,.03),stone,.004)
    area('Window / warm left',(-2.2,-2.1,2.65),(0,.2,1.03),340,1.7,'#FFE9C7','RECTANGLE',2.4)
    area('Softbox right',(2.4,-.9,1.8),(.2,0,1),165,2,'#D6E4ED')
    area('Wall graze',(-.2,.3,2.7),(0,.9,.7),70,1.0,'#F5D6A9')
    camera((.65,-5.7,1.8),(-.02,.12,1.035),3.12,1320,980)
    render('collection')
def card(pid):
    setup()
    p=next(p for p in CAT['products'] if p['id']==pid);c=CAT['defaults'][pid];size=next(s for s in p['sizes'] if s['id']==c['size']);h=size['height']/1000;d=size['diameter']/1000
    colors={'mira':('#B6A28D','#9A8575'),'vesper':('#82887B','#70796F'),'terra':('#ACA998','#898879')}
    floor=mat('Fine plaster floor',colors[pid][0],0,.8,(15,.18,.002));wall=mat('Fine plaster wall',colors[pid][1],0,.9,(11,.2,.003))
    product(pid,(0,0,0))
    cube('Floor',(0,0,-.025),(8,8,.05),floor,0)
    cube('Backdrop',(0,max(.38,d*1.5),1.2),(8,.06,4),wall,0)
    # Pendant is shown as a suspended product with the top canopy visibly meeting a slab.
    if pid=='vesper':
        bpy.data.objects['Floor'].location.z=-.42
        cube('Ceiling',(0,0,h+.025),(8,8,.05),wall,0)
    power=132 if pid=='terra' else 34
    if pid=='vesper':
        area('Key',(-h*1.35,-h*1.7,h*.80),(0,0,h*.26),115,h*.9,'#FFEDDF','RECTANGLE',h*.65)
        area('Fill',(h*1.29,-h*.8,h*.46),(0,0,h*.35),50,h*.9,'#D9E7F6')
        area('Rim',(.23*h,.1,h*.68),(0,0,h*.14),20,h*.5,'#FFE9CE')
    else:
        area('Key',(-h*1.4,-h*1.8,h*1.9),(0,0,h*.5),power,h*1.5,'#FFEDDF','RECTANGLE',h*1.8)
        area('Fill',(h*1.4,-h*.8,h*1.23),(0,0,h*.56),power*.36,h*1.1,'#D9E7F6')
        area('Rim',(.23*h,.1,h*1.7),(0,0,h*.6),power*.25,h*.8,'#FFE9CE')
    target=(0,0,h*.5)
    camz=h*.70 if pid=='mira' else h*.37 if pid=='vesper' else h*.68
    camera((h*.5,-h*3.1,camz),target,h*1.45,900,760)
    render(pid)
if __name__=='__main__':
    modes=sys.argv[sys.argv.index('--')+2:] if '--' in sys.argv else []
    if not modes or 'collection' in modes:hero()
    for pid in ('mira','vesper','terra'):
        if not modes or pid in modes:card(pid)

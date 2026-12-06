"""Original exhibit model: 3U-form-factor CubeSat visual concept.

Run with Blender 4.3+: blender -b --python build-tools/cubesat-generate.py
Optional: append -- --quick for a smaller preview.
No imported geometry, photographs, downloaded materials or texture maps.
This is a NEW visual concept, not the user's previously discussed CAD assembly.
The Cal Poly CDS Rev.14.1 is referenced ONLY for nominal body proportions.
No flight, manufacturing, structural, thermal, electrical or CDS validation.
"""
import bpy
import bmesh
import math
import random
import json
import sys
from pathlib import Path
from mathutils import Vector

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'assets'
BUILD = ROOT / 'build-tools'
QUICK = '--quick' in sys.argv
random.seed(260612)
bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete(use_global=False)
for block in list(bpy.data.materials):
    bpy.data.materials.remove(block)

groups = {}
parts = {}
mesh_cache = {}
materials = {}


def material(name, color, metallic=0, roughness=.35, coat=0):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get('Principled BSDF')
    bsdf.inputs['Base Color'].default_value = (*color, 1)
    bsdf.inputs['Metallic'].default_value = metallic
    bsdf.inputs['Roughness'].default_value = roughness
    bsdf.inputs['Coat Weight'].default_value = coat
    bsdf.inputs['Coat Roughness'].default_value = .08
    mat.diffuse_color = (*color, 1)
    materials[name] = mat
    return mat


AL = material('Satin machined aluminium', (.56, .60, .65), .88, .24)
EDGE = material('Polished edge aluminium', (.73, .78, .83), .94, .17)
DARK = material('Graphite anodized aluminium', (.028, .036, .045), .72, .29)
BLACK = material('Black structural composite', (.009, .013, .018), .30, .38)
SOLAR = [material('Photovoltaic indigo '+str(i), color, .40, .16, .6) for i, color in enumerate([
    (.004, .008, .025), (.0045, .0105, .0325), (.006, .0125, .0355), (.0035, .007, .0195)])]
BUS = material('Solar silver interconnect', (.30, .34, .41), .88, .25)
GOLD = material('Gold thermal blanket', (.57, .33, .075), .85, .27)
GOLD_LIGHT = material('Gold bonding strip', (.68, .47, .16), .78, .30)
BRASS = material('Brass standoff and terminals', (.47, .29, .095), .80, .25)
PCB = material('Deep green PCB solder mask', (.017, .085, .064), .10, .36, .12)
FR4 = material('Exposed FR4 edges', (.14, .15, .071), .05, .5)
IC = material('IC ceramic graphite', (.018, .020, .025), .12, .39)
CERAMIC = material('Ivory ceramic and connector', (.66, .64, .54), .06, .34)
SILVER = material('Tin component terminals', (.55, .60, .60), .88, .22)
RED = material('Muted copper red harness', (.24, .028, .018), .04, .40)
WIRE = material('Pale harness insulation', (.49, .47, .38), .04, .48)
GLASS = material('Aperture optical coating', (.0015, .004, .008), .25, .055, 1)
GLASS2 = material('Inner optical violet coating', (.006, .0025, .013), .30, .06, 1)

for name in ['frame', 'payload', 'solar-left', 'solar-right', 'electronics']:
    empty = bpy.data.objects.new(name, None)
    bpy.context.collection.objects.link(empty)
    empty['role'] = name
    empty['status'] = 'new visual concept; not validated hardware'
    groups[name] = empty
    parts[name] = []


def object_from_mesh(name, mesh, location, mat, group, rotation=None):
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    obj.location = location
    if rotation is not None:
        obj.rotation_mode = 'QUATERNION'
        obj.rotation_quaternion = rotation
    if len(mesh.materials) == 0:
        mesh.materials.append(mat)
    elif mesh.materials[0] != mat:
        mesh = mesh.copy()
        obj.data = mesh
        mesh.materials.clear()
        mesh.materials.append(mat)
    obj.parent = groups[group]
    parts[group].append(obj)
    return obj


def box(name, location, size, mat, group, bevel=.00035, segments=2):
    # Sub-millimetre contacts and tiny passives do not benefit from bevel tessellation.
    if min(size)<.0021 and max(size)<.016:
        bevel=0
    key = ('box', tuple(size), bevel, segments, mat.name)
    if key not in mesh_cache:
        bm = bmesh.new()
        bmesh.ops.create_cube(bm, size=1)
        for vertex in bm.verts:
            vertex.co.x *= size[0]
            vertex.co.y *= size[1]
            vertex.co.z *= size[2]
        if bevel:
            bmesh.ops.bevel(bm, geom=list(bm.edges), offset=min(bevel, min(size)*.4), segments=segments, affect='EDGES')
        bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
        mesh = bpy.data.meshes.new(name+'.geometry')
        bm.to_mesh(mesh)
        bm.free()
        mesh_cache[key] = mesh
    return object_from_mesh(name, mesh_cache[key], location, mat, group)


def cylinder(name, location, radius, depth, mat, group, axis=(0, 0, 1), sides=20):
    key = ('cylinder', radius, depth, sides, mat.name)
    if key not in mesh_cache:
        bm = bmesh.new()
        bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=sides, radius1=radius, radius2=radius, depth=depth)
        mesh = bpy.data.meshes.new(name+'.geometry')
        bm.to_mesh(mesh)
        bm.free()
        for poly in mesh.polygons:
            poly.use_smooth = len(poly.vertices) == 4
        mesh_cache[key] = mesh
    rotation = Vector(axis).to_track_quat('Z', 'Y')
    return object_from_mesh(name, mesh_cache[key], location, mat, group, rotation)


def rod(name, start, end, radius, mat, group, sides=12):
    a, b = Vector(start), Vector(end)
    return cylinder(name, (a+b)*.5, radius, (b-a).length, mat, group, b-a, sides)


def ring(name, location, outer, inner, depth, mat, group, axis=(0, -1, 0), sides=48):
    vertices, faces = [], []
    for z, radius in [(-depth*.5, outer), (depth*.5, outer), (-depth*.5, inner), (depth*.5, inner)]:
        vertices += [(radius*math.cos(i*math.tau/sides), radius*math.sin(i*math.tau/sides), z) for i in range(sides)]
    for i in range(sides):
        j=(i+1)%sides
        faces.extend([(i,j,sides+j,sides+i), (2*sides+j,2*sides+i,3*sides+i,3*sides+j),
                      (sides+i,sides+j,3*sides+j,3*sides+i), (j,i,2*sides+i,2*sides+j)])
    mesh=bpy.data.meshes.new(name+'.geometry')
    mesh.from_pydata(vertices,[],faces)
    mesh.update()
    for p in mesh.polygons:
        p.use_smooth = p.index%4 < 2
    return object_from_mesh(name, mesh, location, mat, group, Vector(axis).to_track_quat('Z','Y'))


def surface(name, vertices, faces, mat, group, smooth=False):
    mesh=bpy.data.meshes.new(name+'.geometry')
    mesh.from_pydata(vertices,[],faces)
    mesh.update()
    for p in mesh.polygons:
        p.use_smooth=smooth
    return object_from_mesh(name,mesh,(0,0,0),mat,group)


def wire(name, points, radius, mat, group, resolution=2):
    curve=bpy.data.curves.new(name+'.curve','CURVE')
    curve.dimensions='3D'
    curve.resolution_u=4
    curve.bevel_depth=radius
    curve.bevel_resolution=resolution
    if len(points)>20:
        spline=curve.splines.new('POLY')
        spline.points.add(len(points)-1)
        for p,co in zip(spline.points,points):p.co=(*co,1)
    else:
        spline=curve.splines.new('BEZIER')
        spline.bezier_points.add(len(points)-1)
        for p,co in zip(spline.bezier_points, points):
            p.co=co;p.handle_left_type='AUTO';p.handle_right_type='AUTO'
    obj=bpy.data.objects.new(name,curve)
    bpy.context.collection.objects.link(obj)
    curve.materials.append(mat)
    obj.parent=groups[group]
    parts[group].append(obj)
    return obj


def screw(name, location, group, axis=(0,-1,0), radius=.00175):
    normal=Vector(axis).normalized()
    cylinder(name+'.washer',location,radius*1.22,.00055,DARK,group,axis,12)
    cap=Vector(location)+normal*.00045
    cylinder(name+'.head',cap,radius,.0008,EDGE,group,axis,12)
    cylinder(name+'.socket',cap+normal*.00043,radius*.48,.000055,BLACK,group,axis,6)


# 100 x 100 x 340.5 mm frame. Four genuine L-profile corners with narrow satin edge lands.
HEIGHT=.3405
for sx in [-1,1]:
    for sy in [-1,1]:
        box('corner longitudinal rail web', (sx*.04575,sy*.049,0), (.0085,.002,HEIGHT), AL,'frame',.00045,2)
        box('corner longitudinal rail return', (sx*.049,sy*.04575,0), (.002,.0085,HEIGHT), AL,'frame',.00045,2)
        box('rail bearing edge', (sx*.04965,sy*.046,0), (.0007,.0057,HEIGHT-.004), EDGE,'frame',.00015,1)
        for z in [-.151,-.099,-.047,.005,.057,.109,.151]:
            screw('rail front fastener', (sx*.0457,sy*.05015,z),'frame',(0,sy,0),.0014)
        for z in [-.161,.161]:
            box('corner end boss',(sx*.0425,sy*.0425,z),(.011,.011,.008),DARK,'frame',.0007,2)
            screw('end boss screw',(sx*.0425,sy*.0425,z+(1 if z>0 else -1)*.0042),'frame',(0,0,1 if z>0 else -1),.0018)

for z in [-.1605,.1605]:
    for y in [-.046,.046]:
        box('perimeter cross beam',(0,y,z),(.091,.0065,.007),AL,'frame',.00055,2)
    for x in [-.046,.046]:
        box('perimeter cross beam',(x,0,z),(.0065,.086,.007),AL,'frame',.00055,2)
for z in [-.085,.087]:
    box('front open bay cross tie',(0,-.046,z),(.087,.0045,.0048),AL,'frame',.00045,2)
    box('back cross tie',(0,.046,z),(.087,.0045,.0055),AL,'frame',.0004,2)
    for x in [-.046,.046]:
        box('side bay cross tie',(x,0,z),(.005,.086,.0045),AL,'frame',.00045,2)

# Rear enclosure, chamfered lower service module and removable-panel edge lips.
box('rear instrument enclosure',(0,.043,0),(.080,.003,.302),DARK,'frame',.0012,3)
for x in [-.038,.038]:
    box('rear enclosure bright lip',(x,.0456,0),(.0011,.0013,.296),AL,'frame',.0002,1)
for z in [-.139,-.075,0,.075,.139]:
    for x in [-.035,.035]:
        screw('rear captive fastener',(x,.0457,z),'frame',(0,1,0),.00145)
box('lower service enclosure',(0,0,-.125),(.080,.077,.064),DARK,'frame',.002,3)
for x in [-.041,.041]:
    box('lower side face',(x,0,-.125),(.0018,.076,.057),AL,'frame',.00065,2)
    for y in [-.028,.028]:
        for z in [-.145,-.105]:
            screw('service panel screw',(x+(.0012 if x>0 else -.0012),y,z),'frame',(1 if x>0 else -1,0,0),.0015)

# A narrow restrained thermal blanket. Actual shallow triangulated foil folds, no texture image.
nx,nz=18,13
verts=[]
for j in range(nz+1):
    for i in range(nx+1):
        x=-.037+i*.074/nx; z=-.152+j*.054/nz
        ripple=.00042*math.sin(i*1.8+j*.9)+.00025*math.sin(j*2.7-i*.7)
        if i in (0,nx) or j in (0,nz):ripple*=.2
        verts.append((x,-.0406+ripple,z))
faces=[]
for j in range(nz):
    for i in range(nx):
        k=j*(nx+1)+i
        faces.extend([(k,k+nx+2,k+1),(k,k+nx+1,k+nx+2)])
surface('crinkled lower thermal blanket',verts,faces,GOLD,'frame',True)
for x in [-.0355,.0355]:box('thermal blanket binding',(x,-.041,-.125),(.002,.0005,.052),GOLD_LIGHT,'frame',.00015,1)
for z in [-.1505,-.0995]:box('thermal blanket binding',(0,-.041,z),(.070,.0005,.002),GOLD_LIGHT,'frame',.00015,1)
for x in [-.026,.026]:
    for z in [-.144,-.106]:screw('thermal blanket clamp',(x,-.0415,z),'frame',(0,-1,0),.0012)

# Open electronics bay: six separated green boards, standoffs, chips, passives and keyed headers.
for x in [-.033,.033]:
    for y in [-.032,.032]:
        cylinder('electronics stack tie rod',(x,y,-.002),.0015,.175,BRASS,'electronics',sides=12)
        for z in [-.078,.078]:screw('stack end screw',(x,y,z),'electronics',(0,0,1 if z>0 else -1),.0015)

board_levels=[-.070,-.042,-.014,.014,.042,.070]
for board_i,z in enumerate(board_levels):
    box('board %02d FR4 substrate'%board_i,(0,0,z),(.074,.071,.00155),FR4,'electronics',.0007,1)
    box('board %02d solder mask'%board_i,(0,0,z+.0009),(.0728,.0698,.0003),PCB,'electronics',.0006,1)
    for x in [-.033,.033]:
        for y in [-.032,.032]:
            cylinder('PCB screw landing',(x,y,z+.0012),.0032,.00024,BRASS,'electronics',sides=12)
            if board_i<5:cylinder('hex stack spacer',(x,y,z+.0148),.0024,.025,BRASS,'electronics',sides=6)
    # A specific component arrangement, varied by board, rather than random blocks.
    chip_positions=[(-.015,-.009,.017,.017),(.016,.006,.012,.014),(-.016,.020,.013,.008)]
    for ci,(x,y,w,d) in enumerate(chip_positions):
        box('board %02d ceramic IC %d'%(board_i,ci),(x,y,z+.0033),(w,d,.004),IC,'electronics',.0005,2)
        for sy in [-1,1]:
            for pin in range(6):
                box('IC silver gullwing lead',(x-w*.40+pin*w*.16,y+sy*(d*.5+.0009),z+.0018),(.0007,.0024,.0005),SILVER,'electronics',.0001,1)
        box('IC orientation mark',(x-w*.28,y-d*.28,z+.00535),(.0012,.0012,.00012),CERAMIC,'electronics',.0001,1)
    # Front header with visible individual gold contact blades.
    box('board front keyed connector',(0,-.0328,z+.0047),(.025,.008,.007),CERAMIC,'electronics',.0005,2)
    box('connector mouth',(0,-.0370,z+.0048),(.021,.0003,.0032),BLACK,'electronics',.00015,1)
    for pin in range(10):
        box('front header gold contact',(-.009+pin*.002,-.03725,z+.0047),(.00065,.00035,.0021),BRASS,'electronics',.00005,1)
    # Two local power components, regular decoupling capacitor banks and track hints.
    for x in [.013,.024]:
        box('power choke',(x,-.015,z+.005),(.008,.010,.008),DARK,'electronics',.0008,2)
        box('choke silver cap',(x,-.015,z+.0092),(.0055,.0075,.0003),AL,'electronics',.0002,1)
    for i in range(8):
        x=-.027+i*.0075
        box('ceramic decoupling capacitor',(x,.028,z+.0022),(.0032,.0017,.0021),CERAMIC,'electronics',.0002,1)
        for side in [-1,1]:box('capacitor solder termination',(x+side*.0016,.028,z+.0021),(.0006,.002,.0018),SILVER,'electronics',.0001,1)
    for i in range(5):
        box('fine PCB route',(-.028+i*.009,.011,z+.00111),(.00022,.024,.00008),GOLD_LIGHT,'electronics',0)
        box('route contact landing',(-.028+i*.009,.022,z+.00118),(.0013,.0013,.0001),BRASS,'electronics',.00015,1)

# A restrained loom down the open side with retaining clips and a service connector.
for i,mat in enumerate([RED,WIRE,BLACK]):
    x=.038+i*.0012
    wire('routed electronics loom',[(x,-.018,-.073),(x+.002,-.024,-.045),(x+.002,-.025,.008),(x,-.018,.057),(x-.007,-.021,.078)],.00052,mat,'electronics',1)
for z in [-.049,.011,.058]:box('loom retaining clip',(.041,-.024,z),(.008,.004,.003),CERAMIC,'electronics',.0004,2)
box('service interface housing',(.027,-.041,-.083),(.021,.009,.009),DARK,'electronics',.0007,2)
for x in [.022,.026,.030,.034]:cylinder('service interface socket',(x,-.046,-.083),.0011,.0005,BRASS,'electronics',(0,-1,0),12)

# Optical payload: machined aperture plate, black baffle barrel, nested optical surfaces.
# Rectangular plate with a genuine through-opening uses a polar outline matched to a circle.
sides=64; verts=[]
for y,inner in [(-.041,False),(-.047,False),(-.041,True),(-.047,True)]:
    for i in range(sides):
        angle=math.tau*i/sides;cx,sz=math.cos(angle),math.sin(angle)
        radius=.0248 if inner else min(.038/max(abs(cx),1e-8),.032/max(abs(sz),1e-8))
        verts.append((cx*radius,y,.121+sz*radius))
faces=[]
for i in range(sides):
    j=(i+1)%sides
    faces.extend([(i,j,sides+j,sides+i),(2*sides+j,2*sides+i,3*sides+i,3*sides+j),
                  (sides+i,sides+j,3*sides+j,3*sides+i),(j,i,2*sides+i,2*sides+j)])
surface('aperture mount with through opening',verts,faces,AL,'payload')
box('payload instrument body',(0,.002,.122),(.066,.070,.062),DARK,'payload',.003,3)
ring('aperture outer polished lip',(0,-.050,.121),.0275,.0236,.005,EDGE,'payload')
ring('matte optical hood',(0,-.056,.121),.0257,.0218,.009,BLACK,'payload')
ring('aperture retaining ring',(0,-.061,.121),.0230,.0205,.002,AL,'payload')
ring('inner baffle ring',(0,-.051,.121),.0208,.0189,.002,DARK,'payload')
cylinder('recessed optical front element',(0,-.050,.121),.019,.0012,GLASS,'payload',(0,-1,0),64)
cylinder('nested coated optical element',(0,-.05075,.121),.0135,.0001,GLASS2,'payload',(0,-1,0),64)
ring('inner optical glint',(0,-.05085,.121),.0140,.0134,.00015,GLASS,'payload',sides=64)
# A shallow convex front element gives continuous studio reflections at close viewing distances.
vertices=[(0,-.0517,.121)]
for radial in range(1,9):
    radius=.0187*radial/8
    for i in range(64):
        angle=math.tau*i/64
        vertices.append((radius*math.cos(angle),-.0517+.00085*(radial/8)**2,.121+radius*math.sin(angle)))
faces=[(0,1+(i+1)%64,1+i) for i in range(64)]
for radial in range(7):
    for i in range(64):
        a=1+radial*64+i;b=1+radial*64+(i+1)%64
        faces.append((a,b,b+64,a+64))
surface('convex optical front coating',vertices,faces,GLASS,'payload',True)
for x in [-.031,.031]:
    for z in [.098,.144]:screw('payload aperture fastener',(x,-.0473,z),'payload',(0,-1,0),.0020)
for i in range(12):
    angle=math.tau*i/12
    cylinder('lens hood radial knurl',(math.cos(angle)*.026,-.056,.121+math.sin(angle)*.026),.00055,.006,DARK,'payload',(0,1,0),8)

# Compact planar RF patch and top deck. No protruding fantasy antenna.
box('upper instrument deck',(0,0,.1645),(.078,.078,.0028),DARK,'payload',.0012,2)
box('ceramic patch antenna substrate',(-.017,-.010,.167),(.029,.029,.0022),CERAMIC,'payload',.001,2)
box('patch radiating plane',(-.017,-.010,.1683),(.023,.023,.0003),BRASS,'payload',.0007,2)
for x in [-.032,-.002]:
    for y in [-.025,.005]:cylinder('patch corner rivet',(x,y,.1680),.0010,.0007,AL,'payload',sides=12)
box('top sensor block',(.022,.016,.167),(.024,.023,.003),BLACK,'payload',.001,2)
box('top sensor window',(.022,.016,.1686),(.017,.016,.0003),GLASS,'payload',.0005,2)
for y in [-.028,.031]:
    screw('top deck fastener',(.031,y,.1665),'payload',(0,0,1),.00155)


def cell(name,cx,cz,width,height,mat,group):
    chamfer=.0016
    contour=[(-width/2+chamfer,-height/2),(width/2-chamfer,-height/2),(width/2,-height/2+chamfer),
             (width/2,height/2-chamfer),(width/2-chamfer,height/2),(-width/2+chamfer,height/2),
             (-width/2,height/2-chamfer),(-width/2,-height/2+chamfer)]
    verts=[(cx+x,y,cz+z) for y in [-.0034,-.0040] for x,z in contour]
    faces=[tuple(range(7,-1,-1)),tuple(range(8,16))]
    faces += [(i,(i+1)%8,(i+1)%8+8,i+8) for i in range(8)]
    surface(name,verts,faces,mat,group)
    # Etched contacts are flat mesh strips, not heavy textures or emissive decoration.
    vs=[];fs=[]
    for i in range(7):
        z=cz+(i-3)*height*.115; halfw=width*.455;thick=.000055
        k=len(vs);vs.extend([(cx-halfw,-.004045,z-thick),(cx+halfw,-.004045,z-thick),(cx+halfw,-.004045,z+thick),(cx-halfw,-.004045,z+thick)]);fs.append((k,k+1,k+2,k+3))
    for i in [-1,1]:
        x=cx+i*width*.26;halfheight=height*.455;thick=.000095
        k=len(vs);vs.extend([(x-thick,-.00406,cz-halfheight),(x+thick,-.00406,cz-halfheight),(x+thick,-.00406,cz+halfheight),(x-thick,-.00406,cz+halfheight)]);fs.append((k,k+1,k+2,k+3))
    surface(name+' conductive grid',vs,fs,BUS,group)


# Two symmetric fully deployed wings. 4 x 9 individually chamfered cells per wing.
for sign,group in [(-1,'solar-left'),(1,'solar-right')]:
    center=sign*.151
    box('solar panel structural laminate',(center,0,0),(.156,.004,.286),BLACK,group,.0010,2)
    box('solar rear substrate',(center,.00235,0),(.150,.0008,.280),DARK,group,.0006,2)
    for edge in [-1,1]:
        box('solar wing perimeter rail',(center+edge*.0772,-.0002,0),(.0026,.0062,.286),AL,group,.00045,2)
        box('solar wing end rail',(center,-.0002,edge*.1417),(.153,.0062,.0027),AL,group,.00045,2)
    for row in range(9):
        for col in range(4):
            cx=center+(col-1.5)*.0366;cz=(row-4)*.0304
            cell('wing cell %d %d'%(row,col),cx,cz,.0344,.0279,SOLAR[(row+col*2)%4],group)
        # Visible inter-cell link at alternating ends of each string.
        for col in range(3):
            x=center+(col-1)*.0366
            box('cell string bridge',(x,-.00395,(row-4)*.0304+.009),(.0045,.0002,.0013),BRASS,group,.0001,1)
    for x in [center-.070,center+.070]:
        for z in [-.134,.134]:screw('panel corner fastener',(x,-.0038,z),group,(0,-1,0),.00135)
    # Rear stiffeners: real structure remains meaningful when the visitor rotates the object.
    for z in [-.094,0,.094]:
        box('wing rear transverse stiffener',(center,.005,z),(.150,.003,.004),AL,group,.0005,2)
    rod('wing rear diagonal brace',(center-.069,.0052,-.130),(center+.069,.0052,.130),.0017,DARK,group,10)
    rod('wing rear diagonal brace',(center+.069,.0052,-.130),(center-.069,.0052,.130),.0017,DARK,group,10)
    box('solar cable terminal block',(center-sign*.060,.007,-.028),(.014,.007,.023),BLACK,group,.001,2)
    for z in [-.033,-.023]:cylinder('solar rear terminal',(center-sign*.060,.011,z),.0021,.0018,BRASS,group,(0,1,0),12)
    # Two hinges per wing, with silver knuckles, brass pins, brackets and spring spirals.
    for z in [-.101,.101]:
        box('body hinge base',(sign*.051,0,z),(.012,.012,.021),DARK,'frame',.001,2)
        box('deployed hinge bridge',(sign*.0655,0,z),(.026,.006,.013),AL,group,.00065,2)
        for j in [-1,0,1]:cylinder('hinge knuckle',(sign*.062,0,z+j*.0085),.0042,.0075,AL if j else DARK,group,sides=16)
        cylinder('hinge pin',(sign*.062,0,z),.0015,.029,BRASS,group,sides=12)
        for dz in [-.015,.015]:cylinder('hinge pin end',(sign*.062,0,z+dz),.0024,.0015,EDGE,group,sides=12)
        pts=[]
        for i in range(49):
            a=i/48*math.tau*4
            pts.append((sign*.062+.00475*math.cos(a),.00475*math.sin(a),z-.006+i/48*.012))
        wire('hinge torsion spring',pts,.00035,BRASS,group,1)
        for dz in [-.006,.006]:screw('hinge base screw',(sign*.047,-.0065,z+dz),'frame',(0,-1,0),.0012)
    wire('solar flexible harness',[(sign*.045,.015,-.055),(sign*.059,.020,-.061),(sign*.074,.017,-.050),(sign*.091,.012,-.028)],.00085,WIRE,group,1)
    wire('solar return harness',[(sign*.045,.018,-.051),(sign*.061,.024,-.055),(sign*.078,.020,-.046),(sign*.091,.014,-.023)],.0007,RED,group,1)


# Consolidate to five named selectable assemblies. This also keeps WebGL draw calls low.
for group, objects in parts.items():
    for obj in objects:
        if obj.type=='CURVE':
            bpy.ops.object.select_all(action='DESELECT');obj.select_set(True);bpy.context.view_layer.objects.active=obj
            bpy.ops.object.convert(target='MESH')
    bpy.ops.object.select_all(action='DESELECT')
    for obj in objects:obj.select_set(True)
    bpy.context.view_layer.objects.active=objects[0]
    objects[0].data=objects[0].data.copy()
    bpy.ops.object.join()
    merged=bpy.context.object
    merged.name=group+'.mesh'
    bpy.context.scene.cursor.location=(0,0,0)
    bpy.ops.object.origin_set(type='ORIGIN_CURSOR',center='MEDIAN')
    # One shared material slot per physical finish.
    remap={};unique=[]
    for index,mat in enumerate(merged.data.materials):
        if mat not in unique:unique.append(mat)
        remap[index]=unique.index(mat)
    material_indices=[remap[poly.material_index] for poly in merged.data.polygons]
    merged.data.materials.clear()
    for mat in unique:merged.data.materials.append(mat)
    for poly,index in zip(merged.data.polygons,material_indices):poly.material_index=index
    merged['assembly']=group
    merged['source']='Original procedural mesh; build-tools/cubesat-generate.py'
    # Recalculate coherent normals after merging all hand-authored surfaces.
    bm=bmesh.new();bm.from_mesh(merged.data);bmesh.ops.recalc_face_normals(bm,faces=list(bm.faces));bm.to_mesh(merged.data);bm.free()

# Static export, no foreign textures. glTF converts Blender Z-up to Y-up automatically.
bpy.context.view_layer.update()
selected=[]
for obj in bpy.context.scene.objects:
    if obj.type=='MESH' or obj in groups.values():selected.append(obj)
bpy.ops.object.select_all(action='DESELECT')
for obj in selected:obj.select_set(True)
bpy.ops.export_scene.gltf(filepath=str(OUT/'cubesat.glb'),export_format='GLB',use_selection=True,
    export_yup=True,export_apply=True,export_texcoords=False,export_normals=True,
    export_materials='EXPORT',export_animations=False,export_cameras=False,export_lights=False,
    export_extras=True,export_draco_mesh_compression_enable=False)

world_points=[obj.matrix_world @ Vector(corner) for obj in selected if obj.type=='MESH' for corner in obj.bound_box]
low=[min(v[i] for v in world_points) for i in range(3)]
high=[max(v[i] for v in world_points) for i in range(3)]
gltf_min=[low[0],low[2],-high[1]];gltf_max=[high[0],high[2],-low[1]]
manifest={
 'title':'CubeSat / 3U — original visual exhibit concept',
 'status':'NEW VISUAL CONCEPT. No engineering, manufacturing or flight validation.',
 'provenance':'Generated from original primitives and custom geometry by cubesat-generate.py. Not an export, modification or verification of the user’s earlier CAD assembly. No external model, client image, photograph or texture was used.',
 'units':'metres','up_axis':'Y','wing_axis':'X','front_axis':'+Z','origin':'frame geometric center; parent assembly origins at [0,0,0]',
 'nominal_frame_dimensions_m':{'X':.100,'Y':.3405,'Z':.100},
 'deployed_bounds_m':{'min':gltf_min,'max':gltf_max,'size':[gltf_max[i]-gltf_min[i] for i in range(3)]},
 'groups':[{'node':name,'mesh':name+'.mesh','explode_translation_m':translation} for name,translation in [
  ('frame',[0,0,0]),('payload',[0,.085,0]),('solar-left',[-.065,0,0]),('solar-right',[.065,0,0]),('electronics',[0,0,.13])]],
 'materials':'PBR base color, metallic, roughness and clearcoat; no image textures',
 'geometry_notes':['Chamfered silver L-section rails and frame cross-ties','Two symmetric wings with 72 individually chamfered photovoltaic cells and modeled conductive grids','Deployable hinges, torsion springs, harnesses and rear stiffeners','Six-board electronics stack with standoffs, ICs, passives, headers and terminals','Machined optical aperture and planar antenna patch','Restrained gold foil modeled with shallow physical wrinkles'],
 'reference':{'title':'Cal Poly CubeSat Design Specification Rev.14.1','url':'https://www.nasa.gov/wp-content/uploads/2018/01/cubesatdesignspecificationrev14_12022-02-09.pdf','use':'Nominal 3U body proportions only. No claim of CDS compliance.'},
 'generator':'build-tools/cubesat-generate.py','model':'assets/cubesat.glb','poster':'assets/cubesat-poster.webp',
 'glb_bytes':(OUT/'cubesat.glb').stat().st_size,
 'mesh_vertices':sum(len(obj.data.vertices) for obj in selected if obj.type=='MESH'),
 'mesh_polygons':sum(len(obj.data.polygons) for obj in selected if obj.type=='MESH')
}
(OUT/'cubesat-manifest.json').write_text(json.dumps(manifest,ensure_ascii=False,indent=2)+'\n')
print('CUBESAT_METRICS '+json.dumps({'bytes':manifest['glb_bytes'],'bounds':manifest['deployed_bounds_m'],'vertices':manifest['mesh_vertices']}))

# Cinematic object-only studio lighting, rendered with a transparent camera background.
scene=bpy.context.scene
scene.render.engine='CYCLES'
scene.cycles.samples=64 if QUICK else 192
scene.cycles.use_denoising=False
scene.cycles.max_bounces=8
scene.cycles.transparent_max_bounces=4
scene.render.resolution_x=960 if QUICK else 1600
scene.render.resolution_y=720 if QUICK else 1200
scene.render.resolution_percentage=100
scene.render.film_transparent=True
scene.world.use_nodes=True
scene.world.node_tree.nodes.get('Background').inputs['Color'].default_value=(.13,.16,.22,1)
scene.world.node_tree.nodes.get('Background').inputs['Strength'].default_value=.28

def area(name,location,power,size,color,target=(0,0,0),shape='DISK',size_y=None):
    data=bpy.data.lights.new(name,'AREA');data.energy=power;data.color=color;data.shape=shape;data.size=size
    if shape=='RECTANGLE':data.size_y=size_y or size
    obj=bpy.data.objects.new(name,data);bpy.context.collection.objects.link(obj);obj.location=location
    obj.rotation_euler=(Vector(target)-obj.location).to_track_quat('-Z','Y').to_euler()
    return obj

area('large neutral softbox',(-.36,-.52,.62),55,.42,(.91,.95,1.0),target=(0,0,.02),shape='RECTANGLE',size_y=.65)
area('front soft strip',(.45,-.50,.12),16,.14,(.77,.85,1.0),target=(0,0,.01),shape='RECTANGLE',size_y=.48)
area('warm edge reflection',(.22,.31,.52),70,.28,(1.0,.88,.68),target=(0,0,.04),shape='RECTANGLE',size_y=.52)
area('cool wing rim',(-.42,.15,-.12),35,.18,(.43,.58,1.0),target=(0,0,-.03),shape='RECTANGLE',size_y=.44)
area('electronics reveal',(0,-.32,.08),6,.16,(.90,1.0,.94),target=(0,0,0),shape='RECTANGLE',size_y=.20)
camera_data=bpy.data.cameras.new('Exhibit camera')
camera=bpy.data.objects.new('Exhibit camera',camera_data);bpy.context.collection.objects.link(camera)
camera.location=(.55,-1.05,.60)
camera.rotation_euler=(Vector((0,0,.005))-camera.location).to_track_quat('-Z','Y').to_euler()
camera_data.type='ORTHO';camera_data.ortho_scale=.59;camera_data.lens=55
scene.camera=camera
scene.view_settings.view_transform='AgX'
scene.view_settings.look='AgX - Medium High Contrast'
scene.view_settings.exposure=-1.0
scene.render.image_settings.file_format='PNG';scene.render.image_settings.color_mode='RGBA';scene.render.image_settings.color_depth='8'
render_path=BUILD/('cubesat-preview.png' if QUICK else 'cubesat-render.png')
scene.render.filepath=str(render_path)
bpy.ops.wm.save_as_mainfile(filepath=str(BUILD/'cubesat-source.blend'))
bpy.ops.render.render(write_still=True)
print('CUBESAT_RENDER '+str(render_path))
try:
    from PIL import Image
    rendered=Image.open(render_path).convert('RGBA')
    background=Image.new('RGBA',rendered.size,(0,0,0,255));background.alpha_composite(rendered)
    webp=OUT/('cubesat-preview.webp' if QUICK else 'cubesat-poster.webp')
    background.convert('RGB').save(webp,'WEBP',quality=94,method=6)
    print('CUBESAT_WEBP '+str(webp))
except ImportError:
    print('Convert the rendered RGBA PNG to black-background WebP with Pillow in the host Python environment.')

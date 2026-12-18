"""TRIDENT | visual model, not clinical or manufacturing geometry.
Run with Blender 4.5 from the supplied 4K template. Local +Z points toward ceramic.
The concealed surfaces are artist reconstructions.
"""
import bpy, bmesh, numpy as np, math, os, sys
from pathlib import Path
from mathutils import Vector, Matrix
from numpy import exp, sin, cos, pi, sqrt, abs
root=Path(__file__).resolve().parent
sc=bpy.context.scene
bpy.context.preferences.filepaths.save_version=0
for o in list(sc.objects): bpy.data.objects.remove(o,do_unlink=True)
for c in list(bpy.data.collections): bpy.data.collections.remove(c)
def group(name):
    c=bpy.data.collections.new(name)
    sc.collection.children.link(c)
    return c
parts=group("01   /   TRIDENT     •     Assembly")
studio=group("02   /   Preview studio")
cams=group("03   /   Views")
def new(name,data,coll):
    obj=bpy.data.objects.new(name,data)
    coll.objects.link(obj)
    return obj
axis=new("00   /   Turn around local Z",None,parts)
axis.empty_display_type="PLAIN_AXES"
axis.empty_display_size=1.65
axis['Info']='Exterior visualization only. Rotate this parent around Z.'
def surface(name,color,rough,metal=0,coat=0,sss=0,scale=0,amp=0):
    m=bpy.data.materials.new(name)
    m.use_nodes=True
    m.diffuse_color=(*color,1)
    n=m.node_tree.nodes
    bs=n.get("Principled BSDF")
    def put(k,x):bs.inputs[k].default_value=x
    put('Base Color',(*color,1));put('Metallic',metal);put('Roughness',rough)
    put('IOR',1.51);put('Coat Weight',coat);put('Coat Roughness',.125)
    if sss:
        put('Subsurface Weight',sss);put('Subsurface Scale',.48)
        put('Subsurface Radius',(1.0,.77,.57))
    if amp:
        tex=n.new('ShaderNodeTexCoord');tex.location=(-1020,150)
        noise=n.new('ShaderNodeTexNoise');noise.location=(-790,150)
        noise.inputs['Scale'].default_value=scale
        noise.inputs['Detail'].default_value=2.5
        bump=n.new('ShaderNodeBump');bump.location=(-435,-50)
        bump.inputs['Strength'].default_value=amp
        bump.inputs['Distance'].default_value=.009
        for a,b in [(tex.outputs['Object'],noise.inputs['Vector']),(noise.outputs['Fac'],bump.inputs['Height']),(bump.outputs['Normal'],bs.inputs['Normal'])]:
            m.node_tree.links.new(a,b)
    return m
cer=surface('Ivory   /   glazed ceramic',(.84,.732,.596),.179,0,.26,.108,6,.12)
ti=surface('Titanium   /   turned',(.414,.394,.364),.376,1,0,0,62,.32)
rim=surface('Titanium   /   satin collar',(.56,.528,.49),.335,1,0,0,90,.16)
gleam=surface('Titanium   /   polished bevel',(.55,.53,.49),.175,1)
def clamp(x): return np.clip(x,0,1)
def fade(x):
    k=clamp(x);return k*k*(3-2*k)
def G(x):return exp(-x*x)
def ring(a,rx,ry,z):
    return np.stack(np.broadcast_arrays(rx*cos(a),ry*sin(a),z),axis=-1)
def revolved(name,rows,mat,bevels=()):
    arr=np.array(rows,dtype='float64')
    nr,na,_=arr.shape
    verts=arr.reshape((-1,3)).tolist()
    verts.append(arr[0].mean(axis=0).tolist());verts.append(arr[-1].mean(axis=0).tolist())
    # All rings increase in Z, counter-clockwise viewed from above.
    a=np.arange((nr-1)*na)
    b=a+1-(a%na==na-1)*na
    faces=np.stack([a,b,b+na,a+na],axis=1).tolist()
    faces.extend([(nr*na,(i+1)%na,i) for i in range(na)])
    faces.extend([(nr*na+1,(nr-1)*na+i,(nr-1)*na+(i+1)%na) for i in range(na)])
    me=bpy.data.meshes.new(name)
    me.from_pydata(verts,[],faces)
    assert not me.validate(verbose=True),name
    me.update()
    me.polygons.foreach_set('use_smooth',np.ones(len(me.polygons),dtype=bool))
    obj=new(name,me,parts);obj.parent=axis
    me.materials.append(mat)
    if bevels:
        me.materials.append(gleam)
        indices=np.zeros(len(me.polygons),dtype=np.int32)
        for i in bevels:indices[i*na:(i+1)*na]=1
        me.polygons.foreach_set('material_index',indices)
    bm=bmesh.new();bm.from_mesh(me)
    assert all(e.is_manifold and e.is_contiguous for e in bm.edges),name
    assert min(f.calc_area() for f in bm.faces)>1e-10
    volume=bm.calc_volume(signed=True)
    assert volume>0
    bm.free()
    print("MESH",name,len(verts),len(faces),"volume",round(volume,3),flush=True)
    return obj
def angles(n): return 2*pi*np.arange(n)/n

# Rounded asymmetric perimeter, secondary ridges, grooves and fossae.
def anatomy(u,v):
    # Main mesiodistal fissure with a subtle dogleg through the central pit
    line=.035-.093*sin(4.05*u+.6)+.036*sin(8*u-.3)+.014*sin(19*u)
    split=-.105+.14*v+.05*sin(6.6*v-.55)+.05*cos(v*3)
    f=v-line; g=u-split
    crown=5.56 + .10*u + .14*v
    # Four distinct enamel cusps
    for i,(x,y,wx,wy,h) in enumerate([
        (-.59,-.523,.406,.451,1.50),(.475,-.58,.458,.425,1.87),
        (-.633,.443,.455,.481,1.682),(.49,.56,.45,.428,1.645)]):
        X=u-x;Y=v-y
        sl=[.14,-.27,-.23,.20][i]
        dx=(X+sl*Y)/wx;dy=Y/wy
        q=dx*dx+dy*dy
        crown+=h*(.68*exp(-q)+.32*exp(-2.90*q))
        # triangular ridge running inward
        d=(X*y-Y*x)/sqrt(x*x+y*y)
        l=(X*x+Y*y)/sqrt(x*x+y*y)
        crown+=.31*G((d+.027*sin(l*12))/.131)*G((l+.335)/.258)
        crown-=.073*G((d+.164-.025*sin(l*10))/.067)*G((l+.47)/.19)
        crown+=.044*G((d-.215)/.054)*G((l+.32)/.16)
    crown+=.61*G((abs(u)-.805)/.21)*G((v+.025)/.38)
    crown+=.20*G((abs(v)-.80)/.19)*G(u/.58)
    crown-=.255*G(f/.145)*G(u/.721)+.163*G(f/.033)*G(u/.602)
    crown-=.16*G(g/.157)*G(v/.69)+.122*G(g/.037)*G(v/.63)
    for x,y in [(-.073,-.005),(.61,-.02),(-.676,.05)]:
        crown-=.183*G((u-x)/.087)*G((v-y)/.085)
    for x,y,k in [(.57,-.052,.68),(.62,-.05,-1.23),(-.65,.057,-.64),(-.64,.06,1.14),(.115,-.093,-1.21),(-.326,.115,-.97)]:
        d=((u-x)-k*(v-y)+.34*(v-y)**2)
        crown-=.083*G(d/.041)*G((v-y)/.182)
    crown+=.041*sin(13*u+5*v)*sin(11*v+2*u)*exp(-.56*(u**2+v**2))
    crown+=.018*sin(19*u-8*v+.45)*sin(18*v+6*u)*exp(-1.3*(u**2+v**2))
    crown += .796*G((u+.013)/.244)*G((v-.624)/.233)
    crown += .123*G((u+.127)/.183)*G((v+.633)/.19)
    return crown
a=angles(256)
ca=cos(a);sa=sin(a)
edge=1/(abs(ca)**3.0+abs(sa)**3.0)**(1/3.)
u=ca*edge;v=sa*edge
def plan(u,v):
    x=4.41*u*(1-.055*v-.035*v*v+.02*u) + .38+.13*v
    y=3.99*v*(1-.03*u+.02*v)+.14*u-.12
    return x,y
def contour(t):
    x,y=plan(t*u,t*v)
    z=anatomy(t*u,t*v)
    return x,y,z
def sculpt(t):
    # t is height fraction along axial walls
    front=fade((-v-.46)*2.5);rear=fade((v-.48)*2.5)
    sides=fade((abs(u)-.55)*2.8)
    d=u+.118+.038*t+.032*sin(4.6*t+.6)
    w=.065+.084*(1-t)
    frontcut=.141*G(d/w)+.132*G(d/.246)
    backcut=.128*G((u-.05+.17*t)/.102)+.058*G((u-.04+.13*t)/.293)
    sidecut=.222*G((v-.085+.042*t)/.135)
    shape=-(front*frontcut+rear*backcut+sides*sidecut)*fade((t-.05)/.71)
    shape+=.047*sin(7*a+.62*sin(t*4.4))*sin(pi*t)**2
    shape+=.024*sin(15*a+.8*t)*sin(pi*t)
    shape+=.037*G((u-.395-.048*sin(5*t))/.183)*front*sin(pi*t)
    shape+=.089*G((u-.561+.059*t)/.178)*front*fade(t/.625)
    shape+=.063*G((u+.581+.046*t)/.191)*front*fade(t/.685)
    shape+=.087*G((v-.521+.027*t)/.205)*sides*fade(t/.625)
    shape+=.008*sin(27*a+.975*sin(3*t))*sin(pi*t)**2
    return shape
def wall(t):
    # Latitude interpolated from the round shoulder to greatest convexity
    xn,yn=plan(u,v)
    e=1-(1-t)**2.21
    s=sculpt(t)
    dr=.089*sin(pi*t)**2
    x=(1-e)*2.46*ca+e*xn+ca*(s+dr)
    y=(1-e)*2.46*sa+e*yn+sa*(s+dr)
    z=.05+3.68*t+.12*sin(2*a+.5)*t+.12*cos(3*a)*t
    return np.stack([x,y,z],axis=-1)
rows=[ring(a,r,r,h) for r,h in [(.24,-.05),(1.72,-.05),(2.28,-.05),(2.38,-.04),(2.425,-.014),(2.45,.025)]]
rows.extend(wall(t) for t in np.linspace(0,1,42))
def top(r):
    x,y,z=contour(r)
    s=sculpt(1)*fade((r-.60)/.4)
    return np.stack([x+s*ca,y+s*sa,z],axis=-1)
r0=.86
p0=wall(1);p1=top(r0)
m0=(wall(1)-wall(.999))/.001*.89
m1=(top(r0-.001)-top(r0))/.001*.332
for h in np.linspace(0,1,31)[1:-1]:
    rows.append((1+2*h**3-3*h**2)*p0+(h**3-2*h**2+h)*m0+(3*h**2-2*h**3)*p1+(h**3-h**2)*m1)
rows.extend(top(r) for r in np.linspace(r0,.008,94))
crown=revolved("01   /   Crown",rows,cer)
sub=crown.modifiers.new("Surface refinement",'SUBSURF')
sub.levels=1;sub.render_levels=1;sub.show_only_control_edges=True
# Exterior collar. Separate from threaded shank.
a=angles(144)
profile=[(.12,-1.69),(1.85,-1.69),(2.18,-1.69),(2.285,-1.686),
 (2.332,-1.675),(2.354,-1.647),(2.358,-1.619),(2.36,-1.578),
 (2.36,-1.55),(2.349,-1.527),(2.346,-1.48),(2.345,-1.467),
 (2.352,-.45),(2.358,-.37),(2.365,-.345),(2.366,-.31),
 (2.363,-.289),(2.353,-.277),(2.33,-.265),(2.32,-.248),
 (2.335,-.232),(2.389,-.20),(2.412,-.155),(2.417,-.079),
 (2.407,-.059),(2.386,-.042),(2.13,-.032),(.1,-.032)]
collar=revolved("02   /   Collar",[ring(a,r,r,z) for r,z in profile],rim,(4,5,6,9,13,14,16,19,21,24))
sub=collar.modifiers.new("Collar bevels",'SUBSURF')
sub.levels=1;sub.render_levels=2;sub.show_only_control_edges=True
# Variable depth tapered helical ridge with radiused crests and cutaways.
a=angles(144)
def thread(z):
    depth=-z-1.66
    turn=depth+a/(pi*2)+.32*max(depth-10,0)**2
    ph=(turn+.497)%1-.5
    k=abs(ph)/np.where(ph>0,.233,.31)
    k=clamp(k)
    tooth=(1-k)**1.85*(1+1.85*k*exp(-k*7))
    tooth=.81*tooth+.19*(1-fade(k))
    fade_in=fade((depth-.055)/.83)
    fade_out=fade((12.89-depth)/.98)*(1-.59*fade((depth-10)/2.29))
    t=clamp(depth/12.88)
    core=2.025-.35*t-.225*t*t-.176*fade((depth-10)/3)
    r=core+.44*fade_in*fade_out*tooth
    r+=.095*(1-fade((depth-.10)/.28))
    # Three broad reliefs at the apex. Smooth minima at their shoulders.
    arc=3*(a+.172*depth+.20)
    flute=exp(-2.2*(1-cos(arc)))
    r-=(.235+.23*tooth*fade_out)*flute*fade((depth-8.6)/2.92)*(1-fade((depth-11.65)/1.24))
    return r
rows=[ring(a,r,r,z) for r,z in [(.14,-15.23),(.47,-15.205),(.735,-15.14),(.945,-15.012),(1.095,-14.88),(1.206,-14.74),(1.254,-14.63)]]
for z in np.linspace(-14.55,-1.68,935):
    r=thread(z);rows.append(ring(a,r,r,z))
rows.extend(ring(a,r,r,z) for r,z in [(2.10,-1.67),(2.03,-1.65),(.11,-1.65)])
implant=revolved("03   /   Implant   •   continuous thread",rows,ti)
sub=implant.modifiers.new("Machined radii",'SUBSURF')
sub.levels=0;sub.render_levels=1;sub.show_only_control_edges=True

# Neutral review lighting. No images, external plug-ins or animation required.
world=bpy.data.worlds.new("Graphite")
sc.world=world;world.use_nodes=True
world.node_tree.nodes.get('Background').inputs[0].default_value=(.003,.0035,.0045,1)
def aim(o,target,roll=0):
    o.rotation_euler=((Vector(target)-o.location).to_track_quat('-Z','Y').to_matrix()@Matrix.Rotation(math.radians(roll),3,'Z')).to_euler()
def soft(name,loc,at,w,h,power,c=(1.,1.,1.)):
    data=bpy.data.lights.new(name,'AREA')
    o=new(name,data,studio)
    data.energy=power;data.color=c;data.shape='RECTANGLE';data.size=w;data.size_y=h
    o.location=loc;aim(o,at)
    return o
soft('01   /   Tall softbox',(-12,-7,11),(0,0,1),2.3,17,1020,(1,.948,.884))
soft('02   /   Warm edge',(9,2,2),(0,0,1),3.85,24,3580,(1,.91,.816))
soft('03   /   Reflection strip',(-8,4,4),(0,0,-2),2.,24,1390,(.845,.91,1))
soft('04   /   Top light',(0,4,16),(0,0,0),11,1.85,1210,(1.,.96,.925))
soft('05   /   Fill',(6,-15,6),(0,0,1),9,15,289,(.88,.92,1.))
soft('06   /   Lower strip',(9,-5,-11),(0,0,-9),1.45,16,270,(.91,.944,1.))
soft('07   /   Shoulder edge',(-7,-3,-5),(0,0,-6),.67,14,148,(1.0,.925,.856))
soft('08   /   Cap glint',(0,-9,13),(0,0,5),.8,8,340,(1.,.945,.84))
soft('09   /   Apex',(-2,6,-14),(0,0,-10),5.5,3.8,540,(.86,.905,1.0))
soft('10   /   Line',(13,-2,6),(0,0,4),.67,13,495,(1.,.977,.86))
soft("11   /   Ceramic edge",(6,-4,1),(0,0,3),.19,7,66,(1.,.945,.84))
def camera(name,elev,azimuth,roll,zmid,span):
    data=bpy.data.cameras.new(name)
    o=new(name,data,cams)
    elev=math.radians(elev);azimuth=math.radians(azimuth)
    target=Vector((0,0,zmid))
    o.location=target+Vector((cos(elev)*sin(azimuth),-cos(elev)*cos(azimuth),sin(elev)))*55
    data.type='ORTHO';data.ortho_scale=span;data.clip_end=160
    aim(o,target,roll)
    return o
cover=camera("01   /   Cover",11,7,22.2,-3.3,25.9)
macro=camera("02   /   Ceramic",16,27,15,2.4,13.4)
table=camera("03   /   Occlusal",84,-9,0,3.8,12.5)
back=camera("04   /   Reverse",26,152,-12,1,16.)
wide=camera("05   /   Wide frame",11,7,22.2,-3.3,45.9)
detail=camera("06   /   Three-quarter",42,-31,-21,2.77,13.55)
sc.camera=wide
sc.view_settings.view_transform='AgX'
sc.view_settings.look='AgX - Medium High Contrast'
sc.render.image_settings.color_mode='RGB'
sc.render.use_persistent_data=True
sc.render.filepath='//frames/Trident_####'
sc['Model note']='Artistic visualization only. No patient scan or production CAD. Reference: Trident cover.'
sc['Preview']='Cameras 01 to 04 are for model inspection. Camera 05 is the landscape master.'
for o in bpy.context.view_layer.objects: o.select_set(False)
axis.select_set(True);bpy.context.view_layer.objects.active=axis
for screen in bpy.data.screens:
    for area in screen.areas:
        if area.type=='VIEW_3D':
            sp=area.spaces.active
            sp.region_3d.view_distance=37
            sp.region_3d.view_location=(0,0,-3.3)
            sp.region_3d.view_rotation=cover.rotation_euler.to_quaternion()
            sp.region_3d.view_perspective='ORTHO'
            sp.overlay.show_extras=False
            sp.overlay.show_floor=False;sp.overlay.show_axis_x=False;sp.overlay.show_axis_y=False
            sp.shading.color_type='MATERIAL'
            sp.shading.show_cavity=True
            sp.shading.cavity_type='WORLD'
            sp.overlay.show_cursor=False;sp.overlay.show_relationship_lines=False
            sp.clip_end=300.
def review(cam,w,h,samples,name):
    sc.camera=cam
    sc.render.resolution_percentage=100
    sc.render.resolution_x=w;sc.render.resolution_y=h
    sc.render.use_overwrite=True
    sc.render.image_settings.color_depth='8'
    sc.cycles.samples=samples
    sc.cycles.use_adaptive_sampling=False
    sc.render.filepath=str(root/(name+'.png'))
    bpy.ops.render.render(write_still=True)
    print("REVIEW",name,flush=True)
# Save a self-contained, editable scene before the review overrides.
sc.render.resolution_x=3840;sc.render.resolution_y=2160
sc.render.resolution_percentage=100
sc.frame_set(1)
bpy.context.view_layer.update()
if '--save' in sys.argv:
    dst=root/'Trident-Crown-v01.blend'
    if dst.exists(): raise FileExistsError('Refusing to overwrite an existing master')
    bpy.ops.wm.save_as_mainfile(filepath=str(dst),relative_remap=False,compress=True)
if '--preview' in sys.argv:
    (root/'preview').mkdir(exist_ok=True)
    review(cover,1296,1728,42,'preview/Trident-01')
    review(macro,1420,1420,32,'preview/Trident-02')
    review(detail,1180,1180,32,'preview/Trident-03')
    # Reduce the overhead light for the top view to show the relief.
    for o in studio.objects:
        if o.name.startswith(('04','08','02')): o.data.energy*=.28
    review(table,1120,1120,32,'preview/Trident-04')
    review(back,1100,1100,32,'preview/Trident-05')

"""TRIDENT - material study. Use Blender 4.5 on an untouched copy of Trident-Crown-v01.blend.
Run with --save to write a new master or --proofs to render the look-development plates.
No external textures. Distances below are scaled for this particular mesh.
"""
import bpy, math, sys, os, numpy as np, time
from pathlib import Path
from mathutils import Vector, Matrix
from numpy import exp, sin, cos, sqrt
root=Path(bpy.data.filepath).parent
assert Path(bpy.data.filepath).name=='Trident-Crown-v01.blend'
sc=bpy.context.scene
bpy.context.preferences.filepaths.save_version=0
crown,collar,thread=sorted((o for o in sc.objects if o.type=='MESH'),key=lambda o:o.name)
axis=crown.parent
cameras=sorted([o for o in sc.objects if o.type=='CAMERA'],key=lambda o:o.name)
cover,macro,table,back,wide,detail=cameras
proc=bpy.context.preferences.addons['cycles'].preferences
proc.refresh_devices()
print("DEVICE",proc.compute_device_type,[d.name for d in proc.devices if d.use], flush=True)
def points(obj):
    co=np.empty(len(obj.data.vertices)*3,dtype=np.float32)
    obj.data.vertices.foreach_get('co',co)
    return co.reshape(-1,3).T
def weight(ob,name,values):
    layer=ob.data.attributes.new(name=name,type='FLOAT',domain='POINT')
    layer.data.foreach_set("value",np.ascontiguousarray(np.clip(values,0.,1.),dtype=np.float32))
    ob.data.update()
def fade(x):
    k=np.clip(x,0.,1.)
    return k*k*(3-2*k)
def G(x):
    return exp(-x*x)
# Reproject the original occlusal landmarks into material coordinates.
# Only scalar point attributes are written. Mesh positions never change.
x,y,z=points(crown)
u=x/4.41
for _ in range(5):
    v=(y-.14*u+.12)/(3.99*(1-.03*u+.02*(y/4)))
    u=(x-.38-.13*v)/(4.41*(1-.055*v-.035*v*v+.02*u))
f=v-(.035-.093*sin(4.05*u+.6)+.036*sin(8*u-.3)+.014*sin(19*u))
g=u-(-.105+.14*v+.05*sin(6.6*v-.55)+.05*cos(v*3))
pit=np.zeros_like(f)
for a,b in [(-.073,-.005),(.61,-.02),(-.676,.05)]:
    pit+=G((u-a)/.10)*G((v-b)/.09)
fossa=fade((z-3.85)/.64)*fade((6.57-z)/1.62)*G((u/.79)**2)*G((v/.711)**2)
detail_mask=.84*G((f+.005*sin(45*u))/.016)*G((u/.628)**2)+.63*G(g/.018)*G((v/.518)**2)
for a,b,k in [(.57,-.052,.68),(.62,-.05,-1.23),(-.65,.057,-.64),(-.64,.06,1.14),(.115,-.093,-1.21),(-.326,.115,-.97)]:
    detail_mask+=.51*G(((u-a)-k*(v-b)+.34*(v-b)**2)/.015)*G((v-b)/.13)
grooves=(detail_mask+.24*pit)*fade((z-4.1)/.45)*fade((6.10-z)/.64)
ochre=(.50*G(f/.139)*G(u/.62)+.36*G(g/.14)*G(v/.49)+.48*pit)*fossa
streak=.033*cos(x*2.7+.3*sin(3*y)+.36*z)+.039*sin(y*3+1.4*x+z*.44)
gradient=fade((z+.22+streak*4)/7.32)
# Cool translucent edge vs warm core
weight(crown,'T01 Enamel',gradient)
weight(crown,'T02 Honey',np.clip(.47*fossa+.31*ochre,0,1))
weight(crown,'T03 Fissures',grooves)
weight(crown,'T04 Tips',fade((z-5.22)/1.98))
tx,ty,tz=points(thread)
d=-tz-1.66
a=np.arctan2(ty,tx)
phase=d+a/math.tau+.32*np.maximum(d-10,0)**2
crest=(phase+.497)%1-.5
weight(thread,'T05 Turned lands',G(crest/.078)*fade((d-.05)/.75)*fade((12.87-d)/1.10))
# Node graph authoring utilities
class Finish:
    def __init__(self,title,c):
        self.m=bpy.data.materials.new(title)
        self.m.diffuse_color=(*c,1)
        self.m.use_nodes=True
        self.t=self.m.node_tree
        self.t.nodes.clear()
        out=self.node('ShaderNodeOutputMaterial','Surface',1670,330)
        self.bs=self.node('ShaderNodeBsdfPrincipled','Finish',1300,330)
        self.link(self.bs.outputs[0],out.inputs[0])
        self.uv=self.node('ShaderNodeTexCoord','Attached to part',-1660,-180).outputs['Object']
        self.set('Base Color',(*c,1))
    def node(self,key,label,x,y):
        n=self.t.nodes.new(key)
        n.label=label;n.name=label
        n.location=(x,y)
        n.width=188
        return n
    def link(self,v,s):
        if isinstance(v,bpy.types.NodeSocket): self.t.links.new(v,s)
        else:s.default_value=v
    def set(self,k,v):
        self.link(v,self.bs.inputs[k])
    def mask(self,name,x,y):
        n=self.node('ShaderNodeAttribute',name,x,y)
        n.attribute_name=name
        return n.outputs['Fac']
    def map(self,src,title,x,y,lo,hi,a=0,b=1):
        n=self.node('ShaderNodeMapRange',title,x,y)
        n.clamp=True
        for i,k in enumerate([src,a,b,lo,hi]):self.link(k,n.inputs[i])
        return n.outputs[0]
    def mul(self,a,b,title,x,y):
        n=self.node('ShaderNodeMath',title,x,y)
        n.operation='MULTIPLY'
        self.link(a,n.inputs[0]);self.link(b,n.inputs[1])
        return n.outputs[0]
    def mix(self,fac,a,b,title,x,y,mode='MIX'):
        n=self.node('ShaderNodeMixRGB',title,x,y)
        n.blend_type=mode
        for i,k in enumerate([fac,a,b]):
            if isinstance(k,tuple) and len(k)==3:k=(*k,1)
            self.link(k,n.inputs[i])
        return n.outputs[0]
    def ramp(self,src,title,x,y,stops):
        n=self.node('ShaderNodeValToRGB',title,x,y)
        n.width=245
        ramp=n.color_ramp;ramp.interpolation='EASE'
        ramp.elements.remove(ramp.elements[1])
        for i,(p,c) in enumerate(stops):
            el=ramp.elements.new(p) if i else ramp.elements[0]
            el.position=p;el.color=(*c,1)
        self.link(src,n.inputs[0]);return n.outputs[0]
    def scale(self,scale,title,x,y):
        n=self.node('ShaderNodeVectorMath',title,x,y)
        n.operation='MULTIPLY'
        self.link(self.uv,n.inputs[0]);self.link(scale,n.inputs[1])
        return n.outputs[0]
    def noise(self,scale,octaves,rough,title,x,y,uv=None,warp=0):
        n=self.node('ShaderNodeTexNoise',title,x,y)
        self.link(uv if uv is not None else self.uv,n.inputs['Vector'])
        for k,v in [('Scale',scale),('Detail',octaves),('Roughness',rough),('Distortion',warp)]:self.link(v,n.inputs[k])
        return n.outputs[0]
    def bump(self,h,dist,strength,title,x,y,normal=None):
        n=self.node('ShaderNodeBump',title,x,y)
        self.link(h,n.inputs['Height']);self.link(dist,n.inputs['Distance']);self.link(strength,n.inputs['Strength'])
        if normal is not None:self.link(normal,n.inputs['Normal'])
        return n.outputs[0]
    def anisotropy(self,f):
        t=self.node('ShaderNodeTangent','Around spindle',930,-540)
        t.direction_type='RADIAL';t.axis='Z'
        self.set('Tangent',t.outputs[0]);self.set(next(i.name for i in self.bs.inputs if i.name.startswith('Anisotropic') and 'Rotation' not in i.name),f)
    def done(self):
        for n in self.t.nodes:n.select=False
        self.t.nodes.active=self.bs
        return self.m

def ceramic():
    s=Finish('01   /   Ceramic   •   ivory glaze',(.77,.655,.45))
    s.m.roughness=.15
    enamel=s.mask('T01 Enamel',-1610,1010)
    honey=s.mask('T02 Honey',-1020,1260)
    fissure=s.mask('T03 Fissures',-840,1610)
    tips=s.mask('T04 Tips',260,90)
    tissue=s.ramp(enamel,'Enamel over warm core',-1300,1060,[
        (0,(.689,.464,.249)),(.29,(.775,.605,.36)),(.6,(.802,.676,.487)),(.845,(.760,.696,.577)),(1,(.694,.695,.702))])
    patches=s.noise(.82,3,.54,'Hand layering',-1270,610,warp=.36)
    tint=s.map(patches,'Cloud amplitude',-971,641,.0,.28,.25,.765)
    body=s.mix(tint,tissue,(.761,.715,.673),'Body variation',-689,803)
    pocket=s.mix(honey,body,(.63,.412,.192),'Fossa color',-417,997)
    dry=s.noise(10.2,2,.56,'Localized pigment',-1270,1645)
    pigment=s.map(dry,'Stain strength',-982,1980,.26,.68,.295,.695)
    shade=s.mul(fissure,pigment,'Fired-in details',-390,1501)
    final=s.mix(shade,pocket,(.296,.138,.042),'Occlusal tint',-108,1160)
    # Low-amplitude variation beneath the clear glaze
    rods=s.scale((2.36,2.29,.70),'Vertical grain',-1290,-50)
    grain=s.noise(1.37,3,.55,'Mineral variation',-955,-62,uv=rods,warp=.151)
    value=s.map(grain,'Variation limit',-610,127,.923,1.043,.205,.824)
    s.set('Base Color',s.mix(1.,final,value,'Enamel color',579,800,'MULTIPLY'))
    s.set('IOR',1.525);s.set('Specular IOR Level',.485)
    s.set('Subsurface Weight',.534)
    s.bs.subsurface_method='RANDOM_WALK'
    s.set('Subsurface Scale',s.map(tips,'Optical depth',732,245,.87,1.42))
    s.set('Subsurface Radius',(1.,.778,.511))
    s.set('Transmission Weight',.038)
    s.set('Coat Weight',.387);s.set('Coat IOR',1.47)
    s.set('Roughness',s.map(grain,'Porcelain gloss',405,496,.087,.151,.22,.76))
    pol=s.noise(5.85,3.3,.52,'Glaze breakup',-928,-531,warp=.105)
    s.set('Coat Roughness',s.map(pol,'Gloss variation',358,-130,.043,.089,.243,.725))
    w=s.noise(1.81,2.9,.53,'Polished ripples',-900,-1020,warp=.137)
    pores=s.noise(25.1,2.15,.54,'Glaze microfinish',-580,-1492)
    a=s.bump(w,.044,.792,'Long waves',-282,-714)
    b=s.bump(pol,.018,.546,'Orange peel',78,-706,a)
    c=s.bump(pores,.0036,.247,'Micro variation',483,-753,b)
    s.set('Normal',c);s.set('Coat Normal',c)
    return s.done()

def metal_collar(edge=False,gold=False):
    if gold:c=(.9,.65,.262)
    else:c=(.556,.561,.573) if edge else (.392,.427,.473)
    s=Finish('04   /   Bright bevel' if edge else ('05   /   Champagne collar' if gold else '02   /   Turned titanium'),c)
    s.set('Metallic',1);s.anisotropy(.20 if edge else .41)
    s.m.metallic=1;s.m.roughness=.163
    brush=s.scale((.64,.64,82.),'Lathe axis',-1230,510)
    lines=s.noise(1.0,2.2,.485,'Tool finish',-903,480,uv=brush)
    pits=s.noise(92.,1.4,.5,'Fine polish',-901,-204)
    flat=s.map(lines,'Silver sheen',-325,755,.78,1.08,.14,.83)
    s.set('Base Color',s.mix(1,c,flat,'Polish bands',308,557,'MULTIPLY'))
    s.set('Roughness',s.map(lines,'Microscratches',279,189,.067 if edge else .105,.14 if edge else .223,.188,.84))
    a=s.bump(lines,.0014,.115 if edge else .186,'Fine lathe marks',-236,-130)
    b=s.bump(pits,.0009,.121,'Burnish',236,-176,a)
    s.set('Normal',b)
    return s.done()
def titanium():
    s=Finish('03   /   Dark titanium   •   blasted',(.225,.227,.232))
    s.m.metallic=.9;s.m.roughness=.52
    s.set('Metallic',.91)
    s.anisotropy(.13)
    lands=s.mask('T05 Turned lands',-443,1020)
    field=s.noise(3.68,3.1,.62,'Blasted surface',-903,904)
    grains=s.noise(30.,2.24,.60,'Grit',-936,385)
    fine=s.noise(70.,1.3,.56,'Fine etch',-930,-93)
    machining=s.scale((1.0,1.0,39.),'Radial cut',-1250,-603)
    marks=s.noise(1.0,1.45,.49,'Feed marks',-928,-600,uv=machining)
    mask=s.mix(.74,field,grains,'Granulation',-505,487)
    patina=s.ramp(mask,'Titanium finish',-151,777,[(.18,(.053,.056,.067)),(.5,(.147,.148,.166)),(.78,(.426,.429,.452))])
    boost=s.mul(lands,.63,'Edge polish',-35,1158)
    base=s.mix(boost,patina,(.342,.345,.359),'Machined lands',492,805)
    s.set('Base Color',base)
    frost=s.map(grains,'Diffusion',-228,302,.272,.657,.22,.786)
    s.set('Roughness',s.mix(boost,frost,(.25,.25,.25),'Crest contrast',455,355))
    a=s.bump(marks,.0093,.57,'Tool lines',-456,-648)
    b=s.bump(grains,.015,.565,'Shot peening',-88,-192,a)
    c=s.bump(fine,.006,.47,'Etch',350,-184,b)
    s.set('Normal',c)
    return s.done()
crown.data.materials[0]=ceramic()
collar.data.materials[0]=metal_collar()
collar.data.materials[1]=metal_collar(edge=True)
thread.data.materials[0]=titanium()

def proof(cam,w,h,samples,name):
    sc.camera=cam
    sc.render.resolution_percentage=100
    sc.render.resolution_x=w;sc.render.resolution_y=h
    sc.render.use_overwrite=True
    sc.render.image_settings.color_depth='8'
    sc.cycles.samples=samples
    sc.cycles.use_adaptive_sampling=False
    sc.render.filepath=str(root/(name+'.png'))
    t0=time.monotonic()
    bpy.ops.render.render(write_still=True)
    print("REVIEW",name,round(time.monotonic()-t0,2),flush=True)

# Calibrated against the supplied macro photos. Only light cards,
# with a low-level reflection card for the lower tip.
studio=next(c for c in sc.collection.children if c.name.startswith('02'))
def place(o,target,roll=0):
    o.rotation_euler=((Vector(target)-o.location).to_track_quat('-Z','Y').to_matrix()@Matrix.Rotation(math.radians(roll),3,'Z')).to_euler()
def soft(name,loc,at,w,h,power,c=(1.,1.,1.),roll=0,reflect=False):
    data=bpy.data.lights.new(name,'AREA');o=bpy.data.objects.new(name,data)
    studio.objects.link(o)
    data.energy=power;data.color=c;data.shape='RECTANGLE';data.size=w;data.size_y=h
    o.location=loc;place(o,at,roll)
    if reflect:o.visible_diffuse=False
    return o
def lighting():
    for o in list(studio.objects):
        if o.type=='LIGHT': bpy.data.objects.remove(o,do_unlink=True)
    cool=(.814,.91,1.)
    warm=(1.,.945,.873)
    sc.view_settings.exposure=.225
    soft('L1 | Key',(-10.25,-11.15,7.15),(0,0,3.8),4.8,3.93,1515,(.961,.987,1.),31)
    soft('L2 | Glaze',(8.22,-9.6,6),(0,0,3),3.93,3.56,716,(.976,.992,1),12)
    soft('L3 | Top',(-2,3,14),(0,0,0),9,1.85,777,(1.,.982,.943),-17)
    soft('L4 | Strip',(10,5,3),(0,0,2),2.1,19,2940,warm,6)
    soft('L5 | Edge',(-9,2,1),(0,0,1),1.56,17,648,cool,-3)
    fill=soft('L6 | Base fill',(-3,-14,-4),(0,0,2),10.2,10.6,482,warm)
    fill.visible_glossy=False
    soft('L7 | Metal',(-9,-6,-8),(0,0,-8),.9,14,174,(.625,.884,1.))
    soft('L8 | Hairline',(6,-6,-7),(0,0,-10),1.35,15,175,cool)
    soft('L9 | Apex',(-2,6,-14),(0,0,-10),5.5,3.8,555,cool)
    soft('L10 | Crown',(-2,-6.,12),(0,0,5),1.7,3.7,295,(.965,.99,1),14,True)
    soft('L11 | Rear',(-1,11,8),(0,0,3),6.5,1.9,696,(1,.949,.91),18)
    soft('L12 | Band',(7,-5,1),(0,0,4),.51,7.75,74,(1.,.96,.89),-10)
    soft('L13 | Collar',(1,0,-13),(0,0,-9),4,5,58,cool)
    soft('L14 | Base reflection',(-4.2,-9,-.9),(0,0,-1),2.6,9,71,(.655,.911,1.),12,True)
    soft('L15 | Kick',(3,5,-12),(0,0,-12),1.25,8,186,(.732,.88,1.))
    soft('L16 | Heel',(-4,-7,-17),(0,0,-14),1.5,6.1,120,(.88,.912,1.),26)
lighting()
def inspection(name,el,az,roll,zmid,span):
    data=bpy.data.cameras.new(name)
    cam=bpy.data.objects.new(name,data)
    next(c for c in sc.collection.children if c.name.startswith('03')).objects.link(cam)
    el,az=math.radians(el),math.radians(az)
    target=Vector((0,0,zmid))
    cam.location=target+Vector((math.cos(el)*math.sin(az),-math.cos(el)*math.cos(az),math.sin(el)))*55
    data.type='ORTHO';data.ortho_scale=span;data.clip_end=160
    place(cam,target,roll)
    return cam
mt=inspection('07   /   Shoulder detail',10,20,20,-2.16,9.25)
gl=inspection('08   /   Glaze',33,6,24,3.25,12.35)

# Additional finishes stay local, including when not assigned to a mesh.
neutral=crown.data.materials[0]
silver=collar.data.materials[0]
champagne=metal_collar(gold=True)
champagne.use_fake_user=True
caramel=neutral.copy()
caramel.name='06   /   Ceramic   •   warm MOV'
caramel.diffuse_color=(.695,.468,.282,1)
caramel.use_fake_user=True
for stop,rgb in zip(caramel.node_tree.nodes['Enamel over warm core'].color_ramp.elements,[
    (.518,.236,.093),(.628,.321,.159),(.723,.436,.272),(.726,.548,.423),(.683,.615,.576)]):
    stop.color=(*rgb,1.)
caramel.node_tree.nodes['Fossa color'].inputs[2].default_value=(.51,.251,.075,1)
caramel.node_tree.nodes['Body variation'].inputs[2].default_value=(.852,.586,.401,1)
caramel.node_tree.nodes['Finish'].inputs['Subsurface Weight'].default_value=.56
# Keep the node tree legible and label groups by operation.
for mat in [neutral,caramel,silver,champagne,collar.data.materials[1],thread.data.materials[0]]:
    for n in mat.node_tree.nodes:
        if n.type in ('BUMP','TEX_NOISE'):
            n.use_custom_color=True;n.color=(.18,.27,.325)
        if n.type=='ATTRIBUTE':
            n.use_custom_color=True;n.color=(.262,.19,.3)
        if n.type=='VALTORGB':
            n.use_custom_color=True;n.color=(.264,.226,.166)
        if n.type=='BSDF_PRINCIPLED': n.width=248
        if n.type=='TANGENT': n.location.y=-850
    if mat in (neutral,caramel):
        nodes=mat.node_tree.nodes
        nodes['T04 Tips'].location=(261,24)
        nodes['Gloss variation'].location=(582,-284)
        nodes['Micro variation'].location=(582,-772)
        nodes['Porcelain gloss'].location=(397,390)
        nodes['Optical depth'].location=(902,117)
        nodes['Body variation'].location=(-675,858)
        nodes['T03 Fissures'].location=(-692,1614)
        nodes['Stain strength'].location=(-987,1740)
        nodes['Fired-in details'].location=(-413,1550)
        nodes['Fossa color'].location=(-387,1043)
        nodes['Glaze breakup'].location=(-914,-595)
        nodes['Polished ripples'].location=(-914,-1198)
for mat in list(bpy.data.materials):
    if not mat.users and not mat.use_fake_user:bpy.data.materials.remove(mat)
for light in list(bpy.data.lights):
    if not light.users:bpy.data.lights.remove(light)
for m in [neutral,silver,collar.data.materials[1],thread.data.materials[0]]:
    m.use_fake_user=True

sc.camera=wide
sc.render.resolution_percentage=100
sc.render.resolution_x=3840;sc.render.resolution_y=2160
sc.cycles.samples=128
sc.cycles.use_adaptive_sampling=True
sc.cycles.adaptive_threshold=.008
sc.cycles.use_denoising=True
sc.cycles.denoiser='OPENIMAGEDENOISE'
sc.render.image_settings.file_format='PNG'
sc.render.image_settings.color_mode='RGB'
sc.render.image_settings.color_depth='16'
sc.render.filepath='//frames/v02/Trident_####'
sc.render.use_overwrite=False
sc.render.use_placeholder=False
sc['Preview']='Material proof. Lens 05 full view, 07 titanium detail, 08 glaze. Additional local finishes 05 and 06.'
sc['Stage']='v02  |  Materials'
sc.frame_set(1)
bpy.context.view_layer.update()
for ob in bpy.context.view_layer.objects:ob.select_set(False)
crown.select_set(True);bpy.context.view_layer.objects.active=crown
guide=bpy.data.texts.new('TRIDENT • Материалы')
guide.write("""TRIDENT    /    02     Материалы

Камера 05 показывает весь объект, 07 — соединение и резьбу, 08 — глазурь.
Вид по умолчанию в редакторе служит для работы с геометрией. F12 запускает рендер в Cycles.
Для проверки под студийным светом в окне 3D используйте Z → Rendered.

Варианты в списке материалов
01 Crown, первый слот     01 Ceramic — основной тон, 06 Ceramic — тёплый вариант по ролику
02 Collar, первый слот    02 Turned titanium — серебристый, 05 Champagne — золотистый
Второй слот основания отвечает за полированные фаски.
Маски T01–T05 хранятся на вершинах. Микрофактура задана в локальных координатах.
Общая ось поворота — родительский объект 00. В сцене нет анимации.
Оттенки подобраны визуально для рекламы. Геометрия и материалы не предназначены для производства.
""")
def save():
    target=root/'Trident-Crown-v02.blend'
    if target.exists():raise FileExistsError('Refusing to overwrite an existing master')
    (root/'frames'/'v02').mkdir(exist_ok=True,parents=True)
    print(bpy.ops.wm.save_as_mainfile(filepath=str(target),relative_remap=False,compress=True))
def deliver():
    (root/'preview'/'v02').mkdir(exist_ok=True,parents=True)
    f='preview/v02/'
    # Keep one full-resolution 16-bit benchmark at the settings of the actual master.
    sc.render.filepath=str(root/(f+'Trident-4K.png'))
    if Path(sc.render.filepath).exists():raise FileExistsError(sc.render.filepath)
    start=time.monotonic()
    bpy.ops.render.render(write_still=True)
    print('4K TIME',round(time.monotonic()-start,2),flush=True)
    proof(cover,1620,2160,96,f+'Trident')
    proof(macro,1840,1840,100,f+'Ivory')
    proof(gl,1540,1540,84,f+'Glaze')
    proof(mt,1880,1510,96,f+'Titanium')
    proof(table,1380,1380,96,f+'Occlusal')
    proof(detail,1380,1380,84,f+'Detail')
    collar.data.materials[0]=champagne
    proof(macro,1840,1840,100,f+'Champagne')
    collar.data.materials[0]=silver
    crown.data.materials[0]=caramel
    proof(macro,1840,1840,100,f+'Warm')
    crown.data.materials[0]=neutral
if '--save' in sys.argv:save()
if '--proofs' in sys.argv:deliver()

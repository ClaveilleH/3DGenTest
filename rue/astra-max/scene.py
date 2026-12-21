"""Rue des Tilleuls. Standalone, metric Blender 4.5 game environment."""
import bpy
import math
import random
from math import sin, cos, pi, tau, sqrt
from mathutils import Vector, Matrix
from functools import lru_cache

# No dependency on selection, context, external assets or the startup scene.
bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
sc.unit_settings.system = 'METRIC'
sc.unit_settings.scale_length = 1.0
rng = random.Random(211)
X, Y, Z = (1,0,0), (0,1,0), (0,0,1)
V = Vector

def collection(name):
    col = bpy.data.collections.new(name)
    sc.collection.children.link(col)
    return col

street = collection("01 | Pavement and carriageway")
north = collection("02 | North elevation")
south = collection("03 | South elevation")
public = collection("04 | Street furniture")
green = collection("05 | Linden trees")
traffic = collection("06 | Vehicles")
market = collection("07 | Shops and terrace")
group = street

# Materials. The five wall finishes retain their exact linear albedos.
# Coloured meshes store supplementary colour in their own glTF COLOR_0.
tinted = set()
def mat(name, rgb, rough=.72, metal=0, emit=0, grain=0, tint=False, brick=False):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    m.diffuse_color = (*rgb,1)
    n = m.node_tree.nodes
    link = m.node_tree.links.new
    p = n.get("Principled BSDF")
    p.inputs['Base Color'].default_value = (*rgb,1)
    p.inputs['Roughness'].default_value = rough
    p.inputs['Metallic'].default_value = metal
    if emit:
        p.inputs['Emission Color'].default_value = (*rgb,1)
        p.inputs['Emission Strength'].default_value = emit
    if tint:
        attr=n.new("ShaderNodeVertexColor")
        attr.layer_name="Tint"
        attr.location=(-540,320)
        link(attr.outputs['Color'],p.inputs['Base Color'])
        tinted.add(m)
    if grain:
        coord=n.new('ShaderNodeTexCoord')
        coord.location=(-1200,-40)
        tex=n.new('ShaderNodeTexNoise')
        tex.location=(-900,-130)
        link(coord.outputs['Object'],tex.inputs['Vector'])
        tex.inputs['Scale'].default_value=grain
        tex.inputs['Detail'].default_value=3.0
        tex.inputs['Roughness'].default_value=.65
        bump=n.new('ShaderNodeBump')
        bump.location=(-250,-100)
        link(tex.outputs['Fac'],bump.inputs['Height'])
        bump.inputs['Distance'].default_value=.016 if grain>20 else .035
        bump.inputs['Strength'].default_value=.32 if grain>20 else .18
        link(bump.outputs['Normal'],p.inputs['Normal'])
        if brick:
            sep=n.new('ShaderNodeSeparateXYZ')
            sep.location=(-950,-480)
            link(coord.outputs['Object'],sep.inputs[0])
            add=n.new('ShaderNodeMath')
            add.operation='ADD'
            add.location=(-770,-440)
            link(sep.outputs[0],add.inputs[0])
            link(sep.outputs[1],add.inputs[1])
            uv=n.new('ShaderNodeCombineXYZ')
            uv.location=(-590,-480)
            link(add.outputs[0],uv.inputs[0])
            link(sep.outputs[2],uv.inputs[1])
            bricks=n.new('ShaderNodeTexBrick')
            bricks.location=(-360,-540)
            link(uv.outputs[0],bricks.inputs[0])
            for nm,val in [('Scale',1.),('Mortar Size',.006),('Mortar Smooth',.8),('Brick Width',.295),('Row Height',.102)]:
                bricks.inputs[nm].default_value=val
            mortar=n.new('ShaderNodeBump')
            mortar.location=(-60,-280)
            link(bricks.outputs['Fac'],mortar.inputs['Height'])
            link(bump.outputs['Normal'],mortar.inputs['Normal'])
            mortar.invert=True
            mortar.inputs['Distance'].default_value=.008
            mortar.inputs['Strength'].default_value=.7
            link(mortar.outputs[0],p.inputs['Normal'])
    return m

wall=[mat("Render | "+name,c,grain=32,brick=i==2) for i,(name,c) in enumerate([
    ("Roussillon",(.55,.33,.09)),("Champagne",(.72,.62,.42)),("Fired brick",(.33,.07,.04)),
    ("Ardoise",(.12,.18,.3)),("Sauge",(.2,.3,.18))])]
cream=mat("Limestone | dressed",(.81,.727,.56),grain=35)
stone=mat("Limestone | base course",(.53,.458,.344),grain=26)
white=mat("Porcelain enamel",(.92,.887,.767),.45)
iron=mat("Iron | fir black",(.024,.043,.045),.34,.5)
gilt=mat("Satin brass",(.78,.422,.112),.3,.65)
zinc=mat("Weathered zinc",(.154,.187,.20),.52,.38)
blue=mat("Lacquer | duck green",(.025,.143,.138),.39)
cherry=mat("Lacquer | oxblood",(.245,.035,.02),.39)
navy=mat("Lacquer | midnight",(.028,.052,.11),.38)
wood=mat("Chestnut",(.44,.167,.051),.47,grain=16)
black=mat("Tyre rubber",(.013,.015,.018),.69)
glass=mat("Window | sky reflections",(.14,.28,.37),.215,.24,tint=True)
lit=mat("Window | amber interior",(1,.61,.255),.34,0,.38)
bulb=mat("Light | opal glass",(1,.779,.43),.27,0,2.4)
road=mat("Asphalt",(.095,.109,.123),.91,grain=52)
pave=mat("Paving | limestone",(.5,.46,.39),.84,grain=31,tint=True)
curb=mat("Granite",(.45,.43,.392),.81,grain=36)
paint=mat("Reflective road paint",(.87,.86,.776),.68,grain=43)
detail=mat("Pigments",(.6,.5,.4),.67,tint=True)
bark=mat("Bark",(.156,.082,.042),grain=15,tint=True)
leaves=mat("Linden | leaf colour",(.18,.4,.052),.88,tint=True)
redcar=mat("Vermilion enamel",(.71,.048,.019),.205,.34)
seacar=mat("Lagoon enamel",(.021,.307,.395),.195,.35)
silver=mat("Bright nickel",(.59,.652,.68),.236,.77)
tintcar=mat("Smoked auto glass",(.056,.136,.196),.15,.42,tint=True)
brake=mat("Stop lens",(.72,.012,.008),.25,.25,.16)
awningred=mat("Canvas | poppy",(.72,.047,.03),.79,grain=44)
awningcream=mat("Canvas | linen",(.967,.82,.525),.81,grain=44)
shadow=mat("Deep reveal",(.033,.035,.037),.92)
clay=mat("Terracotta",(.58,.186,.078),.83)
# The aggregate includes crisp chips, with much broader value variation underneath.
def aggregate(m):
    n=m.node_tree.nodes
    link=m.node_tree.links.new
    p=n.get('Principled BSDF')
    uv=next(a for a in n if a.type=='TEX_COORD')
    fine=next(a for a in n if a.type=='TEX_NOISE')
    broad=n.new('ShaderNodeTexNoise')
    broad.location=(-900,365)
    link(uv.outputs['Object'],broad.inputs['Vector'])
    broad.inputs['Scale'].default_value=.62
    broad.inputs['Detail'].default_value=5
    mix=n.new('ShaderNodeMixRGB')
    mix.location=(-620,325)
    mix.inputs[0].default_value=.37
    link(fine.outputs[0],mix.inputs[1])
    link(broad.outputs[0],mix.inputs[2])
    ramp=n.new("ShaderNodeValToRGB")
    ramp.location=(-390,370)
    ramp.color_ramp.elements[0].position=.24
    ramp.color_ramp.elements[0].color=(.029,.036,.048,1)
    ramp.color_ramp.elements[1].position=.76
    ramp.color_ramp.elements[1].color=(.174,.194,.207,1)
    link(mix.outputs[0],ramp.inputs[0])
    link(ramp.outputs[0],p.inputs[0])
aggregate(road)

def node(name,mesh=None,loc=(0,0,0),parent=None):
    ob=bpy.data.objects.new(name,mesh)
    group.objects.link(ob)
    if parent is not None: ob.parent=parent
    ob.location=loc
    if mesh is None:
        ob.empty_display_size=.22
        ob.empty_display_type='PLAIN_AXES'
    return ob

def part(root,what,i,m,loc=(0,0,0)):
    name=f"{root.name}_{what}_{i}"
    return node(name,m.mesh(name) if isinstance(m,Geo) else m,loc,root)

def copy_prop(proto,name,loc,ang=0):
    # Reuse even the submeshes. Every element remains selectable and exportable.
    ob=node(name,proto.data,loc)
    ob.rotation_euler.z=ang
    for child in proto.children:
        copy=node(name+child.name[len(proto.name):],child.data,child.location,ob)
        copy.rotation_euler=child.rotation_euler
    return ob

def mul(c,f):
    return tuple(min(1,max(0,a*f)) for a in c)

class Geo:
    """Small indexed mesh builder. Coordinates and all profiles in metres."""
    def __init__(self):
        self.v=[]; self.faces=[]; self.mats=[]; self.idx=[]; self.smooth=[]; self.color=[]
    def patch(self,points,faces,m,smooth=False,c=None):
        k=len(self.v)
        if m not in self.mats:self.mats.append(m)
        j=self.mats.index(m)
        self.v.extend(points)
        if c is not None:
            if isinstance(c[0],(int,float)):self.color.extend([c]*len(points))
            else:self.color.extend(c)
        else:self.color.extend([None]*len(points))
        for i,face in enumerate(faces):
            self.faces.append(tuple(k+a for a in face))
            self.idx.append(j)
            self.smooth.append(smooth if type(smooth)==bool else smooth[i])
        return self
    def box(self,m,center,size,c=None,rot=None):
        x,y,z=center
        a,b,d=(s*.5 for s in size)
        v=[(-a,-b,-d),(a,-b,-d),(a,b,-d),(-a,b,-d),(-a,-b,d),(a,-b,d),(a,b,d),(-a,b,d)]
        if rot is not None:v=[rot@V(p) for p in v]
        return self.patch([(x+u,y+w,z+t) for u,w,t in v],
            [(3,2,1,0),(4,5,6,7),(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7)],m,c=c)
    def casing(self,m,center,size):
        # Exposed faces of a section butted at both ends, seated on a wall.
        x,y,z=center
        a,b,d=(s*.5 for s in size)
        v=[(-a,-b,-d),(a,-b,-d),(a,b,-d),(-a,b,-d),(-a,-b,d),(a,-b,d),(a,b,d),(-a,b,d)]
        faces=[(2,3,7,6)]+([(1,2,6,5),(3,0,4,7)] if a<d else [(3,2,1,0),(4,5,6,7)])
        return self.patch([(x+u,y+w,z+t) for u,w,t in v],faces,m)
    def quad(self,m,points,c=None):
        return self.patch(points,[tuple(range(len(points)))],m,c=c)
    def loft(self,m,rings,cap=True,smooth=False,c=None,close=True):
        n=len(rings[0]);l=len(rings);f=[]
        for i in range(l-1):
            for j in range(n if close else n-1):
                a=i*n+j;b=i*n+(j+1)%n
                f.append((a,b,b+n,a+n))
        s=[smooth]*len(f)
        if cap:
            f.extend([tuple(reversed(range(n))),tuple(range((l-1)*n,l*n))])
            s.extend([False,False])
        return self.patch([p for ring in rings for p in ring],f,m,s,c)
    def lathe(self,m,org,profile,n=16,axis=Z,cap=True,c=None,smooth=True):
        w=V(axis).normalized()
        u=V(X) if abs(w.x)<.001 else V(Y)
        v=w.cross(u).normalized()
        u=v.cross(w)
        radial=[u*cos(a*tau/n)+v*sin(a*tau/n) for a in range(n)]
        rings=[[V(org)+w*h+r*q for q in radial] for h,r in profile]
        return self.loft(m,rings,cap,smooth,c)
    def pipe(self,m,p,q,r,n=10,r2=None,c=None):
        vec=V(q)-V(p)
        return self.lathe(m,p,[(0,r),(vec.length,r if r2 is None else r2)],n,vec,c=c)
    def path(self,m,points,r,n=8,c=None):
        # Continuous tube with mitred joints, using parallel transport.
        rings=[];last=None
        for i,pt in enumerate(points):
            w=(V(points[min(i+1,len(points)-1)])-V(points[max(0,i-1)])).normalized()
            if last is None:last=V(X) if abs(w.x)<.8 else V(Y)
            v=w.cross(last).normalized()
            u=v.cross(w);last=u
            rings.append([V(pt)+r*(u*cos(tau*j/n)+v*sin(tau*j/n)) for j in range(n)])
        return self.loft(m,rings,True,True,c)
    def prism(self,m,xz,y0,y1,c=None):
        # Outline in XZ, counterclockwise when seen from -Y.
        if sum(a[0]*b[1]-b[0]*a[1] for a,b in zip(xz,xz[1:]+xz[:1]))<0:xz=xz[::-1]
        return self.loft(m,[[(x,y,z) for x,z in xz] for y in (y1,y0)],c=c)
    def transform(self,fn,rev=False):
        self.v=[fn(x,y,z) for x,y,z in self.v]
        if rev:self.faces=[f[::-1] for f in self.faces]
        return self
    def mesh(self,name):
        mesh=bpy.data.meshes.new(name)
        mesh.from_pydata(self.v,[],self.faces)
        for m in self.mats:mesh.materials.append(m)
        mesh.polygons.foreach_set('material_index',self.idx)
        mesh.polygons.foreach_set('use_smooth',self.smooth)
        if any(m in tinted for m in self.mats):
            col=mesh.color_attributes.new(name="Tint",type='BYTE_COLOR',domain='POINT')
            data=[]
            for c in self.color:
                if c is None:c=(1,1,1)
                data.extend(c if len(c)==4 else (*c,1))
            col.data.foreach_set("color",data)
        mesh.update()
        return mesh
    def obj(self,name,loc=(0,0,0),parent=None):
        return node(name,self.mesh(name),loc,parent)

def rectangle(w,d,cut=0):
    a=w/2;b=d/2;t=cut
    if not t:return [(-a,-b),(a,-b),(a,b),(-a,b)]
    return [(-a+t,-b),(a-t,-b),(a,-b+t),(a,b-t),(a-t,b),(-a+t,b),(-a,b-t),(-a,-b+t)]
def bevel(g,m,center,size,b=.01,c=None,cut=0):
    x,y,z=center;w,d,h=size
    return g.loft(m,[[(x+u,y+v,z+dz) for u,v in rectangle(w-2*t,d-2*t,cut)]
                  for dz,t in ((-h/2,0),(h/2-b,0),(h/2,b))],c=c)
def ring(g,m,center,r,t,n=32,segments=6,axis=Y):
    p=[(t*sin(i*tau/segments),r+t*cos(i*tau/segments)) for i in range(segments+1)]
    return g.lathe(m,center,p,n,axis,False)
def bar(g,m,a,b,d,w=None,c=None):
    vec=V(b)-V(a)
    return g.box(m,(V(a)+V(b))*.5,(d,w or d,vec.length),c=c,rot=vec.to_track_quat('Z','Y').to_matrix())

# Surfaces, kerbs, drainage and road paint
asphalt=Geo().box(road,(0,0,-.105),(60,8,.21)).obj('roadway')
for i in range(10):
    Geo().box(paint,(0,0,0),(3,.15,.004)).obj(f'marking_dash_{1+i:02}',(-27+6*i,0,.004))
for i in range(6):
    Geo().box(paint,(0,0,0),(3,.5,.004)).obj(f'crosswalk_stripe_{1+i}',(12,-2.75+i*1.1,.004))
for s,side in [(1,'N'),(-1,'S')]:
    pl=Geo().box(zinc,(0,0,.0695),(60,3,.139))
    for j in range(5):
        d=.552
        y=s*(-1.5+.24+(j+.5)*d)
        for k in range(60+j%2):
            l=max(-30,-30+k-.5*(j%2)); r=min(30,l+1 if k else -29-.5*(j%2))
            color=mul((.522,.493,.438) if j!=4 else (.408,.385,.335),rng.uniform(.89,1.08))
            pl.loft(pave,[[((l+r)/2+a,y+b,z) for a,b in rectangle(r-l-gap,d-gap)]
                          for z,gap in [(.14,.004),(.15,.021)]],False,c=color)
            pl.quad(pave,[((l+r)/2+a,y+b,.15) for a,b in rectangle(r-l-.021,d-.021)],color)
    for k in range(50):
        bevel(pl,curb,(-29.4+1.2*k,-s*1.38,.075),(1.183,.239,.15),.014)
    walk=pl.obj('sidewalk_'+side,(0,s*5.5,0))
    gut=Geo()
    for i in range(150):
        x=-29.8+i*.4
        gut.quad(pave,[(x+a,s*3.89+b,.002) for a,b in rectangle(.391,.208)],mul((.221,.221,.214),rng.uniform(.76,1.19)))
    for i in range(6):
        x=-26.4+10*i
        gut.box(iron,(x,s*3.82,.005),(.62,.343,.006))
        for j in range(11):
            gut.quad(zinc,[(x+(j-5)*.053+u,s*3.82+v,.011) for u,v in rectangle(.022,.31)])
        for dy in (-.15,0,.15):gut.quad(zinc,[(x+u,s*3.82+dy+v,.012) for u,v in rectangle(.603,.023)])
    part(asphalt,'gutter',1 if s==1 else 2,gut)
man=Geo().lathe(iron,(0,0,0),[(0,.357),(.004,.357)],32)
man.lathe(zinc,(0,0,0),[(.004,.324),(.006,.324)],32)
for r in [.076,.14,.278,.303]:
    man.lathe(iron,(0,0,0),[(.007,r+.005),(.007,r-.005)],32,cap=False)
for i in range(16):
    t=i*tau/16
    man.pipe(iron,(.154*cos(t),.154*sin(t),.006),(.269*cos(t),.269*sin(t),.006),.008,5)
manhole=man.mesh('Cast covers')
for j,(x,y) in enumerate([(-23,1.5),(-2.2,-1.7),(22,1.48)]):
    part(asphalt,'cover',j+1,manhole,(x,y,0))

# Elevations are drawn in right, outward, up coordinates. A reflection at the
# root of the north row lets both sides use the same pane and millwork meshes.
def panel(g,m,x,d,z,w,h,c=None):
    return g.quad(m,[(x-w/2,d,z-h/2),(x-w/2,d,z+h/2),(x+w/2,d,z+h/2),(x+w/2,d,z-h/2)],c)
def trim(g,m,x,d,z,w,h,t,depth):
    for k in (-1,1):
        g.casing(m,(x+k*(w-t)/2,d,z),(t,depth,h))
        g.casing(m,(x,d,z+k*(h-t)/2),(w-2*t,depth,t))
    return g
def line(g,m,x,d,z,w,t,depth):
    return g.box(m,(x,d,z),(w,depth,t))
def arch_curve(x,z,r,rise,n=12):
    return [(x+cos(i*pi/n)*r,z+sin(i*pi/n)*rise) for i in range(n+1)]
def arch_trim(g,m,x,d,z,r,h,t,depth,n=12):
    # Three exposed surfaces of an arched moulding.
    rings=[[(a,dd,b) for a,b in arch_curve(x,z,r+dr,h+dr,n)]
           for dr,dd in [(0,d-depth),(0,d),(t,d),(t,d-depth)]]
    return g.loft(m,rings,False,close=False)
def pane(g,x,d,z,w,h,col,seed=0):
    # A tonal sky reflection broken up by the skyline and the mullions.
    rand=random.Random(seed)
    left,right=x-w/2,x+w/2
    hi,lo=z+h/2,z-h/2
    k=z+rand.uniform(-.27,.14)*h
    panel(g,glass,x,d,z,w,h,[mul(col,f) for f in (.35,1.52,1.42,.39)])
    a=rand.uniform(.18,.67)*w+left
    b=k+rand.uniform(.04,.21)*h
    skyline=[(left,lo),(left,k),(a,k+.02),(a,b),(right,b-.025),(right,lo)]
    if seed%2:skyline=[(2*x-u,v) for u,v in reversed(skyline)]
    g.quad(glass,[(u,d+.004,v) for u,v in skyline],[mul(col,.32 if v>lo else .24) for u,v in skyline])
    if seed%3==0:
        g.quad(glass,[(left+.015*w,d+.007,hi),(left+.2*w,d+.007,hi),(left+.8*w,d+.007,lo),(left+.65*w,d+.007,lo)],
               [mul(col,t) for t in (1.66,1.66,.35,.33)])
    return g
@lru_cache(None)
def window_mesh(style):
    g=Geo()
    colors=[(.134,.258,.333),(.106,.199,.284),(.168,.29,.359),(.108,.199,.23),(.199,.326,.454)]
    g.box(shadow,(0,-.011,0),(1.2,.027,1.6))
    if style==15:
        panel(g,lit,0,.006,0,1.197,1.597)
    else:pane(g,0,.006,0,1.196,1.596,colors[style%5],style)
    if style in (1,2,7,9,13,15):
        for s in (-1,1):
            p=[(.342,.791),(.599,.791),(.599,-.791),(.409,-.791),(.494,-.36),(.433,.165)]
            if s==1:p.reverse()
            col=(.612,.47,.316) if style==15 else (.367,.398,.386)
            g.quad(detail,[(s*x,.015,z) for x,z in p],[mul(col,1.09 if abs(x)>.5 else .7) for x,z in p])
    if style in (4,12,8):
        for i in range((style//4)+1):
            panel(g,stone,0,.018,.755-i*.095,1.2,.087)
    return g.mesh('Glazing %02d'%style)

@lru_cache(None)
def casement(outer,inner,pattern):
    g=Geo()
    trim(g,outer,0,.069,0,1.36,1.76,.08,.15)
    trim(g,inner,0,.053,0,1.2,1.6,.044,.069)
    g.casing(inner,(0,.059,0),(.049,.071,1.54))
    line(g,inner,0,.058,.355,1.12,.052,.065)
    if pattern==1:line(g,inner,0,.049,-.224,1.12,.025,.039)
    if pattern==2:
        for i in (-1,1):g.casing(inner,(i*.277,.052,.561),(.025,.038,.395))
    return g.mesh("Rebated casement")
sill=bevel(Geo(),cream,(0,0,0),(1.5,.349,.1),.018).mesh("Stone sill")
@lru_cache(None)
def shutters(m):
    g=Geo()
    for s in (-1,1):
        x=s*.975
        g.box(m,(x,.043,0),(.552,.079,1.66))
        for dx in (-.233,.233):g.box(m,(x+dx,.103,0),(.056,.05,1.66))
        for j in range(13):
            z=-.72+j*.12
            g.quad(m,[(x-.222,.124,z-.037),(x-.222,.083,z+.059),(x+.222,.083,z+.059),(x+.222,.124,z-.037)])
        for dz in (-.661,.661):panel(g,iron,x+s*.157,.13,dz,.145,.041)
    return g.mesh("Persiennes")
@lru_cache(None)
def juliet():
    g=Geo()
    line(g,iron,0,.243,-.295,1.415,.046,.048)
    line(g,iron,0,.243,-.735,1.41,.03,.03)
    for i in range(9):g.casing(iron,((i-4)*.166,.243,-.507),(.021,.025,.463))
    for k in (-1,1):
        g.box(iron,(k*.677,.17,-.295),(.042,.195,.046))
    return g.mesh("Guard")
@lru_cache(None)
def planter(style):
    r=random.Random(style+692)
    g=Geo()
    g.loft(clay, [[(a,b+.211,z) for a,b in rectangle(w,d)]
                  for w,d,z in [(.98,.17,-.81),(1.04,.23,-.637)]])
    g.box(clay,(0,.211,-.629),(1.08,.256,.052))
    g.box(iron,(0,.211,-.596),(.99,.201,.026))
    for i in range(33):
        x=r.uniform(-.47,.47);y=r.uniform(.16,.33);z=r.uniform(-.593,-.48)
        length=r.uniform(.076,.199)
        tip=(x+r.uniform(-.091,.091),y+length,z+r.uniform(-.27,.062))
        g.quad(detail,[(x,y,-.619),(x-.066,y+.063,z),tip,(x+.066,y+.066,z-.022)],r.choice([(.06,.172,.037),(.139,.285,.054),(.253,.384,.046)]))
    for i in range(17):
        x=r.uniform(-.498,.498);y=r.uniform(.221,.42);z=r.uniform(-.61,-.424)
        col=r.choice([(.921,.038,.046),(.971,.199,.12),(.985,.525,.16)] if style else [(.848,.076,.192),(.96,.586,.53),(.966,.785,.65)])
        g.patch([(x-.057,y,z),(x+.052,y,z-.015),(x,y+.062,z+.019),(x,y,z+.071)],
                [(2,1,0),(2,0,3),(3,1,2),(1,3,0)],detail,c=col)
    return g.mesh('Geraniums')
def upper_bay(root,x,z,idx,style,fl,decor,last=False,is_bal=False,end=None):
    # Checked mullions, surrounds and ledges remain independent objects.
    inner=[white,navy,white,white,cream][style]
    outer=[cream,stone,stone,cream,cream][style]
    gl=window_mesh(15 if rng.random()<.067 else rng.randrange(15))
    fr=casement(outer,inner,[1,2,1,0,1][style])
    if end is not None:
        for j,(mesh,d,dz) in enumerate(((gl,.029,0),(fr,0,0),(sill,.118,-.86))):
            a=part(root,'flank',idx*3+j+1,mesh,(end*(6+d),x,z+dz))
            a.rotation_euler.z=-end*pi/2
        return
    part(root,'window',idx,gl,(x,.029,z))
    part(root,'frame',idx,fr,(x,0,z))
    part(root,'sill',idx,sill,(x,.078,z-.86))
    if (style==0 or style==4 and fl==0 or style==2 and last):
        part(root,'persiennes',idx,shutters(blue if style!=4 else navy),(x,0,z))
    elif not is_bal and (fl==0 or (style==3 and fl%2==0)):
        part(root,'guard',idx,juliet(),(x,0,z))
    if not is_bal and rng.random()<(.32 if style in (0,4) else .16):
        part(root,'flowers',idx,planter(idx%2),(x,0,z))
    if style in (1,3,4) or not last:
        line(decor,outer,x,.085,z+.934,1.547,.117,.213)
        line(decor,cream,x,.106,z+1.006,1.646,.048,.248)
        if fl==0 and style in (1,3):
            decor.prism(cream,[(x-.84,z+1.035),(x,z+1.303),(x+.84,z+1.035)],-.008,.163)
            decor.prism(stone,[(x-.581,z+1.074),(x,z+1.253),(x+.581,z+1.074)],.158,.17)
        elif style in (1,4):
            decor.prism(cream,[(x-.085,z+.787),(x-.147,z+1.039),(x+.147,z+1.039),(x+.085,z+.787)],.14,.239)
    if style==1:
        for dx in (-.537,.537):
            decor.box(stone,(x+dx,.088,z-1.024),(.155,.164,.243))
    elif style==3:
        line(decor,stone,x,.018,z-1.063,1.115,.211,.064)
        panel(decor,cream,x,.056,z-1.063,1.008,.141)
def balcony(root,x,n):
    part(root,'balcony',n,bevel(Geo(),cream,(0,0,0),(1.6,.6,.1),.013),(x,.3,7.65))
    forge=Geo()
    for j in range(8):
        rel=(j-3.5)*.2
        bal=Geo().box(iron,(0,0,0),(.025,.027,.9))
        bal.box(gilt,(0,0,.218),(.049,.049,.045))
        part(root,'baluster',8*(n-1)+j+1,bal,(x+rel,.55,8.15))
        if j<7:
            for d in (-1,1):
                bar(forge,iron,(rel,.55,8.14),(rel+.1,.55,8.14+d*.194),.016)
                bar(forge,iron,(rel+.2,.55,8.14),(rel+.1,.55,8.14+d*.194),.016)
    part(root,'rail',n,Geo().box(iron,(0,0,0),(1.6,.065,.057)),(x,.55,8.62))
    for s in (-1,1):
        for i in range(3):forge.box(iron,(s*.765,.55-.175*i,8.15),(.033,.03,.9))
        forge.box(iron,(s*.765,.281,8.62),(.055,.562,.057))
        forge.prism(stone,[(s*.59-.07,7.598),(s*.59+.07,7.598),(s*.59+.07,7.418),(s*.59-.07,7.418)],0,.365)
    for dz in (7.787,8.46):
        line(forge,iron,0,.55,dz,1.586,.027,.034)
    part(root,'ironwork',n,forge,(x,0,0))

# Ground floors. The apartment fronts have arched French lights and
# decorative fanlights, with slightly different woodwork on every block.
@lru_cache(None)
def arcade(style,variant):
    g=Geo()
    mill=[blue,navy,cherry,navy,blue][style]
    col=[(.087,.187,.261),(.15,.202,.253),(.096,.153,.176)][variant]
    r=1.002
    h=[.71,.982,.56,.792,.68][style]
    z=3.466-h
    bottom=.55
    g.box(shadow,(0,.085,(z+bottom)/2),(2*r+.107,.071,z-bottom+.14))
    pane(g,0,.126,(z+bottom)/2,2*r,z-bottom,col,style*6+variant)
    g.prism(glass,arch_curve(0,z,r,h),.078,.134,mul(col,.79))
    for s in (-1,1):
        g.casing(cream,(s*(r+.093),.104,(bottom+z)/2),(.188,.143,z-bottom+.07))
        g.casing(mill,(s*(r-.033),.15,(bottom+z)/2),(.085,.096,z-bottom))
        g.casing(cream,(s*(r+.09),.128,z),(.278,.225,.129))
    arch_trim(g,cream,0,.194,z,r,h,.177,.146)
    arch_trim(g,mill,0,.172,z,r-.077,h-.077,.093,.091)
    g.prism(stone,[(-.095,3.376),(-.156,3.694),(.156,3.694),(.095,3.376)],.173,.245)
    for dz in (z,bottom,z-.46):
        line(g,mill,0,.15,dz,2.008,.105,.118)
    line(g,cream,0,.139,.472,2.4,.136,.221)
    line(g,cream,0,.081,.345,2.211,.139,.108)
    for j in (-1,1):
        g.casing(mill,(j*.337,.163,(bottom+z)/2),(.053,.081,z-bottom))
    # Three rays on either side of the centre and a semi-circular hub.
    for j in range(1,6):
        a=j*pi/6
        bar(g,mill,(0,.151,z),(r*.956*cos(a),.151,z+h*.949*sin(a)),.038)
    arch_trim(g,mill,0,.183,z,.266,.21,.036,.034,8)
    if variant==1:
        for sign in (-1,1):
            for i in range(3):
                x=sign*(.879-i*.157)
                panel(g,detail,x,.138,(bottom+z-.46)/2,.155,z-.46-bottom,mul((.464,.394,.309),1-i*.177))
    else:
        for j in range(2 if style in (0,2,4) else 4):
            panel(g,stone,0,.136,z-.111-j*.103,1.963,.094)
        if variant==0:
            # Pleated linen half-curtains.
            for j in range(11):
                x=(j-5)*.178
                color=mul((.618,.555,.429),.68 if j%2==0 else .898)
                panel(g,detail,x,.14,bottom+.234,.174,.412,color)
            line(g,gilt,0,.146,bottom+.445,1.935,.02,.018)
    return g.mesh("Arched light")
def entrance(m,sill_z,shop):
    # The checked door includes the leaf, lockset and transom.
    bottom=sill_z
    top=3.171 if shop else 3.017
    mid=(top+bottom)/2
    g=Geo()
    g.box(m,(0,.124,mid),(1.556,.16,top-bottom))
    g.box(shadow,(0,.21,mid),(.018,.021,top-bottom-.043))
    for s in (-1,1):
        x=s*.365
        for z,h in [(bottom+.46,.588),((bottom+.865+top-.206)/2,top-.206-bottom-.865)]:
            trim(g,wood if m==cherry else iron,x,.218,z,.578,h,.042,.034)
            if z>bottom+.65:
                pane(g,x,.224,z,.496,h-.08,(.128,.221,.245),3+(s>0))
                line(g,m,x,.244,z+h*.186,.518,.032,.054)
                if not shop:g.box(m,(x,.244,z),(.033,.05,h-.035))
            else:
                g.box(m,(x,.229,z),(.392,.051,h-.173))
        line(g,gilt,x,.218,bottom+.091,.665,.08,.02)
        g.box(gilt,(s*.099,.249,bottom+1.046),(.059,.049,.208))
        g.pipe(gilt,(s*.099,.302,bottom+.975),(s*.099,.302,bottom+1.198),.024,8)
        line(g,gilt,x,.232,bottom+.839,.269,.037,.023)
    return g
def portal(g,x,z0,m,shop):
    t=3.171 if shop else 3.017
    outer=m if shop else cream
    trim(g,outer,x,.16,(z0+t)/2,1.924,t-z0+.008,.163,.204)
    if not shop:
        panel(g,glass,x,.144,3.183,1.59,.281,(.084,.144,.158))
        for i in range(-2,3):g.box(gilt,(x+i*.272,.184,3.167),(.02,.018,.279))
        for s in (-1,1):
            g.box(cream,(x+s*.879,.154,3.151),(.167,.195,.392))
            g.box(stone,(x+s*.899,.157,z0+.142),(.251,.28,.284))
        for zz,w,d,h,ma in [(3.38,1.99,.29,.149,cream),(3.511,2.208,.365,.122,stone),(3.592,2.306,.407,.072,cream)]:
            line(g,ma,x,d/2,zz,w,h,d)
    else:line(g,gilt,x,.23,3.218,1.973,.038,.093)
    # A small old-fashioned wall lantern on a brass bracket.
    if not shop:
        xx=x-1.241
        g.box(iron,(xx,.132,2.142),(.131,.198,.203))
        g.pipe(gilt,(xx,.14,2.178),(xx,.351,2.282),.026,8)
        g.lathe(iron,(xx,.329,0),[(2.216,.028),(2.3,.092),(2.342,.112)],6)
        g.lathe(bulb,(xx,.329,0),[(2.338,.093),(2.593,.145)],6)
        g.lathe(iron,(xx,.329,0),[(2.593,.182),(2.628,.179),(2.735,.044),(2.78,.033)],6)
        for k in range(6):
            a=k*tau/6
            bar(g,iron,(xx+.093*cos(a),.329+.093*sin(a),2.338),(xx+.145*cos(a),.329+.145*sin(a),2.596),.013)

def bakery_shelf(g,x,w,zz,tier):
    n=int(w/.36)
    for j in range(n):
        a=x+w*(j-(n-1)*.5)/n
        b=zz+.109
        col=rng.choice([(.769,.333,.065),(.585,.209,.041),(.91,.557,.14)])
        if tier and w<2:
            # Splayed baguettes with diagonal flour scores in a wicker bin.
            for k,lean in enumerate((-.133,.122)):
                height=.559+.112*cos(3*j+2*k)
                angle=lean+.053*sin(j)
                def loaf(u,v,d):
                    return a+(k-.5)*.136+u+v*angle,d+.015*k,zz+.05+v
                shape=[(-.058,0),(-.066,height-.096),(-.053,height-.033),(0,height),(.054,height-.03),(.065,height-.1),(.057,0)]
                g.quad(detail,[loaf(u,v,.155) for u,v in shape],[mul(col,f) for f in (.35,.97,1.12,1.14,1.01,.85,.39)])
                for l in range(3):
                    h=height-.119-l*.086
                    g.quad(awningcream,[loaf(u,h+v,.169) for u,v in [(-.042,-.031),(-.01,.018),(.049,.041),(.008,-.007)]])
            g.prism(wood,[(a-.145,zz+.035),(a+.145,zz+.035),(a+.17,zz+.22),(a-.17,zz+.22)],.154,.2)
            for h in (.113,.198):
                panel(g,gilt,a,.206,zz+h,.322,.016)
        elif tier and j in [1,3,4,5,7]:
            # Berry and vanilla cakes on small porcelain stands.
            top=.103 if j%2==0 else .144
            panel(g,white,a,.192,zz+.05,.316,.027)
            panel(g,detail,a,.179,zz+.056+top/2,.27,top,col)
            for h in [.036,top-.014]:
                panel(g,awningcream,a,.19,zz+.058+h,.274,.028)
            for k in range(3):
                g.quad(awningred,[(a+.085*(k-1)+.034*cos(t*tau/6),.193,zz+.081+top+.03*sin(t*tau/6)) for t in range(6)])
        else:
            width=.151+.012*cos(j*2.166)
            height=.084+.016*sin(j*4.77)
            vertices=[(a+width*cos(k*pi/4),.178,b+height*sin(k*pi/4)) for k in range(8)]
            g.patch(vertices+[(a,.215,b+.021)],[(8,(k+1)%8,k) for k in range(8)],detail,
                    c=[mul(col,1.042+.201*sin(k*pi/4)) for k in range(8)]+[col])
            for dx in [-.062,0,.062]:
                g.quad(awningcream,[(a+dx-.022,.21,b+.06),(a+dx+.022,.219,b-.007),(a+dx+.041,.215,b+.014)])
        if j%3==1:
            panel(g,cream,a,.23,zz-.004,.136,.078)
            panel(g,wood,a,.235,zz-.004,.069,.015)

def shopfront(root,shop,s):
    g=Geo()
    m=blue if s>0 else cherry
    g.box(m,(0,.021,1.91),(11.825,.073,3.722))
    # Shop piers and raised panelled stall risers.
    for x,w in [(-4.524,1.675),(-1.5,3.5),(1.58,1.853)]:
        trim(g,iron,x,.108,1.6,w+.166,2.18,.083,.086)
        trim(g,gilt,x,.159,1.6,w+.235,2.244,.02,.031)
        trim(g,gilt,x,.119,.342,w,.267,.015,.031)
        line(g,wood,x,.19,.554,w+.186,.094,.231)
        panel(g,glass,x,.106,2.971,w,.412,(.138,.254,.289))
        for dx in [-w*.34,0,w*.34]:
            g.box(m,(x+dx,.13,2.976),(.065,.083,.447))
        display=Geo()
        display.box(shadow,(0,-.013,0),(w,.031,2))
        pane(display,0,.005,0,w-.004,1.998,(.101,.176,.181) if s>0 else (.097,.129,.19),7 if x>0 else 0)
        if w==3.5:part(root,'shopwindow',1,display,(x,.068,1.6))
        else:part(root,'vitrine',1 if x<0 else 2,display,(x,.068,1.6))
        for i in range(2 if s>0 else 3):
            zz=.801+.375*i
            line(g,wood if s>0 else m,x,.166,zz,w-.029,.068,.103)
            line(g,gilt,x,.219,zz+.012,w-.029,.018,.014)
            if s==1:
                bakery_shelf(g,x,w,zz,i)
            else:
                u=x-w/2+.022
                while u<x+w/2-.117:
                    ww=rng.uniform(.064,.135);hh=rng.uniform(.152,.309)
                    col=rng.choice([(.689,.263,.082),(.89,.68,.391),(.317,.517,.406),(.122,.182,.237),(.514,.064,.035)])
                    panel(g,detail,u+ww/2,.165,zz+.034+hh/2,ww-.008,hh,col)
                    panel(g,gilt,u+ww/2,.17,zz+hh-.036,ww-.025,.014)
                    u+=ww
        for sign in (-1,1) if w>3 else (1,):
            xx=x+(sign*.82 if w>3 else 0)
            g.box(iron,(xx,.128,2.44),(.014,.02,.31))
            g.lathe(gilt,(xx,.135,2.212),[(0,.176),(.052,.15),(.135,.03)],10)
            g.lathe(bulb,(xx,.135,2.212),[(-.052,.049),(0,.105)],10)
        if w>3:
            for dx in (-.85,.85):
                g.box(m,(x+dx,.217,1.6),(.053,.081,2.094))
    for x in (-5.645,-3.47,.439,2.765,5.267):
        g.box(m,(x,.128,1.754),(.233,.214,3.337))
        for z in (.307,3.183):
            g.box(m,(x,.158,z),(.346,.283,.281))
            g.box(gilt,(x,.173,z+.144),(.324,.302,.044))
        line(g,gilt,x,.242,1.72,.023,2.409,.012)
    line(g,m,0,.127,3.562,11.632,.57,.239)
    for z in (3.352,3.795):
        line(g,gilt,0,.254,z,11.52,.025,.034)
    if s>0:
        # Gilded sheaf to balance the lettering over the entrance.
        for center,width in [(-4.42,1.78),(-1.47,1.8),(5.07,.857)]:
            for i in [-1,1]:
                line(g,gilt,center,.26,3.599+i*.03,width,.012,.018)
        for side in (-1,1):
            for i in range(6):
                xx=-2.965+(i-3)*.153
                g.quad(gilt,[(xx,.265,3.604),(xx+.092,.265,3.604+side*.096),
                             (xx+.25,.265,3.604+side*.134),(xx+.138,.265,3.604+side*.034)])
        line(g,gilt,-2.974,.261,3.604,1.2,.021,.015)
    else:
        for side in (-1,1):
            for i in (0,1):line(g,gilt,side*4.388,.254,3.575+i*.085,1.784-i*.37,.022,.028)
            g.lathe(gilt,(side*3.1,.263,3.613),[(0,.072),(.017,.072)],8,Y)
    part(root,'joinery',1,g)
    # Built-in Bfont keeps the text editable in a completely offline file.
    name=root.name+'_sign_text'
    f=bpy.data.curves.new(name,'FONT')
    f.body=shop;f.align_x='CENTER';f.align_y='CENTER'
    f.size=.446;f.space_character=1.35;f.extrude=.013;f.bevel_depth=0;f.bevel_resolution=0
    f.resolution_u=4;f.materials.append(bulb)
    o=node(name,f,(2.21 if s==1 else 0,.265,3.587),root)
    o.rotation_euler.x=pi/2
    o.scale=(s*1.164,1,-1)
def rear_elevation(root,h,style,floors,index,s):
    # Less ornate service elevations face the back lots.
    g=Geo()
    for z,t in [(3.836,.202),(4.1,.105),(.318,.319),(h-.32,.121)]:
        line(g,stone,0,.051,z,12,t,.149)
    def light(g,x,z,w,h,style,t=0):
        m=cream if style!=1 else stone
        g.box(m,(x,.04,z),(w+.242,.088,h+.23))
        col=[(.088,.161,.242),(.145,.254,.306),(.122,.188,.243),(.197,.298,.387)][t%4]
        panel(g,glass,x,.09,z,w,h,[mul(col,f) for f in (.35,1.35,1.43,.555)])
        panel(g,m,x,.1,z,.059,h)
        panel(g,m,x,.104,z+.273*h,w,.06)
        g.casing(cream,(x,.087,z-h*.5-.087),(w+.371,.195,.112))
    for j in range(4):
        x=j*3-4.5
        light(g,x,1.953,1.425,1.985,style,3*j+index)
        for k in range(floors):
            light(g,x,5.6+k*3,1.079,1.572,style,2*j+k+style)
    for x in [-5.746,5.746]:
        g.box(stone,(x,.031,h*.5),(.302,.094,h-.32))
        g.box(zinc,(x-.068,.119,h*.5),(.092,.092,h-.232))
    g.transform(lambda x,y,z:(x,-5.798-y,z),True)
    part(root,"courtyard",1,g)
    # Windows in the portions of gables exposed above a neighbouring roof.
    heights=[10,13,10,16,13] if s==1 else [13,10,16,10,13]
    for sec in (-1,1):
        nb=index+sec
        if not 1<=nb<=5 or heights[nb-1]>=h:continue
        side=Geo()
        for level in range(heights[nb-1],h,3):
            for u in (-1.47,1.47):light(side,u,level+1.6,.933,1.455,style,nb)
        line(side,stone,0,.069,h-.225,6,.193,.165)
        side.transform(lambda x,y,z:(sec*(6+y),-3-sec*x,z))
        part(root,"attic",2 if sec==1 else 1,side)
def building(s,index,style,floors,shop=None):
    global group
    group=north if s>0 else south
    cx=(index-3)*12
    h=4+floors*3
    name='building_'+('N' if s>0 else 'S')+str(index)
    root=node(name,None,(cx,7*s,0))
    root.scale.y=-s
    # Solid parapet, with a lowered flat zinc deck behind it.
    body=Geo().box(wall[style],(0,-2.899,(h-.51)/2),(12,5.798,h-.51))
    for k in (-1,1):
        body.box(wall[style],(0,-3+k*2.88,h-.255),(12,.24,.51))
        body.box(wall[style],(5.89*k,-3,h-.255),(.22,5.52,.51))
    body.obj(name+'_body',parent=root)
    g=Geo()
    crown=Geo()
    for z,d,t,m in [(h-.239,.196,.122,stone),(h-.124,.355,.108,cream),(h-.035,.416,.07,cream)]:
        line(crown,m,0,d*.5-.032,z,12.2 if d>.35 else 12.06,t,d)
    part(root,'cornice',1,crown)
    line(g,cream,0,.063,h-.524,12,.079,.17)
    if style in (1,3,4):
        for j in range(24):
            g.casing(cream,(-5.75+j*.5,.109,h-.394),(.169,.234,.178))
    # Setback skylights and standing seams, all below parapet height.
    roof=Geo()
    roof.box([clay,zinc,zinc,navy,stone][style],(0,-3,h-.506),(11.849,5.629,.032))
    for j in range(14):
        roof.quad(iron,[(-5.48+j*.84+u,-3+v,h-.481) for u,v in rectangle(.033,5.519)])
    for x in ((-3.35,2.44) if style in (1,3) else (-.72,)):
        roof.box(iron,(x,-3.14,h-.37),(1.872,1.324,.286))
        roof.box(glass,(x,-3.14,h-.206),(1.8,1.25,.044),(.124,.264,.344))
        for dx in (-.45,0,.45):roof.box(zinc,(x+dx,-3.14,h-.179),(.047,1.269,.052))
    # Clay pots and a masonry chimney on the party wall.
    x=4.818 if index%2 else -4.738
    roof.box(stone,(x,-4.59,h-.347),(1.173,.636,.304))
    roof.box(cream,(x,-4.59,h-.204),(1.24,.676,.077))
    for dx in [-.363,0,.363]:
        roof.lathe(clay,(x+dx,-4.59,h-.167),[(0,.13),(.13,.129),(.15,.14)],8,cap=False)
        roof.quad(iron,[(x+dx+.121*cos(i*pi/4),-4.59+.121*sin(i*pi/4),h-.025) for i in range(8)])
    # Secondary flues and a service hatch enrich the high view.
    if style in (1,2,4):
        x=-4.31 if x>0 else 4.31
        roof.box(iron,(x,-1.333,h-.414),(1.437,1.227,.17))
        roof.box(zinc,(x,-1.333,h-.26),(1.306,1.116,.255))
        for j in range(7):
            roof.box(iron,(x,-1.795+j*.15,h-.119),(1.131,.051,.035))
    for j in range(style%3+1):
        a,b=-3.079+.42*j,-1.181
        roof.lathe(zinc,(a,b,h-.498),[(0,.152),(.067,.093),(.329,.087),(.361,.127),(.421,.104)],10,cap=False)
        roof.quad(iron,[(a+.101*cos(i*tau/10),b+.101*sin(i*tau/10),h-.092) for i in range(10)])
    part(root,'roof',1,roof)
    ledges=[(3.88,.127,cream,.369),(3.998,.116,stone,.278),(4.122,.132,cream,.173),(.262,.214,stone,.183)]
    if not shop:
        for i in range(8):
            line(g,stone if style in (0,1,3) else wall[style],0,.018,.563+i*.429,11.96,.417,.108)
    for z,t,m,d in ledges:
        line(g,m,0,d*.5-.014,z,12,t,d)
    for side in (-1,1):
        x=side*5.774
        # Quoins and facade piers
        g.box(cream if style in (1,3) else stone,(x,.067,1.996),(.437,.184,3.671))
        for z in (.373,3.538):
            g.box(stone,(x,.111,z),(.493,.244,.391))
        for j in range(2*floors*3-2):
            w=.449 if j%2==0 else .293
            g.box(cream if style in (0,2,4) else stone,(side*(6-w/2),.034,4.417+.5*j),(w,.091,.475))
    # Intermediate floor lines.
    for j in range(1,floors):
        z=4+j*3
        line(g,stone,0,.022,z,12,.123,.082)
        line(g,cream,0,.053,z+.069,12,.045,.147)
    for floor in range(floors):
        for j in range(4):
            upper_bay(root,-4.5+3*j,5.6+floor*3,floor*4+j+1,style,floor,g,floor==floors-1,style==1 and floor==1 and j in [1,2])
    if style==1:
        for j,x in enumerate((-1.5,1.5)):balcony(root,x,j+1)
    if shop:
        shopfront(root,shop,s)
    else:
        for j in range(3):part(root,'arcade',j+1,arcade(style,(j+index)%3),(-4.213+2.691*j,0,0))
    dm=([blue,cherry,navy,wood,cherry][style] if not shop else blue if s>0 else cherry)
    raised=name=='building_S4'
    z0=.6 if raised else .15
    part(root,'door',1,entrance(dm,z0,shop),(4,0,0))
    portal(g,4,z0,dm,shop)
    # End elevations continue the masonry and windows around the corner.
    if index in [1,5]:
        side=-1 if index==1 else 1
        for z,t,m,d in ledges+[(h-.126,.243,cream,.276),(h-.312,.104,stone,.159)]:
            g.box(m,(side*(6+d*.30),-2.899,z),(d*.71,5.798,t))
        for j,y in enumerate((-1.5,-4.5)):
            a=part(root,'return',j+1,arcade(style,j),(6*side,y,0))
            a.rotation_euler.z=-side*pi/2
            for fl in range(floors):
                upper_bay(root,y,5.6+fl*3,fl*2+j,style,fl,g,end=side)
    rear_elevation(root,h,style,floors,index,s)
    # Thin rear roof coping and weathered rainwater downpipe.
    g.box(cream,(0,-5.95,h-.079),(12,.32,.158))
    g.box(stone,(0,-5.91,h-.217),(12,.29,.118))
    x=-5.872
    g.pipe(zinc,(x,.234,.197),(x,.234,h-.219),.047,8)
    for j in range(floors+1):
        g.pipe(iron,(x,.234,1.1+j*3),(x,.234,1.184+j*3),.065,8)
    part(root,'masonry',1,g)

for side,blocks in [(1,[(0,2),(1,3),(2,2),(3,4),(4,3)]),
                    (-1,[(2,3),(3,2),(1,4),(4,2),(0,3)])]:
    for j,(style,floors) in enumerate(blocks,1):
        shop={(1,3):'BOULANGERIE',(-1,2):'LIBRAIRIE'}.get((side,j))
        building(side,j,style,floors,shop)

# Cast-iron street furniture. Local z=0 is the point of contact with the paving.
group=public
def streetlamp():
    # The stone shoe, turned shaft, scroll bracket and glazed lantern are
    # separate linked meshes. Offset the shaft to centre the whole bracket.
    y=.34
    shoe=Geo().lathe(iron,(0,y,0),[(0,.176),(.049,.176),(.085,.149)],16)
    root=shoe.obj('lamp_01',(-20,4.5,.15))
    g=Geo()
    g.lathe(iron,(0,y,0),[(.07,.145),(.158,.141),(.21,.105),(.535,.091),(.652,.067),
                           (.703,.091),(.781,.061),(3.119,.038),(3.193,.064),(3.239,.042),
                           (3.836,.039),(3.862,.061),(3.935,.033),(4,.006)],24)
    for z,r,h in [(.148,.145,.035),(.69,.093,.027),(3.18,.065,.032),(3.84,.065,.035)]:
        g.lathe(gilt,(0,y,0),[(z,r),(z+h,r)],12,cap=False)
    part(root,'pole',1,g)
    arm=Geo()
    arm.path(iron,[(0,y,3.682),(0,.155,3.735),(0,-.268,3.735),(0,-.416,3.661),(0,-.416,3.579)],.037,8)
    arm.path(iron,[(0,.35,3.279),(0,.199,3.344),(0,-.005,3.598),(0,-.14,3.687),
                    (0,-.214,3.616),(0,-.193,3.544),(0,-.126,3.54)],.019,6)
    ring(arm,gilt,(0,.198,3.575),.116,.016,12,4,X)
    part(root,'arm',1,arm)
    head=Geo()
    p=(0,-.416,0)
    head.lathe(iron,p,[(2.82,.017),(2.896,.071),(2.95,.112),(2.999,.177),(3.033,.159)],8,smooth=False)
    head.lathe(bulb,p,[(3.027,.149),(3.435,.236)],8,cap=False,smooth=False)
    head.lathe(iron,p,[(3.41,.238),(3.456,.277),(3.478,.269),(3.555,.102),(3.624,.055)],8,smooth=False)
    head.lathe(gilt,p,[(3.43,.256),(3.453,.278)],8,cap=False)
    for i in range(8):
        a=i*pi/4
        bar(head,iron,(.154*cos(a),p[1]+.154*sin(a),3.016),(.243*cos(a),p[1]+.243*sin(a),3.423),.019)
    part(root,'head',1,head)
    # Centre the asymmetric bracket on the specified lamp coordinate.
    for obj in [root]+list(root.children):
        obj.data.transform(Matrix.Translation((0,.089,0)))
    return root
lamp=streetlamp()
for i in range(1,6):
    copy_prop(lamp,f'lamp_{i+1:02}',(-20+20*(i//2),-4.5 if i%2 else 4.5,.15),pi if i%2 else 0)

def bench():
    frame=Geo()
    for y in (-.154,.121):
        frame.box(iron,(0,y,.332),(1.347,.045,.054))
    root=frame.obj('bench_01',(-18,6.3,.15))
    for j in range(5):
        g=Geo()
        if j<3:
            y=-.223+.159*j
            bevel(g,wood,(0,y,.417),(1.8,.153,.058),.009,cut=.013)
            for x in (-.683,.683):
                g.pipe(gilt,(x,y,.443),(x,y,.45),.013,6)
        else:
            y=.197+(j-3)*.061
            z=.629+(j-3)*.189
            bevel(g,wood,(0,0,0),(1.8,.16,.05),.009,cut=.017)
            for x in (-.683,.683):g.pipe(gilt,(x,0,.025),(x,0,.033),.013,6)
            g.transform(lambda x,b,c:(x,y+.224*b-.975*c,z+.975*b+.224*c))
        part(root,'slat',j+1,g)
    for j,x in enumerate((-.683,.683),1):
        g=Geo()
        g.path(iron,[(0,-.214,.032),(0,-.087,.245),(0,-.12,.349),
                     (0,.145,.349),(0,.258,.831)],.037,8)
        g.pipe(iron,(0,.188,.021),(0,.059,.341),.036,8)
        g.box(iron,(0,-.035,.371),(.084,.47,.036))
        for y in (-.226,.19):
            g.box(iron,(0,y,.019),(.103,.13,.038))
        part(root,'leg',j,g,(x,0,0))
        rest=Geo()
        rest.path(iron,[(0,-.124,.446),(0,-.182,.537),(0,-.175,.593),(0,-.124,.638),
                         (0,.048,.654),(0,.183,.643)],.025,8)
        rest.box(wood,(0,-.019,.667),(.077,.262,.035))
        part(root,'armrest',j,rest,(x,0,0))
    return root
seat=bench()
copy_prop(seat,'bench_02',(8,-6.3,.15),pi)
copy_prop(seat,'bench_03',(22,6.3,.15))
def bin_model():
    g=Geo()
    g.lathe(iron,(0,0,0),[(0,.204),(.055,.218),(.117,.211),(.727,.235),(.792,.25)],24)
    g.lathe(blue,(0,0,0),[(.149,.215),(.686,.239)],24,cap=False)
    for k in range(16):
        t=k*tau/16
        bar(g,iron,(.219*cos(t),.219*sin(t),.1),(.238*cos(t),.238*sin(t),.753),.023)
    g.lathe(gilt,(0,0,0),[(.696,.242),(.726,.246)],24,cap=False)
    g.lathe(black,(0,0,0),[(.776,.185),(.939,.166)],24,cap=False)
    for x in (-.214,.214):g.box(iron,(x,0,.86),(.032,.132,.178))
    root=g.obj('bin_01',(-16,6.4,.15))
    lid=Geo().lathe(iron,(0,0,0),[(.906,.25),(.932,.25),(.98,.207),(1,.11)],24)
    part(root,'lid',1,lid)
    return root
bin1=bin_model()
for i,(x,y) in enumerate([(10.2,-6.4),(-4,-4.6),(24,6.4)],2):
    copy_prop(bin1,f'bin_{i:02}',(x,y,.15))
def bollard():
    b=Geo().lathe(iron,(0,0,0),[(0,.075),(.061,.075),(.093,.055),(.732,.051),(.766,.064),(.813,.057),(.86,.06),(.889,.038),(.9,.011)],24)
    b.lathe(paint,(0,0,0),[(.655,.053),(.726,.053)],24,cap=False)
    b.lathe(gilt,(0,0,0),[(.81,.061),(.839,.063)],24,cap=False)
    return b.obj('bollard_01',(9,4.25,.15))
post=bollard()
for i in range(1,8):
    copy_prop(post,f'bollard_{i+1:02}',([9,10,14,15][i//2],-4.25 if i%2 else 4.25,.15))

# Bakery canopy. Each panel includes a scalloped section of the valance.
group=market
awning=node("awning_01",None,(0,6.4,2.9))
for i in range(9):
    g=Geo()
    w=5/9
    m=awningred if i%2==0 else awningcream
    g.loft(m,[[(x,y,z) for x,y,z in [(-w/2,-.6,.151+t),(w/2,-.6,.151+t),
                                      (w/2,.6,.476+t),(-w/2,.6,.476+t)]] for t in (0,.024)])
    curve=[(w*j/8-w/2,.076-.076*sin(pi*j/8)) for j in range(9)]
    g.prism(m,curve+[(w/2,.156),(-w/2,.156)],-.6,-.583)
    part(awning,'stripe',i+1,g,((i-4)*w,0,0))
brace=Geo()
for s in (-1,1):
    brace.pipe(iron,(s*2.39,.564,.047),(s*2.39,-.581,.132),.019,8)
    brace.pipe(iron,(s*2.39,-.225,.101),(s*2.39,.371,.431),.011,6)
brace.pipe(gilt,(-2.482,-.57,.14),(2.482,-.57,.14),.021,8)
part(awning,'support',1,brace)
stairs=node('stairs_01',None,(16,-6.55,.15))
for i in range(3):
    dz=.15*(i+1)
    g=Geo()
    bevel(g,curb,(0,0,dz/2),(1.6,.3,dz),.009)
    g.box(cream,(0,.145,dz-.027),(1.58,.01,.025))
    g.box(zinc,(0,.148,dz-.094),(1.57,.004,.079))
    part(stairs,'step',1+i,g,(0,.3-.3*i,0))
for s in (-1,1):
    g=Geo()
    for j in range(3):
        g.pipe(iron,(0,.309-.3*j,.15+.15*j),(0,.309-.3*j,.999+.15*j),.023,8)
        g.lathe(iron,(0,.309-.3*j,.15+.15*j),[(0,.052),(.044,.045)],8)
    g.path(iron,[(0,.412,.956),(0,.379,.963),(0,-.342,1.324),(0,-.432,1.324)],.037,10)
    part(stairs,'handrail',1 if s<0 else 2,g,(s*.746,0,0))

def cafe_table():
    g=Geo().lathe(iron,(0,0,0),[(0,.208),(.038,.206),(.082,.144),(.125,.059)],16)
    root=g.obj("table_01",(-3,5.6,.15))
    stem=Geo().lathe(iron,(0,0,0),[(.08,.087),(.201,.045),(.559,.036),(.66,.068),(.697,.163)],16)
    stem.lathe(gilt,(0,0,0),[(.14,.067),(.178,.057)],16,cap=False)
    part(root,'leg',1,stem)
    top=Geo().lathe(gilt,(0,0,0),[(.687,.324),(.708,.35),(.743,.35)],32)
    top.lathe(awningcream,(0,0,0),[(.742,.34),(.75,.337)],32)
    top.lathe(cherry,(0,0,0),[(.75,.302),(.7507,.281)],32,cap=False)
    part(root,'top',1,top)
    return root
table=cafe_table()
copy_prop(table,"table_02",(2,5.6,.15))
def chair():
    g=Geo()
    for y in [-.161,.161]:g.box(blue,(0,y,.379),(.381,.033,.059))
    root=g.obj('chair_01',(-3.65,5.6,.15))
    g=Geo()
    for j in range(5):
        bevel(g,wood,((j-2)*.083+.012,0,.444),(.076,.444,.035),.005,cut=.014)
    part(root,'seat',1,g)
    g=Geo()
    for z in [.688,.837]:
        g.box(blue if z<.79 else wood,(-.2,0,z),(.041,.444,.123))
        g.box(gilt,(-.178,0,z+.04),(.005,.439,.009))
    for s in (-1,1):
        g.pipe(blue,(-.17,.169*s,.428),(-.208,.197*s,.884),.017,8)
    part(root,'back',1,g)
    for i in range(4):
        x,y=rectangle(2,2)[i]
        leg=Geo().pipe(blue,(x*.203,y*.2,.011),(x*.151,y*.155,.43),.016,8,.021)
        leg.pipe(iron,(x*.203,y*.2,.001),(x*.202,y*.2,.024),.02,8)
        part(root,'leg',1+i,leg)
    return root
c1=chair()
for j,x in enumerate([-2.35,1.35,2.65],2):
    copy_prop(c1,'chair_%02d'%j,(x,5.6,.15),pi if j%2==0 else 0)

# Linked Tilia street trees. Seven individual crowns grow from a single
# tapering leader and four lateral forks. No particles or generated instances.
group=green
def unit_sphere():
    # One subdivision of an icosahedron, with vertices welded on the edges.
    p=[V(Z),-V(Z)]
    for k in range(10):
        p.append(V((2*cos(pi*k/5),2*sin(pi*k/5),1 if k%2==0 else -1)).normalized())
    f=[]
    def add(a,b,c):
        if (p[b]-p[a]).cross(p[c]-p[a]).dot(p[a])<0:f.append((a,c,b))
        else:f.append((a,b,c))
    for k in range(10):
        a,b,c=2+k,2+(k+1)%10,2+(k+2)%10
        add(a,b,c)
        add(k%2,c,a)
    mid={}
    def split(a,b):
        edge=min(a,b),max(a,b)
        if edge not in mid:
            mid[edge]=len(p)
            p.append((p[a]+p[b]).normalized())
        return mid[edge]
    orig=f;f=[]
    for a,b,c in orig:
        d=split(a,b);e=split(b,c);h=split(c,a)
        f.extend([(a,d,h),(d,b,e),(h,e,c),(d,e,h)])
    return p,f,orig

ico,icofaces,petals=unit_sphere()
def crown(pos,dim,index):
    g=Geo()
    r=random.Random(826+index*5)
    origin=V(pos)
    colors=[(.124,.312,.049),(.178,.341,.036),(.226,.412,.048),(.152,.338,.036),
            (.204,.401,.047),(.246,.452,.057),(.264,.46,.085)]
    base=colors[index]
    def radial(q):
        return V((q.x*dim[0],q.y*dim[1],q.z*dim[2]))
    def colour(q,w):
        k=max(0,min(1,.495+.47*q.z+.085*q.x+.062*sin(q.x*13+2*index)))
        return tuple(min(1,v) for v in mul((base[0]*(.45+.84*k),base[1],base[2]*(1.62-.82*k)),w*(.35+.81*k)))
    pts=[];cols=[]
    for q in ico:
        pts.append(origin+radial(q)*r.uniform(.742,.997))
        cols.append(colour(q,r.uniform(.36,.75)))
    g.patch(pts,icofaces,leaves,True,cols)
    # Pairs and trios of folded leaves along a quasi-uniform spiral.
    count=157
    for j in range(count):
        a=j*2.39996323+index*3.012
        h=(j+.5)/count*2-1
        q=V((sqrt(1-h*h)*cos(a),sqrt(1-h*h)*sin(a),h))
        u=q.cross(V(Z)).normalized()
        v=q.cross(u)
        foot=origin+radial(q)*r.uniform(.67,.902)
        phase=r.uniform(0,tau)
        for k in range(r.choice((2,3,3))):
            a=phase+tau*k/3
            tangent=u*cos(a)+v*sin(a)
            normal=q.cross(tangent)
            sz=r.uniform(.097,.191)
            tip=foot+(q*r.uniform(.69,1.58)+tangent*1.22)*sz
            tip.z-=sz*r.uniform(.15,.83)
            centre=foot.lerp(tip,.53)
            c=colour(q,r.uniform(.756,1.451))
            off=(normal+.22*q)*sz*.512
            verts=[foot,centre-off,tip,centre+off+q*sz*.21]
            g.patch(verts,[(0,1,2),(0,2,3)],leaves,c=[mul(c,.56),mul(c,.874),mul(c,1.15),c])
    return g
def linden():
    g=Geo()
    g.lathe(iron,(0,0,0),[(0,.6),(.009,.599)],24)
    g.lathe(zinc,(0,0,0),[(.01,.595),(.011,.542)],24,cap=False)
    g.lathe(zinc,(0,0,0),[(.01,.32),(.012,.268)],24,cap=False)
    for k in range(32):
        a=k*tau/32
        g.quad(zinc,[(r*cos(a+b),r*sin(a+b),.012) for r,b in [(.256,-.041),(.566,-.041),(.566,.041),(.256,.041)]])
    g.lathe(shadow,(0,0,0),[(.011,.231),(.013,.233)],16)
    root=g.obj('tree_01',(-14,5.5,.15))
    woodcol=(.179,.093,.044)
    t=Geo()
    rings=[];cols=[]
    for x,y,z,r,f in [(0,0,.002,.212,.43),(0,0,.147,.165,.784),(-.035,.004,.849,.126,.925),
                     (-.016,-.025,1.573,.112,1.01),(.052,-.014,2.035,.102,.828),
                     (-.012,.076,2.558,.076,.552),(-.12,.154,3.051,.053,.426),(.088,.009,3.949,.024,.52)]:
        rings.append([(x+r*cos(j*tau/24),y+r*sin(j*tau/24),z) for j in range(24)])
        cols.extend([mul(woodcol,f*(.89+.31*sin(j*4.292))) for j in range(24)])
    t.loft(bark,rings,smooth=True,c=cols)
    part(root,'trunk',1,t)
    tips=[(-.745,.182,2.98),(.851,.09,3.014),(-.218,-.865,3.122),(.216,.749,3.319)]
    for j,pt in enumerate(tips):
        g=Geo()
        a=V((0,0,1.58+j*.146))
        b=a.lerp(V(pt),.39)
        b.z-=.193
        c=a.lerp(V(pt),.74)
        c.x+=.121*(-1 if j%2 else 1)
        for p,q,r,w in [(a,b,.091,.068),(b,c,.071,.047),(c,V(pt),.051,.029)]:
            v=(q-p).normalized()
            g.pipe(bark,p-.034*v,q+.034*v,r,8,w,mul(woodcol,.759))
        g.pipe(bark,b,a.lerp(V(pt),.723)+V((.15,-.074,.503)),.047,7,.017,mul(woodcol,.68))
        end=c+V((.229*(-1)**j,.31*(-1)**(j//2),.621))
        g.pipe(bark,c,end,.031,6,.009,mul(woodcol,.62))
        part(root,'branch',j+1,g)
    lobes=[((-.692,.153,3.053),(.81,.825,.783)),((.739,.066,3.058),(.733,.82,.803)),
           ((-.115,-.706,3.264),(.863,.767,.755)),((.073,.733,3.355),(.848,.749,.829)),
           ((-.511,-.23,3.963),(.838,.789,.747)),((.503,.22,4.059),(.847,.745,.798)),
           ((-.106,-.054,4.374),(.746,.71,.65))]
    crowns=[crown(p,scale,i) for i,(p,scale) in enumerate(lobes)]
    low=[min(p[i] for g in crowns for p in g.v) for i in range(3)]
    high=[max(p[i] for g in crowns for p in g.v) for i in range(3)]
    def normalise(x,y,z):
        return ((x-low[0])*3/(high[0]-low[0])-1.5,(y-low[1])*3/(high[1]-low[1])-1.5,z*5/high[2])
    for i,g in enumerate(crowns):
        g.transform(normalise)
        part(root,'clump',i+1,g)
    return root
tree=linden()
tree_spots=[(-14,5.5),(-6,-5.5),(6.5,5.5),(18,-5.5),(27,5.5)]
for i,(x,y) in enumerate(tree_spots[1:],2):
    copy_prop(tree,'tree_%02d'%i,(x,y,.15),[.5,1.5,1,.5][i-2]*pi)

# A small upright city cycle with a rear carrier and a sprung leather saddle.
group=traffic
def bicycle():
    root=node('bicycle_01',None,(6.5,6.5,.15))
    g=Geo()
    for i,x in enumerate((-.55,.55)):
        wheel=Geo()
        ring(wheel,black,(0,0,0),.309,.021,32,8)
        wheel.lathe(silver,(0,0,0),[(.013,.292),(.012,.279),(-.012,.279),(-.013,.292)],32,Y,False)
        part(root,'wheel',i+1,wheel,(x,0,.33))
        # Endpoints lie on a radius measured from each hub, at 15° + k*30°.
        for j in range(12):
            theta=pi/12+j*tau/12
            vec=V((cos(theta),0,sin(theta)))
            spoke=Geo().pipe(silver,-.151*vec,.151*vec,.0036,5)
            part(root,'spoke',i*12+j+1,spoke,V((x,0,.33))+.17*vec)
        g.pipe(zinc,(x,-.068,.33),(x,.068,.33),.023,10)
        g.pipe(silver,(x,-.073,.33),(x,.073,.33),.011,8)
        # Enamel mudguards made from bent sheet.
        path=[]
        for j in range(15):
            t=.28+j*.174 if i==0 else .707+j*.141
            path.append([(x+r*cos(t),w,.33+r*sin(t)) for r,w in [(.343,-.036),(.354,0),(.343,.036)]])
        g.loft(blue,path,False,True,close=False)
    crank=(-.092,0,.318)
    seat=(-.21,0,.815)
    head=(.377,0,.866)
    neck=(.419,0,.718)
    g.pipe(redcar,crank,seat,.024,10)
    g.pipe(redcar,crank,neck,.024,10)
    g.pipe(redcar,head,neck,.025,10)
    g.pipe(redcar,(-.196,0,.766),(.389,0,.816),.017,10)
    for s in (-1,1):
        a=(-.55,s*.047,.33)
        g.pipe(redcar,a,(-.097,s*.036,.318),.012,8)
        g.pipe(redcar,a,(-.197,s*.02,.786),.013,8)
        g.path(redcar,[(.421,0,.742),(.434,s*.055,.656),(.501,s*.055,.395),(.55,s*.049,.33)],.014,8)
        g.pipe(iron,(-.55,s*.056,.33),(-.693,s*.062,.731),.009,6)
        g.pipe(iron,(-.55,s*.056,.33),(-.394,s*.062,.731),.009,6)
        g.pipe(iron,(-.762,s*.062,.726),(-.262,s*.062,.726),.011,6)
    for x in (-.762,-.635,-.503,-.362,-.264):
        g.pipe(iron,(x,-.063,.725),(x,.063,.725),.009,6)
    g.pipe(silver,seat,(-.243,0,.954),.014,8)
    g.box(brake,(-.772,0,.722),(.027,.073,.039))
    g.pipe(silver,(-.092,-.088,.318),(-.092,.088,.318),.021,12)
    ring(g,silver,(-.092,-.069,.318),.09,.011,20,5)
    ring(g,zinc,(-.55,-.069,.33),.043,.008,14,5)
    for s in (-1,1):
        g.pipe(iron,(-.55,-.073,.33+s*.043),(-.092,-.073,.318+s*.09),.006,6)
        g.pipe(silver,(-.092,s*.088,.318),(-.092+s*.123,s*.088,.318+s*.101),.012,6)
        g.box(iron,(-.092+s*.123,s*.138,.318+s*.101),(.085,.108,.023))
        g.box(gilt,(-.092+s*.123,s*.193,.318+s*.101),(.068,.004,.014))
    g.pipe(iron,(-.254,-.044,.326),(-.336,-.146,.006),.008,6)
    part(root,'chassis',1,g)
    sadd=Geo().loft(wood,[[(-.238+x*size,y*size,z) for x,y in [(-.127,-.072),(-.089,-.096),(.017,-.079),
                    (.103,-.026),(.157,-.023),(.161,.021),(.103,.026),(.017,.079),(-.089,.096),(-.127,.072)]]
                    for z,size in [(.926,.74),(.953,1),(.98,.9)]])
    part(root,'saddle',1,sadd)
    h=Geo()
    h.path(silver,[head,(.359,0,.944),(.421,0,.982)],.016,8)
    h.path(silver,[(.267,-.271,1.017),(.391,-.181,1.017),(.423,-.082,.98),(.423,.082,.98),
                   (.391,.181,1.017),(.267,.271,1.017)],.013,8)
    for s in (-1,1):
        h.pipe(wood,(.371,.197*s,1.017),(.251,.28*s,1.017),.019,8)
    h.lathe(gilt,(.379,-.16,.997),[(.023,.033),(.043,.029),(.053,.01)],10)
    h.lathe(iron,(.424,0,.785),[(0,.035),(.064,.046)],10,X)
    h.pipe(bulb,(.487,0,.785),(.497,0,.785),.04,10)
    part(root,'handlebar',1,h)
bicycle()

# Two compact European hatchbacks. Body sections fold back behind real
# wheel openings. The tyres, wheel discs and cast spokes share a single mesh.
@lru_cache(None)
def tyre():
    w=Geo()
    w.lathe(black,(0,0,0),[(-.12,.211),(-.116,.267),(-.094,.316),(-.072,.33),(.071,.33),
                         (.097,.322),(.115,.293),(.12,.249),(.118,.216),(.093,.202)],32,Y,False)
    w.lathe(silver,(0,0,0),[(.092,.217),(.119,.216),(.117,.204),(.083,.187)],32,Y,False)
    w.lathe(iron,(0,0,0),[(-.095,.208),(.068,.206)],24,Y)
    w.lathe(zinc,(0,0,0),[(.071,.169),(.08,.169)],24,Y)
    for j in range(8):
        t=tau*j/8
        shape=[(.039,-.262),(.133,-.078),(.205,-.109),(.206,.115),(.111,.145),(.042,.346)]
        outline=[(rad*cos(t+u),rad*sin(t+u)) for rad,u in shape]
        w.prism(silver,outline,.083,.113)
    w.lathe(silver,(0,0,0),[(.081,.067),(.11,.068),(.119,.046)],16,Y)
    w.lathe(iron,(0,0,0),[(.118,.038),(.1199,.036)],16,Y)
    for j in range(5):
        a=tau*j/5
        w.pipe(iron,(.049*cos(a),.111,.049*sin(a)),(.049*cos(a),.118,.049*sin(a)),.007,5)
    return w.mesh('Alloy rim and radial tyre')

def cabin(root,m,sport):
    # Parameterised swept glass. t runs from the belt line to the roof.
    lo,hi=(-1.768,-1.049) if sport else (-1.799,-1.316)
    fore=.242 if sport else .304
    def shape(t):
        return (lo+(hi-lo)*t,1.005+(fore-1.005)*t,.799-.155*t+.025*sin(pi*t),.909+.514*t)
    def side(u,t,s,offset=0):
        a,b,w,z=shape(t)
        return a+(b-a)*u,s*(w+offset-.025*(2*u-1)**2),z
    def curved(u,t,s,offset=0):
        a,b,w,z=shape(t)
        return ((b if s>0 else a)+s*(.109*(1-.536*t)*(1-u*u)+offset),u*(w-.094),z+.025*(1-u*u))
    # Smooth body-colour pillars surrounding the separately inset glazing.
    cabin=Geo()
    shell=[]
    for t in (0,.26,.7,1):
        outline=[curved(j/5,t,1) for j in range(-5,6)]
        outline+=[side(1-j/5,t,1) for j in range(6)]
        outline+=[curved(-j/5,t,-1) for j in range(-5,6)]
        outline+=[side(j/5,t,-1) for j in range(6)]
        shell.append(outline)
    cabin.loft(m,shell,False,True)
    # A thin raised cap and a gently crowned roof panel.
    rmat=navy if sport else cream
    centre=(fore+hi)*.5
    rr=[]
    for height,scale in [(1.434,1.023),(1.475,1.013),(1.497,.952),(1.5,.796)]:
        rr.append([(centre+(x-centre)*scale,y*scale,height) for x,y,z in shell[-1]])
    cabin.loft(rmat,[shell[-1]]+rr,True,True)
    part(root,'coachwork',1,cabin)
    dark=(.018,.044,.069);sky=(.143,.311,.434)
    def glaze(g,fn,u0,u1,t0,t1,s,sgn,isfront):
        for border in [True,False]:
            mat=black if border else tintcar
            margin=.021 if border else 0
            us=[u0-margin+(u1-u0+2*margin)*j/10 for j in range(11)]
            if sgn==-1:us=us[::-1]
            ts=[t0-margin,.373,.485,.732,t1+margin]
            cs=[];rings=[]
            for j,t in enumerate(ts):
                row=[]
                for u in us:
                    tt=t if j!=2 else t+.049*cos(3*u)
                    row.append(fn(u,tt,s,.012 if border else .022))
                    col=[dark,(.033,.078,.115),(.086,.176,.262),(.102,.216,.294),sky][j]
                    cs.append(mul(col,(1-.24*abs(u))*(1 if isfront else .717)))
                rings.append(row)
            g.loft(mat,rings,False,True,None if border else cs,False)
    for sign in (-1,1):
        g=Geo()
        glaze(g,curved,-.962,.962,.063,.952,sign,sign,True)
        part(root,'windshield' if sign==1 else 'hatch',1,g)
        g=Geo()
        # The central black pillar separates the two roll-down lights.
        for u,v in ((.046,.438),(.486,.954)):
            glaze(g,side,u,v,.081,.929,sign,-sign,False)
        g.loft(black,[[side(u,t,sign,.015) for u in (.433,.49)] for t in (.064,.94)],False,False,close=False)
        g.path(silver,[side(u/6,.04,sign,.019) for u in range(7)],.013,5)
        part(root,'lightside',1 if sign<0 else 2,g)
    fittings=Geo()
    for j in (-1,1):
        fittings.path(iron,[curved(u,.087+.04*u,1,.031) for u in (j*.031,j*.293,j*.766)],.011,5)
        p=side(.87,.147,j,.01)
        fittings.pipe(black,p,(p[0]-.028,j*.858,1.049),.024,7)
        x=p[0]-.053
        fittings.loft(m,[[(x+u,j*.861+v,z) for u,v in rectangle(w,d,.031)]
                         for z,w,d in [(1.018,.124,.144),(1.066,.157,.181),(1.123,.133,.145)]],True,True)
        fittings.box(silver,(x-.073,j*.861,1.071),(.008,.113,.064))
    fittings.box(rmat,(hi-.04,0,1.423),(.181,1.246,.048))
    fittings.box(brake,(hi-.133,0,1.42),(.008,.396,.028))
    part(root,'mirrors',1,fittings)

def auto_body(root,m,sport):
    def arch(x):
        dx=abs(abs(x)-1.35)
        if dx>.379:return .205
        return .33+sqrt(max(0,.369**2-dx**2))
    def halfwidth(x):
        return .887-.014*cos(x*2)-.206*(max(0,abs(x)-1.762)/.32)**2.814
    def deck(x):
        return .963-.186*(max(0,x-.89)/1.21)**1.39-.025*max(0,-x-1.407)**2
    rings=[]
    xs=[-2.067,-2.047,-1.998,-1.944,-1.828,-.797,-.592,-.28,.222,.563,.851,1.874,1.99,2.045,2.067]
    for x in (-1.35,1.35):
        xs.extend([x-.402,x-.381,x+.381,x+.402]+[x+.369*cos(j*pi/12) for j in range(13)])
    xs.sort()
    for x in xs:
        w=halfwidth(x);top=deck(x);bottom=arch(x)
        edge=min(.767,top-.073)
        if abs(x)>1.898:bottom+=.061*((abs(x)-1.898)/.169)
        shape=[(.349*w,top-.007),(.734*w,top-.026),(.887*w,top-.046),(.969*w,top-.083),
               (.993*w,edge+.042),(w,edge),(.996*w,edge*.413+.587*bottom),(.978*w,bottom+.028),
               (.958*w,bottom),(.744*w,bottom-.007)]
        rings.append([(x,0,top)]+[(x,-y,z) for y,z in shape]+[(x,y,z) for y,z in shape[::-1]])
    g=Geo().loft(m,rings,True,True)
    g.box(black,(0,0,.389),(3.862,1.349,.456))
    for s in (-1,1):
        # Recess outline, swaged wheel arch lips, sills and the shut lines.
        for x in (-1.35,1.35):
            arc=[(x-.374,.212)]+[(x-.368*cos(i*pi/16),.33+.368*sin(i*pi/16)) for i in range(17)]+[(x+.374,.212)]
            g.path(black,[(a,s*(halfwidth(a)*.976),z) for a,z in arc],.021,6)
            g.path(m,[(a,s*(halfwidth(a)*.999),z+.032) for a,z in arc],.019,5)
        g.box(iron,(0,s*.866,.214),(1.94,.054,.072))
        g.path(silver,[(x,s*(halfwidth(x)+.002),.75) for x in (-1.91,-1.739,-1.436,-.65,0,.667,1.385,1.693,1.81)],.009,6)
        for x0,x1 in ((-.946,-1.267),(-.31,-.317),(.881,.8)):
            g.path(iron,[(x0,s*(halfwidth(x0)*.982),.252),(x0,s*halfwidth(x0),.518),
                         (x1,s*(halfwidth(x1)+.004),.776),(x1,s*(halfwidth(x1)*.92),.899)],.006,5)
        for x in [-1.025,-.111]:
            g.box(black,(x,s*halfwidth(x),.803),(.197,.029,.048))
            g.box(silver,(x,s*(halfwidth(x)+.012),.807),(.177,.037,.029))
        # Fine creases at the bonnet edges, rising towards the A pillars.
        g.path(m,[(x,s*.58,deck(x)-.01) for x in (1,1.171,1.43,1.652,1.875,2.04)],.017,6)
    part(root,'body',1,g)
    cabin(root,m,sport)

def plate(g,x,sign):
    g.box(black,(x,0,.482),(.022,.543,.143))
    g.box(white,(x+sign*.012,0,.482),(.017,.499,.107))
    for side in (-1,1):g.box(navy,(x+sign*.021,.231*side,.482),(.008,.035,.109))
    marks=[0b1110111,0b0101111,0b1101101,0b1111101,0b0101101,0b0100111,0b1111011]
    for i,mask in enumerate(marks):
        y=(i-3)*.056
        for bit,(dy,dz,w,h) in enumerate([(0,.033,.031,.01),(0,0,.031,.009),(0,-.033,.031,.01),
                                         (-.016,-.016,.008,.036),(.016,-.016,.008,.036),(-.016,.016,.008,.036),(.016,.016,.008,.036)]):
            if mask>>bit&1:
                g.quad(iron,[(x+sign*.026,sign*(y+dy+r),.482+dz+t) for r,t in rectangle(w,h)])
def auto_trim(root,m,sport):
    for k,s in enumerate((-1,1)):
        # Bezel, inset reflector, indicator and LED running light.
        h=Geo()
        if sport:
            h.lathe(iron,(2.021,s*.557,.647),[(0,.119),(.062,.12)],8,X)
            h.box(iron,(2.058,s*.503,.657),(.044,.308,.181))
            h.box(silver,(2.077,s*.517,.649),(.026,.29,.145))
            h.box(white,(2.088,s*.521,.648),(.016,.268,.116))
            h.box(bulb,(2.097,s*.521,.69),(.006,.266,.017))
            for dy in (-.066,.05):
                h.pipe(bulb,(2.079,s*(.52+dy),.634),(2.101,s*(.52+dy),.634),.042,12)
        else:
            h.lathe(silver,(1.989,s*.558,.671),[(0,.132),(.092,.135),(.096,.117)],24,X)
            h.lathe(white,(2.077,s*.558,.671),[(0,.115),(.014,.108),(.022,.065)],24,X)
            ring(h,bulb,(2.09,s*.558,.671),.091,.009,20,5,X)
        h.box(gilt,(2.069,s*.695,.565),(.019,.074,.042))
        part(root,'headlight',k+1,h)
    g=Geo()
    for s in (-1,1):
        # Wraparound rear lenses.
        g.box(iron,(-2.056,s*.571,.698),(.046,.289,.266))
        g.box(brake,(-2.073,s*.576,.707),(.042,.261,.227))
        g.box(white,(-2.095,s*.576,.689),(.006,.215,.041))
        g.box(gilt,(-2.098,s*.621,.776),(.005,.128,.045))
        g.box(brake,(-2.004,s*.795,.715),(.079,.038,.115))
        g.box(iron,(2.07,s*.535,.36),(.034,.256,.113))
        g.pipe(white,(2.078,s*.534,.361),(2.098,s*.534,.361),.041,12)
        # Bumper facings and two-tone lower valances.
        g.box(iron,(s*2.045,0,.316),(.11,1.441,.122))
        g.box(silver,(s*2.095,0,.367),(.012,1.435,.022))
        plate(g,s*2.069,s)
    g.box(black,(2.067,0,.557),(.027,.799,.303))
    for i in range(4):g.box(zinc,(2.08,0,.59+.033*i),(.017,.762,.012))
    g.lathe(silver,(2.084,0,.661),[(0,.052),(.011,.046)],12,X)
    g.box(silver,(-2.072,0,.615),(.024,.746,.019))
    g.lathe(silver,(-2.068,0,.752),[(0,.053),(.018,.04)],12,(-1,0,0))
    g.lathe(zinc,(-2.093,.509,.209),[(0,.051),(.134,.056)],12,X)
    g.pipe(black,(-2.094,.509,.209),(-2.081,.509,.209),.043,12)
    part(root,'fittings',1,g)
def car(index,x,y,m):
    root=node(f'car_{index:02}',None,(x,y,0))
    if y>0:root.rotation_euler.z=pi
    for j in range(4):
        side=1 if j%2 else -1
        wheel=part(root,'wheel',4-j if y>0 else j+1,tyre(),(-1.35 if j<2 else 1.35,.8*side,.33))
        if side==-1:wheel.rotation_euler.z=pi
    auto_body(root,m,index==2)
    auto_trim(root,m,index==2)
car(1,-10,-3,redcar)
car(2,18,3,seacar)
bpy.context.view_layer.update()

# Vertex alpha allows soft, local grounding on the pavement, in both EEVEE
# and the GLB. These shadows describe contact, independent of sun direction.
contact=mat("Contact | soft occlusion",(.006,.009,.013),1,tint=True)
contact.surface_render_method='BLENDED'
nt=contact.node_tree
p=nt.nodes.get("Principled BSDF")
p.inputs["Specular IOR Level"].default_value=0
attr=next(n for n in nt.nodes if n.type=='VERTEX_COLOR')
nt.links.new(attr.outputs["Alpha"],p.inputs['Alpha'])
def shade(a):return (.004,.006,.009,a)
def spot(g,x,y,z,rx,ry,power,n=12,shape=1):
    def curve(t):return math.copysign(abs(t)**shape,t)
    outline=[(curve(cos(tau*i/n)),curve(sin(tau*i/n))) for i in range(n)]
    pts=[(x,y,z)]
    faces=[];colors=[shade(power)]
    for scale,k in ((.508,.721),(1,0)):
        pts.extend([(x+scale*rx*u,y+scale*ry*v,z) for u,v in outline])
        colors.extend([shade(power*k)]*n)
    for i in range(n):
        j=1+i;h=1+(i+1)%n
        faces.extend([(0,j,h),(j,j+n,h+n,h)])
    g.patch(pts,faces,contact,c=colors)
def falloff(g,points,a,b):
    g.quad(contact,points,[shade(a),shade(a),shade(b),shade(b)])
def occlusion():
    global group
    group=street
    g=Geo()
    for x,y in [(-10,-3),(18,3)]:
        spot(g,x,y,.008,2.44,1.193,.83,24,.436)
        for dx in (-1.35,1.35):
            for dy in (-.8,.8):
                spot(g,x+dx,y+dy,.012,.42,.336,.84,14,.77)
    for s in (-1,1):
        for d,t,a,b in [(4,3.892,.57,.169),(3.892,3.622,.169,0)]:
            falloff(g,[(-30*s,d*s,.014),(30*s,d*s,.014),(30*s,t*s,.014),(-30*s,t*s,.014)],a,b)
    ob=part(asphalt,'occlusion',1,g)
    ob.visible_shadow=False
    for s in (-1,1):
        g=Geo()
        def mark(x,y,rx,ry,p,n=12,t=1):
            spot(g,x,s*y,.1531,rx,ry,p,n,t)
        for d,t,a,b in [(7,6.664,.64,.19),(6.664,6.183,.19,0)]:
            falloff(g,[(-30*s,d*s,.153),(30*s,d*s,.153),(30*s,t*s,.153),(-30*s,t*s,.153)],a,b)
        for x in (-20,0,20):mark(x,4.929,.42,.42,.6)
        for x,y in tree_spots:
            if y*s>0:
                mark(x,abs(y),1.205,1.205,.34,18)
                mark(x,abs(y),.396,.396,.7)
        for x in [9,10,14,15]:mark(x,4.25,.214,.214,.57,9)
        for x,y in [(-16,6.4),(10.2,-6.4),(-4,-4.6),(24,6.4)]:
            if s*y>0:mark(x,abs(y),.485,.456,.765)
        for x in ([-18,22] if s==1 else [8]):
            mark(x,6.3,1.132,.536,.43,14,.754)
            for dx in (-.683,.683):
                for dy in (-.221,.199):
                    mark(x+dx,6.3+dy,.133,.154,.527,8)
        if s>0:
            for x in (-3,2):
                mark(x,5.6,.529,.481,.51)
                for dx in (-.65,.65):mark(x+dx,5.6,.343,.337,.349,12,.744)
            for x in (5.95,7.05):mark(x,6.5,.293,.074,.612)
            for x in (2.879,5.278):mark(x,6.441,.381,.377,.66)
            mark(-4.83,5.91,.431,.348,.337)
        if s<0:
            mark(-9.24,6.453,.382,.378,.66)
            mark(-16.336,6.101,.714,.376,.465,14,.62)
            mark(16,6.399,1.119,.598,.679,16,.339)
        ob=part(bpy.data.objects['sidewalk_'+('N' if s>0 else 'S')],'occlusion',1,g,(0,-5.5*s,0))
        ob.visible_shadow=False
    for s in (1,-1):
        group=north if s==1 else south
        for j in range(1,6):
            name='building_'+('N' if s==1 else 'S')+str(j)
            root=bpy.data.objects[name]
            h=bpy.data.objects[name+'_body'].dimensions.z
            g=Geo()
            for z,d,t,density in [(h-.3,.007,.363,.36),(3.86,.084,.269,.35),(4.13,.004,.26,.23)]:
                falloff(g,[(-5.964,d,z),(5.964,d,z),(5.964,d,z-t),(-5.964,d,z-t)],density,0)
            for k in range(round((h-4)/3)):
                for x in (-4.5,-1.5,1.5,4.5):
                    z=5.6+k*3-.902
                    falloff(g,[(x-.737,.004,z),(x+.737,.004,z),(x+.837,.004,z-.215),(x-.837,.004,z-.215)],.316,0)
                    for dx in (-1,1):
                        l=x+.679*dx;r=x+.789*dx
                        falloff(g,[(l,.003,z+.051),(l,.003,z+1.794),(r,.003,z+1.793),(r,.003,z+.05)],.25,0)
            part(root,'occlusion',1,g).visible_shadow=False
occlusion()

# Longitudinal wear on the tarmac is intentionally subtle and discontinuous.
def weather():
    n=road.node_tree.nodes
    link=road.node_tree.links.new
    uv=next(a for a in n if a.type=='TEX_COORD')
    rgb=next(a for a in n if a.type=='VALTORGB')
    sep=n.new('ShaderNodeSeparateXYZ')
    sep.location=(-1040,827)
    link(uv.outputs['Object'],sep.inputs[0])
    off=n.new('ShaderNodeMath')
    off.operation='ABSOLUTE';off.location=(-824,827)
    link(sep.outputs[1],off.inputs[0])
    scale=n.new('ShaderNodeMath')
    scale.operation='MULTIPLY';scale.location=(-634,827)
    link(off.outputs[0],scale.inputs[0]);scale.inputs[1].default_value=.25
    track=n.new('ShaderNodeValToRGB')
    track.location=(-446,828)
    r=track.color_ramp
    r.interpolation='EASE'
    for pos,val in [(0,.865),(.147,.994),(.308,.713),(.48,.998),(.72,.73),(.848,.914),(.98,.56)]:
        p=r.elements[0] if pos==0 else r.elements.new(pos)
        p.color=(val,val,val,1)
    link(scale.outputs[0],track.inputs[0])
    blend=n.new('ShaderNodeMixRGB')
    blend.blend_type='MULTIPLY';blend.inputs[0].default_value=.539
    blend.location=(-95,532)
    link(track.outputs[0],blend.inputs[2]);link(rgb.outputs[0],blend.inputs[1])
    # Give glTF a constant material factor as well as the Blender microtexture.
    albedo=n.new('ShaderNodeMix')
    albedo.data_type='RGBA'
    albedo.blend_type='MULTIPLY'
    albedo.inputs[0].default_value=1
    albedo.inputs[6].default_value=(.101,.113,.126,1)
    albedo.location=(104,433)
    for stop in rgb.color_ramp.elements:
        stop.color=tuple(stop.color[j]/albedo.inputs[6].default_value[j] for j in range(3))+(1,)
    link(blend.outputs[0],albedo.inputs[7])
    link(albedo.outputs[2],n.get("Principled BSDF").inputs[0])
weather()
bpy.context.view_layer.update()

# Street-level finishing details. Enamel number plates use the same inset
# borders and colours on residential doors on both sides of the street.
def numeral(g,x,y,z,digit,sign):
    patterns=[
        [[(0,0),(0,1),(.1,1.1),(.56,1.1),(.64,1),(.64,.1),(.55,0),(0,0)]],
        [[(.09,.882),(.362,1.102),(.362,0)],[(.121,0),(.594,0)]],
        [[(0,.841),(.143,1.105),(.495,1.105),(.657,.894),(.559,.661),(0,0),(.687,0)]],
        [[(0,1.08),(.627,1.08),(.267,.631),(.534,.61),(.665,.423),(.665,.162),(.44,0),(.176,0),(.027,.163)]],
        [[(.469,0),(.469,1.104),(0,.327),(.669,.327)]],
        [[(.645,1.092),(.076,1.092),(.036,.597),(.481,.623),(.658,.433),(.623,.163),(.471,0),(.141,0),(0,.124)]],
        [[(.613,1.067),(.319,1.06),(.081,.783),(.031,.307),(.152,.028),(.473,0),(.644,.189),(.621,.45),(.45,.572),(.031,.525)]],
        [[(0,1.101),(.653,1.101),(.145,0)]],
        [[(.326,.597),(.038,.84),(.137,1.083),(.548,1.075),(.615,.813),(.33,.56),(.01,.4),(.02,.154),(.214,0),(.568,.014),(.677,.238),(.326,.597)]],
        [[(.597,.563),(.273,.519),(.058,.609),(0,.948),(.224,1.113),(.463,1.088),(.636,.883),(.603,.34),(.443,.068),(.065,0)]]]
    for path in patterns[int(digit)]:
        path=[(x+(u-.312)*sign*.121,z+(v-.55)*.121) for u,v in path]
        for (u,v),(a,b) in zip(path,path[1:]):
            d=V((a-u,b-v)).normalized()
            w=.009*d.y;h=-.009*d.x
            g.quad(white,[(u-w,y,v-h),(u+w,y,v+h),(a+w,y,b+h),(a-w,y,b-h)])
for s in (1,-1):
    group=north if s==1 else south
    for j in range(5):
        root=bpy.data.objects['building_'+('N' if s==1 else 'S')+str(j+1)]
        shop=root.name in ('building_N3','building_S2')
        g=Geo()
        x=5.315 if not shop else 5.319
        z=1.955 if root.name!='building_S4' else 2.203
        g.box(iron,(x,.198 if shop else .108,z),(.371,.09 if shop else .081,.271))
        g.box(navy,(x,.249,z),(.339,.024,.242))
        for dx in (-.148,.148):
            panel(g,cream,x+dx,.262,z,.009,.222)
        for dz in (-.106,.106):
            panel(g,cream,x,.262,z+dz,.298,.009)
        for i,k in enumerate(str(12+j*2-(s==1))):numeral(g,x+(.065 if i else -.065)*s,.265,z,k,s)
        if not shop:
            for k,pt in enumerate(g.v):
                if k>=8:g.v[k]=(pt[0],pt[1]-.091,pt[2])
        part(root,"number",1,g)

# An A-frame slate for the baker and a rack of colourful editions for the
# bookseller. These goods stand independently on the paving.
group=market
def sandwich():
    g=Geo()
    for sign in (-1,1):
        for x in (-.28,.28):
            bar(g,wood,(x,.249*sign,.005),(x,0,1.06),.058)
            g.pipe(gilt,(x-.032,0,1.014),(x+.032,0,1.014),.018,6)
    for dz in (.211,.967):
        g.box(wood,(0,-.249+.237*dz,dz),(.584,.079,.062))
    slate=Geo()
    slate.box(iron,(0,0,.598),(.526,.046,.734))
    def mark(path,r=.008,m=awningcream):
        for a,b in zip(path,path[1:]):
            u,v=a;w,h=b
            d=V((w-u,h-v)).normalized()
            dx=r*d.y;dz=-r*d.x
            slate.quad(m,[(u+dx,-.027,v+dz),(w+dx,-.027,h+dz),(w-dx,-.027,h-dz),(u-dx,-.027,v-dz)])
    # Hand-lettered café menu and illustration in coloured chalk.
    for i,spelling in enumerate([[[(.81,1),(.28,1),(.051,.762),(.065,.191),(.247,0),(.828,.044)]],
                                 [[(0,0),(.393,1),(.84,0)],[(.19,.396),(.636,.396)]],
                                 [[(0,0),(0,1),(.725,1)],[(.031,.561),(.521,.561)]],
                                 [[(.766,1),(0,1),(0,0),(.799,0)],[(0,.523),(.568,.523)],[(.277,1.095),(.656,1.285)]]]):
        for path in spelling:
            mark([(-.189+i*.104+x*.087,.741+z*.098) for x,z in path],.007)
    for x in [-.031,.034]:
        mark([(x,.612),(x+.011,.641),(x-.004,.669)],.006,white)
    mark([(-.085,.594),(-.064,.532),(-.037,.51),(.04,.51),(.074,.529),(.088,.594),(-.085,.594)],.008,white)
    mark([(.081,.586),(.121,.59),(.128,.56),(.07,.539)],.009,white)
    mark([(-.119,.476),(.119,.476)],.008)
    for j in range(3):
        z=.424-.055*j
        mark([(-.179,z),(-.094,z+.004),(.053-j*.031,z)],.007,white)
        mark([(.11,z),(.173,z)],.006,white)
    mark([(-.193,.701),(.193,.701)],.006,clay)
    # Tilt both the slate and the drawn details with the trestle.
    slate.transform(lambda x,y,z:(x,y-.249+.237*z,z))
    root=g.obj('menu_01',(-4.83,5.91,.15))
    root.rotation_euler.z=.22
    part(root,'slate',1,slate)
    return root
sandwich()
def rack():
    g=Geo()
    r=random.Random(93)
    for side in (-1,1):
        g.box(wood,(side*.46,0,.557),(.044,.377,1.114))
    for j in range(3):
        z=.164+j*.328
        g.box(wood,(0,0,z),(.939,.407,.041))
        g.box(gilt,(0,.2,z+.111),(.916,.018,.022))
        for i in range(5):
            x=(i-2)*.169
            m=r.choice([redcar,navy,cream,clay,blue,wall[0]])
            g.box(m,(x,.126,z+.151),(.153,.047,.242))
            panel(g,awningcream,x,.151,z+.201,.105,.019)
            panel(g,gilt,x,.152,z+.169,.078,.013)
    g.obj("bookstall_01",(-16.336,-6.101,.15))
rack()

def espresso(x,y,index):
    # A small café setting, with a ceramic cup, coffee and a posy.
    g=Geo()
    g.lathe(white,(0,0,0),[(0,.063),(.012,.103),(.017,.095),(.014,.059)],16)
    g.lathe(white,(0,0,0),[(.014,.042),(.023,.054),(.106,.066),(.107,.059)],16)
    g.lathe(wood,(0,0,0),[(.106,.058),(.108,.053)],16)
    ring(g,white,(.071,0,.061),.032,.009,12,5,Y)
    g.lathe(gilt,(0,0,0),[(.086,.066),(.096,.066)],16,cap=False)
    g.obj(f"espresso_{index:02}",(x,y,.901))
def posy(x,y,n):
    g=Geo()
    g.lathe(blue,(0,0,0),[(0,.053),(.018,.056),(.093,.067),(.149,.028),(.183,.027)],12)
    g.lathe(gilt,(0,0,0),[(.166,.033),(.187,.033)],12)
    for i in range(6):
        a=i*tau/6
        top=V((.073*cos(a),.072*sin(a),.253+.082*sin(4*a)))
        g.pipe(blue,(0,0,.138),top,.005,4)
        g.patch([top+q*.044 for q in ico[:12]],
                petals,
                awningred if i%2 else awningcream)
    g.obj(f"posy_{n:02}",(x,y,.901))
for i,x in enumerate((-3,2)):
    espresso(x-.15,5.563,i*2+1)
    if i==1:espresso(x+.166,5.586,2)
    posy(x+.014,5.742,i+1)
# Terracotta bay planters flanking the glazed entrance.
def bayplanter():
    g=Geo()
    g.lathe(clay,(0,0,0),[(0,.163),(.064,.163),(.362,.221),(.385,.242),(.453,.242),(.465,.219)],16)
    g.lathe(cream,(0,0,0),[(.321,.216),(.355,.224)],16,cap=False)
    g.lathe(shadow,(0,0,0),[(.464,.207),(.466,.212)],16)
    r=random.Random(45)
    for i in range(110):
        t=i*2.39996
        a=r.uniform(.027,.196)
        z=.972-1.81*a+r.uniform(-.135,.069)
        p=V((a*cos(t),a*sin(t),.447))
        q=V((cos(t),sin(t),0))
        v=V((-sin(t),cos(t),0))
        size=r.uniform(.024,.068)
        tip=p+q*r.uniform(.039,.126)+V((0,0,z-.446))
        mid=p.lerp(tip,.586)+V((0,0,.104))
        c=r.choice([(.115,.286,.041),(.172,.347,.047),(.046,.188,.051),(.286,.39,.056)])
        g.patch([p,mid+v*size,tip,mid-v*size,mid+q*.027],
                [(0,1,4),(1,2,4),(2,3,4),(3,0,4)],leaves,c=[mul(c,.233),c,mul(c,1.149),c,mul(c,.864)])
        if i%6==0:
            scale=.038+r.uniform(-.016,.008)
            g.patch([tip+pt*scale for pt in ico[:12]],
                petals,
                awningred if (i//6)%4!=0 else awningcream)
    return g.mesh('Pots of geraniums')
pot=bayplanter()
for j,(x,y) in enumerate([(2.879,6.446),(5.278,6.425),(-9.24,-6.453)],1):
    a=node(f'planter_{j:02}',pot,(x,y,.15))
    a.rotation_euler.z=pi*j/2

# Cast warning studs in two rows of buff pavers by the zebra crossing.
group=street
for d,side in [(1,'N'),(-1,'S')]:
    g=Geo()
    for j in range(6):
        x=10.75+j*.5
        yy=-d*.982
        g.quad(pave,[(x+u,yy+v,.151) for u,v in rectangle(.491,.47)],(.784,.595,.299))
        for a in range(5):
            for b in range(5):
                p=x+(a-2)*.094
                q=yy+(b-2)*.092
                g.quad(pave,[(p+.022*cos(i*pi/3),q+.022*sin(i*pi/3),.155) for i in range(6)],(.51,.369,.204))
    part(bpy.data.objects['sidewalk_'+side],'warning',1,g)

# A little windblown litter. Each leaf has a central fold, and is laid
# separately in tree wells, on slabs or in the gutter.
def leaf_litter():
    rand=random.Random(51909)
    g=Geo()
    colors=[(.285,.35,.035),(.337,.292,.064),(.455,.152,.036),(.574,.415,.038),(.279,.212,.059)]
    def leaf(x,y,z):
        size=rand.uniform(.034,.079)
        a=rand.uniform(0,tau)
        u=V((cos(a),sin(a),0))*size
        v=V((-sin(a),cos(a),0))*size*.63
        p=V((x,y,z))
        c=rand.choice(colors)
        g.patch([p-u,p+v,p+u,p-v,p+V((0,0,.015))],
                [(1,0,4),(2,1,4),(3,2,4),(0,3,4)],detail,c=[mul(c,.667),c,mul(c,.924),mul(c,.728),mul(c,1.128)])
    for x,y in tree_spots:
        sign=1 if y>0 else -1
        for i in range(38):
            dx=rand.gauss(0,1.089);dy=rand.gauss(-.28,.741)
            if abs(dx)<2.78 and .64<math.hypot(dx,dy) and -1.42<dy<1.117:
                leaf(x+dx,y+sign*dy,.154)
        for i in range(23):
            dx=rand.gauss(0,1.356)
            if x+dx<29.93:leaf(x+dx,sign*rand.uniform(3.479,3.951),.0165)
    for i in range(90):
        x=rand.uniform(-29.8,29.8)
        y=rand.choice([-1,1])*rand.uniform(3.56,3.94)
        leaf(x,y,.017)
    g.obj("leaf_litter")
leaf_litter()
bpy.context.view_layer.update()

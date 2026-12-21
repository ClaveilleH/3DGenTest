"""Rue des Tilleuls. All dimensions in metres."""
import bpy, random
from math import sin, cos, pi, tau, sqrt
from mathutils import Vector
from functools import lru_cache

bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
sc.unit_settings.system='METRIC'
rnd=random.Random(72)
mats=[]
def paint(name, rgb, rough=.72, metal=0, emission=0, noise=None, gradient=None):
    m=bpy.data.materials.new(name)
    m.use_nodes=True
    m.diffuse_color=(*rgb,1)
    tree=m.node_tree
    def node(t): return tree.nodes.new("ShaderNode"+t)
    def link(a,b): tree.links.new(a,b)
    p=tree.nodes.get('Principled BSDF').inputs
    p['Base Color'].default_value=m.diffuse_color
    p['Roughness'].default_value=rough
    p['Metallic'].default_value=metal
    if emission:
        p['Emission Color'].default_value=m.diffuse_color
        p['Emission Strength'].default_value=emission
    if noise:
        n=node("TexNoise")
        link(node('TexCoord').outputs['Object'],n.inputs['Vector'])
        n.inputs['Scale'].default_value=noise[0]
        n.inputs['Detail'].default_value=3
        b=node("Bump")
        link(n.outputs['Fac'],b.inputs['Height'])
        b.inputs['Strength'].default_value=.38
        b.inputs['Distance'].default_value=noise[1]
        link(b.outputs[0],p['Normal'])
        if len(noise)>2:
            ramp=node('ValToRGB')
            link(n.outputs['Fac'],ramp.inputs[0])
            for e,pos,f in zip(ramp.color_ramp.elements,[.22,.78],noise[2:]):
                e.position=pos
                e.color=(*(v*f for v in rgb),1)
            link(ramp.outputs[0],p['Base Color'])
    if gradient:
        split=node("SeparateXYZ")
        link(node("TexCoord").outputs['Generated'],split.inputs[0])
        ramp=node("ValToRGB")
        link(split.outputs[2],ramp.inputs[0])
        for e,c in zip(ramp.color_ramp.elements,(rgb,gradient)):
            e.color=(*c,1)
        link(ramp.outputs[0],p['Base Color'])
    if not emission and len(mats)>=5 and name not in ("Black rubber","Cast iron"):
        ao=node("AmbientOcclusion")
        ao.inputs['Distance'].default_value=.84
        if p['Base Color'].is_linked:
            link(p['Base Color'].links[0].from_socket,ao.inputs['Color'])
        else:
            ao.inputs['Color'].default_value=m.diffuse_color
        link(ao.outputs[0],p['Base Color'])
    mats.append(m)
    return m

ochre,cream,brick,blue,sage=[paint(name,c,noise=(24,.008)) for name,c in zip(
    ['Safran','Vanille','Brique','Ardoise','Sauge'],
    [(.55,.33,.09),(.72,.62,.42),(.33,.07,.04),(.12,.18,.3),(.2,.3,.18)])]
ivory=paint("Alabaster",(.88,.81,.65))
white=paint("Porcelain",(.94,.93,.87))
sand=paint("Champagne limestone",(.58,.47,.33),noise=(12,.009,.78,1.15))
putty=paint("Limestone in shade",(.36,.29,.22))
stone=paint("Blue granite",(.24,.26,.27))
slate=paint("Lead",(.109,.13,.15),.53,.28)
iron=paint("Cast iron",(.024,.043,.048),.39,.38)
black=paint("Black rubber",(.012,.015,.021))
brass=paint("Gilt bronze",(.88,.5,.13),.27,.64)
silver=paint("Nickel",(.59,.66,.68),.25,.78)
glass=paint("Reflected sky",(.023,.055,.09),.16,.33,gradient=(.23,.43,.54))
dark=paint("Smoked glass",(.012,.027,.039),.19,.25,gradient=(.094,.17,.23))
light=paint("Opaline", (1,.74,.36),.31,emission=2.2)
lit=paint("Lamplight",(1,.52,.16),.32,emission=.48,gradient=(.35,.15,.046))
red=paint("Poppy",(.71,.038,.023),.42)
wine=paint("Claret",(.23,.021,.029),.4)
green=paint("Malachite",(.022,.151,.117),.4)
teal=paint("Peacock lacquer",(.017,.30,.34),.23,.31)
amber=paint("Tangerine enamel",(.96,.24,.036),.22,.28)
walnut=paint("Walnut",(.115,.046,.021))
oak=paint("Varnished oak",(.42,.157,.052),.47,noise=(8,.005,.72,1.25))
bread=paint("Croissant",(.91,.483,.141))
leaves=[paint(k,c,noise=(16,.035,.68,1.27)) for k,c in zip(
    ["Juniper","Laurel","Linden","Anise"],[(.039,.137,.033),(.096,.29,.049),(.215,.464,.062),(.42,.626,.104)])]
road=paint("Tarmac",(.078,.087,.104),.92,noise=(49,.016,.44,1.71))
# A second scale of mottling breaks up the aggregate
nt=road.node_tree
tex=nt.nodes.new("ShaderNodeTexNoise")
tex.inputs['Scale'].default_value=.73
tex.inputs['Detail'].default_value=5
nt.links.new(nt.nodes.new('ShaderNodeTexCoord').outputs['Object'],tex.inputs['Vector'])
ramp=nt.nodes.new('ShaderNodeValToRGB')
ramp.color_ramp.elements[0].position=.25
ramp.color_ramp.elements[0].color=(.78,.79,.80,1)
ramp.color_ramp.elements[1].position=.73
ramp.color_ramp.elements[1].color=(1.24,1.21,1.19,1)
nt.links.new(tex.outputs['Fac'],ramp.inputs[0])
multiply=nt.nodes.new("ShaderNodeMixRGB")
multiply.blend_type='MULTIPLY'
multiply.inputs[0].default_value=1
ao=next(n for n in nt.nodes if n.type=='AMBIENT_OCCLUSION')
nt.links.new(ao.inputs[0].links[0].from_socket,multiply.inputs[1])
nt.links.new(ramp.outputs[0],multiply.inputs[2])
nt.links.new(multiply.outputs[0],ao.inputs[0])
chalk=paint("Road paint",(.883,.874,.807),noise=(45,.008,.8,1.1))
bakery=paint("Amber interior",(.26,.093,.027),.19,.21,gradient=(.043,.022,.012))
crust=paint("Brioche",(.701,.254,.051),.65)
cobalt=paint("Crossing blue",(.021,.119,.539),.42)
paving=[paint("Paver "+str(i),c,noise=(17,.01,.8,1.2)) for i,c in enumerate(
    [(.49,.458,.391),(.408,.384,.34),(.44,.419,.377)])]

# Thin reflected streaks on the pastry case, over the displayed goods.
reflection=paint("Window sheen",(.51,.77,.864),.14,.36)
reflection.diffuse_color=(.51,.77,.864,.09)
nt=reflection.node_tree
sheen=nt.nodes.get("Principled BSDF")
sheen.inputs["Alpha"].default_value=.09
tex=nt.nodes.new("ShaderNodeTexWave")
tex.wave_type='BANDS'
tex.bands_direction='X'
tex.inputs['Scale'].default_value=.31
uv=nt.nodes.new("ShaderNodeVectorMath")
uv.operation="DOT_PRODUCT"
uv.inputs[1].default_value=(.94,0,.49)
nt.links.new(nt.nodes.new('ShaderNodeTexCoord').outputs['Object'],uv.inputs[0])
nt.links.new(uv.outputs['Value'],tex.inputs['Vector'])
ramp=nt.nodes.new('ShaderNodeValToRGB')
for el,f,c in zip(ramp.color_ramp.elements,[.59,.98],[.035,.089]):
    el.position=f
    el.color=(c,c,c,1)
nt.links.new(tex.outputs['Fac'],ramp.inputs[0])
nt.links.new(ramp.outputs[0],sheen.inputs["Alpha"])
reflection.surface_render_method="BLENDED"
reflection.use_transparency_overlap=False

# Shallow brickwork in the red facades
nt=brick.node_tree
tex=nt.nodes.new('ShaderNodeTexBrick')
tex.inputs['Scale'].default_value=1
tex.inputs['Mortar Size'].default_value=.008
tex.inputs['Mortar Smooth'].default_value=.006
tex.inputs['Brick Width'].default_value=.352
tex.inputs['Row Height'].default_value=.153
position=nt.nodes.new('ShaderNodeSeparateXYZ')
nt.links.new(nt.nodes.new('ShaderNodeTexCoord').outputs['Object'],position.inputs[0])
uv=nt.nodes.new('ShaderNodeCombineXYZ')
total=nt.nodes.new('ShaderNodeMath')
total.operation='ADD'
for k in range(2):nt.links.new(position.outputs[k],total.inputs[k])
nt.links.new(total.outputs[0],uv.inputs[0])
nt.links.new(position.outputs[2],uv.inputs[1])
nt.links.new(uv.outputs[0],tex.inputs['Vector'])
bump=nt.nodes.new('ShaderNodeBump')
bump.invert=True
bump.inputs['Distance'].default_value=.009
bump.inputs['Strength'].default_value=.73
nt.links.new(tex.outputs['Fac'],bump.inputs['Height'])
normal=nt.nodes.get("Principled BSDF").inputs['Normal']
nt.links.new(normal.links[0].from_socket,bump.inputs['Normal'])
nt.links.new(bump.outputs[0],normal)

# Small indexed mesh builder. It also lets a single game prop have several finishes.
class Mesh:
    def __init__(self):
        self.v=[]; self.f=[]; self.m=[]; self.s=[]
    def verts(self,pts):
        i=len(self.v)
        self.v.extend(pts)
        return list(range(i,len(self.v)))
    def face(self,M,idx,smooth=False):
        self.f.append(idx); self.m.append(M); self.s.append(smooth)
    def poly(self,M,pts): self.face(M,self.verts(pts))
    def skin(self,M,rows,cap=True,smooth=False,closed=True):
        prev=None
        for k,r in enumerate(rows):
            row=self.verts(r)
            if prev is None:
                if cap:self.face(M if not isinstance(M,list) else M[0],row[::-1])
            else:
                for i in range(len(row)-(not closed)):
                    j=(i+1)%len(row)
                    self.face(M[k-1] if isinstance(M,list) else M,(prev[i],prev[j],row[j],row[i]),smooth)
            prev=row
        if cap:self.face(M if not isinstance(M,list) else M[-1],row)
        return self
    def box(self,M,x,y,z,a,b,c,r=0):
        u,v,w=a/2,b/2,c/2
        corners=[(-u,-v),(u,-v),(u,v),(-u,v)] if r<=0 else [(-u+r,-v),(u-r,-v),(u,-v+r),(u,v-r),(u-r,v),(-u+r,v),(-u,v-r),(-u,-v+r)]
        return self.skin(M,[[(x+i,y+j,z+k) for i,j in corners] for k in (-w,w)])
    def beam(self,M,p,q,w,h=None):
        p,q=Vector(p),Vector(q)
        d=(q-p).normalized()
        a=d.cross(Vector((0,0,1)) if abs(d.z)<.99 else Vector((0,1,0))).normalized()*w/2
        b=d.cross(a).normalized()*(h or w)/2
        return self.skin(M,[[v-a-b,v+a-b,v+a+b,v-a+b] for v in (p,q)])
    def lathe(self,M,x,y,profile,n=24,smooth=True):
        return self.skin(M,[[(x+r*i,y+r*j,z) for i,j in circle(n)] for z,r in profile],smooth=smooth)
    def rod(self,M,p,q,r,t=None,n=8):
        p,q=Vector(p),Vector(q)
        d=(q-p).normalized()
        a=d.cross(Vector((0,0,1)) if abs(d.z)<.99 else Vector((0,1,0))).normalized()
        b=d.cross(a)
        return self.skin(M,[[v+k*(a*i+b*j) for i,j in circle(n)] for v,k in ((p,r),(q,t or r))],smooth=True)
    def tube(self,M,path,r,n=6):
        path=[Vector(p) for p in path]
        rows=[]
        for i,p in enumerate(path):
            d=(path[min(i+1,len(path)-1)]-path[max(0,i-1)]).normalized()
            a=(d.cross(Vector((0,1,0)) if abs(d.y)<.98 else Vector((0,0,1))) if not i else b.cross(d)).normalized()
            b=d.cross(a)
            rows.append([p+r*(a*u+b*v) for u,v in circle(n)])
        return self.skin(M,rows,smooth=True)
    def ball(self,M,x,y,z,a,b,c,n=8,h=4):
        rows=[]
        for i in range(1,h+1):
            t=pi*((i-.5)/h-.5)
            rows.append([(x+a*cos(t)*u,y+b*cos(t)*v,z+c*sin(t)) for u,v in circle(n)])
        return self.skin(M,rows,smooth=True)
    def place(self,name,parent=None,pos=(0,0,0),flip=False):
        mesh=bpy.data.meshes.new(name)
        mesh.from_pydata([(x,-y,z) for x,y,z in self.v] if flip else self.v,[],[f[::-1] for f in self.f] if flip else self.f)
        palette=list(dict.fromkeys(self.m))
        for m in palette: mesh.materials.append(m)
        mesh.polygons.foreach_set('material_index',[palette.index(m) for m in self.m])
        mesh.polygons.foreach_set('use_smooth',self.s)
        mesh.update()
        return obj(name,mesh,parent,pos)
@lru_cache(None)
def circle(n): return [(cos(i*tau/n),sin(i*tau/n)) for i in range(n)]
def obj(name,data=None,parent=None,pos=(0,0,0),angle=0):
    o=bpy.data.objects.new(name,data)
    sc.collection.objects.link(o)
    o.parent=parent; o.location=pos; o.rotation_euler.z=angle
    return o
def cube(name,M,x,y,z,a,b,c,parent=None,r=0):
    return Mesh().box(M,0,0,0,a,b,c,r).place(name,parent,(x,y,z))
def piece(parent,label,i,g): return g.place(f"{parent.name}_{label}_{i}",parent)
def repeat(family,template,poses):
    parts=[o for o in sc.objects if o.parent==template]
    for i,(x,y,z,theta) in enumerate(poses,1):
        if i==1:
            template.location=(x,y,z); template.rotation_euler.z=theta
        else:
            name=f"{family}_{i:02}"
            root=obj(name,template.data,None,(x,y,z),theta)
            for part in parts:
                o=obj(name+part.name[len(template.name):],part.data,root)
                o.matrix_basis=part.matrix_basis.copy()

# Road and modular limestone pavements
cube('roadway',road,0,0,-.12,60,8,.24)
for i in range(10):cube(f'marking_dash_{i+1:02}',chalk,-27+i*6,0,.003,3,.15,.004)
for i in range(6):cube(f'crosswalk_stripe_{i+1}',chalk,12,-2.75+i*1.1,.003,3,.5,.004)
for s,tag in [(1,'N'),(-1,'S')]:
    p=Mesh().box(stone,0,5.501,-.05,60,2.998,.373)
    gutter=Mesh()
    for i in range(60):
        p.box(rnd.choice([sand,*paving]),i-29.5,4.14,.085,.99,.28,.13,.009)
        gutter.box(stone,i-29.5,3.892,.001,.992,.21,.002)
    for j in range(5):
        for i in range(60+j%2):
            x=-30+i-.5*(j%2)
            a,b=max(-30,x),min(30,x+1)
            p.box(rnd.choice(paving),(a+b)/2,4.28+(j+.5)*.544,.142,(b-a)-.011,.533,.016)
    gutter.place('gutter_'+tag,flip=s<0)
    p.place("sidewalk_"+tag,flip=s<0)
    d=Mesh()
    for x in (-26,-12,1,16,27):
        d.box(iron,x,3.853,.003,.48,.265,.004)
        for i in range(10): d.box(slate,x-.216+i*.048,3.853,.006,.02,.245,.004)
    d.place("drainage_"+tag,flip=s<0)
for i,x in enumerate([-23,-4,23],1):
    m=Mesh().lathe([iron,slate,black,slate],0,0,[(0,.36),(.003,.36),(.005,.33),(.005,.313),(.006,.31)],32)
    for j in range(-4,5):
        for t in [-1,1]:
            m.box(iron,.055*j,t*.124,.007,.023,sqrt(.26**2-(.055*j)**2)*.7,.003)
    m.place(f"access_{i}",None,(x,(-1)**i*1.15,0))

# Window ornaments. Coordinates here are in a local facade plane,
# with depth increasing outwards.
def panel(g,m,x,d,z,w,h):
    g.poly(m,[(x+w/2,d,z-h/2),(x-w/2,d,z-h/2),(x-w/2,d,z+h/2),(x+w/2,d,z+h/2)])
def arch(g,m,x,d,z,r,spring,thick=0,steps=14):
    outer=[(x+r*cos(pi*i/steps),d,z+spring*sin(pi*i/steps)) for i in range(steps+1)]
    if not thick: g.poly(m,outer[::-1])
    else:
        inner=[(x+(r-thick)*cos(pi*i/steps),d,z+(spring-thick)*sin(pi*i/steps)) for i in range(steps+1)]
        for i in range(steps):g.poly(m,[outer[i],inner[i],inner[i+1],outer[i+1]])
def rail(g,x,d,z,w,h):
    g.box(iron,x,d,z+h,w,.048,.052)
    g.box(iron,x,d,z+.07,w,.033,.036)
    for i in range(9):g.box(iron,x-w/2+w*i/8,d,z+h/2,.021,.024,h)
    for u in (-w/2,w/2):g.box(iron,x+u,d/2+.05,z+h,.046,d-.1,.042)
def build(tag,s,cx,wall,floors,trim,base,accent,style):
    name='building_'+tag
    H=4+floors*3
    root=obj(name,pos=(cx,7*s,0))
    def part(label,g): return g.place(name+'_'+label,root,flip=s==1)
    def block(label,m,x,d,z,w,b,h): return cube(name+'_'+label,m,x,-s*d,z,w,b,h,root)
    shop=tag in ('N3','S2')
    # Recessed courtyard face between party walls, and a shallow
    # parapet enclosing the zinc roof. Outer envelope is 12 × 6 × H.
    body=Mesh().box(wall,0,-2.88,(H-.045)*.5,12,5.76,H-.045)
    for a in [-1,1]:
        body.box(wall,5.916*a,-5.88,H*.5,.168,.24,H)
    body.box(wall,0,-.076,H-.025,12,.152,.05)
    part('body',body)
    # Projecting cornice with stepped mouldings and modillions
    g=Mesh()
    for z,b,t,w,m in [(.05,.46,.10,12.2,trim),(.134,.37,.068,12.12,sand),(.195,.31,.054,12.08,trim),(.261,.215,.078,12,trim)]:
        g.box(m,0,b*.5-.045,H-z,w,b,t)
    part('cornice_1',g)
    g=Mesh()
    for i in range(29):g.box(trim,.41*(i-14),.125,H-.334,.138,.212,.118)
    g.box(putty,0,.048,H-.384,12,.104,.09)
    g.box(trim,0,.081,H-.451,12,.17,.072)
    # Roof coping
    g.box(slate,0,-3.037,H-.042,11.76,5.81,.008)
    for i in [-1,1]:
        g.box(trim,i*5.855,-3.01,H-.022,.21,5.97,.044)
    g.box(trim,0,-5.862,H-.097,11.76,.236,.194)
    # Quoins and floor bands
    for side in (-1,1):
        for j in range((H-4)*2-1):
            w=(.28 if j%2 else .46) if style!=2 else .26
            g.box(trim,side*(5.985-w/2),.037,4.25+.5*j,w,.089,.479)
        g.rod(slate,(side*5.61,.09,.18),(side*5.61,.09,H-.24),.052,n=8)
        for floor in range(floors+1):
            z=3.45+3*floor
            g.box(iron,side*5.61,.09,z,.126,.112,.05)
    for j in range(1,floors):
        z=4.02+3*j
        if style in (0,2,4):
            g.box(trim,0,.064,z,11.99,.16,.098)
            g.box(sand,0,.049,z-.107,11.98,.11,.056)
        else:
            g.box(sand,0,.046,z-.032,11.99,.11,.064)
    part('masonry_1',g)
    # Window sashes, cast surrounds and iron guards
    g=Mesh()
    for j in range(floors):
        z=5.6+3*j
        for col in range(4):
            i=j*4+col+1; x=3*col-4.5
            m=rnd.choices([glass,dark,lit],[58,34,8])[0]
            block('window_'+str(i),m,x,.048,z,1.2,.06,1.6)
            f=Mesh()
            for a in [-1,1]:
                f.box(trim,x+a*.64,.075,z,.08,.161,1.6)
                f.box(trim,x,.075,z+a*.84,1.36,.161,.08)
            part('frame_'+str(i),f)
            block('sill_'+str(i),trim,x,.132,z-.86,1.5,.29,.1)
            balcony=wall==cream and j==1 and col in (1,2)
            sash=ivory if style in (1,3,4) else iron
            # Recessed reveals, pulled curtains and blinds
            for side in (-1,1):
                panel(g,iron,x+.578*side,.079,z,.044,1.6)
            if rnd.random()<.48:
                level=rnd.choice([.12,.27,.39,.61])
                panel(g,rnd.choice([sand,ivory,putty]),x,.081,z+.79-level/2,1.114,level)
                panel(g,putty,x,.082,z+.79-level,1.114,.024)
            else:
                for side in (-1,1):
                    panel(g,sand,x+.515*side,.081,z,.081,1.54)
                    panel(g,putty,x+.488*side,.082,z,.013,1.54)
            g.box(sash,x,.099,z,.054,.047,1.6)
            g.box(sash,x,.1,z+.335,1.2,.052,.059)
            if style!=2:
                g.box(sash,x,.097,z-.273,1.2,.04,.034)
            if style in (0,3) and not balcony:
                for side in (-1,1):
                    u=x+side*.965
                    g.box(accent,u,.067,z,.491,.079,1.716)
                    panel(g,iron,u,.108,z,.394,1.56)
                    for k in range(12):panel(g,accent,u,.11,z-.715+.13*k,.394,.105)
                    panel(g,accent,u,.112,z,.4,.092)
                    for a in [-1,1]:panel(g,brass,u+.155*side,.113,z+.63*a,.123,.042)
            if style in (1,2) and j==0:
                arch(g,trim,x,.09,z+.866,.72,.28)
                arch(g,sand,x,.092,z+.866,.555,.192)
                g.box(trim,x,.109,z+1,.156,.136,.293)
            if style in (1,2,4):
                g.box(trim,x,.13,z+.913,1.56,.238,.086)
                g.box(sand,x,.08,z+.782,1.44,.153,.094)
            else:
                g.box(trim,x,.087,z+.88,.18,.197,.191)
            if j==0 and style!=3:
                rail(g,x,.32,z-.796,1.44,.548)
                g.box(trim,x,.18,z-.885,1.55,.381,.078)
            if not balcony and (i+floors+style)%4==0:
                d=.209 if (j==0 and style!=3) else .183
                g.box(rnd.choice([oak,brick,green]),x,d,z-.705,1.034,.176,.198)
                g.box(walnut,x,d,z-.616,1.08,.206,.051)
                for k in range(6):
                    a=x-.45+.18*k
                    g.ball(rnd.choice(leaves[:3]),a,d,z-.516,.148,.151,.117,6,3)
                    g.ball(rnd.choice([red,white,bread]),a+.043,d+.062,z-.435+rnd.uniform(-.03,.05),.068,.068,.07,5,3)
    part('joinery_1',g)
    if wall==cream:
        g=Mesh()
        for i,x in enumerate([-1.5,1.5],1):
            block('balcony_'+str(i),trim,x,.3,7.65,1.6,.6,.1)
            block('rail_'+str(i),iron,x,.55,8.62,1.6,.064,.048)
            for k in range(8):
                u=x-.7+k*.2
                block('baluster_'+str(k+1+8*(i-1)),iron,u,.55,8.15,.027,.027,.9)
                g.box(brass,u,.55,8.25,.05,.05,.07)
            for a in [-1,1]:
                g.box(iron,x+.775*a,.309,8.62,.044,.51,.048)
                for d in (.16,.35,.55):g.box(iron,x+.775*a,d,8.15,.03,.03,.9)
                g.beam(trim,(x+.53*a,.03,7.217),(x+.53*a,.454,7.62),.146)
            g.box(iron,x,.55,7.8,1.56,.033,.032)
            g.box(iron,x,.55,8.486,1.56,.033,.032)
        part("ironwork_1",g)
    # Ground floor
    g=Mesh()
    for z,d,t,m in [(3.975,.369,.111,trim),(3.862,.291,.114,sand),(3.788,.225,.054,trim)]:
        g.box(m,0,d*.5,z,12,d,t)
    if not shop:
        g.box(putty,0,.032,1.936,11.98,.088,3.664)
        for row in range(9):
            g.box(base,0,.045,.36+row*.40,11.985,.121,.386)
        g.box(stone,0,.084,.307,11.99,.173,.314)
        g.box(trim,0,.103,.51,11.99,.21,.091)
        for x in (-5.553,-2.962,-.373,2.218,5.545):
            g.box(trim,x,.117,2.064,.275,.212,3.311)
            for z,w,d,h,m in [(.455,.456,.307,.602,base),(.789,.484,.322,.09,trim),(3.45,.405,.261,.122,trim),(3.62,.505,.313,.209,trim)]:
                g.box(m,x,d/2,z,w,d,h)
        for k in range(3):
            x=-4.26+2.59*k
            g.box(putty,x,.13,1.628,1.989,.083,1.973)
            panel(g,dark,x,.174,1.628,1.82,1.898)
            arch(g,trim,x,.181,2.58,1.009,.8)
            arch(g,dark,x,.183,2.58,.902,.689)
            for a in range(1,6):
                t=a*pi/6
                g.beam(accent,(x,.197,2.58),(x+.9*cos(t),.197,2.58+.693*sin(t)),.032)
            g.box(trim,x,.161,3.314,.211,.157,.29)
            for a in [-1,1]:
                g.box(trim,x+a*.952,.164,1.61,.103,.127,1.94)
                g.box(accent,x+a*.298,.198,1.618,.048,.054,1.912)
                for b in [-1,1]:
                    panel(g,putty,x+a*.593+b*.202,.178,1.624,.102,1.801)
            if style in (0,1,3):
                # Half curtains, with a folded lower edge
                for a in range(3):
                    u=x+(a-1)*.596
                    panel(g,sand,u,.184,2.436,.544,.267)
                    panel(g,putty,u,.185,2.315,.545,.031)
                    for b in (-1,0,1):
                        panel(g,ivory,u+.173*b,.186,2.435,.014,.254)
            if style in (0,4):
                rail(g,x,.364,.702,1.91,.575)
            for z in (1.598,2.58):
                g.box(accent,x,.203,z,1.86,.066,.059)
            g.box(trim,x,.159,.631,2.132,.327,.134)
            g.box(accent,x,.201,.803,1.82,.094,.237)
    else:
        g.box(accent,0,.056,1.966,11.98,.129,3.647)
        g.box(iron,0,.1,.237,11.961,.21,.174)
        g.box(brass,0,.129,3.443,11.67,.054,.028)
        g.box(brass,0,.129,3.775,11.67,.054,.028)
        for x in [-5.64,-3.49,.493,2.59,5.64]:
            g.box(accent,x,.155,1.8,.249,.201,3.236)
            g.box(brass,x,.213,3.242,.297,.117,.086)
            g.box(accent,x,.151,.518,.362,.292,.465)
            panel(g,brass,x,.257,1.987,.022,2.139)
        for k,(x,w) in enumerate([(-4.561,1.548),(-1.5,3.5),(1.54,1.493)]):
            glazing=bakery if tag=='N3' else dark
            if k==1:block('shopwindow_1',glazing,x,.147,1.6,w,.044,2)
            else:g.box(glazing,x,.147,1.6,w,.044,2)
            sheet=Mesh()
            panel(sheet,reflection,x,.294,1.60,w,2)
            part('sheen_'+str(k+1),sheet)
            g.box(glass,x,.163,2.944,w,.056,.548)
            g.box(brass,x,.154,.584,w+.112,.157,.057)
            g.box(brass,x,.161,2.639,w+.104,.116,.048)
            for a in (-1,1):g.box(brass,x+a*w/2,.181,1.918,.05,.064,2.628)
            for a in range(-1,2):g.box(accent,x+a*w/4,.207,2.93,.048,.066,.569)
            for j in range(3):
                zz=.717+j*.384
                g.box(oak,x,.195,zz,w,.117,.059)
                if tag=='S2':
                    for b in range(int(w/.113)-1):
                        h=rnd.uniform(.194,.339)
                        xx=x-w/2+.116+b*.113
                        panel(g,rnd.choice([red,bread,blue,teal,cream,walnut]),xx,.226,zz+.027+h/2,.103,h)
                        panel(g,ivory,xx,.228,zz+.116,.083,.012)
                else:
                    g.box(brass,x,.254,zz+.009,w,.009,.014)
                    for b in range(int(w/.42)):
                        xx=x-w/2+.222+b*.42
                        if j==2:
                            g.ball(crust,xx,.203,zz+.119,.198,.066,.099,9,4)
                            for a in (-1,0,1):
                                t=xx+a*.068
                                g.poly(bread,[(t-.026,.274,zz+.168),(t-.046,.274,zz+.166),(t+.011,.274,zz+.101),(t+.035,.274,zz+.101)])
                        elif j==1:
                            g.ball(bread,xx,.222,zz+.074,.174,.059,.054,8,3)
                            g.box(crust,xx,.211,zz+.148,.289,.099,.098,.03)
                            g.box(ivory,xx,.216,zz+.192,.286,.102,.039,.028)
                            for a in (-1,0,1):g.ball(red,xx+a*.087,.225,zz+.237,.042,.034,.039,6,3)
                        else:
                            g.ball(bread,xx,.21,zz+.104,.17,.066,.082,8,3)
                            g.ball(crust,xx+.056,.21,zz+.193,.184,.068,.071,8,3)
                        if b%2==0:
                            g.box(iron,xx,.264,zz+.04,.121,.023,.071)
                            panel(g,ivory,xx,.277,zz+.044,.071,.011)
            for k2 in range(1,4 if w>2 else 2):
                xx=x-w/2+w*k2/(4 if w>2 else 2)
                g.box(accent,xx,.243,1.601,.051,.056,2)
                g.rod(brass,(xx,.22,2.64),(xx,.22,2.245),.009)
                g.ball(light,xx,.242,2.183,.094,.09,.105,10,5)
                g.lathe(brass,xx,.242,[(2.214,.136),(2.306,.041),(2.317,.033)],12)
            if tag=='N3':
                for a in (-.412,-.322,.322,.412):
                    g.box(oak,x+w*a,.189,2.021,.078,.028,.271)
                    g.box(bread,x+w*a,.216,2.077,.079,.023,.129)
        text='BOULANGERIE' if tag=='N3' else 'LIBRAIRIE'
        data=bpy.data.curves.new(name+'_sign_text','FONT')
        data.body=text; data.align_x='CENTER'; data.align_y='CENTER'
        data.resolution_u=4; data.size=.384; data.space_character=1.43; data.extrude=.01
        data.materials.append(light)
        sign=obj(name+'_sign_text',data,root,(-.09 if tag=='N3' else 0,-s*.162,3.608))
        sign.rotation_euler=(pi/2,0,pi if s<0 else 0)
        for a in [-1,1]:
            panel(g,brass,a*3.707,.156,3.6,2.379,.019)
            g.ball(brass,a*2.365,.174,3.6,.076,.033,.076)
    # The portal and transom
    sill=.6 if tag=='S4' else .15
    ht=2.76-sill
    block('door_1',accent,4,.17,sill+ht/2,1.487,.11,ht)
    for a in (-1,1):
        x=4+.363*a
        g.box(trim if not shop else accent,4+.836*a,.151,1.775,.179,.251,3.246)
        for z,h,m in [(sill+.34,.5,walnut),((2.61+sill+.718)/2,2.61-sill-.718,dark)]:
            panel(g,brass,x,.227,z,.549,h)
            panel(g,m,x,.229,z,.503,h-.045)
        g.box(brass,x-.232*a,.257,sill+.961,.044,.07,.29)
        g.box(accent,x,.234,2.124,.534,.043,.045)
        g.box(accent,x,.233,(2.61+sill+.718)/2,.046,.048,2.61-sill-.718)
        xx=4+a*1.061
        g.box(iron,xx,.212,2.65,.091,.314,.087)
        g.box(light,xx,.351,2.564,.147,.147,.261,.023)
        for z in (2.426,2.71):g.box(iron,xx,.35,z,.191,.191,.042,.034)
    panel(g,iron,4,.228,sill+ht/2,.032,ht)
    g.box(dark,4,.181,3.027,1.54,.088,.476)
    for k in [-2,-1,0,1,2]:g.box(brass,4+.266*k,.231,3.027,.023,.039,.473)
    g.box(brass,4,.199,2.775,1.531,.142,.054)
    g.box(trim if not shop else accent,4,.18,3.371,2.023,.323,.114)
    # Enamel house numbers
    g.box(white,5.179,.267,1.833,.271,.029,.234)
    g.box(blue,5.179,.284,1.833,.243,.012,.207)
    ndata=bpy.data.curves.new(name+'_number_1','FONT')
    ndata.body=str(int(tag[1])*2+(11 if s>0 else 10))
    ndata.size=.159
    ndata.resolution_u=3
    ndata.align_x='CENTER'
    ndata.align_y='CENTER'
    ndata.materials.append(white)
    number=obj(ndata.name,ndata,root,(5.179,-s*.296,1.834))
    number.rotation_euler=(pi/2,0,pi if s<0 else 0)
    part("storey_1",g)
    # Courtyard elevation and exposed gables. Window glass and
    # divided lights are coplanar details at this viewing distance.
    def back(w,base_floor,dx,dy,rz,label):
        g=Mesh()
        g.box(trim,0,.052,H-.134,w,.184,.236)
        g.box(trim,0,.029,H-.371,w,.136,.083)
        if not base_floor:
            g.box(base,0,.037,1.976,w,.104,3.951)
            g.box(trim,0,.085,3.922,w,.177,.167)
            g.box(stone,0,.08,.361,w,.162,.72)
        for floor in range(base_floor,floors+1):
            z=5.6+3*(floor-1) if floor else 2.162
            if floor>1:g.box(trim,0,.041,z-1.583,w,.096,.073)
            for col in range(w//3):
                x=-w/2+1.5+col*3
                g.box(trim,x,.073,z,1.299,.079,1.734)
                panel(g,[glass,dark,glass,dark,lit,glass,dark][(floor+3*col+style)%7],x,.117,z,1.113,1.562)
                panel(g,trim,x,.122,z,.038,1.562)
                panel(g,trim,x,.123,z+.162,1.113,.055)
                g.box(trim,x,.131,z-.86,1.471,.266,.104)
                if style in (1,3):g.box(trim,x,.11,z+.911,1.449,.23,.112)
        if not base_floor:
            for a in [-1,1]:
                g.box(slate,a*(w*.5-.301),.128,(H-.5)/2,.086,.092,H-.5)
        g.v=[(dx+x*cos(rz)-y*sin(rz),dy+x*sin(rz)+y*cos(rz),z) for x,y,z in g.v]
        if label=='rear_1': g.v=[(x,-5.76+(y+5.76)*.88,z) for x,y,z in g.v]
        part(label,g)
    back(12,0,0,-5.76,pi,'rear_1')
    rank=int(tag[1])
    counts=([2,3,2,4,3] if s>0 else [3,2,4,2,3])
    for side in (-1,1):
        nb=rank-1+side
        start=counts[nb]+1 if 0<=nb<5 else 0
        if start<=floors: back(6,start,6*side,-3,-side*pi/2,'gable_'+str(1+(side>0)))
    # Standing seams and flush rooflights
    g=Mesh()
    for j in range(24):
        g.box(iron,-5.75+j*.5,-3,H+.011,.029,5.567,.007)
    for x in (-3.81,0,3.81):
        y=-3.48 if style in [0,1] else -2.54
        g.box(iron,x,y,H+.022,1.957,1.517,.013)
        for a in [-1,0,1]:
            for b in (-1,1):
                g.box(glass,x+a*.608,y+b*.332,H+.032,.549,.61,.006)
    g.v=[(x,y,z-.045) for x,y,z in g.v]
    part('zinc_1',g)

for row in [
    ('N1',1,-24,ochre,2,ivory,sand,green,0),
    ('N2',1,-12,cream,3,ivory,sand,walnut,1),
    ('N3',1,0,brick,2,ivory,sand,green,4),
    ('N4',1,12,blue,4,ivory,stone,iron,2),
    ('N5',1,24,sage,3,ivory,sand,wine,3),
    ('S1',-1,-24,brick,3,sand,putty,green,4),
    ('S2',-1,-12,blue,2,ivory,stone,wine,1),
    ('S3',-1,0,cream,4,ivory,sand,iron,2),
    ('S4',-1,12,sage,2,ivory,sand,walnut,3),
    ('S5',-1,24,ochre,3,ivory,sand,green,0)]:
    build(*row)

# Cast-iron lamp standards, local Y negative points into the road
L=obj('lamp_01')
g=Mesh().lathe([iron,iron,iron,brass,iron,iron,iron,iron,brass,iron,iron,iron,brass,iron],0,.158,
    [(0,.154),(.061,.154),(.126,.127),(.135,.127),(.164,.127),(.53,.109),(.563,.127),(.613,.127),(.696,.078),(.721,.078),(.753,.066),(3.255,.049),(3.265,.082),(3.328,.082),(3.39,.058)])
g.lathe(iron,0,.158,[(3.39,.058),(3.68,.058),(3.716,.098),(3.76,.093),(3.815,.043),(3.891,.008)])
for a,b in circle(12):g.rod(slate,(.121*a,.158+.121*b,.172),(.102*a,.158+.102*b,.522),.012,n=5)
piece(L,'pole',1,g)
g=Mesh().beam(iron,(0,.24,3.636),(0,-.294,3.636),.078,.093)
g.tube(iron,[(0,.158,3.258),(0,.028,3.293),(0,-.094,3.382),(0,-.16,3.49),(0,-.18,3.645)],.026)
g.rod(brass,(0,.106,3.417),(0,-.11,3.622),.014)
piece(L,'arm',1,g)
g=Mesh()
g.lathe([iron,brass,iron,light,iron,iron,brass,iron,iron,brass],0,-.277,
    [(3.634,.112),(3.659,.157),(3.679,.157),(3.685,.126),(3.849,.194),(3.869,.232),(3.889,.232),(3.901,.216),(3.965,.083),(3.974,.043),(4,.023)],8,False)
for a,b in circle(8):
    g.rod(iron,(.129*a,-.277+.129*b,3.675),(.201*a,-.277+.201*b,3.86),.012,n=5)
piece(L,'head',1,g)
repeat('lamp',L,[(x,s*4.599,.15,0 if s==1 else pi) for x in (-20,0,20) for s in (1,-1)])
# Municipal furniture
B=obj('bench_01')
for i in range(3):
    piece(B,'slat',i+1,Mesh().box(oak,0,-.222+.172*i,.423,1.8,.153,.049,.01))
for i in range(2):
    piece(B,'slat',i+4,Mesh().box(oak,0,.219+.024*i,.64+.181*i,1.8,.044,.158,.008))
for i,u in enumerate([-.69,.69],1):
    g=Mesh().box(iron,u,-.032,.379,.073,.52,.064)
    for side in (-1,1):
        a=.198*side-.023
        g.beam(iron,(u,a,.013),(u,.671*a,.36),.065)
        g.box(iron,u,a,.018,.104,.121,.036,.012)
    g.beam(iron,(u,.174,.37),(u,.282,.895),.042,.035)
    piece(B,'leg',i,g)
    g=Mesh().tube(iron,[(u,-.191,.408),(u,-.221,.526),(u,-.207,.602),(u,-.168,.642),(u,.225,.642)],.026)
    g.box(oak,u,.012,.666,.085,.38,.032,.014)
    piece(B,'armrest',i,g)
repeat('bench',B,[(x,y,.15,0 if y>0 else pi) for x,y in [(-18,6.3),(8,-6.3),(22,6.3)]])
G=Mesh().lathe([iron,iron,green,iron,brass,iron],0,0,
    [(0,.223),(.091,.223),(.111,.24),(.696,.24),(.727,.246),(.757,.246),(.79,.241)])
for a,b in circle(16):G.rod(iron,(.237*a,.237*b,.11),(.237*a,.237*b,.703),.011,n=4)
bin1=G.place('bin_01')
piece(bin1,'lid',1,Mesh().lathe([iron,iron,iron,brass,black],0,0,
    [(.79,.25),(.884,.25),(.953,.215),(1,.165),(1,.139),(.795,.123)]))
repeat("bin",bin1,[(x,y,.15,0) for x,y in [(-16,6.4),(10.2,-6.4),(-4,-4.6),(24,6.4)]])
bollard=Mesh().lathe([iron,iron,iron,white,iron,iron,brass,iron],0,0,
    [(0,.075),(.076,.075),(.11,.062),(.709,.062),(.773,.062),(.791,.075),(.858,.075),(.87,.07),(.90,.028)]).place('bollard_01')
repeat('bollard',bollard,[(x,s*4.25,.15,0) for x in (9,10,14,15) for s in (1,-1)])

# Bistro sets
table=obj("table_01")
piece(table,'top',1,Mesh().lathe([iron,brass,brass,ivory],0,0,
    [(.68,.313),(.694,.35),(.743,.35),(.75,.337),(.75,.315)],32))
g=Mesh().lathe([iron,iron,brass,iron,iron,brass,iron],0,0,
    [(0,.247),(.03,.247),(.086,.077),(.116,.077),(.154,.044),(.609,.044),(.633,.066),(.69,.138)])
piece(table,'leg',1,g)
repeat('table',table,[(x,5.6,.15,0) for x in (-3,2)])
chair=obj("chair_01")
piece(chair,'seat',1,Mesh().box(green,0,0,.43,.45,.45,.058,.056))
g=Mesh()
for side in [-1,1]:
    g.tube(iron,[(.193,side*.174,.419),(.205,side*.18,.812),(.19,side*.14,.869)],.018)
g.box(green,.196,0,.834,.053,.359,.132,.02)
g.box(green,.201,0,.693,.039,.357,.076,.013)
piece(chair,'back',1,g)
for i,(a,b) in enumerate([(x,y) for x in (-1,1) for y in (-1,1)],1):
    piece(chair,'leg',i,Mesh().rod(iron,(a*.201,b*.198,.003),(a*.145,b*.145,.429),.016,.021))
repeat('chair',chair,[(x,5.6,.15,t) for x,t in [(-3.65,pi),(-2.35,0),(1.35,pi),(2.65,0)]])

# Marquee with scalloped edge
A=obj('awning_01',pos=(0,5.8,2.9))
for i in range(9):
    u=-2.5+i*5/9; v=u+5/9
    m=red if not i%2 else ivory
    g=Mesh()
    g.skin(m,[[(u,0,b),(v,0,b),(v,1.2,.34+b),(u,1.2,.34+b)] for b in [.127,.16]])
    profile=[(u,0,.154),(v,0,.154)]+[((u+v)/2+5*cos(k*pi/10)/18,0,.088*(1-sin(k*pi/10))) for k in range(11)]
    g.skin(m,[profile,[(x,.022,z) for x,y,z in profile]])
    piece(A,'stripe',i+1,g)
g=Mesh().rod(brass,(-2.5,.046,.118),(2.5,.046,.118),.019)
for x in (-2.452,2.452):g.rod(iron,(x,.042,.107),(x,1.19,.023),.021)
piece(A,"support",1,g)
stairs=obj('stairs_01',pos=(16,-6.1,.15))
for i in range(3):
    h=.15*(i+1)
    g=Mesh().box(stone,0,-.15-.3*i,(h-.044)/2,1.6,.3,h-.044)
    g.box(sand,0,-.15-.3*i,h-.022,1.6,.3,.044,.008)
    piece(stairs,'step',i+1,g)
for i,x in enumerate([-.735,.735],1):
    g=Mesh()
    for j in range(3):
        g.rod(iron,(x,-.15-.3*j,.15+.15*j),(x,-.15-.3*j,1+.15*j),.025)
    g.tube(iron,[(x,-.145,1),(x,-.75,1.3),(x,-.899,1.3)],.035)
    g.rod(brass,(x,-.145,.827),(x,-.752,1.126),.017)
    piece(stairs,'handrail',i,g)

# Clipped lindens with tapering limbs. Subdivided icosahedra carry
# five-point leaf sprigs along the outline.
def spheregeo(level=2):
    a=(1+sqrt(5))/2
    v=[Vector(p).normalized() for p in [(-1,a,0),(1,a,0),(-1,-a,0),(1,-a,0),(0,-1,a),(0,1,a),(0,-1,-a),(0,1,-a),(a,0,-1),(a,0,1),(-a,0,-1),(-a,0,1)]]
    f=[(0,11,5),(0,5,1),(0,1,7),(0,7,10),(0,10,11),(1,5,9),(5,11,4),(11,10,2),(10,7,6),(7,1,8),
       (3,9,4),(3,4,2),(3,2,6),(3,6,8),(3,8,9),(4,9,5),(2,4,11),(6,2,10),(8,6,7),(9,8,1)]
    for _ in range(level):
        new=[]; edges={}
        def midpoint(i,j):
            key=tuple(sorted((i,j)))
            if key not in edges:
                edges[key]=len(v)
                v.append((v[i]+v[j]).normalized())
            return edges[key]
        for x,y,z in f:
            a,b,c=midpoint(x,y),midpoint(y,z),midpoint(z,x)
            new.extend([(x,a,c),(y,b,a),(z,c,b),(a,b,c)])
        f=new
    return v,f
T=obj('tree_01')
g=Mesh().lathe(walnut,0,0,[(0,.203),(.23,.155),(1.41,.131),(2.163,.111),(2.469,.094),(3.675,.044)])
piece(T,'trunk',1,g)
for i,(a,b) in enumerate([(1,.24),(-1,-.28),(-.21,1),(.26,-1)],1):
    h=1.44+.139*i
    p=Vector((.45*a,.416*b,h+.374))
    g=Mesh().rod(walnut,(0,0,h),p,.091,.068)
    g.rod(walnut,p,(.87*a,.886*b,3.126),.069,.041)
    g.rod(walnut,p,(.78*a-.39*b,.723*b+.433*a,2.794),.051,.024)
    piece(T,'branch',i,g)
v,f=spheregeo()
for i,(x,y,z,rx,ry,rz) in enumerate([
    (.765,.144,3.101,.68,.863,.821),(-.746,-.104,3.184,.71,.825,.792),
    (-.185,.748,3.15,.88,.68,.78),(.193,-.748,2.996,.827,.692,.749),
    (-.542,-.242,3.814,.799,.832,.759),(.528,.298,3.883,.8,.881,.791),
    (.048,-.18,4.241,.865,.904,.676)],1):
    g=Mesh()
    origin=Vector((x,y,z))
    g.verts([origin+Vector((p.x*rx,p.y*ry,p.z*rz))*rnd.uniform(.91,1.08) for p in v])
    for tri in f:
        u=sum((v[t] for t in tri),Vector())/3
        level=max(0,min(3,int(1.21+u.z*1.29+.398*(z-3)+rnd.uniform(-.581,.581))))
        g.face(leaves[level],tri)
        if rnd.random()<.17:
            p=sum((g.v[t] for t in tri),Vector())/3
            a=Vector((rnd.uniform(-1,1),rnd.uniform(-1,1),rnd.uniform(-1,1))).cross(u).normalized()
            b=u.cross(a).normalized()
            for sign in (-1,1):
                m=leaves[min(3,level+1)]
                leaf_dir=sign*.115*a+u*.104
                base=p-u*.018
                g.poly(m,[base,base+leaf_dir*.421+b*.054,base+leaf_dir,base+leaf_dir*.55-b*.049])
    piece(T,'clump',i,g)
repeat('tree',T,[(x,y,.15,t) for x,y,t in [(-14,5.5,0),(-6,-5.5,pi/2),(6.5,5.5,pi),(18,-5.5,3*pi/2),(27,5.5,pi/2)]])
# Tree wells
for i,(x,y) in enumerate([(-14,5.5),(-6,-5.5),(6.5,5.5),(18,-5.5),(27,5.5)],1):
    g=Mesh().lathe([iron,slate,walnut],0,0,[(0,.545),(.008,.545),(.008,.494),(.009,.469)])
    for a,b in circle(20):
        g.beam(iron,(.214*a,.214*b,.012),(.497*a,.497*b,.012),.039,.016)
    g.place('well_'+str(i),pos=(x,y,.15))

# A step-through city bicycle
bike=obj('bicycle_01',pos=(6.5,6.5,.15))
def wheel_shell(g,x,z,profile,m,n=32):
    return g.skin(m,[[(x+r*a,y,z-r*b) for a,b in circle(n)] for r,y in profile],cap=False,smooth=True)
g=Mesh()
for k,x in enumerate((-.55,.55)):
    w=Mesh()
    wheel_shell(w,x,.33,[(.285,0),(.295,-.021),(.317,-.021),(.33,-.011),(.33,.011),(.317,.021),(.295,.021),(.285,0)],black)
    wheel_shell(w,x,.33,[(.298,-.015),(.278,-.014),(.278,.014),(.298,.015),(.298,-.015)],silver)
    piece(bike,'wheel',k+1,w)
    g.rod(silver,(x,-.065,.33),(x,.065,.33),.036,n=16)
    for i in range(12):
        t=(i+.5)*pi/6
        spoke=Mesh().rod(silver,(x+.031*cos(t),0,.33+.031*sin(t)),(x+.304*cos(t),0,.33+.304*sin(t)),.0045,n=5)
        piece(bike,'spoke',k*12+i+1,spoke)
    # Wheel covers
    g.skin(wine,[[(x+r*cos(a*pi/24),y,.33+r*sin(a*pi/24)) for a in range(4 if not k else 8,25)] for r,y in [(.343,-.028),(.354,-.018),(.354,.018),(.343,.028)]],cap=False)
hub=(-.063,0,.307)
seat=(-.172,0,.801)
neck=(.347,0,.769)
for side in [-.049,.049]:
    g.rod(red,(-.55,side,.33),seat,.014)
    g.rod(red,(-.55,side,.33),hub,.016)
    g.rod(red,(.55,side,.33),(.359,0,.696),.017)
    g.rod(iron,(-.55,side,.33),(-.665,side,.72),.007)
for a,b in [(hub,seat),(hub,(.359,0,.696)),(neck,(-.15,0,.716)),((.373,0,.659),(.315,0,.864))]:
    g.rod(red,a,b,.023)
g.rod(silver,seat,(-.199,0,.914),.019)
g.rod(silver,(.315,0,.864),(.297,0,.983),.019)
g.rod(iron,(-.063,-.098,.307),(-.063,.098,.307),.081,n=16)
for a in (-1,1):
    g.rod(silver,(-.063,a*.084,.307),(-.063+.11*a,a*.084,.307+.088*a),.014)
    g.box(black,-.063+.11*a,a*.114,.307+.088*a,.079,.102,.024)
    g.rod(black,(-.55,-.055,.33+a*.036),(-.063,-.055,.307+a*.074),.008)
g.rod(iron,(-.242,.047,.31),(-.348,.237,.008),.011)
g.box(iron,-.553,0,.721,.405,.165,.027,.012)
g.ball(light,.432,0,.774,.057,.05,.052)
g.box(red,-.763,0,.714,.028,.062,.047)
piece(bike,'cycle',1,g)
piece(bike,'saddle',1,Mesh().ball(walnut,-.203,0,.917,.143,.098,.04,12))
g=Mesh().tube(silver,[(.236,-.278,1.029),(.317,-.172,1.029),(.349,-.116,.981),(.346,0,.981),(.349,.116,.981),(.317,.172,1.029),(.236,.278,1.029)],.014)
g.rod(silver,(.297,0,.983),(.346,0,.981),.019)
for a in (-1,1):g.rod(walnut,(.236,.278*a,1.029),(.317,.172*a,1.029),.021)
piece(bike,'handlebar',1,g)

# Compact two-tone hatchbacks
def motorcar(index,X,Y,theta,paint,roof):
    car=obj("car_%02d"%index,pos=(X,Y,0),angle=theta)
    g=Mesh()
    tire_profile=[(.184,-.119),(.251,-.12),(.297,-.111),(.323,-.086),(.33,-.066),(.33,.066),(.323,.086),(.297,.111),(.251,.12),(.184,.119)]
    for k,(x,y) in enumerate([(x,y) for x in (-1.35,1.35) for y in (-.8,.8)],1):
        m=Mesh()
        wheel_shell(m,0,0,tire_profile,black)
        wheel_shell(m,0,0,[(.211,-.1199),(.211,.1199),(.179,.1199),(.179,-.1199),(.211,-.1199)],silver)
        m.rod(slate,(0,-.093,0),(0,.093,0),.18,n=24)
        m.rod(silver,(0,-.119,0),(0,.119,0),.072,n=16)
        a=1 if y>0 else -1
        for u,v in circle(8):
            m.beam(silver,(0,a*.102,0),(.185*u,a*.102,.185*v),.022,.032)
        m.place(car.name+'_wheel_'+str(k),car,(x,y,.33))
        # Moulded arch trims
        arc=[(x-.385,a*.902,.231)]+[(x-.385*cos(i*pi/16),a*.902,.33+.385*sin(i*pi/16)) for i in range(17)]+[(x+.385,a*.902,.231)]
        g.tube(black,arc,.032,8)
    g.box(black,0,0,.387,3.951,1.377,.328,.14)
    # Continuous exterior surface, from wheel wells up to bonnet
    def shape(x):
        if x>1.0:
            t=(x-1.0)/1.1
            r=.906-.203*t**7
            z=.94-.13*t**2-.082*t**8
        elif x<-1.5:
            t=(-1.5-x)/.6
            r=.906-.192*t**5
            z=.957-.031*t**2-.077*t**6
        else:
            z=.94+.0068*(1.-x); r=.906
        return r,z
    stations=[-2.084,-2.066,-1.996,-1.887,-1.746]
    for side in (-1,1):
        if side>0:stations.extend([-.96,-.831,-.441,-.201,.11,.73,.96])
        x=1.35*side
        stations.extend([x-.38*cos(i*pi/16) for i in range(17)])
    stations.extend([1.745,1.896,1.99,2.063,2.084])
    rows=[]
    for x in stations:
        w,z=shape(x)
        dx=abs(abs(x)-1.35)
        bottom=.33+sqrt(max(0,.38**2-dx**2)) if dx<=.38 else .231
        edge=[(.666,bottom),(w-.017,bottom),(w,bottom+.042),(w,z-.125),(w-.014,z-.074),(w-.079,z-.014),(w-.238,z+.012)]
        rows.append([(x,b,c) for b,c in edge]+[(x,0,z+.03)]+[(x,-b,c) for b,c in reversed(edge)])
    g.skin(paint,rows,smooth=True,closed=False)
    g.box(iron,0,0,.225,1.951,1.786,.076,.054)
    # Glasshouse
    outline=[(-1.789,.736,.954),(-1.746,.745,1.043),(-1.447,.641,1.372),(-1.301,.616,1.438),(.287,.616,1.438),(.465,.628,1.389),(1.144,.751,.958)]
    for side in (-1,1):
        g.poly(dark,[(x,side*w,z) for x,w,z in (outline if side>0 else outline[::-1])])
        # Chrome belt, window seals and uprights
        g.tube(silver,[(x,side*y,z) for x,y,z in [(-1.796,.745,.969),(-1.5,.768,.953),(.9,.771,.935),(1.16,.755,.949)]],.018)
        for k in (0,1,2,3,4,5):
            p,q=outline[k:k+2]
            g.beam(paint if k in (0,1,2) else iron,(p[0],p[1]*side,p[2]),(q[0],q[1]*side,q[2]),.081 if k!=1 else .141,.083)
        g.beam(iron,(-.371,.77*side,.933),(-.421,.627*side,1.433),.092,.094)
        g.beam(iron,(-1.267,.758*side,.954),(-1.167,.627*side,1.418),.047,.047)
        for u in (-.349,.902):
            g.tube(iron,[(u,.757*side,.942),(u,.891*side,.878),(u,.908*side,.83),(u,.908*side,.412),(u-.04,.908*side,.322),(u-.109,.908*side,.305)],.006,5)
        for u in (-.821,-.207):g.box(silver,u,side*.913,.811,.177,.04,.034,.012)
        g.box(silver,0,side*.904,.309,1.854,.014,.021)
        g.rod(iron,(.838,side*.743,.984),(.721,side*.862,1.043),.029)
        g.ball(roof,.713,side*.872,1.064,.082,.075,.053,12,5)
    # Curved front and rear glazing
    m=Mesh()
    for rear in (False,True):
        top=outline[2 if rear else -2]
        low=outline[0 if rear else -1]
        rows=[]
        for j in range(3):
            p=Vector(low).lerp(Vector(top),j/2)
            rows.append([(p.x+(-1 if rear else 1)*(.039 if j==1 else .024)*(1-u*u),u*p.y,p.z+.011*(1-u*u)) for u in [-1,-.6,0,.6,1]])
        (g if rear else m).skin(dark,rows[::-1] if rear else rows,cap=False,smooth=True,closed=False)
    piece(car,'windshield',1,m)
    g.skin(roof,[[(x,-w,z-.03),(x,-w,z),(x,-w+.097,z+.034),(x,0,z+.048),(x,w-.097,z+.034),(x,w,z),(x,w,z-.03)][::-1] for x,w,z in
        [(-1.519,.537,1.368),(-1.436,.647,1.413),(-1.166,.661,1.444),(-.645,.654,1.452),(.174,.652,1.434),(.434,.627,1.402),(.511,.576,1.371)]],smooth=True)
    # Bumpers, plates, masked front and tail lamps
    for side in (-1,1):
        g.box(iron,side*2.013,0,.329,.177,1.576,.177,.067)
        g.box(silver,side*2.095,0,.344,.024,1.36,.052)
        g.box(iron,side*2.082,0,.558,.034,.903,.309,.015)
        for j in range(4):g.box(slate,side*2.099,0,.456+j*.066,.017,.807,.021)
        g.box(white,side*2.11,0,.526,.014,.436,.098)
        g.box(blue,side*2.12,-.182*side,.526,.011,.043,.098)
        for a in range(6):g.box(iron,side*2.121,side*(-.106+.052*a),.526,.011,.033,.052)
        g.box(wine,-2.057,side*.598,.684,.084,.269,.298,.032)
        g.box(red,-2.099,side*.598,.733,.021,.244,.124)
        g.box(bread,-2.098,side*.598,.611,.02,.244,.046)
        h=Mesh().ball(silver,2.034,.588*side,.704,.067,.145,.116,14,7)
        h.ball(light,2.054,.588*side,.704,.056,.127,.096,14,7)
        piece(car,'headlight',1 if side<0 else 2,h)
    # Rear screen wiper, defroster and badge
    g.rod(iron,(-1.844,0,.998),(-1.791,.512,1.069),.015)
    g.rod(silver,(-2.098,0,.792),(-2.121,0,.792),.047,n=16)
    g.box(silver,-2.116,0,.789,.263,.01,.021)
    for k in range(5):
        h=.083+.059*k
        row=[(-1.795+.342*h/.418-.038*(1-u*u),u*(.686-.265*h),.953+h) for u in (-1,-.6,0,.6,1)]
        g.tube(iron,row,.005,4)
    g.rod(silver,(-2.093,-.54,.223),(-1.951,-.54,.223),.048,n=16)
    g.rod(black,(-2.095,-.54,.223),(-2.097,-.54,.223),.04,n=16)
    piece(car,'coachwork',1,g)

motorcar(1,-10,-3,0,teal,ivory)
motorcar(2,18,3,pi,amber,iron)

# Fresh coffee, flowers and a small chalkboard outside the bakery.
for i,x in enumerate((-3,2),1):
    g=Mesh()
    for a in (-1,1):
        u=a*.195
        g.lathe([white,white,white,white,walnut],u,0,[(0,.079),(.012,.097),(.013,.041),(.026,.039),(.107,.063),(.108,.053)],16)
        g.tube(white,[(u+a*.044,0,.087),(u+a*.084,0,.084),(u+a*.084,0,.05),(u+a*.04,0,.044)],.009,5)
    g.lathe([green,teal,green],0,.142,[(0,.053),(.084,.061),(.13,.027),(.161,.031)],12)
    for k in range(5):
        a,b=circle(5)[k]
        top=(.078*a,.142+.078*b,.325+.035*k% .095)
        g.rod(leaves[0],(0,.142,.159),top,.005,n=5)
        g.ball(red if k%2 else bread,*top,.05,.05,.046,7,3)
    g.place('service_%02d'%i,pos=(x,5.6,.9))
g=Mesh()
for k in [-1,1]:
    g.beam(oak,(k*.283,-.19,0),(k*.283,-.151,1.026),.059)
    g.beam(oak,(k*.283,.233,0),(k*.283,-.151,1.026),.046)
g.box(iron,0,-.165,.621,.541,.052,.751)
for zz in (.242,.989):g.box(oak,0,-.163,zz,.609,.085,.054)
for zz in (.462,.572,.682):
    g.box(white,-.066,-.194,zz,.263,.004,.015)
    g.box(bread,.153,-.194,zz,.062,.004,.023)
for zz in (.337,.765):g.box(bread,0,-.193,zz,.457,.004,.009)
g.place('menu_01',pos=(3.07,5.927,.15)).rotation_euler.z=-.249
font=bpy.data.curves.new('Cafe','FONT')
font.body='CAFÉ'; font.size=.143; font.align_x='CENTER'; font.align_y='CENTER'
font.extrude=.002; font.resolution_u=3; font.materials.append(white)
obj("menu_01_title_1",font,bpy.data.objects['menu_01'],(0,-.201,.855)).rotation_euler.x=pi/2

# Potted bay trees at the entrance
for i,x in enumerate([5.175,-5.51],1):
    g=Mesh().lathe([brick,oak,brick,oak,walnut],0,0,
        [(0,.179),(.052,.182),(.39,.233),(.41,.262),(.477,.257),(.477,.212)],16)
    g.lathe(walnut,0,0,[(.466,.032),(.911,.019)],8)
    for k in range(18):
        t=k*2.39996; y=k/9-1
        g.ball(leaves[1 if y<0 else 2],.193*cos(t)*sqrt(1-y*y),.193*sin(t)*sqrt(1-y*y),.981+y*.209,.167,.166,.197,7,4)
    g.place('laurel_%02d'%i,pos=(x,6.352,.15))

# Enamel pedestrian crossing signs on opposing approaches
for i,(x,y,angle) in enumerate([(10,-4.58,-pi/2),(14,4.58,pi/2)],1):
    g=Mesh().lathe([iron,iron,stone],0,0,[(0,.079),(.142,.079),(.195,.034),(2.62,.034)],12)
    g.box(white,0,-.067,2.483,.694,.053,.694)
    g.box(cobalt,0,-.097,2.483,.65,.016,.65)
    g.poly(white,[(-.29,-.108,2.252),(.29,-.108,2.252),(0,-.108,2.748)])
    for k in range(-2,3):g.box(black,k*.079,-.112,2.29,.048,.009,.025)
    g.rod(black,(-.024,-.111,2.572),(-.024,-.118,2.572),.035,n=12)
    for a,b,w in [((-.02,2.521),(.008,2.434),.048),((.008,2.434),(.097,2.301),.028),((.008,2.434),(-.057,2.383),.029),((-.057,2.383),(-.079,2.308),.029),((-.026,2.514),(-.112,2.435),.02),((-.019,2.514),(.079,2.441),.02)]:
        g.beam(black,(a[0],-.119,a[1]),(b[0],-.119,b[1]),.023,w)
    g.box(stone,0,-.038,2.483,.69,.012,.69)
    for z in (2.281,2.694):
        g.box(slate,0,-.018,z,.464,.036,.046)
        g.box(silver,0,.021,z,.103,.057,.058)
    g.place('passage_%02d'%i,pos=(x,y,.15)).rotation_euler.z=angle

# Two small wrought iron trade signs, with raised pictograms.
for i,(x,y,angle,finish) in enumerate([(2.927,6.79,0,green),(-9.091,-6.79,pi,wine)],1):
    g=Mesh()
    g.beam(iron,(0,0,3.54),(0,-1.28,3.54),.046)
    g.beam(iron,(0,0,3.122),(0,-.513,3.54),.046)
    g.ball(brass,0,-1.278,3.539,.061,.061,.061)
    for a in (-.579,-1.042):g.rod(brass,(0,a,3.54),(0,a,3.19),.012)
    g.rod(brass,(-.047,-.801,2.911),(.047,-.801,2.911),.427,n=32)
    g.rod(finish,(-.053,-.801,2.911),(.053,-.801,2.911),.392,n=32)
    if i==1:
        for j in range(-3,4):
            k=.123-.023*abs(j)
            g.ball(bread if j%2==0 else crust,0,-.801+j*.082,2.973-.018*j*j,.119,.099,k,10,5)
    else:
        for a in (-1,1):
            g.beam(white,(0,-.801,2.784),(0,-.801+a*.201,2.858),.132,.047)
            g.beam(white,(0,-.801,2.973),(0,-.801+a*.201,3.047),.132,.047)
            for k in (.035,.085,.135,.185):g.box(ivory,0,-.801+a*k,2.879+.335*k,.129,.054,.202)
    g.place('enseigne_%02d'%i,pos=(x,y,0)).rotation_euler.z=angle

# Fallen leaves collected at the edges of the tree wells and in the gutters.
g=Mesh()
for x,y in [(-14,5.5),(-6,-5.5),(6.5,5.5),(18,-5.5),(27,5.5)]:
    for j in range(52):
        if j<17:
            u=x+rnd.uniform(-2.01,2.01)
            v=(1 if y>0 else -1)*rnd.uniform(3.681,3.98)
            z=.007
        else:
            t=rnd.random()*tau
            r=rnd.uniform(.56,1.35)
            u=x+r*cos(t)
            v=y+r*sin(t)
            z=.153
        m=rnd.choice([leaves[1],leaves[2],ochre,oak,sand,leaves[3]])
        t=rnd.random()*tau
        a=Vector((cos(t),sin(t),0))*rnd.uniform(.034,.079)
        b=Vector((-a.y,a.x,.004))*.517
        p=Vector((u,v,z))
        g.poly(m,[p-a,p-.193*a-b,p+a,p-.178*a+b])
g.place("litter_1")
bpy.context.view_layer.update()

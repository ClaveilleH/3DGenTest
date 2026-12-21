import bpy, math, random, os
from mathutils import Vector
from math import sin, cos, pi

# A complete, measured street kit. All meshes and surfaces are made here.
bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete(use_global=False)
for data in list(bpy.data.materials): bpy.data.materials.remove(data)
for data in list(bpy.data.worlds): bpy.data.worlds.remove(data)
scene = bpy.context.scene
scene.unit_settings.system = 'METRIC'
scene.unit_settings.scale_length = 1.0
scene.render.engine = 'BLENDER_EEVEE_NEXT'
random.seed(1409)

M = {}
def material(key, color, rough=.65, metal=0, noise=None, emission=None):
    m = bpy.data.materials.new(key)
    m.diffuse_color = (*color, 1)
    m.use_nodes = True
    p = m.node_tree.nodes.get('Principled BSDF')
    p.inputs['Base Color'].default_value = (*color, 1)
    p.inputs['Roughness'].default_value = rough
    p.inputs['Metallic'].default_value = metal
    if emission:
        p.inputs['Emission Color'].default_value = (*color, 1)
        p.inputs['Emission Strength'].default_value = emission
    if noise:
        t = m.node_tree.nodes.new('ShaderNodeTexNoise')
        t.inputs['Scale'].default_value = noise[0]
        t.inputs['Detail'].default_value = 3
        coord = m.node_tree.nodes.new('ShaderNodeTexCoord')
        m.node_tree.links.new(coord.outputs['Object'], t.inputs['Vector'])
        b = m.node_tree.nodes.new('ShaderNodeBump')
        b.inputs['Strength'].default_value = noise[1]
        b.inputs['Distance'].default_value = noise[2]
        m.node_tree.links.new(t.outputs['Fac'], b.inputs['Height'])
        m.node_tree.links.new(b.outputs['Normal'], p.inputs['Normal'])
    M[key] = m
    return m

material('Asphalt', (.065,.075,.08), .93, noise=(110,.28,.006))
material('Stone paving', (.43,.43,.38), .88, noise=(65,.16,.012))
material('Stone paving light', (.50,.49,.43), .85, noise=(65,.14,.012))
material('Stone paving grey', (.36,.38,.36), .85, noise=(65,.13,.012))
material('Limestone', (.73,.68,.54), .76, noise=(85,.13,.009))
material('Ochre', (.55,.33,.09), .8, noise=(42,.17,.018))
material('Cream', (.72,.62,.42), .8, noise=(42,.16,.015))
material('Brick', (.33,.07,.04), .88, noise=(42,.22,.022))
material('Slate blue', (.12,.18,.3), .8, noise=(42,.17,.015))
material('Sage', (.2,.3,.18), .8, noise=(42,.17,.015))
material('Slate roof', (.10,.13,.15), .63, .18, noise=(50,.15,.01))
material('Painted iron', (.025,.045,.042), .38, .55)
material('Steel', (.30,.35,.36), .32, .78)
material('Brass', (.57,.36,.10), .3, .7)
material('Oiled oak', (.30,.135,.048), .48, noise=(9,.13,.012))
material('Walnut', (.095,.043,.024), .42, noise=(12,.13,.012))
material('Blue glass', (.065,.16,.22), .18, .42)
material('Glass glints', (.18,.32,.38), .22, .45)
material('Store green', (.035,.095,.075), .48)
material('Burgundy canvas', (.38,.045,.032), .79, noise=(150,.16,.004))
material('Ivory canvas', (.9,.83,.62), .84, noise=(150,.16,.004))
material('Leaves dark', (.12,.25,.055), .86)
material('Leaves green', (.17,.32,.065), .86)
material('Leaves sunlit', (.23,.38,.085), .87)
material('Bark', (.18,.09,.037), .94, noise=(7,.4,.06))
material('Petrol enamel', (.035,.22,.24), .25, .6)
material('Garnet enamel', (.37,.035,.025), .25, .55)
material('Rubber', (.012,.016,.018), .88, noise=(120,.16,.006))
material('Warm light', (.95,.76,.39), .25, emission=1.5)
material('Tail light', (.55,.012,.008), .22, emission=.6)
material('Road paint', (.88,.85,.7), .85, noise=(180,.25,.004))
material('Recess', (.018,.027,.029), .9)
material('Interior amber', (.48,.30,.105), .65)

# Primitive functions use local coordinates when there is a parent.
def mesh(name, verts, faces, mat=None, parent=None, indices=None):
    d = bpy.data.meshes.new(name + '_mesh')
    d.from_pydata(verts, [], faces)
    d.update()
    o = bpy.data.objects.new(name, d)
    bpy.context.collection.objects.link(o)
    if parent: o.parent = parent
    mats = mat if isinstance(mat, (list,tuple)) else ([mat] if mat else [])
    for m in mats: d.materials.append(M[m] if isinstance(m,str) else m)
    if indices:
        for p, mi in zip(d.polygons, indices): p.material_index = mi
    return o

def box_data(loc, size):
    x,y,z = loc; a,b,c = [s/2 for s in size]
    return [(x+sx*a,y+sy*b,z+sz*c) for sx,sy,sz in [(-1,-1,-1),(-1,-1,1),(-1,1,-1),(-1,1,1),(1,-1,-1),(1,-1,1),(1,1,-1),(1,1,1)]], [(0,4,6,2),(1,3,7,5),(0,1,5,4),(2,6,7,3),(0,2,3,1),(4,5,7,6)]

def boxes(name, specs, mat, parent=None, bevel=0):
    vs=[]; fs=[]; ids=[]
    for s in specs:
        loc,size=s[:2]
        v,f=box_data(loc,size); off=len(vs)
        vs.extend(v); fs.extend(tuple(i+off for i in q) for q in f)
        ids.extend([s[2] if len(s)>2 else 0]*6)
    o=mesh(name,vs,fs,mat,parent,ids)
    if bevel >= .012:
        b=o.modifiers.new('Soft manufactured edges','BEVEL'); b.width=bevel; b.segments=1
    return o

def box(name,loc,size,mat,parent=None,bevel=0):
    return boxes(name,[(loc,size)],mat,parent,bevel)

def empty(name,loc=(0,0,0)):
    o=bpy.data.objects.new(name,None); bpy.context.collection.objects.link(o); o.location=loc
    return o

def cylinder(name,loc,radius,depth,mat,parent=None,vertices=32,radius2=None,axis='Z',bevel=0):
    vs=[]; fs=[]
    r2=radius if radius2 is None else radius2
    for z,r in [(-depth/2,radius),(depth/2,r2)]:
        for i in range(vertices):
            a=2*pi*i/vertices; p=(r*cos(a),r*sin(a),z)
            if axis=='Y': p=(p[0],p[2],p[1])
            elif axis=='X': p=(p[2],p[0],p[1])
            vs.append(tuple(p[k]+loc[k] for k in range(3)))
    fs.append(tuple(reversed(range(vertices))))
    fs.append(tuple(range(vertices,2*vertices)))
    for i in range(vertices): j=(i+1)%vertices; fs.append((i,j,j+vertices,i+vertices))
    o=mesh(name,vs,fs,mat,parent)
    for p in o.data.polygons[2:]: p.use_smooth=True
    if bevel:
        b=o.modifiers.new('Rounded edges','BEVEL'); b.width=bevel; b.segments=1
    return o

def tube(name, points, radius, mat, parent=None, sides=12, radii=None):
    vs=[]; fs=[]
    pp=[Vector(p) for p in points]
    for i,p in enumerate(pp):
        t=pp[min(i+1,len(pp)-1)]-pp[max(i-1,0)]
        t.normalize(); helper=Vector((0,0,1)) if abs(t.z)<.9 else Vector((0,1,0))
        u=t.cross(helper).normalized(); v=t.cross(u).normalized()
        r=radii[i] if radii else radius
        for k in range(sides): vs.append(tuple(p+r*(u*cos(2*pi*k/sides)+v*sin(2*pi*k/sides))))
    fs.append(tuple(reversed(range(sides))))
    for i in range(len(pp)-1):
        for k in range(sides): j=(k+1)%sides; fs.append((i*sides+k,i*sides+j,(i+1)*sides+j,(i+1)*sides+k))
    fs.append(tuple(range((len(pp)-1)*sides,len(pp)*sides)))
    o=mesh(name,vs,fs,mat,parent)
    for p in o.data.polygons: p.use_smooth=True
    return o

def ring(name,loc,outer,inner,depth,mat,parent=None,axis='Y',n=48):
    vs=[]; fs=[]
    for h in [-depth/2,depth/2]:
        for r in [outer,inner]:
            for i in range(n):
                a=2*pi*i/n
                p=(r*cos(a),h,r*sin(a)) if axis=='Y' else (r*cos(a),r*sin(a),h)
                vs.append(tuple(p[k]+loc[k] for k in range(3)))
    for i in range(n):
        j=(i+1)%n
        fs.extend([(i,j,2*n+j,2*n+i),(n+j,n+i,3*n+i,3*n+j),(i,n+i,n+j,j),(2*n+j,3*n+j,3*n+i,2*n+i)])
    o=mesh(name,vs,fs,mat,parent)
    for p in o.data.polygons: p.use_smooth=True
    return o

def frame(name,x,y,z,w,h,depth,t,mat,parent=None):
    return boxes(name,[((x-w/2+t/2,y,z),(t,depth,h)),((x+w/2-t/2,y,z),(t,depth,h)),((x,y,z+h/2-t/2),(w-2*t,depth,t)),((x,y,z-h/2+t/2),(w-2*t,depth,t))],mat,parent,.012)

def text(name,body,loc,size,mat,parent=None,side=1):
    d=bpy.data.curves.new(name+'_font','FONT'); d.body=body; d.align_x='CENTER'; d.align_y='CENTER'; d.size=size; d.extrude=0; d.bevel_depth=0; d.resolution_u=3; d.bevel_resolution=0
    o=bpy.data.objects.new(name,d); bpy.context.collection.objects.link(o)
    if parent: o.parent=parent
    o.location=loc
    o.rotation_euler=(pi/2 if side==1 else pi/2,0,0 if side==1 else pi)
    d.materials.append(M[mat]); return o

def descendants(o):
    yield o
    for c in o.children: yield from descendants(c)

def bounds(o):
    bpy.context.view_layer.update()
    ps=[q.matrix_world @ Vector(v) for q in descendants(o) if q.type=='MESH' for v in q.bound_box]
    return [min(p[i] for p in ps) for i in range(3)],[max(p[i] for p in ps) for i in range(3)]

def place(o,cx,cy,bottom):
    lo,hi=bounds(o)
    o.location.x += cx-(lo[0]+hi[0])/2
    o.location.y += cy-(lo[1]+hi[1])/2
    o.location.z += bottom-lo[2]

def linked_copy(source, name, cx, cy, bottom, angle=0):
    oldprefix=source.name
    mapping={}
    for old in descendants(source):
        new=old.copy(); new.data=old.data
        new.name=name+old.name[len(oldprefix):]
        bpy.context.collection.objects.link(new); mapping[old]=new
        new.parent=mapping.get(old.parent)
    r=mapping[source]
    r.rotation_euler.z=angle
    place(r,cx,cy,bottom)
    return r

# Street structure, limestone curbs and individually jointed paving.
road=box('roadway',(0,0,-.12),(60,8,.24),'Asphalt')
for side,label in [(1,'N'),(-1,'S')]:
    sw=box('sidewalk_'+label,(0,side*5.5,-.025),(60,3,.35),'Stone paving grey')
    pave=[]; curb=[]
    for k in range(60): curb.append(((-29.5+k,side*4.135,.1125),(.986,.27,.075)))
    boxes('sidewalk_'+label+'_curbstone_1',curb,'Limestone',sw,.012)
    # Coordinates on the slab remain global because its mesh, rather than its transform, carries its position.
    for row in range(4):
        y=4.27+(row+.5)*(2.73/4)
        shift=.6 if row%2 else 0
        for col in range(51):
            left=max(-30,-30+col*1.2-shift); right=min(30,-30+(col+1)*1.2-shift)
            if right-left>.02:
                pave.append((((left+right)/2,side*y,.139),(right-left-.015,2.73/4-.014,.022),random.choices([0,1,2],[6,2,1])[0]))
    boxes('sidewalk_'+label+'_paver_1',pave,['Stone paving','Stone paving light','Stone paving grey'],sw)
    box('roadway_gutter_'+label+'_1',(0,side*3.94,-.003),(60,.12,.018),'Slate roof',road)
    for x in [-26,-7,7,26]:
        box('sidewalk_'+label+'_drainframe_'+str(x),(x,side*3.84,.003),(.6,.25,.015),'Steel')
        for j in range(9): box('sidewalk_'+label+'_drainslot_'+str(x)+'_'+str(j),(x-.25+j*.0625,side*3.84,.014),(.027,.21,.01),'Recess')
for i in range(10): box('marking_dash_%02d'%(i+1),(-27+6*i,0,.008),(3,.15,.012),'Road paint')
for i in range(6): box('crosswalk_stripe_%d'%(i+1),(12,-2.75+1.1*i,.009),(3,.5,.014),'Road paint')
# Parking corners and fine edge seams.
for cx,cy in [(-10,-3),(18,3)]:
    for dx in [-2.55,2.55]:
        box('parking_corner_'+str(cx)+'_'+str(dx),(cx+dx,cy,.009),(.075,1.80,.012),'Road paint')
        box('parking_return_'+str(cx)+'_'+str(dx),(cx+dx-math.copysign(.25,dx),cy-math.copysign(.9,cy),.009),(.5,.075,.012),'Road paint')

# Architecture: recessed roofs, masonry bodies and four precisely spaced bays per floor.
def arch(name,x,y,bottom,w,h,depth,mat,parent):
    r=w/2; spring=bottom+h-r
    contour=[(-r,bottom),(r,bottom),(r,spring)]
    contour += [(r*cos(a),spring+r*sin(a)) for a in [pi*k/16 for k in range(1,17)]]
    vs=[(x+u,y+sgn*depth/2,z) for sgn in [-1,1] for u,z in contour]; n=len(contour)
    fs=[tuple(reversed(range(n))),tuple(range(n,2*n))]
    fs += [(i,(i+1)%n,(i+1)%n+n,i+n) for i in range(n)]
    return mesh(name,vs,fs,mat,parent)

buildings=[('N1',-24,1,10,'Ochre',2),('N2',-12,1,13,'Cream',3),('N3',0,1,10,'Brick',2),('N4',12,1,16,'Slate blue',4),('N5',24,1,13,'Sage',3),('S1',-24,-1,13,'Brick',3),('S2',-12,-1,10,'Slate blue',2),('S3',0,-1,16,'Cream',4),('S4',12,-1,10,'Sage',2),('S5',24,-1,13,'Ochre',3)]
for label,cx,side,h,col,floors in buildings:
    nm='building_'+label; b=empty(nm); fy=side*7; out=-side
    # The body has the prescribed size; a low perimeter parapet contains a recessed roof.
    body_specs=[((cx,side*10,(h-.32)/2),(12,6,h-.32)),((cx,side*12.88,h-.16),(12,.24,.32)),((cx-5.88,side*10,h-.16),(.24,6,.32)),((cx+5.88,side*10,h-.16),(.24,6,.32)),((cx,side*7.12,h-.16),(12,.24,.32))]
    boxes(nm+'_body',body_specs,col,b)
    box(nm+'_roof_1',(cx,side*10,h-.302),(11.5,5.5,.035),'Slate roof',b)
    # Shallow standing seams and small brass framed skylights stay below the parapets.
    seams=[((cx-5.3+j*.58,side*10,h-.277),(.018,5.4,.02)) for j in range(19)]
    boxes(nm+'_roofseam_1',seams,'Steel',b)
    for j in [-1,1]:
        box(nm+'_skylightframe_'+str(j),(cx+j*2.7,side*10.4,h-.21),(1.3,1.2,.16),'Painted iron',b,.025)
        box(nm+'_skylight_'+str(j),(cx+j*2.7,side*10.4,h-.121),(1.16,1.06,.025),'Blue glass',b,.014)
        box(nm+'_skylightmullion_'+str(j),(cx+j*2.7,side*10.4,h-.098),(.03,1.06,.025),'Steel',b)
    box(nm+'_plinth_1',(cx,fy+out*.075,.36),(12,.16,.42),'Stone paving grey',b,.012)
    box(nm+'_stringcourse_1',(cx,fy+out*.09,4.05),(12,.19,.20),'Limestone',b,.014)
    # Ground-floor stone piers and rusticated corner blocks.
    for j,dx in enumerate([-5.72,2.72,5.72]):
        box(nm+'_pier_'+str(j+1),(cx+dx,fy+out*.08,2.1),(.29,.18,3.75),'Limestone',b,.012)
        box(nm+'_pierbase_'+str(j+1),(cx+dx,fy+out*.13,.7),(.41,.25,.18),'Limestone',b,.012)
        box(nm+'_piercapital_'+str(j+1),(cx+dx,fy+out*.13,3.88),(.44,.26,.16),'Limestone',b,.012)
    q=[]
    for dx in [-5.79,5.79]:
        for k in range(int((h-4.35)/.48)):
            q.append(((cx+dx,fy+out*.07,4.32+k*.48),(.34,.17,.37)))
    boxes(nm+'_quoins_1',q,'Limestone',b,.012)
    wn=0
    for fl in range(floors):
        z=5.6+3*fl
        if fl>0: box(nm+'_floorband_'+str(fl),(cx,fy+out*.055,z-1.47),(11.8,.12,.095),'Limestone',b,.009)
        for dx in [-4.5,-1.5,1.5,4.5]:
            wn+=1; x=cx+dx
            box(nm+'_window_'+str(wn),(x,fy+out*.065,z),(1.2,.065,1.6),'Blue glass',b,.007)
            frame(nm+'_frame_'+str(wn),x,fy+out*.065,z,1.36,1.76,.17,.08,'Limestone',b)
            box(nm+'_sill_'+str(wn),(x,fy+out*.075,z-.86),(1.5,.36,.1),'Limestone',b,.012)
            boxes(nm+'_sash_'+str(wn),[((x,fy+out*.115,z),(.042,.035,1.57)),((x,fy+out*.115,z+.07),(1.18,.035,.042))],'Ivory canvas',b,.004)
            # Slim glass reflections catch the daylight without replacing the measured glass.
            glv=[(x-.53,fy+out*.102,z+.67),(x-.36,fy+out*.102,z+.67),(x+.16,fy+out*.102,z-.67),(x+.06,fy+out*.102,z-.67)]
            mesh(nm+'_reflection_'+str(wn),glv,[(0,1,2,3)],'Glass glints',b)
            # A lintel with a restrained central keystone.
            box(nm+'_lintel_'+str(wn),(x,fy+out*.105,z+.96),(1.5,.20,.12),'Limestone',b,.012)
            if fl==0:
                box(nm+'_keystone_'+str(wn),(x,fy+out*.17,z+1.0),(.18,.22,.22),'Limestone',b,.014)
    # The cornice is one measured, stepped mesh.
    boxes(nm+'_cornice_1', [((cx,fy+out*.07,h-.25),(12,.18,.10)),((cx,fy+out*.11,h-.165),(12.1,.26,.07)),((cx,fy+out*.15,h-.065),(12.2,.36,.13))], 'Limestone', b,.008)
    dentils=[((cx-5.7+k*.475,fy+out*.09,h-.39),(.19,.20,.14)) for k in range(25)]
    boxes(nm+'_dentil_1',dentils,'Limestone',b,.008)
    # Each door has its own dark leaf, inset glazing, raised panels, brass fittings and sill.
    sill=.6 if label=='S4' else .15; dh=2.7
    dx=cx+4
    box(nm+'_door_1',(dx,fy+out*.075,sill+dh/2),(1.15,.12,dh),'Walnut',b,.015)
    frame(nm+'_doorframe_1',dx,fy+out*.11,sill+dh/2,1.42,dh+.20,.23,.135,'Limestone',b)
    box(nm+'_threshold_1',(dx,fy+out*.17,sill-.015),(1.48,.38,.055),'Limestone',b,.008)
    box(nm+'_doorglass_1',(dx,fy+out*.15,sill+1.93),(.84,.04,1.08),'Blue glass',b,.014)
    for j in [-1,1]:
        frame(nm+'_paneltrim_'+str(j),dx+j*.255,fy+out*.15,sill+.62,.40,.83,.045,.035,'Oiled oak',b)
        box(nm+'_doorstile_'+str(j),(dx+j*.29,fy+out*.182,sill+1.93),(.025,.025,1.08),'Brass',b)
    cylinder(nm+'_knob_1',(dx+.40,fy+out*.205,sill+1.10),.042,.065,'Brass',b,24,axis='Y')
    box(nm+'_letterbox_1',(dx,fy+out*.16,sill+1.16),(.29,.04,.055),'Brass',b,.008)
    box(nm+'_numberplate_1',(dx+1.02,fy+out*.145,2.05),(.26,.06,.33),'Store green',b,.012)
    text(nm+'_address_text',str(11+buildings.index((label,cx,side,h,col,floors))*2),(dx+1.02,fy+out*.183,2.05),.17,'Ivory canvas',b,side)
    if label in ['N3','S2']:
        sx=cx-1.5
        box(nm+'_shopwindow_1',(sx,fy+out*.075,1.6),(3.5,.10,2.0),'Blue glass',b,.009)
        frame(nm+'_shopframe_1',sx,fy+out*.14,1.6,3.72,2.20,.20,.11,'Store green',b)
        for j in [-.58,.58]: box(nm+'_shopmullion_'+str(j),(sx+j,fy+out*.205,1.6),(.045,.04,1.95),'Brass',b)
        box(nm+'_shopkick_1',(sx,fy+out*.13,.42),(3.72,.20,.34),'Store green',b,.015)
        # The second display bay gives each shop a full commercial frontage.
        arch(nm+'_display_1',cx-4.58,fy+out*.085,.62,1.45,2.44,.08,'Blue glass',b)
        box(nm+'_signboard_1',(cx-.5,fy+out*.14,3.68),(9.8,.22,.50),'Store green' if label=='N3' else 'Burgundy canvas',b,.025)
        frame(nm+'_signbeading_1',cx-.5,fy+out*.265,3.68,9.52,.40,.035,.025,'Brass',b)
        text(nm+'_sign_text','BOULANGERIE' if label=='N3' else 'LIBRAIRIE',(cx-.5,fy+out*.294,3.68),.34,'Ivory canvas',b,side)
        text(nm+'_subline_text','PAIN  •  PÂTISSERIE' if label=='N3' else 'LIVRES  •  ÉDITIONS',(sx,fy+out*.22,.43),.12,'Ivory canvas',b,side)
        if label=='S2':
            # Carefully aligned book spines and shelves seen in the lower display.
            for row in range(2):
                box(nm+'_bookshelf_'+str(row),(sx,fy+out*.225,1.0+row*.63),(3.3,.035,.045),'Oiled oak',b)
                for j in range(22):
                    hh=random.uniform(.26,.43)
                    box(nm+'_book_'+str(row*22+j),(sx-1.55+j*.146,fy+out*.217,1.03+row*.63+hh/2),(.10,.055,hh),['Ochre','Burgundy canvas','Sage','Limestone'][j%4],b,.005)
        else:
            for row in range(2):
                box(nm+'_breadtray_'+str(row),(sx,fy+out*.224,.89+row*.52),(3.25,.04,.055),'Oiled oak',b)
                for j in range(9):
                    loaf=box(nm+'_loaf_'+str(row*9+j),(sx-1.4+j*.35,fy+out*.225,1.0+row*.52),(.27,.055,.14),'Ochre',b,.06)
    else:
        for j,off in enumerate([-4.4,-1.45,1.45]):
            arch(nm+'_groundrecess_'+str(j+1),cx+off,fy+out*.07,.60,1.85,2.7,.12,'Limestone',b)
            arch(nm+'_groundglass_'+str(j+1),cx+off,fy+out*.145,.73,1.58,2.42,.06,'Blue glass',b)
            box(nm+'_groundtransom_'+str(j+1),(cx+off,fy+out*.192,2.31),(1.58,.035,.055),'Walnut',b)
            box(nm+'_groundmullion_'+str(j+1),(cx+off,fy+out*.192,1.74),(.045,.035,2.0),'Walnut',b)
            box(nm+'_groundglint_'+str(j+1),(cx+off-.45,fy+out*.19,1.65),(.11,.014,1.6),'Glass glints',b)
    if label in ['N2','S3']:
        bar=0
        for j,x in enumerate([cx-1.5,cx+1.5]):
            yy=side*6.7
            box(nm+'_balcony_'+str(j+1),(x,yy,7.65),(1.6,.6,.1),'Limestone',b,.015)
            for k in range(8):
                bar+=1
                cylinder(nm+'_baluster_'+str(bar),(x-.7+k*.2,side*6.45,8.15),.018,.9,'Painted iron',b,12)
                # Small cast brass collars make the fine railings legible.
                cylinder(nm+'_balconycollar_'+str(bar),(x-.7+k*.2,side*6.45,8.03),.029,.065,'Brass',b,12)
            box(nm+'_rail_'+str(j+1),(x,side*6.45,8.62),(1.6,.055,.05),'Painted iron',b,.015)
            for k in [-1,1]:
                box(nm+'_return_'+str(j)+'_'+str(k),(x+k*.76,side*6.70,8.62),(.045,.55,.05),'Painted iron',b,.012)
                cylinder(nm+'_sidepost_'+str(j)+'_'+str(k),(x+k*.76,side*6.94,8.15),.018,.9,'Painted iron',b,12)

# Traditional swan-neck lamps: shared foot, pole, arm and a glazed lantern.
lamp=cylinder('lamp_01',(0,0,.14),.13,.28,'Painted iron',vertices=32,radius2=.095,bevel=.012)
cylinder('lamp_01_pole_1',(0,0,1.91),.067,3.46,'Painted iron',lamp,32,radius2=.044)
for i,z in enumerate([.33,.42,3.26]): cylinder('lamp_01_collar_'+str(i),(0,0,z),.083,.055,'Brass' if i==2 else 'Painted iron',lamp,32,bevel=.007)
pts=[]
for i in range(17):
    t=i/16
    pts.append((0,-.37*t,3.38+.60*sin(t*pi/2)))
tube('lamp_01_arm_1',pts,.034,'Painted iron',lamp,16)
# The single head mesh contains metal rails, faceted luminous glass and its pyramidal cap.
vs=[]; fs=[]; ids=[]
for z,w in [(3.38,.13),(3.77,.205),(3.81,.225)]:
    for x,y in [(-w,-w),(w,-w),(w,w),(-w,w)]: vs.append((x,y-.37,z))
for k in range(4): fs.append((k,(k+1)%4,(k+1)%4+4,k+4)); ids.append(1)
for k in range(4): fs.append((4+k,4+(k+1)%4,8+(k+1)%4,8+k)); ids.append(0)
vs.append((0,-.37,3.98))
for k in range(4): fs.append((8+k,8+(k+1)%4,12)); ids.append(0)
head=mesh('lamp_01_head_1',vs,fs,['Painted iron','Warm light'],lamp,ids)
for k,(x,y) in enumerate([(-1,-1),(1,-1),(1,1),(-1,1)]):
    tube('lamp_01_lanternbar_'+str(k),[(x*.13,y*.13-.37,3.38),(x*.205,y*.205-.37,3.77)],.015,'Painted iron',lamp,8)
box('lamp_01_lanternbase_1',(0,-.37,3.37),(.29,.29,.035),'Painted iron',lamp,.012)
place(lamp,-20,4.5,.15)
for i,(x,y) in enumerate([(-20,-4.5),(0,4.5),(0,-4.5),(20,4.5),(20,-4.5)],2): linked_copy(lamp,'lamp_%02d'%i,x,y,.15,pi if y<0 else 0)

# Park benches, each with the exact five oak slats and linked cast-iron pieces.
bench=box('bench_01',(0,0,.33),(1.55,.075,.075),'Painted iron',bevel=.015)
for i,y in enumerate([-.22,0,.22],1): box('bench_01_slat_'+str(i),(0,y,.45),(1.8,.16,.06),'Oiled oak',bench,.018)
for i,z in enumerate([.66,.82],4): box('bench_01_slat_'+str(i),(0,.265,z),(1.8,.07,.16),'Oiled oak',bench,.018)
for i,x in enumerate([-.68,.68],1):
    specs=[((x,0,.05),(.12,.51,.10)),((x,-.12,.255),(.085,.075,.39)),((x,.22,.45),(.085,.075,.82)),((x,0,.40),(.10,.49,.075))]
    boxes('bench_01_leg_'+str(i),specs,'Painted iron',bench,.022)
for i,x in enumerate([-.82,.82],1): tube('bench_01_armrest_'+str(i),[(x,-.23,.46),(x,-.23,.65),(x,-.16,.69),(x,.20,.69),(x,.25,.65)],.026,'Painted iron',bench,12)
# Small brass screw heads sit within the slats.
for j,x in enumerate([-.68,.68]):
    for i,y in enumerate([-.22,0,.22]): cylinder('bench_01_screw_'+str(j*3+i),(x,y,.482),.012,.006,'Brass',bench,12)
place(bench,-18,6.3,.15)
linked_copy(bench,'bench_02',8,-6.3,.15,pi)
linked_copy(bench,'bench_03',22,6.3,.15)

# Circular steel litter bins with vertical ribs and sheltered lids.
bin0=cylinder('bin_01',(0,0,.445),.235,.89,'Painted iron',vertices=48,bevel=.012)
cylinder('bin_01_lid_1',(0,0,.95),.25,.10,'Painted iron',bin0,48,radius2=.225,bevel=.015)
for i,z in enumerate([.075,.72,.88]): ring('bin_01_band_'+str(i),(0,0,z),.247,.228,.035,'Steel',bin0,axis='Z',n=48)
for i in range(20):
    a=2*pi*i/20; x=.238*cos(a); y=.238*sin(a)
    cylinder('bin_01_rib_'+str(i),(x,y,.39),.008,.60,'Painted iron',bin0,8)
box('bin_01_opening_1',(0,-.236,.79),(.24,.025,.11),'Recess',bin0,.035)
box('bin_01_badge_1',(0,-.247,.51),(.12,.015,.13),'Brass',bin0,.02)
place(bin0,-16,6.4,.15)
for i,(x,y) in enumerate([(10.2,-6.4),(-4,-4.6),(24,6.4)],2): linked_copy(bin0,'bin_%02d'%i,x,y,.15)

# Eight real round, turned cast-iron bollards.
vs=[]; fs=[]; ids=[]; profile=[(0,.073),(.035,.075),(.08,.059),(.65,.048),(.72,.052),(.755,.061),(.78,.075),(.82,.073),(.86,.06),(.885,.035),(.9,0)]
for z,r in profile:
    for i in range(32): vs.append((r*cos(2*pi*i/32),r*sin(2*pi*i/32),z))
for j in range(len(profile)-1):
    for i in range(32): fs.append((j*32+i,j*32+(i+1)%32,(j+1)*32+(i+1)%32,(j+1)*32+i)); ids.append(1 if j==4 else 0)
fs.append(tuple(reversed(range(32)))); ids.append(0)
bol=mesh('bollard_01',vs,fs,['Painted iron','Ivory canvas'],indices=ids)
for p in bol.data.polygons: p.use_smooth=True
place(bol,9,4.25,.15)
for i,(x,y) in enumerate([(9,-4.25),(10,4.25),(10,-4.25),(14,4.25),(14,-4.25),(15,4.25),(15,-4.25)],2): linked_copy(bol,'bollard_%02d'%i,x,y,.15)

# Airy, seven-clump trees. Each linked clump includes an irregular leaf surface and leaf tips.
tree=ring('tree_01',(0,0,.01),.61,.20,.02,'Painted iron',axis='Z',n=48)
for i in range(16):
    a=2*pi*i/16
    tube('tree_01_gratebar_'+str(i),[(.20*cos(a),.20*sin(a),.012),(.59*cos(a),.59*sin(a),.012)],.012,'Painted iron',tree,6)
cylinder('tree_01_soil_1',(0,0,.008),.56,.012,'Recess',tree,48)
cylinder('tree_01_trunk_1',(0,0,1.53),.145,3.06,'Bark',tree,32,radius2=.075)
branches=[((0,0,1.8),(-.91,-.20,3.45)),((0,0,2.03),(.92,.10,3.58)),((0,0,2.30),(-.10,-.90,3.65)),((0,0,2.48),(.18,.88,3.84))]
for i,(a,b) in enumerate(branches,1):
    mid=tuple((a[k]+b[k])*.5 for k in range(3))
    tube('tree_01_branch_'+str(i),[a,mid,b],.06,'Bark',tree,12,[.075,.052,.025])
clumps=[((-.78,-.15,3.55),(.72,.78,.85)),((.78,0,3.60),(.72,.80,.82)),((-.10,-.82,3.60),(.85,.68,.85)),((.10,.82,3.65),(.85,.68,.85)),((-.45,.35,4.25),(.82,.85,.75)),((.48,-.35,4.25),(.80,.85,.75)),((0,0,3.88),(.66,.65,.76))]
for ci,(loc,scale) in enumerate(clumps,1):
    bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=3,radius=1)
    ico=bpy.context.object
    base=[v.co.copy() for v in ico.data.vertices]; faces=[tuple(p.vertices) for p in ico.data.polygons]
    bpy.data.objects.remove(ico,do_unlink=True)
    rng=random.Random(920+ci)
    vv=[]
    for p in base:
        p*=rng.uniform(.91,1.09); vv.append(tuple(p))
    faceids=[1 for _ in faces]
    # Tiny pointed leaves soften the silhouette. They belong to the same clump mesh.
    for k in range(75):
        a=rng.uniform(0,2*pi); zz=rng.uniform(-1,1); rr=math.sqrt(max(0,1-zz*zz)); n=Vector((rr*cos(a),rr*sin(a),zz))
        center=n*rng.uniform(.94,1.06)
        tangent=n.cross(Vector((0,0,1)))
        if tangent.length<.01: tangent=Vector((1,0,0))
        tangent.normalize(); bit=n.cross(tangent).normalized()
        off=len(vv); length=rng.uniform(.08,.17); wid=length*.45
        vv.extend([tuple(center-tangent*length),tuple(center+bit*wid),tuple(center+tangent*length),tuple(center-bit*wid)])
        faces.extend([(off,off+1,off+2),(off,off+2,off+3)]); faceids.extend([rng.choice([0,1,2])]*2)
    lows=[min(p[k] for p in vv) for k in range(3)]; highs=[max(p[k] for p in vv) for k in range(3)]
    vv=[tuple(loc[k]+scale[k]*(2*(p[k]-lows[k])/(highs[k]-lows[k])-1) for k in range(3)) for p in vv]
    o=mesh('tree_01_clump_'+str(ci),vv,faces,['Leaves dark','Leaves green','Leaves sunlit'],tree,faceids)
    for p in o.data.polygons: p.use_smooth=True
place(tree,-14,5.5,.15)
for i,(x,y) in enumerate([(-6,-5.5),(6.5,5.5),(18,-5.5),(27,5.5)],2): linked_copy(tree,'tree_%02d'%i,x,y,.15,(i%4)*pi/2)

# Two carefully modelled compact European cars, with exact wheel positions.
def car(name,cx,cy,paint,reverse=False):
    # Eight-point chamfered section sweeps form a small rounded hatchback body.
    sections=[(-2.1,.67,.38,.61),(-1.88,.82,.29,.77),(-1.25,.86,.27,.85),(1.18,.86,.27,.81),(1.91,.78,.32,.69),(2.1,.66,.39,.61)]
    vv=[]; ff=[]
    for x,w,bot,top in sections:
        vv += [(x,-w+.10,bot),(x,w-.10,bot),(x,w,bot+.10),(x,w,top-.10),(x,w-.11,top),(x,-w+.11,top),(x,-w,top-.10),(x,-w,bot+.10)]
    for j in range(len(sections)-1):
        for k in range(8): ff.append((j*8+k,j*8+(k+1)%8,(j+1)*8+(k+1)%8,(j+1)*8+k))
    ff.extend([tuple(reversed(range(8))),tuple(range(40,48))])
    root=mesh(name,vv,ff,paint)
    bev=root.modifiers.new('Coachwork fillets','BEVEL'); bev.width=.045; bev.segments=2
    cabin=[(-1.27,-.75,.79),(-1.27,.75,.79),(1.24,.75,.79),(1.24,-.75,.79),(-.80,-.59,1.46),(-.80,.59,1.46),(.60,.59,1.46),(.60,-.59,1.46)]
    mesh(name+'_cabin_1',cabin,[(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7),(4,5,6,7)],paint,root)
    box(name+'_roof_1',(-.1,0,1.475),(1.45,1.18,.05),paint,root,.045)
    # Windshield, rear screen and divided side glass follow the cabin slope.
    mesh(name+'_windshield_1',[(.65,-.56,1.43),(.65,.56,1.43),(1.20,.70,.85),(1.20,-.70,.85)],[(0,1,2,3)],'Blue glass',root)
    mesh(name+'_rearwindow_1',[(-.85,-.56,1.42),(-1.23,-.70,.86),(-1.23,.70,.86),(-.85,.56,1.42)],[(0,1,2,3)],'Blue glass',root)
    for s in [-1,1]:
        mesh(name+'_sideglass_'+str(s),[(-1.17,s*.754,.86),(-.76,s*.604,1.40),(-.13,s*.604,1.40),(-.13,s*.754,.86),(-.06,s*.754,.86),(-.06,s*.604,1.40),(.56,s*.604,1.40),(1.13,s*.754,.86)],[(0,1,2,3),(4,5,6,7)],'Blue glass',root)
        tube(name+'_windowtrim_'+str(s),[(-1.20,s*.76,.84),(-.80,s*.61,1.44),(.59,s*.61,1.44),(1.19,s*.76,.84),(-1.20,s*.76,.84)],.018,'Rubber',root,8)
        box(name+'_doorhandle_'+str(s),(.28,s*.866,.78),(.22,.024,.035),'Steel',root,.012)
        box(name+'_reardoorhandle_'+str(s),(-.88,s*.866,.78),(.17,.024,.035),'Steel',root,.009)
        tube(name+'_sidesill_'+str(s),[(-1.76,s*.85,.35),(1.70,s*.85,.35)],.025,'Painted iron',root,8)
        # A fine door shut line.
        tube(name+'_doorseam_'+str(s),[(-.12,s*.868,.80),(-.13,s*.87,.42),(.91,s*.84,.42),(1.0,s*.83,.72)],.006,'Recess',root,6)
        box(name+'_mirror_'+str(s),(.90,s*.89,1.02),(.20,.15,.11),paint,root,.04)
        box(name+'_mirrorface_'+str(s),(.83,s*.89,1.02),(.012,.13,.075),'Steel',root,.018)
    wi=0
    for x in [-1.35,1.35]:
        for y in [-.8,.8]:
            wi+=1
            cylinder(name+'_wheel_'+str(wi),(x,y,.33),.33,.24,'Rubber',root,40,axis='Y',bevel=.025)
            outside=y+math.copysign(.125,y)
            cylinder(name+'_alloy_'+str(wi),(x,outside,.33),.21,.016,'Steel',root,32,axis='Y',bevel=.012)
            cylinder(name+'_hub_'+str(wi),(x,outside+math.copysign(.012,y),.33),.068,.022,'Painted iron',root,24,axis='Y',bevel=.008)
            for k in range(5):
                a=2*pi*k/5
                tube(name+'_rimspoke_'+str(wi)+'_'+str(k),[(x+.07*cos(a),outside+math.copysign(.014,y),.33+.07*sin(a)),(x+.18*cos(a+.12),outside+math.copysign(.014,y),.33+.18*sin(a+.12))],.022,'Limestone',root,6)
            # Upper half-arch lip; its gaps expose the tyres.
            pts=[(x+.366*cos(pi*t/16),y+math.copysign(.03,y),.33+.366*sin(pi*t/16)) for t in range(17)]
            tube(name+'_archtrim_'+str(wi),pts,.024,paint,root,8)
    for i,s in enumerate([-1,1],1):
        box(name+'_headlight_'+str(i),(2.065,s*.48,.62),(.045,.31,.16),'Warm light',root,.045)
        box(name+'_taillight_'+str(i),(-2.045,s*.48,.62),(.04,.25,.13),'Tail light',root,.035)
    box(name+'_grille_1',(2.104,0,.43),(.023,.87,.16),'Recess',root,.04)
    for j in range(3): box(name+'_grillebar_'+str(j),(2.119,0,.39+j*.04),(.01,.76,.012),'Steel',root)
    box(name+'_frontplate_1',(2.122,0,.60),(.018,.39,.085),'Limestone',root,.008)
    box(name+'_rearplate_1',(-2.104,0,.48),(.018,.39,.085),'Limestone',root,.008)
    box(name+'_frontbumper_1',(2.065,0,.31),(.06,1.30,.07),'Painted iron',root,.025)
    box(name+'_rearbumper_1',(-2.065,0,.31),(.06,1.30,.07),'Painted iron',root,.025)
    # The roof fixes the height at 1.5; tyre bottoms are exactly on the road.
    root.location=(cx,cy,0)
    if reverse: root.rotation_euler.z=pi
    return root
car('car_01',-10,-3,'Petrol enamel')
car('car_02',18,3,'Garnet enamel',True)

# A genuine, spoked city bicycle, not solid disks.
bike=empty('bicycle_01',(6.5,6.5,.15))
for i,x in enumerate([-.55,.55],1):
    ring('bicycle_01_wheel_'+str(i),(x,0,.33),.33,.294,.035,'Rubber',bike,n=48)
    ring('bicycle_01_rim_'+str(i),(x,0,.33),.295,.282,.038,'Steel',bike,n=48)
    cylinder('bicycle_01_hub_'+str(i),(x,0,.33),.038,.12,'Steel',bike,24,axis='Y')
    for k in range(12):
        a=(15+k*30)*pi/180
        p=(x+.015*cos(a),0,.33+.015*sin(a)); q=(x+.325*cos(a),0,.33+.325*sin(a))
        tube('bicycle_01_spoke_'+str((i-1)*12+k+1),[p,q],.0045,'Steel',bike,6)
A=(-.55,0,.33); B=(-.13,0,.30); C=(-.30,0,.75); D=(.34,0,.76); E=(.55,0,.33)
for i,pts in enumerate([[A,B,C,A],[B,D,C],[D,E],[(.28,.035,.75),(.51,.035,.33)], [C,(-.34,0,.90)]]): tube('bicycle_01_frame_'+str(i),pts,.022,'Burgundy canvas',bike,12)
box('bicycle_01_saddle_1',(-.34,0,.92),(.29,.17,.055),'Walnut',bike,.035)
tube('bicycle_01_stem_1',[D,(.34,0,1.015)],.016,'Steel',bike,12)
tube('bicycle_01_handlebar_1',[(.36,-.20,.96),(.34,-.17,1.035),(.34,.17,1.035),(.36,.20,.96)],.015,'Painted iron',bike,12)
cylinder('bicycle_01_crank_1',B,.072,.10,'Steel',bike,32,axis='Y')
for s in [-1,1]:
    tube('bicycle_01_pedalrod_'+str(s),[(-.13,s*.065,.30),(-.13+s*.11,s*.07,.24)],.013,'Steel',bike,8)
    box('bicycle_01_pedal_'+str(s),(-.13+s*.11,s*.12,.24),(.08,.12,.025),'Painted iron',bike,.007)
tube('bicycle_01_chain_1',[(-.55,-.075,.34),(-.13,-.075,.37),(-.13,-.075,.23),(-.55,-.075,.30),(-.55,-.075,.34)],.008,'Painted iron',bike,6)
tube('bicycle_01_rack_1',[(-.79,-.08,.74),(-.39,-.08,.74),(-.39,.08,.74),(-.79,.08,.74),(-.79,-.08,.74)],.013,'Painted iron',bike,8)
for s in [-1,1]: tube('bicycle_01_rackstay_'+str(s),[(-.55,s*.06,.33),(-.70,s*.08,.74)],.009,'Steel',bike,8)

# A scalloped, nine-panel bakery awning, slope and valance made in the same stripes.
awn=empty('awning_01')
for i in range(9):
    x0=-2.5+i*5/9; x1=x0+5/9
    vs=[(x0,7,3.4),(x1,7,3.4),(x1,5.8,3.10),(x0,5.8,3.10)]
    fs=[(0,1,2,3)]
    # Scallop subdivision reaches the requested low point at z=2.9.
    for k in range(9):
        t=k/8; x=x0+(x1-x0)*t
        vs.extend([(x,5.8,3.10),(x,5.8,2.97-.07*sin(pi*t))])
        if k:
            off=4+2*k; fs.append((off-2,off,off+1,off-1))
    o=mesh('awning_01_stripe_'+str(i+1),vs,fs,'Burgundy canvas' if i%2==0 else 'Ivory canvas',awn)
    sol=o.modifiers.new('Canvas thickness','SOLIDIFY'); sol.thickness=.008; sol.offset=-1
for i,x in enumerate([-2.46,2.46]):
    tube('awning_01_support_'+str(i),[(x,6.96,2.95),(x,5.85,3.08),(x,6.96,3.38)],.015,'Painted iron',awn,10)

# Raised sage-green entrance: three solid, correctly dimensioned steps.
stairs=empty('stairs_01')
for i,(y,top) in enumerate([(-6.25,.3),(-6.55,.45),(-6.85,.6)],1):
    box('stairs_01_step_'+str(i),(16,y,(top+.15)/2),(1.6,.3,top-.15),'Limestone',stairs,.008)
for i,x in enumerate([15.25,16.75],1):
    # Compound tubes are joined below so each handrail is a single mesh object.
    railparts=[]
    railparts.append(tube('temporaryrail',[(x,-6.16,.15),(x,-6.16,1.10),(x,-6.90,1.47),(x,-6.96,1.47)],.024,'Painted iron',stairs,12))
    railparts.append(tube('temporaryrail',[(x,-6.87,.60),(x,-6.87,1.45)],.022,'Painted iron',stairs,12))
    bpy.ops.object.select_all(action='DESELECT')
    for o in railparts: o.select_set(True)
    bpy.context.view_layer.objects.active=railparts[0]
    bpy.ops.object.join(); railparts[0].name='stairs_01_handrail_'+str(i)

# Café furniture: pale circular tops on iron pedestal feet and four linked oak chairs.
def table(name,x,y):
    r=empty(name)
    cylinder(name+'_top_1',(0,0,.7225),.35,.055,'Limestone',r,48,bevel=.015)
    parts=[((0,0,.34),(.055,.055,.64)),((0,0,.027),(.59,.055,.054)),((0,0,.027),(.055,.59,.054))]
    boxes(name+'_leg_1',parts,'Painted iron',r,.018)
    ring(name+'_rim_1',(0,0,.724),.35,.338,.035,'Brass',r,axis='Z',n=48)
    r.location=(x,y,.15)
    return r
table('table_01',-3,5.6); table('table_02',2,5.6)
chair=box('chair_01',(0,0,.40),(.425,.425,.045),'Painted iron',bevel=.015)
box('chair_01_seat_1',(0,0,.444),(.45,.45,.055),'Oiled oak',chair,.022)
backspec=[((-.205,0,.7),(.04,.45,.40)),((-.20,0,.89),(.05,.45,.02))]
# A light framed back with three horizontal oak bands, one multi-material mesh.
backspec=[((-.205,-.2075,.68),(.04,.035,.40),0),((-.205,.2075,.68),(.04,.035,.40),0)]
for z in [.63,.75,.87]: backspec.append(((-.20,0,z),(.05,.45,.06),1))
boxes('chair_01_back_1',backspec,['Painted iron','Oiled oak'],chair,.012)
for i,(x,y) in enumerate([(-.18,-.18),(-.18,.18),(.18,-.18),(.18,.18)],1):
    tube('chair_01_leg_'+str(i),[(x*1.12,y*1.12,0),(x,y,.405)],.014,'Painted iron',chair,12)
place(chair,-3.65,5.6,.15)
linked_copy(chair,'chair_02',-2.35,5.6,.15,pi)
linked_copy(chair,'chair_03',1.35,5.6,.15)
linked_copy(chair,'chair_04',2.65,5.6,.15,pi)


# Rear elevations and the four exposed gables receive the same architectural care.
# These economical planar assemblies are ideal for the distant game views.
def facade_panel(name, x, y, z, width, height, normal, parent):
    # normal is the outward horizontal vector of the wall.
    nx,ny=normal; ux,uy=ny,-nx
    def pt(u,v,dd): return (x+ux*u+nx*dd,y+uy*u+ny*dd,z+v)
    outer=[(-width/2-.07,-height/2-.07),(width/2+.07,-height/2-.07),(width/2+.07,height/2+.07),(-width/2-.07,height/2+.07)]
    inner=[(-width/2,-height/2),(width/2,-height/2),(width/2,height/2),(-width/2,height/2)]
    mesh(name+'_trim_1',[pt(u,v,.055) for u,v in outer+inner],[(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7)],'Limestone',parent)
    mesh(name+'_glass_1',[pt(u,v,.045) for u,v in inner],[(0,1,2,3)],'Blue glass',parent)
    if nx:
        boxes(name+'_sash_1',[((x+nx*.063,y,z),(.028,width,.033)),((x+nx*.063,y,z),(.028,.033,height))],'Ivory canvas',parent)
        box(name+'_sill_1',(x+nx*.07,y,z-height/2-.10),(.22,width+.3,.09),'Limestone',parent)
    else:
        boxes(name+'_sash_1',[((x,y+ny*.063,z),(width,.028,.033)),((x,y+ny*.063,z),(.033,.028,height))],'Ivory canvas',parent)
        box(name+'_sill_1',(x,y+ny*.07,z-height/2-.10),(width+.3,.22,.09),'Limestone',parent)
for label,cx,side,h,col,floors in buildings:
    nm='building_'+label; b=bpy.data.objects[nm]
    for fl in range(floors):
        for j,dx in enumerate([-4.5,-1.5,1.5,4.5]):
            facade_panel(nm+'_rearbay_'+str(fl*4+j+1),cx+dx,side*13,5.6+fl*3,1.08,1.55,(0,side),b)
    box(nm+'_rearplinth_1',(cx,side*13.04,.42),(12,.09,.38),'Stone paving grey',b)
    box(nm+'_rearband_1',(cx,side*13.05,4.04),(12,.12,.17),'Limestone',b)
    box(nm+'_rearcornice_1',(cx,side*13.06,h-.13),(12.08,.18,.24),'Limestone',b)
    for j in [-4.5,-1.5,1.5,4.5]: facade_panel(nm+'_rearground_'+str(j),cx+j,side*13,2.1,1.10,2.10,(0,side),b)
    if label[-1] in '15':
        nx=-1 if label[-1]=='1' else 1
        xx=cx+nx*6
        for fl in range(floors):
            for j,yy in enumerate([8.6,11.4]): facade_panel(nm+'_gablebay_'+str(fl*2+j),xx,side*yy,5.6+fl*3,1.12,1.55,(nx,0),b)
        for j,yy in enumerate([8.6,11.4]): facade_panel(nm+'_gableground_'+str(j),xx,side*yy,2.05,1.12,2.05,(nx,0),b)
        box(nm+'_gableband_1',(xx+nx*.05,side*10,4.04),(.12,6,.17),'Limestone',b)
        box(nm+'_gablecornice_1',(xx+nx*.06,side*10,h-.13),(.18,6,.24),'Limestone',b)


# Brick relief uses metre-sized courses, with the exact body colour kept in Base Color.
_brick=M['Brick']; _nt=_brick.node_tree; _p=_nt.nodes.get('Principled BSDF')
_tc=_nt.nodes.new('ShaderNodeTexCoord'); _sep=_nt.nodes.new('ShaderNodeSeparateXYZ'); _nt.links.new(_tc.outputs['Object'],_sep.inputs[0])
_add=_nt.nodes.new('ShaderNodeMath'); _add.operation='ADD'; _nt.links.new(_sep.outputs['X'],_add.inputs[0]); _nt.links.new(_sep.outputs['Y'],_add.inputs[1])
_vec=_nt.nodes.new('ShaderNodeCombineXYZ'); _nt.links.new(_add.outputs[0],_vec.inputs['X']); _nt.links.new(_sep.outputs['Z'],_vec.inputs['Y'])
_br=_nt.nodes.new('ShaderNodeTexBrick'); _br.inputs['Scale'].default_value=1; _br.inputs['Brick Width'].default_value=.48; _br.inputs['Row Height'].default_value=.20; _br.inputs['Mortar Size'].default_value=.012; _br.inputs['Mortar Smooth'].default_value=.006
_nt.links.new(_vec.outputs[0],_br.inputs['Vector'])
_bump=_nt.nodes.new('ShaderNodeBump'); _bump.invert=True; _bump.inputs['Strength'].default_value=.3; _bump.inputs['Distance'].default_value=.013
_nt.links.new(_br.outputs['Fac'],_bump.inputs['Height']); _nt.links.new(_bump.outputs[0],_p.inputs['Normal'])
# Restrained mineral variation in the road surface.
_nt=M['Asphalt'].node_tree; _p=_nt.nodes.get('Principled BSDF'); _no=next(n for n in _nt.nodes if n.type=='TEX_NOISE')
_ramp=_nt.nodes.new('ShaderNodeValToRGB'); _ramp.color_ramp.elements[0].position=.16; _ramp.color_ramp.elements[0].color=(.043,.051,.056,1); _ramp.color_ramp.elements[1].position=.85; _ramp.color_ramp.elements[1].color=(.078,.087,.090,1)
_nt.links.new(_no.outputs['Fac'],_ramp.inputs[0]); _nt.links.new(_ramp.outputs[0],_p.inputs['Base Color'])

# A few maintained window boxes bring the residential bays to life.
for label,cx,side,h,col,floors in buildings:
    if label not in ['N1','N5','S1','S5']: continue
    b=bpy.data.objects['building_'+label]; fy=side*7; out=-side
    for bi,dx in enumerate([-1.5,1.5],1):
        x=cx+dx; y=fy+out*.30
        box('building_'+label+'_planter_'+str(bi),(x,y,4.59),(1.24,.26,.18),'Store green',b,.014)
        box('building_'+label+'_planterrim_'+str(bi),(x,y,4.69),(1.30,.29,.035),'Painted iron',b,.012)
        vv=[]; ff=[]; inds=[]; rng=random.Random(int(cx+40)+bi)
        for k in range(24):
            px=x+rng.uniform(-.57,.57); py=y+rng.uniform(-.10,.10); pz=rng.uniform(4.72,4.87)
            # Four radial leaves and a warm flower head per sprig.
            for a in range(4):
                an=a*pi/2+rng.random(); off=len(vv)
                vv.extend([(px,py,4.70),(px+.08*cos(an-.4),py+.08*sin(an-.4),pz-.025),(px+.16*cos(an),py+.16*sin(an),pz),(px+.08*cos(an+.4),py+.08*sin(an+.4),pz+.025)])
                ff.extend([(off,off+1,off+2),(off,off+2,off+3)]); inds.extend([0,0])
            if k%2==0:
                off=len(vv); vv.append((px,py,pz+.045))
                for a in range(6): vv.append((px+.045*cos(a*pi/3),py+.045*sin(a*pi/3),pz+.02))
                for a in range(6): ff.append((off,off+1+a,off+1+(a+1)%6)); inds.append(1 if k%4 else 2)
        mesh('building_'+label+'_flowers_'+str(bi),vv,ff,['Leaves dark','Burgundy canvas','Ivory canvas'],b,inds)

# Enamel street plaques with an inset ivory rule.
for j,(label,x,side) in enumerate([('N1',-28.6,1),('S5',28.5,-1)],1):
    p=empty('street_plaque_%02d'%j); fy=side*7; out=-side
    box('street_plaque_%02d_panel_1'%j,(x,fy+out*.16,3.35),(1.57,.08,.51),'Slate blue',p,.025)
    frame('street_plaque_%02d_border_1'%j,x,fy+out*.208,3.35,1.46,.41,.018,.016,'Ivory canvas',p)
    text('street_plaque_%02d_text_1'%j,'RUE DES ARTISANS',(x,fy+out*.225,3.35),.115,'Ivory canvas',p,side)

# A pavement menu outside the bakery, well clear of the street sight lines.
menu=empty('cafe_menu_01')
for i,x in enumerate([-5.19,-4.65]):
    tube('cafe_menu_01_support_'+str(i),[(x,6.16,.15),(x,5.97,1.16),(x,5.71,.15)],.025,'Oiled oak',menu,8)
box('cafe_menu_01_board_1',(-4.92,5.96,.735),(.55,.05,.80),'Recess',menu,.018)
frame('cafe_menu_01_frame_1',-4.92,5.92,.735,.62,.87,.045,.04,'Oiled oak',menu)
text('cafe_menu_01_title_1','CAFÉ',(-4.92,5.888,.98),.13,'Ivory canvas',menu)
text('cafe_menu_01_copy_1','CROISSANT',(-4.92,5.888,.78),.070,'Ivory canvas',menu)
text('cafe_menu_01_price_1','2,50 €',(-4.92,5.888,.57),.10,'Ivory canvas',menu)
# Cups are independent tabletop props, preserving the measured furniture envelopes.
for i,(x,y) in enumerate([(-3.06,5.58),(2.06,5.61)],1):
    cylinder('cafe_saucer_%02d'%i,(x,y,.910),.082,.018,'Ivory canvas',vertices=24,bevel=.004)
    ring('cafe_cup_%02d'%i,(x,y,.956),.048,.035,.080,'Ivory canvas',axis='Z',n=24)
    cylinder('cafe_coffee_%02d'%i,(x,y,.990),.034,.004,'Walnut',vertices=24)
    ring('cafe_handle_%02d'%i,(x+.056,y,.96),.028,.018,.012,'Ivory canvas',n=24)

# Useful game metadata; no camera, light or world is part of the deliverable.
scene['description']='Rue des Artisans — measured, modular European city street'
scene['north_axis']='+Y'
scene['units']='metres'
for o in bpy.data.objects:
    if o.type=='MESH':
        o.data.update()
# Keep a reproducible asset alongside the native scene when the script is run.
try:
    bpy.ops.export_scene.gltf(filepath=os.path.abspath('street_scene.glb'), export_format='GLB', export_apply=True, export_cameras=False, export_lights=False, export_extras=True)
except Exception as exc:
    print('GLB export:',exc)
print('Street complete:',len(bpy.data.objects),'objects,',len(bpy.data.materials),'materials')

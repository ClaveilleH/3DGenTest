"""European city-centre street. Run: blender -b --factory-startup -P scene.py"""
import bpy, bmesh, math, random
import numpy as np
from mathutils import Vector, Matrix

random.seed(7)
RNG = np.random.default_rng(7)
for coll in (bpy.data.objects, bpy.data.meshes, bpy.data.materials, bpy.data.cameras,
             bpy.data.lights, bpy.data.curves, bpy.data.images):
    for it in list(coll):
        coll.remove(it)
scene = bpy.context.scene
ROOT = scene.collection
scene.unit_settings.system = 'METRIC'
pi, sin, cos = math.pi, math.sin, math.cos

# ------------------------------------------------------------------ textures
def noise(n, beta, lo=1):
    """Tileable noise, spectrum 1/f^beta, normalised to unit deviation."""
    f = np.fft.fft2(RNG.standard_normal((n, n)))
    k = np.hypot(np.fft.fftfreq(n)[:, None], np.fft.fftfreq(n)[None, :]) * n
    k[0, 0] = 1
    f = f * np.where(k < lo, 0, k ** -beta)
    r = np.real(np.fft.ifft2(f))
    return (r - r.mean()) / r.std()

def image(name, rgb, srgb=True):
    n = rgb.shape[0]
    im = bpy.data.images.new(name, n, n, alpha=False)
    q = 80 if srgb else 85
    im.colorspace_settings.name = 'sRGB' if srgb else 'Non-Color'
    a = np.ones((n, n, 4), np.float32)
    a[..., :3] = np.clip(rgb, 0, 1)
    if srgb:
        c = a[..., :3]
        a[..., :3] = np.where(c < .0031308, c * 12.92, 1.055 * c ** (1 / 2.4) - .055)
    a[..., :3] = np.round(a[..., :3] * q) / q if srgb else np.round((a[..., :3] - .5) * q) / q + .5   # compact PNGs
    im.pixels.foreach_set(a.ravel())
    im.update()
    im.pack()
    return im

def normal_image(name, h, px):
    """h: height in metres, px: metres per pixel."""
    dx = (np.roll(h, -1, 1) - np.roll(h, 1, 1)) / (2 * px)
    dy = (np.roll(h, -1, 0) - np.roll(h, 1, 0)) / (2 * px)
    v = np.stack([-dx, -dy, np.ones_like(h)], -1)
    v /= np.linalg.norm(v, axis=-1, keepdims=True)
    return image(name, v * .5 + .5, False)

def grid_tiles(n, cols, rows, joint, shift=.5):
    """distance to joint (px) and random value per tile, running bond."""
    y, x = np.mgrid[0:n, 0:n] + .5
    r = np.floor(y / n * rows).astype(int)
    xs = (x / n * cols + (r % 2) * shift) % cols
    c = np.floor(xs).astype(int) % cols
    fx, fy = xs % 1, (y / n * rows) % 1
    d = np.minimum(np.minimum(fx, 1 - fx) * n / cols, np.minimum(fy, 1 - fy) * n / rows)
    val = RNG.random((rows, cols))[r, c]
    return np.clip(d / joint, 0, 1), val, fx, fy

def make_textures():
    T = {}
    n = 1024                                   # asphalt, 8 m
    sp, lo = noise(n, .25), noise(n, 1.5, 2)
    g = .085 * (1 + .16 * sp + .10 * lo)
    T['asphalt'] = image('tx_asphalt', np.stack([g, g, g], -1))
    T['asphalt_n'] = normal_image('tx_asphalt_n', noise(512, .5) * .0016, 8 / 512)
    n = 1024                                   # paving, 4 m, slabs .5 x .4
    j, v, _, _ = grid_tiles(n, 8, 10, 2.6)
    m = (.80 + .30 * v) * (1 + .05 * noise(n, .5) + .05 * noise(n, 1.5, 2))
    m *= .45 + .55 * j
    T['paving'] = image('tx_paving', m[..., None] * np.array([.36, .335, .30]))
    j, v, _, _ = grid_tiles(512, 8, 10, 2.2)
    T['paving_n'] = normal_image('tx_paving_n', j * .006 + noise(512, .8) * .0006, 4 / 512)
    n = 512                                    # brick, 1 m : 4 x 13 courses
    j, v, _, _ = grid_tiles(n, 4, 14, 4.5)
    T['brick_n'] = normal_image('tx_brick_n', j * .006 + v * .0015 * j + noise(n, .8) * .0005, 1 / n)
    T['plaster_n'] = normal_image('tx_plaster_n', noise(256, 1.1, 3) * .0032, 3 / 256)
    for key, cols, rows, base in (('tile', 10, 8, (.36, .115, .055)), ('slate', 8, 12, (.085, .095, .115))):
        j, v, fx, fy = grid_tiles(512, cols, rows, 3, 0 if key == 'tile' else .5)
        c = (.65 + .6 * v) * (.5 + .5 * j) * (.65 + .35 * np.clip((1 - fy) * 3, 0, 1)) * (1 + .06 * noise(512, .8))
        T[key] = image('tx_' + key, c[..., None] * np.array(base))
        h = (1 - fy) * .02 + (.025 * np.sin(fx * pi) if key == 'tile' else .004 * j)
        T[key + '_n'] = normal_image('tx_' + key + '_n', h, 2 / 512)
    return T
TX = make_textures()
UVSCALE = {}

def mat(name, col, rough=.6, metal=0, emit=None, es=1, alpha=1, tex=None, nrm=None, uv=1, ns=1, coat=0):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    b = next(x for x in nt.nodes if x.type == 'BSDF_PRINCIPLED')
    b.inputs['Base Color'].default_value = (*col, 1)
    b.inputs['Roughness'].default_value = rough
    b.inputs['Metallic'].default_value = metal
    b.inputs['Coat Weight'].default_value = coat
    b.inputs['Coat Roughness'].default_value = .05
    if emit:
        b.inputs['Emission Color'].default_value = (*emit, 1)
        b.inputs['Emission Strength'].default_value = es
    if alpha < 1:
        b.inputs['Alpha'].default_value = alpha
        m.surface_render_method = 'BLENDED'
    if tex:
        t = nt.nodes.new('ShaderNodeTexImage'); t.image = TX[tex]
        nt.links.new(t.outputs['Color'], b.inputs['Base Color'])
    if nrm:
        t = nt.nodes.new('ShaderNodeTexImage'); t.image = TX[nrm]
        k = nt.nodes.new('ShaderNodeNormalMap'); k.inputs['Strength'].default_value = ns
        nt.links.new(t.outputs['Color'], k.inputs['Color'])
        nt.links.new(k.outputs['Normal'], b.inputs['Normal'])
    m.diffuse_color = (*col, 1)
    UVSCALE[name] = uv
    return m

M = {}
def dm(key, *a, **k): M[key] = mat(key, *a, **k)
dm('ochre', (.55, .33, .09), .85, nrm='plaster_n', uv=3, ns=.45)
dm('cream', (.72, .62, .42), .85, nrm='plaster_n', uv=3, ns=.45)
dm('brick', (.33, .07, .04), .85, nrm='brick_n', uv=1)
dm('slateblue', (.12, .18, .3), .8, nrm='plaster_n', uv=3, ns=.45)
dm('sage', (.2, .3, .18), .85, nrm='plaster_n', uv=3, ns=.45)
dm('stone', (.60, .55, .46), .8, nrm='plaster_n', ns=.5, uv=3)
dm('stone_dark', (.27, .255, .235), .85, nrm='plaster_n', ns=.5, uv=2)
dm('asphalt', (.085, .085, .09), .9, tex='asphalt', nrm='asphalt_n', uv=8)
dm('paving', (.33, .31, .28), .85, tex='paving', nrm='paving_n', uv=4)
dm('granite', (.42, .41, .40), .75, nrm='plaster_n', ns=.5, uv=2)
dm('white_paint', (.78, .78, .75), .6)
dm('glass', (.025, .04, .055), .06, coat=.6)
dm('curtain', (.50, .47, .40), .35, coat=.8)
dm('lit', (.8, .55, .28), .3, emit=(1, .58, .24), es=.7, coat=.8)
dm('joinery', (.74, .72, .66), .5)
dm('green_wood', (.025, .09, .06), .38)
dm('red_wood', (.17, .022, .022), .38)
dm('blue_wood', (.035, .085, .17), .4)
dm('oak', (.30, .15, .06), .55)
dm('iron', (.018, .02, .022), .42, metal=.4)
dm('steel', (.62, .63, .65), .25, metal=1)
dm('gold', (.75, .50, .16), .3, metal=1)
dm('lamp_glow', (.95, .85, .65), .3, emit=(1, .82, .52), es=2.2)
dm('roof_tile', (.36, .115, .055), .8, tex='tile', nrm='tile_n', uv=2)
dm('roof_slate', (.085, .095, .115), .55, tex='slate', nrm='slate_n', uv=2)
dm('zinc', (.20, .22, .24), .45, metal=.6)
dm('bark', (.13, .085, .055), .95, nrm='plaster_n', uv=.7, ns=1.5)
dm('leaf', (.075, .19, .03), .6)
dm('leaf_light', (.16, .30, .05), .6)
dm('soil', (.055, .036, .022), 1)
dm('paint_red', (.42, .018, .015), .28, coat=1)
dm('paint_blue', (.03, .13, .28), .28, metal=.2, coat=1)
dm('rubber', (.016, .016, .017), .75)
dm('headlight', (.85, .88, .9), .08, emit=(1, 1, 1), es=.35, coat=1)
dm('fabric_red', (.50, .03, .028), .85)
dm('fabric_cream', (.78, .70, .54), .85)
dm('shop_glass', (.10, .14, .15), .03, alpha=.14)
dm('shop_inside', (.17, .085, .04), .8, emit=(1, .55, .25), es=.07)
dm('bread', (.66, .36, .12), .6, emit=(1, .52, .18), es=.13)

# ------------------------------------------------------------------ mesh builder
class MB:
    def __init__(s): s.v, s.f, s.m, s.mats = [], [], [], []
    def mi(s, k):
        if k not in s.mats: s.mats.append(k)
        return s.mats.index(k)
    def face(s, pts, m, n=None):
        """Add polygon; n = direction its normal should follow."""
        pts = [Vector(p) for p in pts]
        if n is not None:
            nn = Vector((0, 0, 0))
            for i in range(1, len(pts) - 1):
                nn += (pts[i] - pts[0]).cross(pts[i + 1] - pts[0])
            if nn.dot(Vector(n)) < 0: pts.reverse()
        i = len(s.v); s.v += pts
        s.f.append(tuple(range(i, i + len(pts)))); s.m.append(s.mi(m))
    def box(s, c, d, m, b=0, rot=None):
        c = Vector(c); h = Vector(d) / 2
        R = rot or Matrix.Identity(3)
        if b <= 0:
            for a in range(3):
                for sg in (-1, 1):
                    n = Vector((0, 0, 0)); n[a] = sg
                    o1, o2 = (a + 1) % 3, (a + 2) % 3
                    p = []
                    for u, w in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
                        q = Vector((0, 0, 0)); q[a] = sg * h[a]; q[o1] = u * h[o1]; q[o2] = w * h[o2]
                        p.append(c + R @ q)
                    s.face(p, m, R @ n)
            return s
        b = min(b, min(h) * .9)
        i0 = len(s.v); idx = {}
        for sx in (-1, 1):
            for sy in (-1, 1):
                for sz in (-1, 1):
                    for a in range(3):
                        q = Vector((sx * h.x, sy * h.y, sz * h.z))
                        for o in range(3):
                            if o != a: q[o] -= b * (sx, sy, sz)[o]
                        idx[(sx, sy, sz, a)] = len(s.v); s.v.append(c + R @ q)
        def add(ks):
            ii = [idx[k] for k in ks]
            p = [s.v[i] for i in ii]
            nn = (p[1] - p[0]).cross(p[2] - p[0])
            if nn.dot(sum(p, Vector()) / len(p) - c) < 0: ii.reverse()
            s.f.append(tuple(ii)); s.m.append(s.mi(m))
        def k(a, sa, o1, s1, o2, s2, w):
            t = [0, 0, 0]; t[a], t[o1], t[o2] = sa, s1, s2
            return (*t, w)
        for a in range(3):
            o1, o2 = (a + 1) % 3, (a + 2) % 3
            for sg in (-1, 1):
                add([k(a, sg, o1, u, o2, w, a) for u, w in ((-1, -1), (1, -1), (1, 1), (-1, 1))])
            for u in (-1, 1):
                for w in (-1, 1):
                    add([k(a, -1, o1, u, o2, w, o1), k(a, -1, o1, u, o2, w, o2),
                         k(a, 1, o1, u, o2, w, o2), k(a, 1, o1, u, o2, w, o1)])
        for sx in (-1, 1):
            for sy in (-1, 1):
                for sz in (-1, 1): add([(sx, sy, sz, a) for a in range(3)])
        return s
    def lathe(s, prof, m, c=(0, 0, 0), n=24, axis='Z', caps=True):
        """prof: [(radius, height[, material])] bottom to top."""
        A = {'Z': Matrix.Identity(3), 'Y': Matrix(((1, 0, 0), (0, 0, 1), (0, -1, 0))),
             'X': Matrix(((0, 0, 1), (1, 0, 0), (0, 1, 0)))}[axis] if isinstance(axis, str) else axis
        c = Vector(c); i0 = len(s.v)
        for p in prof:
            for k in range(n):
                t = 2 * pi * k / n
                s.v.append(c + A @ Vector((p[0] * cos(t), p[0] * sin(t), p[1])))
        for r in range(len(prof) - 1):
            mm = s.mi(prof[r][2] if len(prof[r]) > 2 else m)
            for k in range(n):
                a, b = i0 + r * n + k, i0 + r * n + (k + 1) % n
                s.f.append((a, b, b + n, a + n)); s.m.append(mm)
        if caps:
            if prof[0][0] > 1e-4: s.f.append(tuple(reversed(range(i0, i0 + n)))); s.m.append(s.mi(prof[0][2] if len(prof[0]) > 2 else m))
            e = i0 + (len(prof) - 1) * n
            if prof[-1][0] > 1e-4: s.f.append(tuple(range(e, e + n))); s.m.append(s.mi(prof[-1][2] if len(prof[-1]) > 2 else m))
        return s
    def tube(s, pts, r, m, n=8, closed=False):
        """Round tube along a polyline; r scalar or list."""
        pts = [Vector(p) for p in pts]; L = len(pts); i0 = len(s.v)
        rs = r if isinstance(r, (list, tuple)) else [r] * L
        ref = None
        for i, p in enumerate(pts):
            if closed: d = pts[(i + 1) % L] - pts[i - 1]
            else: d = pts[min(i + 1, L - 1)] - pts[max(i - 1, 0)]
            d.normalize()
            if ref is None:
                ref = d.cross(Vector((0, 0, 1)) if abs(d.z) < .9 else Vector((0, 1, 0)))
            ref = (ref - d * ref.dot(d)).normalized(); w = d.cross(ref)
            for k in range(n):
                t = 2 * pi * k / n
                s.v.append(p + (ref * cos(t) + w * sin(t)) * rs[i])
        for i in range(L if closed else L - 1):
            for k in range(n):
                a, b = i0 + i * n + k, i0 + i * n + (k + 1) % n
                e = i0 + ((i + 1) % L) * n
                s.f.append((a, b, e + (k + 1) % n, e + k)); s.m.append(s.mi(m))
        if not closed:
            s.f.append(tuple(reversed(range(i0, i0 + n)))); s.m.append(s.mi(m))
            s.f.append(tuple(range(i0 + (L - 1) * n, i0 + L * n))); s.m.append(s.mi(m))
        return s
    def ball(s, c, r, m, n=12, k=7):
        r = (r, r, r) if not isinstance(r, (tuple, list)) else r
        i0 = len(s.v)
        s.lathe([(max(sin(pi * i / k), 1e-5), -cos(pi * i / k)) for i in range(k + 1)], m, n=n, caps=False)
        for i in range(i0, len(s.v)):
            q = s.v[i]; s.v[i] = Vector((q.x * r[0] + c[0], q.y * r[1] + c[1], q.z * r[2] + c[2]))
        return s
    def extrude_x(s, prof, x0, x1, m):
        """prof: closed (y,z) polygon extruded along X."""
        cy = sum(p[0] for p in prof) / len(prof); cz = sum(p[1] for p in prof) / len(prof)
        area = sum(prof[i][0] * prof[(i + 1) % len(prof)][1] - prof[(i + 1) % len(prof)][0] * prof[i][1] for i in range(len(prof)))
        sg = 1 if area > 0 else -1
        for i, a in enumerate(prof):
            b = prof[(i + 1) % len(prof)]
            n = (0, (b[1] - a[1]) * sg, -(b[0] - a[0]) * sg)
            s.face([(x0, *a), (x1, *a), (x1, *b), (x0, *b)], m, n)
        s.face([(x0, *p) for p in prof], m, (-1, 0, 0)); s.face([(x1, *p) for p in prof], m, (1, 0, 0))
        return s
    def slab(s, x0, x1, z0, z1, yf, yb, holes, m, sides=True):
        """Wall panel facing -Y with rectangular holes (x0,x1,z0,z1,depth_y,closed)."""
        xs = sorted({x0, x1, *[h[0] for h in holes], *[h[1] for h in holes]})
        zs = sorted({z0, z1, *[h[2] for h in holes], *[h[3] for h in holes]})
        for a, b in zip(xs, xs[1:]):
            for c, d in zip(zs, zs[1:]):
                u, w = (a + b) / 2, (c + d) / 2
                if any(h[0] < u < h[1] and h[2] < w < h[3] for h in holes): continue
                s.face([(a, yf, c), (b, yf, c), (b, yf, d), (a, yf, d)], m, (0, -1, 0))
        def ring(a, b, c, d, y, sg):
            s.face([(a, yf, c), (b, yf, c), (b, y, c), (a, y, c)], m, (0, 0, sg))
            s.face([(a, yf, d), (b, yf, d), (b, y, d), (a, y, d)], m, (0, 0, -sg))
            s.face([(a, yf, c), (a, yf, d), (a, y, d), (a, y, c)], m, (sg, 0, 0))
            s.face([(b, yf, c), (b, yf, d), (b, y, d), (b, y, c)], m, (-sg, 0, 0))
        for h in holes:
            ring(*h[:4], h[4], 1)
            if h[5]: s.face([(h[0], h[4], h[2]), (h[1], h[4], h[2]), (h[1], h[4], h[3]), (h[0], h[4], h[3])], m, (0, -1, 0))
        if sides: ring(x0, x1, z0, z1, yb, -1)
        return s
    def mesh(s, name, angle=35, merge=True):
        me = bpy.data.meshes.new(name)
        me.from_pydata(s.v, [], s.f)
        for k in s.mats: me.materials.append(M[k])
        me.polygons.foreach_set('material_index', s.m)
        if merge:
            bm = bmesh.new(); bm.from_mesh(me)
            bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-5)
            bm.to_mesh(me); bm.free()
        finish(me, angle)
        return me

def finish(me, angle=35):
    me.validate()
    uv = me.uv_layers.new(name='UVMap') if not me.uv_layers else me.uv_layers[0]
    for p in me.polygons:
        n = p.normal; a = max(range(3), key=lambda i: abs(n[i]))
        sc = UVSCALE[me.materials[p.material_index].name]
        for li in p.loop_indices:
            c = me.vertices[me.loops[li].vertex_index].co
            if a == 0: t = (c.y, c.z)
            elif a == 1: t = (c.x, c.z)
            else: t = (c.x, c.y)
            uv.data[li].uv = (t[0] / sc, t[1] / sc)
    me.polygons.foreach_set('use_smooth', [True] * len(me.polygons))
    me.set_sharp_from_angle(angle=math.radians(angle))

def obj(name, data=None, loc=(0, 0, 0), parent=None, rot=(0, 0, 0)):
    o = bpy.data.objects.new(name, data)
    ROOT.objects.link(o)
    o.location = loc; o.rotation_euler = rot
    if parent: o.parent = parent
    if data is None: o.empty_display_size = .3
    return o

# ------------------------------------------------------------------ ground
def ground():
    b = MB()
    b.box((0, 0, -.1), (60, 8, .2), 'asphalt')
    obj('roadway', b.mesh('roadway'))
    b = MB()                                      # kerb on local -Y side
    b.box((0, .1, 0), (60, 2.8, .30), 'paving')
    n = 60
    for i in range(n):
        b.box((-29.5 + i, -1.4, 0), (.988, .2, .30), 'granite')
    me = b.mesh('sidewalk')
    obj('sidewalk_N', me, (0, 5.5, 0)); obj('sidewalk_S', me, (0, -5.5, 0), rot=(0, 0, pi))
    d = MB().box((0, 0, 0), (3, .15, .012), 'white_paint').mesh('marking_dash')
    for i in range(10): obj(f'marking_dash_{i+1:02d}', d, (-27 + 6 * i, 0, .008))
    d = MB().box((0, 0, 0), (3, .5, .012), 'white_paint').mesh('crosswalk_stripe')
    for i in range(6): obj(f'crosswalk_stripe_{i+1}', d, (12, -2.75 + 1.1 * i, .008))
    obj('ground_1', MB().box((0, 0, -.13), (150, 110, .2), 'stone_dark').mesh('ground'))
    # stone gutters and manholes
    b = MB()
    for i in range(120): b.box((-29.75 + .5 * i, 0, 0), (.488, .22, .02), 'stone_dark')
    me = b.mesh('gutter')
    obj('gutter_N', me, (0, 3.885, 0)); obj('gutter_S', me, (0, -3.885, 0))
    b = MB().lathe([(.36, 0), (.36, .012), (.33, .012), (.33, .008)], 'iron', n=32)
    for i in range(-3, 4):
        w = 2 * math.sqrt(.3 ** 2 - (i * .085) ** 2)
        b.box((0, i * .085, .010), (w, .035, .008), 'steel' if 0 else 'iron')
    me = b.mesh('manhole')
    obj('manhole_1', me, (-5.5, 1.7, 0)); obj('manhole_2', me, (5.8, -1.6, 0)); obj('manhole_3', me, (-23, -1.7, 0))
    b = MB().box((0, 0, 0), (.5, .3, .01), 'iron')
    for i in range(6): b.box((-.2 + .08 * i, 0, .006), (.03, .24, .008), 'rubber')
    me = b.mesh('drain')
    for i, (x, y) in enumerate([(-16, 3.86), (4, 3.86), (-2, -3.86), (22, -3.86)]): obj(f'drain_{i+1}', me, (x, y, .012))

# ------------------------------------------------------------------ facade parts
def win_mesh(kind, w=1.2, h=1.6):
    b = MB(); t = .065
    for sx in (-1, 1): b.box((sx * (w - t) / 2, .035, 0), (t, .07, h), 'joinery')
    for sz in (-1, 1): b.box((0, .035, sz * (h - t) / 2), (w - 2 * t, .07, t), 'joinery')
    b.box((0, .032, 0), (.075, .064, h - 2 * t), 'joinery')
    b.box((0, .042, h * .22), (w - 2 * t, .044, .04), 'joinery')
    g = 'lit' if kind == 2 else 'glass'
    x, z, y = w / 2 - t, h / 2 - t, .055
    def pane(x0, x1, m): b.face([(x0, y, -z), (x1, y, -z), (x1, y, z), (x0, y, z)], m, (0, -1, 0))
    if kind == 1:
        pane(-x, -x * .55, 'curtain'); pane(-x * .55, x * .55, g); pane(x * .55, x, 'curtain')
    elif kind == 3:
        b.face([(-x, y, -z), (x, y, -z), (x, y, 0), (-x, y, 0)], g, (0, -1, 0))
        b.face([(-x, y, 0), (x, y, 0), (x, y, z), (-x, y, z)], 'curtain', (0, -1, 0))
    else: pane(-x, x, g)
    return b.mesh(f'window_{kind}_{w}')

def frame_mesh(m, w, h, t=.08, nm='frame'):
    b = MB()
    b.slab(-w/2, w/2, -h/2, h/2, -.05, 0, [(-w/2+t, w/2-t, -h/2+t, h/2-t, .0, False)], m)
    b.slab(-w/2, w/2, -h/2, h/2, -.075, -.05, [(-w/2+.035, w/2-.035, -h/2+.035, h/2-.035, -.05, False)], m)
    return b.mesh(f'{nm}_{m}_{w}')

def shutter_mesh(m, h=1.66):
    b = MB(); w = .6
    for sx in (-1, 1): b.box((sx * (w/2 - .035), -.03, 0), (.07, .045, h), m)
    for z in (-h/2 + .05, 0, h/2 - .05): b.box((0, -.03, z), (w - .14, .045, .1), m)
    b.box((0, -.012, 0), (w - .14, .01, h - .1), m)
    R = Matrix.Rotation(.6, 3, 'X')
    for half in (-1, 1):
        for i in range(6):
            z = half * (.0 + (i + .5) * .118) + half * .06
            b.face([(-.23, -.05, z - .05), (.23, -.05, z - .05), (.23, -.016, z + .05), (-.23, -.016, z + .05)], m, (0, -1, .5))
            b.face([(-.23, -.05, z - .05), (.23, -.05, z - .05), (.23, -.02, z - .055), (-.23, -.02, z - .055)], m, (0, 0, -1))
    return b.mesh('shutter_' + m)

def door_mesh(m, glazed=False):
    """1.2 x 2.4 door, origin at its centre, front at y=0."""
    b = MB(); w, h = 1.2, 2.4
    b.box((0, .06, 0), (w, .05, h), m)
    for sx in (-1, 1): b.box((sx * (w/2 - .04), .035, 0), (.08, .07, h), m)
    b.box((0, .035, h/2 - .04), (w - .16, .07, .08), m)
    b.box((0, .03, -h/2 + .12), (w - .16, .05, .24), m)
    if glazed:
        b.box((0, .033, .13), (.86, .01, 1.9), 'glass')
        for sx in (-1, 1): b.box((sx * .47, .03, .13), (.1, .05, 1.96), m)
        b.box((0, .03, .1), (.86, .045, .05), m)
    else:
        b.box((0, .02, 0), (.05, .06, h - .1), m, .01)
        for sx in (-1, 1):
            b.box((sx * .285, .03, .55), (.36, .03, .95), m)
            b.box((sx * .285, .014, .55), (.26, .02, .83), 'glass')
            b.box((sx * .285, .028, -.42), (.38, .03, .6), m)
            b.box((sx * .285, .018, -.42), (.28, .03, .5), m)
    b.box((.1 if not glazed else .47, -.0, -.12), (.035, .012, .2), 'gold', .004)
    b.ball((.1 if not glazed else .47, -.03, -.1), .032, 'gold', 12, 6)
    return b.mesh(f'door_{m}_{glazed}')

def cornice_mesh(m):
    p = [(0, -.3), (-.06, -.3), (-.08, -.24), (-.08, -.2), (-.15, -.14), (-.24, -.1), (-.24, -.07), (-.32, -.05), (-.34, 0), (0, 0)]
    b = MB().extrude_x([(y, z + .15) for y, z in p], -6.1, 6.1, m)
    for i in range(30): b.box((-5.8 + .4 * i, -.12, -.045), (.13, .1, .09), m)
    return b.mesh('cornice_' + m, 25)

def rear_mesh(kind):
    b = MB().box((0, -.01, 0), (1.12, .02, 1.52), 'glass')
    b.slab(-.66, .66, -.86, .86, -.06, 0, [(-.55, .55, -.75, .75, 0, False)], 'joinery', True)
    b.box((0, -.03, 0), (.07, .03, 1.5), 'joinery').box((0, -.03, .3), (1.1, .03, .04), 'joinery').box((0, -.08, -.88), (1.45, .16, .08), 'stone')
    if kind: 
        for s in (-1, 1): b.box((s * .44, -.015, 0), (.22, .02, 1.5), 'curtain')
    return b.mesh(f'rearpane_{kind}')

CACHE = {}
def C(fn, *a):
    k = (fn.__name__, a)
    if k not in CACHE: CACHE[k] = fn(*a)
    return CACHE[k]

def sill_mesh(m, w):
    return MB().box((0, -.11, 0), (w, .22, .1), m).mesh(f'sill_{m}_{w}')
def lintel_mesh(m):
    b = MB().extrude_x([(0, 0), (-.08, 0), (-.1, .05), (-.17, .09), (-.18, .13), (0, .15)], -.78, .78, m)
    for s in (-1, 1): b.box((s * .66, -.06, -.08), (.09, .11, .17), m)
    return b.mesh('lintel_' + m)
def flowerbox_mesh():
    b = MB().box((0, -.13, .08), (1.0, .17, .16), 'iron', .01)
    r = random.Random(3)
    for i in range(80):
        c = Vector((r.uniform(-.48, .48), r.uniform(-.23, -.05), r.uniform(.15, .34)))
        d = Vector((r.gauss(0, 1), r.gauss(-.6, 1), r.gauss(.6, 1))).normalized()
        u = d.orthogonal().normalized(); v = d.cross(u)
        fl = i % 3 == 0
        k = .035 if fl else .055
        b.face([c + u * k, c + v * k, c - u * k, c - v * k], 'fabric_red' if fl else ('leaf' if i % 2 else 'leaf_light'), d)
    return b.mesh('flowerbox')
def baluster_mesh(): return MB().box((0, 0, 0), (.022, .022, .9), 'iron').mesh('baluster')
def rail_mesh(): return MB().box((0, 0, 0), (1.6, .05, .04), 'iron', .008).mesh('rail')
def balcony_mesh(): return MB().box((0, 0, 0), (1.6, .6, .1), 'stone', .015).mesh('balcony')
def return_mesh():
    b = MB().box((0, .26, .47), (.03, .54, .04), 'iron')
    for i in range(3): b.box((0, .13 + .15 * i, 0), (.018, .018, .9), 'iron')
    b.box((0, .26, -.40), (.02, .54, .02), 'iron')
    return b.mesh('return')
def bracket_mesh():
    return MB().extrude_x([(0, 0), (-.45, 0), (-.45, -.06), (-.3, -.1), (-.12, -.22), (-.08, -.36), (0, -.4)], -.06, .06, 'stone').mesh('bracket', 60)

F = -3.0   # facade plane in building space, street towards -Y

def shop_inside(b, w, kind):
    """Lit display behind the glass; origin at window centre on the facade plane."""
    x, z, d = w / 2 - .02, .95, .85
    b.face([(-x, d, -z), (x, d, -z), (x, d, z), (-x, d, z)], 'shop_inside', (0, -1, 0))
    b.face([(-x, .02, -z), (x, .02, -z), (x, d, -z), (-x, d, -z)], 'oak', (0, 0, 1))
    b.face([(-x, .02, z), (x, .02, z), (x, d, z), (-x, d, z)], 'lit', (0, 0, -1))
    for s in (-1, 1): b.face([(s * x, .02, -z), (s * x, d, -z), (s * x, d, z), (s * x, .02, z)], 'shop_inside', (-s, 0, 0))
    r = random.Random(int(w * 10))
    levels = ((-.93, .32, .45), (-.42, .48, .36), (.06, .56, .30), (.50, .62, .28))
    for li, (zz, y, dp) in enumerate(levels):
        b.box((0, y, zz), (2 * x - .04, dp, .035), 'oak')
        zt = zz + .018
        if kind == 'bread':
            if li == 3:                           # baguettes leaning in baskets
                xx = -x + .28
                while xx < x - .2:
                    b.box((xx, y - .06, zt + .06), (.40, .16, .12), 'oak')
                    for i in range(6):
                        R = Matrix.Rotation(r.uniform(-.25, .25), 3, 'Y')
                        c = Vector((xx - .15 + .06 * i, y - .06, zt + .17)); i0 = len(b.v)
                        b.ball((0, 0, 0), (.034, .034, .2), 'bread', 6, 5)
                        for q in range(i0, len(b.v)): b.v[q] = c + R @ b.v[q]
                    xx += .52
            else:
                xx = -x + .20; k = li
                while xx < x - .15:
                    k = (k + 1) % 3
                    if k == 0: b.ball((xx, y - .05, zt + .085), (.15, .13, .10), 'bread', 10, 6)
                    elif k == 1:
                        for q in range(3): b.ball((xx, y - .1 + q * .08, zt + .045 + .03 * q), (.16, .04, .045), 'bread', 6, 5)
                    else:
                        b.box((xx, y - .05, zt + .012), (.32, .24, .02), 'fabric_cream')
                        for q in range(6): b.ball((xx - .1 + .1 * (q % 3), y - .105 + .11 * (q // 3), zt + .06), (.047, .05, .045), 'bread', 6, 4)
                    xx += .35
        else:
            cols = ['fabric_red', 'blue_wood', 'green_wood', 'fabric_cream', 'ochre', 'paint_blue', 'joinery', 'red_wood', 'sage']
            xx = -x + .1
            while xx < x - .12:
                if r.random() < .22:
                    hh = r.uniform(.24, .32); ww = hh * .72
                    if xx + ww > x - .05: break
                    b.box((xx + ww / 2, y - .08, zt + hh / 2), (ww, .03, hh), r.choice(cols), rot=Matrix.Rotation(-.2, 3, 'X'))
                    b.box((xx + ww / 2, y - .1, zt + hh * .62), (ww * .6, .03, hh * .16), 'joinery', rot=Matrix.Rotation(-.2, 3, 'X'))
                    xx += ww + .04
                else:
                    t, hh = r.uniform(.025, .055), r.uniform(.2, .32)
                    b.box((xx + t / 2, y, zt + hh / 2), (t, .2, hh), r.choice(cols)); xx += t + .003
    return b

def shopwin_mesh(w, wood):
    b = MB(); h, t = 2.0, .07
    for s in (-1, 1): b.box((s * (w - t) / 2, -.02, 0), (t, .13, h), wood, .01)
    for s in (-1, 1): b.box((0, -.02, s * (h - t) / 2), (w - 2 * t, .13, t), wood, .01)
    n = max(1, round(w / 1.2)); 
    for i in range(1, n): b.box((-w/2 + i * w / n, -.02, 0), (.045, .09, h - 2 * t), wood)
    b.box((0, -.02, .62), (w - 2 * t, .08, .04), wood)
    x, z = w/2 - t, h/2 - t
    b.face([(-x, 0, -z), (x, 0, -z), (x, 0, z), (-x, 0, z)], 'shop_glass', (0, -1, 0))
    return b.mesh(f'shopwindow_{w}')

BUILD = [ # name, x, floors, wall, trim, door, options
 ('N1', -24, 2, 'ochre', 'stone', 'green_wood', dict(shut='green_wood', flowers=1, roof='roof_tile')),
 ('N2', -12, 3, 'cream', 'stone', 'blue_wood', dict(balc=(-13.5, -10.5), lintel=1, quoin=1, roof='roof_slate')),
 ('N3', 0, 2, 'brick', 'stone', 'red_wood', dict(shop='BOULANGERIE', roof='roof_tile', flowers=1)),
 ('N4', 12, 4, 'slateblue', 'stone', 'oak', dict(lintel=1, quoin=1, roof='roof_slate')),
 ('N5', 24, 3, 'sage', 'stone', 'red_wood', dict(shut='joinery', roof='roof_tile')),
 ('S1', -24, 3, 'brick', 'stone', 'blue_wood', dict(lintel=1, quoin=1, roof='roof_slate')),
 ('S2', -12, 2, 'slateblue', 'stone', 'green_wood', dict(shop='LIBRAIRIE', shut='joinery', roof='roof_slate')),
 ('S3', 0, 4, 'cream', 'stone', 'green_wood', dict(balc=(-1.5, 1.5), lintel=1, quoin=1, roof='roof_slate')),
 ('S4', 12, 2, 'sage', 'stone', 'oak', dict(shut='joinery', flowers=1, roof='roof_tile')),
 ('S5', 24, 3, 'ochre', 'stone', 'blue_wood', dict(shut='blue_wood', roof='roof_tile')),
]

def building(nm, cx, floors, wall, trim, doorm, op):
    B = 'building_' + nm
    sg = 1 if nm[0] == 'N' else -1           # local x = sg * (world x - cx)
    H = 4 + 3 * floors
    P = obj(B, None, (cx, 10 * sg, 0), rot=(0, 0, 0 if sg > 0 else pi))
    rnd = random.Random(nm)
    dx, shop = 4 * sg, op.get('shop')
    db = .6 if nm == 'S4' else .15           # door sill height
    wins = [(sg * wx, 5.6 + 3 * f) for f in range(floors) for wx in (-4.5, -1.5, 1.5, 4.5)]
    holes = [(x - .6, x + .6, z - .8, z + .8, F + .1, True) for x, z in wins]
    dh = 2.4
    tr = .38                                   # transom light above the door
    holes.append((dx - .6, dx + .6, db, db + dh + tr, F + .12, True))
    if shop:
        bays = [(-1.5 * sg, 3.5), (1.75 * sg, 2.3)]
        for x, w in bays: holes.append((x - w/2 + .03, x + w/2 - .03, .63, 2.57, F + .95, True))
        grounds = [-4.75 * sg]
    else:
        bays, grounds = [], [-4.5 * sg, -1.5 * sg, 1.5 * sg]
    gz, gh = 2.05, 1.6
    holes += [(x - .6, x + .6, gz - gh/2, gz + gh/2, F + .1, True) for x in grounds]
    b = MB().slab(-6, 6, 0, H, F, 3, holes, wall)
    b.face([(-6, 3, 0), (6, 3, 0), (6, 3, H), (-6, 3, H)], wall, (0, 1, 0))
    obj(B + '_body', b.mesh(B + '_body'), (0, 0, 0), P)
    # upper windows
    fr = C(frame_mesh, trim if wall != 'cream' else 'joinery', 1.36, 1.76)
    for i, (x, z) in enumerate(wins, 1):
        kind = rnd.choice([0, 0, 0, 1, 1, 3, 2])
        obj(f'{B}_window_{i}', C(win_mesh, kind), (x, F, z), P)
        obj(f'{B}_frame_{i}', fr, (x, F, z), P)
        obj(f'{B}_sill_{i}', C(sill_mesh, trim, 1.5), (x, F, z - .86), P)
        if op.get('lintel'): obj(f'{B}_lintel_{i}', C(lintel_mesh, trim), (x, F, z + .89), P)
        if op.get('shut'):
            for k, s in enumerate((-1, 1)):
                obj(f'{B}_shutter_{2*i-1+k}', C(shutter_mesh, op['shut']), (x + s * 1.0, F, z), P)
        if op.get('flowers') and z < 6 or (op.get('flowers') and i % 4 == 2):
            obj(f'{B}_flowerbox_{i}', C(flowerbox_mesh), (x, F, z - .81), P)
    obj(f'{B}_cornice_1', C(cornice_mesh, trim), (0, F, H - .15), P)
    # ground floor
    for i, x in enumerate(grounds, 1):
        obj(f'{B}_glazing_{i}', C(win_mesh, rnd.choice([0, 1, 1])), (x, F, gz), P)
        obj(f'{B}_surround_{i}', C(frame_mesh, trim, 1.4, 1.8, .1, 'surround'), (x, F, gz), P)
        obj(f'{B}_ledge_{i}', C(sill_mesh, trim, 1.56), (x, F, gz - .9), P)
    # string course and plinth
    b = MB().extrude_x([(0, -.12), (-.07, -.12), (-.09, -.04), (-.13, .02), (-.13, .08), (0, .11)], -6, 6, trim)
    obj(f'{B}_band_1', b.mesh(B + '_band'), (0, F, 4.0), P)
    b = MB(); cut = [(dx - .78, dx + .78)]
    if shop: cut = [(min(-3.75 * sg, 5.1 * sg), max(-3.75 * sg, 5.1 * sg))]
    for a, c in ((-6, cut[0][0]), (cut[0][1], 6)):
        b.extrude_x([(0, .1), (-.06, .1), (-.06, .68), (-.02, .74), (0, .74)], a, c, 'stone_dark')
    obj(f'{B}_plinth_1', b.mesh(B + '_plinth'), (0, F, 0), P)
    # door, light above, stone portal
    obj(f'{B}_door_1', C(door_mesh, doorm, bool(shop)), (dx, F, db + dh / 2), P)
    b = MB().box((0, .07, 0), (1.2, .02, tr), 'glass')
    for s in (-1, 1): b.box((0, .04, s * (tr/2 - .025)), (1.2, .07, .05), doorm)
    for x in (-.575, 0, .575): b.box((x, .04, 0), (.05 if x else .03, .06, tr), doorm)
    obj(f'{B}_fanlight_1', b.mesh(B + '_fanlight'), (dx, F, db + dh + tr / 2), P)
    if not shop:
        top = db + dh + tr
        b = MB()
        for s in (-1, 1):
            b.box((s * .69, -.04, (db + top) / 2 - .0), (.18, .1, top - db), trim, .012)
            b.box((s * .69, -.05, db + .12), (.22, .14, .24), trim, .012)
        b.box((0, -.05, top + .1), (1.64, .13, .2), trim, .012)
        b.extrude_x([(0, top + .2), (-.12, top + .2), (-.24, top + .27), (-.25, top + .32), (0, top + .36)], -.95, .95, trim)
        b.box((0, -.075, top + .1), (.2, .16, .24), trim, .02)
        b.box((0, .06, db - .03), (1.2, .12, .06), trim)
        obj(f'{B}_portal_1', b.mesh(B + '_portal'), (dx, F, 0), P)
        b = MB().box((0, -.012, 0), (.24, .02, .17), 'blue_wood', .005).box((0, -.024, 0), (.12, .006, .08), 'white_paint')
        obj(f'{B}_plate_1', b.mesh(B + '_plate'), (dx - 1.05, F, db + 1.9), P)
    else:
        lo, hi = cut[0]
        b = MB()
        hs = [(x - w/2, x + w/2, .6, 2.6, 0, False) for x, w in bays]
        hs.append((dx - .6, dx + .6, .15, .15 + dh + tr, 0, False))
        b.slab(lo, hi, .15, 3.42, -.06, 0, hs, doorm)
        for x, w in bays:                      # raised stall-riser panels and top panels
            n = max(2, round(w / 1.1))
            for i in range(n):
                q = w / n
                b.box((x - w/2 + q * (i + .5), -.065, .36), (q - .12, .035, .3), doorm, .012)
                b.box((x - w/2 + q * (i + .5), -.065, 2.99), (q - .12, .035, .42), doorm, .012)
        for x in (lo + .1, hi - .1):
            b.box((x, -.09, 1.79), (.2, .1, 3.27), doorm, .015)
            b.box((x, -.1, .3), (.24, .14, .3), doorm, .015)
            b.box((x, -.1, 3.3), (.24, .14, .2), doorm, .015)
        obj(f'{B}_shopfront_1', b.mesh(B + '_shopfront'), (0, F, 0), P)
        b = MB().box(((lo + hi) / 2, -.06, 3.66), (hi - lo, .12, .44), doorm, .01)
        b.extrude_x([(0, 3.86), (-.13, 3.86), (-.2, 3.91), (-.2, 3.95), (0, 3.98)], lo - .06, hi + .06, doorm)
        for z in (3.475, 3.835): b.box(((lo + hi) / 2, -.122, z), (hi - lo - .16, .008, .014), 'gold')
        obj(f'{B}_fascia_1', b.mesh(B + '_fascia'), (0, F, 0), P)
        kind = 'bread' if nm == 'N3' else 'books'
        for i, (x, w) in enumerate(bays):
            obj(f'{B}_shopwindow_1' if i == 0 else f'{B}_vitrine_1', shopwin_mesh(w, doorm), (x, F, 1.6), P)
            obj(f'{B}_display_{i+1}', shop_inside(MB(), w - .06, kind).mesh(f'{B}_display_{i+1}'), (x, F, 1.6), P)
        cu = bpy.data.curves.new(B + '_sign_text', 'FONT')
        cu.body = shop; cu.size = .36; cu.extrude = .015; cu.resolution_u = 3
        cu.align_x = 'CENTER'; cu.space_character = 1.18
        cu.materials.append(M['gold'] if 0 else M['fabric_cream'])
        obj(B + '_sign_text', cu, (0, F - .137, 3.535), P, (pi / 2, 0, 0))
        b = MB()                               # hanging sign, perpendicular
        x = hi - .1 if nm == 'N3' else lo + .1
    if op.get('quoin'):
        b = MB(); z, k = .78, 0
        while z + .3 < H - .32:
            if not 3.55 < z < 4.1:
                w = .46 if k % 2 else .3
                for s in (-1, 1): b.box((s * (6 - w / 2), -.015, z + .15), (w, .04, .285), trim)
            z += .3; k += 1
        obj(f'{B}_quoin_1', b.mesh(B + '_quoin'), (0, F, 0), P)
    if op.get('balc'):
        nb = nr = nk = 0
        for i, wx in enumerate(op['balc'], 1):
            x = sg * (wx - cx)
            obj(f'{B}_balcony_{i}', C(balcony_mesh), (x, F - .3, 7.65), P)
            for k in range(8):
                nb += 1
                obj(f'{B}_baluster_{nb}', C(baluster_mesh), (x + sg * (-.7 + .2 * k), F - .55, 8.15), P)
            obj(f'{B}_rail_{i}', C(rail_mesh), (x, F - .55, 8.62), P)
            for s in (-1, 1):
                nr += 1; obj(f'{B}_return_{nr}', C(return_mesh), (x + s * .77, F - .55, 8.15), P)
                nk += 1; obj(f'{B}_bracket_{nk}', C(bracket_mesh), (x + s * .55, F, 7.6), P)
    if sg < 0:                                 # rear windows, seen from the roofs side
        k = 0
        for f in range(floors + 1):
            for x in (-3.6, 0, 3.6):
                k += 1
                obj(f'{B}_rearpane_{k}', C(rear_mesh, rnd.choice([0, 1, 0])), (x, 3, 2.3 if f == 0 else 2.6 + 3 * f), P, (0, 0, pi))
    # downpipe at the local right edge
    b = MB().tube([(0, -.09, .2), (0, -.09, H - .45), (0, -.2, H - .3), (0, -.3, H - .05)], .045, 'zinc', 10)
    for z in (1.5, 3.6, 6.8, 9.2): b.box((0, -.06, z), (.12, .1, .04), 'zinc')
    obj(f'{B}_downpipe_1', b.mesh(B + '_downpipe'), (5.86, F, 0), P)
    # roof (stands on the building, not part of its measured volume)
    R = 'roof_' + nm; rm = op['roof']; rh = 2.4
    Q = obj(R, None, P.location, rot=P.rotation_euler)
    b = MB(); e = -3.36; L = math.hypot(3.36, rh)
    for s in (1, -1):
        b.face([(-6, e * s, 0), (6, e * s, 0), (6, 0, rh), (-6, 0, rh)], rm, (0, -s, 1))
    for s in (-6, 6): b.face([(s, e, 0), (s, -e, 0), (s, 0, rh)], wall, (s, 0, 0))
    b.face([(-6, e, 0), (6, e, 0), (6, -e, 0), (-6, -e, 0)], 'zinc', (0, 0, -1))
    b.tube([(-6, 0, rh), (6, 0, rh)], .09, rm, 8)
    obj(R + '_cover_1', b.mesh(R + '_cover'), (0, 0, H + .02), Q)
    b = MB().tube([(-6, e - .03, .0), (6, e - .03, .0)], .065, 'zinc', 10)
    obj(R + '_gutter_1', b.mesh(R + '_gutter'), (0, 0, H + .04), Q)
    if rm == 'roof_slate':
        for i, x in enumerate((-3, 0, 3), 1):
            b = MB().box((0, 0, 0), (1.1, 1.7, 1.2), 'zinc')
            b.box((0, -.86, 0), (.86, .04, .96), 'joinery').box((0, -.875, 0), (.72, .03, .82), 'glass').box((0, -.885, 0), (.05, .03, .82), 'joinery')
            b.extrude_x([(-.95, .6), (.85, .6), (.85, .72), (-.95, .66)], -.66, .66, 'zinc')
            obj(f'{R}_dormer_{i}', C_dormer(b), (x, -1.65, H + 1.18), Q)
    for i, x in enumerate((-4.9, 4.9), 1):
        b = MB().box((0, 0, 0), (.6, .95, 2.0), 'brick' if wall != 'brick' else 'stone_dark').box((0, 0, 1.03), (.72, 1.07, .1), trim)
        for y in (-.28, 0, .28): b.lathe([(.1, 1.08), (.085, 1.38), (.1, 1.4)], 'roof_tile', (0, y, 0), 8)
        obj(f'{R}_chimney_{i}', b.mesh(R + '_chimney'), (x, .9, H + 2.2), Q)

DORM = []
def C_dormer(b):
    if not DORM: DORM.append(b.mesh('dormer'))
    return DORM[0]

# ------------------------------------------------------------------ street furniture
def place(items, parent_mesh, parts):
    """items: (name, x, y, z, rot); parts: (suffix, mesh, loc, rot). Meshes are shared."""
    for name, x, y, z, r in items:
        p = obj(name, parent_mesh, (x, y, z), rot=(0, 0, r))
        for sfx, me, loc, *ro in parts: obj(f'{name}_{sfx}', me, loc, p, ro[0] if ro else (0, 0, 0))

def lamps():
    py = .28; o = (0, py, 0)
    base = MB().lathe([(.17, 0), (.17, .05), (.15, .08)], 'iron', o, 24).mesh('lamp_base')
    prof = [(.12, .08), (.12, .5), (.135, .52), (.135, .57), (.1, .62), (.075, .75), (.062, .9), (.052, 2.2), (.07, 2.23), (.05, 2.3),
            (.042, 3.6), (.06, 3.65), (.035, 3.72), (.03, 3.85), (.05, 3.92), (.005, 4.0)]
    pole = MB().lathe(prof, 'iron', o, 24).mesh('lamp_pole')
    b = MB()
    b.tube([(0, py - .03, 3.5)] + [(0, py - .66 * t, 3.5 + .30 * sin(t * pi * .62)) for t in np.linspace(.1, 1, 12)], .022, 'iron', 10)
    b.tube([(0, py - .22 + .1 * cos(t), 3.56 + .1 * sin(t)) for t in np.linspace(-2.2, 3.2, 16)], .011, 'iron', 8)
    b.tube([(0, py - .66, 3.79), (0, py - .66, 3.62)], .014, 'iron', 8)
    arm = b.mesh('lamp_arm')
    c = (0, py - .66, 0)
    b = MB().lathe([(.015, 3.03), (.05, 3.07), (.1, 3.1), (.11, 3.12)], 'iron', c, 24)
    b.lathe([(.10, 3.12), (.155, 3.42)], 'lamp_glow', c, 24)
    b.lathe([(.175, 3.42), (.18, 3.45), (.13, 3.53), (.06, 3.58), (.045, 3.62), (.012, 3.66)], 'iron', c, 24)
    for k in range(6):
        t = k * pi / 3
        b.tube([(.108 * cos(t), c[1] + .108 * sin(t), 3.11), (.163 * cos(t), c[1] + .163 * sin(t), 3.43)], .009, 'iron', 6)
    head = b.mesh('lamp_head')
    it = [(f'lamp_{i+1:02d}', x, s * 4.5, .15, 0 if s > 0 else pi) for i, (x, s) in enumerate([(-20, 1), (-20, -1), (0, 1), (0, -1), (20, 1), (20, -1)])]
    place(it, base, [('pole_1', pole, (0, 0, 0)), ('arm_1', arm, (0, 0, 0)), ('head_1', head, (0, 0, 0))])

def benches():
    # front towards -Y; box 1.8 x .6 x .9
    beam = MB().box((0, -.04, .36), (1.5, .05, .04), 'iron').mesh('bench_beam')
    slat = MB().box((0, 0, 0), (1.72, .115, .035), 'oak', .008).mesh('bench_slat')
    b = MB()
    b.tube([(0, -.25, .012), (0, -.24, .2), (0, -.22, .37), (0, 0, .385), (0, .13, .39), (0, .2, .6), (0, .265, .86)], .022, 'iron', 8)
    b.tube([(0, .12, .39), (0, .2, .2), (0, .27, .012)], .022, 'iron', 8)
    b.tube([(0, -.235, .16), (0, 0, .24), (0, .2, .16)], .013, 'iron', 8)
    for y in (-.25, .26): b.box((0, y, .012), (.07, .08, .024), 'iron', .005)
    leg = b.mesh('bench_leg')
    arm = MB().tube([(0, -.23, .38), (0, -.27, .5), (0, -.24, .6), (0, -.1, .63), (0, .1, .62), (0, .205, .62)], .02, 'iron', 8)
    arm.box((0, -.08, .645), (.055, .3, .025), 'oak', .008)
    arm = arm.mesh('bench_armrest')
    parts = [(f'slat_{i+1}', slat, (0, y, .42)) for i, y in enumerate((-.22, -.09, .04))]
    parts += [('slat_4', slat, (0, .175, .62), (pi/2 - .26, 0, 0)), ('slat_5', slat, (0, .24, .84), (pi/2 - .26, 0, 0))]
    parts += [('leg_1', leg, (-.72, 0, 0)), ('leg_2', leg, (.72, 0, 0)), ('armrest_1', arm, (-.872, 0, 0)), ('armrest_2', arm, (.872, 0, 0))]
    place([('bench_01', -18, 6.3, .15, 0), ('bench_02', 8, -6.3, .15, pi), ('bench_03', 22, 6.3, .15, 0)], beam, parts)

def bins_bollards():
    b = MB().lathe([(.20, 0), (.21, .03), (.215, .06), (.215, .10), (.235, .12), (.235, .16), (.225, .18), (.225, .60), (.24, .62), (.24, .66),
                    (.225, .68, 'gold'), (.225, .70), (.225, .74), (.245, .76), (.245, .80), (.17, .80, 'rubber'), (.17, .88, 'rubber')], 'green_wood', n=24).mesh('bin_body')
    lid = MB().lathe([(.25, .88), (.25, .91), (.235, .94), (.17, .975), (.08, .99), (.03, 1.0)], 'green_wood', n=24)
    for k in range(4):
        t = pi / 4 + k * pi / 2; lid.tube([(.225 * cos(t), .225 * sin(t), .79), (.225 * cos(t), .225 * sin(t), .89)], .012, 'iron', 8)
    lid = lid.mesh('bin_lid')
    place([(f'bin_{i+1:02d}', x, y, .15, 0) for i, (x, y) in enumerate([(-16, 6.4), (10.2, -6.4), (-4, -4.6), (24, 6.4)])], b, [('lid_1', lid, (0, 0, 0))])
    me = MB().lathe([(.075, 0), (.075, .06), (.058, .09), (.052, .62, 'white_paint'), (.052, .72), (.06, .74), (.045, .775), (.064, .82),
                     (.055, .875), (.03, .893), (.004, .9)], 'iron', n=24).mesh('bollard')
    k = 0
    for x in (9, 10, 14, 15):
        for y in (4.25, -4.25): k += 1; obj(f'bollard_{k:02d}', me, (x, y, .15))

def trees():
    r = random.Random(21)
    b = MB()
    for s in (-1, 1):
        b.box((s * .56, 0, .012), (.08, 1.2, .034), 'granite', .006).box((0, s * .56, .012), (1.04, .08, .034), 'granite', .006)
    b.box((0, 0, .005), (1.04, 1.04, .02), 'soil')
    pit = b.mesh('tree_pit')
    tp = [(0, 0, 0), (.01, 0, .12), (.02, .01, .7), (.0, .03, 1.4), (-.03, .02, 2.1), (0, 0, 2.8), (.03, -.02, 3.5), (.02, 0, 4.1)]
    trunk = MB().tube(tp, [.20, .145, .12, .108, .098, .075, .048, .02], 'bark', 24).mesh('tree_trunk', 80)
    cl = [(.93, .12, 2.85, .56), (-.05, .93, 3.12, .56), (-.93, -.1, 2.95, .56), (.1, -.93, 3.25, .56),
          (.5, .42, 3.85, .52), (-.48, -.38, 3.95, .52), (.0, .05, 4.45, .54)]
    parts = [('trunk_1', trunk, (0, 0, 0))]
    starts = [1.75, 2.0, 1.85, 2.15]
    for i in range(4):
        cx, cy, cz, _ = cl[i]; z0 = starts[i]
        p = [(0, 0, z0), (cx * .3, cy * .3, z0 + .30), (cx * .68, cy * .68, z0 + .68), (cx, cy, cz + .1)]
        b = MB().tube(p, [.065, .052, .038, .015], 'bark', 10)
        q = p[2]; ux = cl[4 if i < 2 else 5]
        b.tube([q, ((q[0] + ux[0]) / 2, (q[1] + ux[1]) / 2, q[2] + .55), (ux[0], ux[1], ux[2])], [.028, .02, .008], 'bark', 8)
        parts.append((f'branch_{i+1}', b.mesh(f'tree_branch_{i+1}', 80), (0, 0, 0)))
    for i, (cx, cy, cz, R) in enumerate(cl):
        cx, cy = cx * .945, cy * .945
        bm = bmesh.new(); bmesh.ops.create_icosphere(bm, subdivisions=3, radius=1)
        ph = [r.uniform(0, 6) for _ in range(3)]
        def rad(d): return 1 + .10 * sin(4 * d.x + ph[0]) + .10 * sin(5 * d.y + ph[1]) + .08 * sin(5 * d.z + ph[2])
        b = MB()
        for f in bm.faces:
            b.face([v.co * rad(v.co) * R * .80 for v in f.verts], 'leaf')
        bm.free()
        n = 410
        for k in range(n):
            z = 1 - 2 * (k + .5) / n; a = k * 2.39996 + r.uniform(-.2, .2)
            d = Vector((math.sqrt(1 - z * z) * cos(a), math.sqrt(1 - z * z) * sin(a), z))
            c = d * rad(d) * R * r.uniform(.80, 1.02)
            nn = (d + Vector((r.gauss(0, .5), r.gauss(0, .5), r.gauss(.15, .5)))).normalized()
            u = nn.orthogonal().normalized(); u = Matrix.Rotation(r.uniform(0, 6.28), 3, nn) @ u; v = nn.cross(u)
            s = r.uniform(.066, .098)
            b.face([c + u * s * 1.35, c + v * s * .7, c - u * s * 1.2, c - v * s * .7], 'leaf_light' if r.random() < .42 + .3 * d.z else 'leaf', nn)
        me = b.mesh(f'tree_clump_{i+1}', 60)
        if i == 6:       # top of the crown exactly at 5 m
            top = max(v.co.z for v in me.vertices); cz = 5 - top
        parts.append((f'clump_{i+1}', me, (cx, cy, cz)))
    ext = [(max(v.co[a] for v in p[1].vertices) + p[2][a], min(v.co[a] for v in p[1].vertices) + p[2][a]) for p in parts for a in (0, 1)]
    print('tree extents', max(e[0] for e in ext), min(e[1] for e in ext))
    place([(f'tree_{i+1:02d}', x, y, .15, k * pi / 2) for i, (x, y, k) in enumerate([(-14, 5.5, 0), (-6, -5.5, 1), (6.5, 5.5, 2), (18, -5.5, 3), (27, 5.5, 1)])], pit, parts)

def cafe():
    top = MB().lathe([(.33, .715), (.35, .722), (.35, .745), (.342, .75)], 'oak', n=32)
    top.lathe([(.352, .725), (.352, .741)], 'gold', n=32, caps=False)
    top = top.mesh('table_top')
    leg = MB().lathe([(.21, 0), (.21, .02), (.12, .045), (.035, .07), (.027, .2), (.027, .62), (.045, .66), (.12, .69), (.12, .72)], 'iron', n=24).mesh('table_leg')
    place([('table_01', -3, 5.6, .15, 0), ('table_02', 2, 5.6, .15, 0)], None, [('top_1', top, (0, 0, 0)), ('leg_1', leg, (0, 0, 0))])
    # cup and glass, resting on the tables
    b = MB().lathe([(.05, 0), (.065, .01), (.065, .013)], 'joinery', (.1, .08, 0), 16).lathe([(.022, .012), (.036, .03), (.038, .07), (.033, .07), (.03, .05)], 'joinery', (.1, .08, 0), 16)
    b.lathe([(.022, 0), (.03, .11), (.028, .11)], 'fabric_red', (-.08, -.1, 0), 14)
    b.box((-.13, .1, .012), (.14, .2, .012), 'fabric_cream')
    me = b.mesh('tableware')
    for i, x in enumerate((-3, 2)): obj(f'tableware_{i+1}', me, (x, 5.6, .9), rot=(0, 0, i * 2.0))
    # chair looks towards +X, box .45 x .45 x .9
    h = .225
    ring = MB().tube([(-.16, -.17, .2), (.17, -.17, .2), (.17, .17, .2), (-.16, .17, .2)], .009, 'iron', 8, True).mesh('chair_stretcher')
    b = MB().box((.01, 0, .452), (.41, .42, .02), 'red_wood', .008)
    b.tube([(-.19, -.2, .445), (.2, -.2, .445), (.2, .2, .445), (-.19, .2, .445)], .011, 'iron', 8, True)
    for i in range(6): b.box((-.145 + i * .062, 0, .465), (.05, .4, .012), 'red_wood', .004)
    seat = b.mesh('chair_seat')
    b = MB()
    b.tube([(-.185, -.2, .44), (-.205, -.2, .7), (-.213, -.19, .84), (-.213, -.14, .886), (-.213, 0, .888), (-.213, .14, .886), (-.213, .19, .84), (-.205, .2, .7), (-.185, .2, .44)], .0115, 'iron', 8)
    for z in (.6, .69, .78): b.box((-.2 - (z - .6) * .03, 0, z), (.014, .385, .055), 'red_wood', .004)
    back = b.mesh('chair_back')
    legs = [MB().tube([(sx * .18, sy * .19, .445), (sx * (h - .013), sy * (h - .013), 0)], .0125, 'iron', 8).mesh(f'chair_leg_{sx}_{sy}') for sx in (-1, 1) for sy in (-1, 1)]
    place([('chair_01', -3.65, 5.6, .15, 0), ('chair_02', -2.35, 5.6, .15, pi), ('chair_03', 1.35, 5.6, .15, 0), ('chair_04', 2.65, 5.6, .15, pi)], ring,
          [('seat_1', seat, (0, 0, 0)), ('back_1', back, (0, 0, 0))] + [(f'leg_{i+1}', l, (0, 0, 0)) for i, l in enumerate(legs)])

def awning():
    P = obj('awning_01', None, (0, 6.4, 0)); w = 5 / 9
    for i in range(9):
        m = 'fabric_red' if i % 2 == 0 else 'fabric_cream'
        b = MB(); pr = [(.6, 3.4), (-.585, 3.09), (-.6, 3.06)]
        x0, x1 = -w / 2, w / 2
        for (y, z), (y2, z2) in zip(pr, pr[1:]):
            b.face([(x0, y, z), (x1, y, z), (x1, y2, z2), (x0, y2, z2)], m, (0, -.3, 1))
            b.face([(x0, y, z - .012), (x1, y, z - .012), (x1, y2 + .004, z2 - .012), (x0, y2 + .004, z2 - .012)], m, (0, .3, -1))
        n = 10
        arc = [(x0 + w * k / n, 2.97 - .07 * sin(pi * k / n)) for k in range(n + 1)]
        for y, d in ((-.6, -1), (-.592, 1)):
            for a, c in zip(arc, arc[1:]): b.face([(a[0], y, 3.06), (c[0], y, 3.06), (c[0], y, c[1]), (a[0], y, a[1])], m, (0, d, 0))
        obj(f'awning_01_stripe_{i+1}', b.mesh(f'awning_stripe_{i+1}'), (-2.5 + w * (i + .5), 0, 0), P)
    b = MB().tube([(-2.49, -.575, 3.06), (2.49, -.575, 3.06)], .017, 'iron', 8)
    for x in (-2.4, 2.4): b.tube([(x, .52, 2.93), (x, -.57, 3.05)], .014, 'iron', 8)
    obj('awning_01_arm_1', b.mesh('awning_arm'), (0, 0, 0), P)

def stairs():
    P = obj('stairs_01', None, (16, -6.55, 0))
    for i, (y, t) in enumerate(((.3, .3), (0, .45), (-.3, .6)), 1):
        obj(f'stairs_01_step_{i}', MB().box((0, 0, 0), (1.6, .3, t - .15), 'granite', .01).mesh(f'step_{i}'), (0, y, (t + .15) / 2), P)
    for i, s in enumerate((-1, 1), 1):
        b = MB(); x = 0
        b.tube([(x, .43, .95), (x, .40, 1.17), (x, .33, 1.22), (x, -.3, 1.535), (x, -.43, 1.54)], .02, 'iron', 10)
        for y, z0, z1 in ((.3, .3, 1.23), (0, .45, 1.38), (-.3, .6, 1.53)):
            b.tube([(x, y, z0 - .01), (x, y, z1)], .014, 'iron', 8); b.box((x, y, z0 + .006), (.06, .06, .012), 'iron')
        b.tube([(x, .3, .78), (x, -.3, 1.08)], .009, 'iron', 8)
        obj(f'stairs_01_handrail_{i}', b.mesh('handrail'), (s * .74, 0, 0), P)

def bicycle():
    P = obj('bicycle_01', None, (6.5, 6.5, .15)); W = [(-.55, 0, .33), (.55, 0, .33)]
    b = MB()
    t = np.linspace(0, 2 * pi, 49)[:-1]
    b.tube([(.314 * cos(a), 0, .314 * sin(a)) for a in t], .016, 'rubber', 8, True)
    b.tube([(.297 * cos(a), 0, .297 * sin(a)) for a in t], .010, 'steel', 6, True)
    wheel = b.mesh('bike_wheel', 80)
    spoke = MB().tube([(-.133, 0, 0), (.133, 0, 0)], .0024, 'steel', 5).mesh('bike_spoke')
    hub = MB().lathe([(.012, -.05), (.012, -.03), (.036, -.03), (.036, -.024), (.016, -.02), (.016, .02), (.036, .024), (.036, .03), (.012, .03), (.012, .05)], 'steel', n=16, axis='Y').mesh('bike_hub')
    k = 0
    for i, w in enumerate(W, 1):
        obj(f'bicycle_01_wheel_{i}', wheel, w, P); obj(f'bicycle_01_hub_{i}', hub, w, P)
        for j in range(12):
            k += 1; a = math.radians(15 + 30 * j)
            obj(f'bicycle_01_spoke_{k}', spoke, (w[0] + .17 * cos(a), 0, w[2] + .17 * sin(a)), P, (0, -a, 0))
    rear, front = Vector(W[0]), Vector(W[1])
    bb, st, hd, ht = Vector((-.12, 0, .29)), Vector((-.27, 0, .78)), Vector((.37, 0, .70)), Vector((.335, 0, .84))
    b = MB(); m = 'green_wood'
    b.tube([bb, st], .017, m, 12).tube([bb, hd], .019, m, 12).tube([st + (bb - st) * .06, ht + (hd - ht) * .2], .016, m, 12).tube([hd + (hd - ht) * .15, ht], .021, m, 12)
    for s in (-1, 1):
        y = Vector((0, s * .045, 0))
        b.tube([bb + y * .6, rear + y], .009, m, 8).tube([st + y * .3, rear + y], .008, m, 8)
        b.tube([hd + y + Vector((.005, 0, -.02)), hd + y + Vector((.05, 0, -.14)), front + y], .011, m, 8)
    b.box(hd + Vector((.006, 0, -.02)), (.04, .115, .03), m, .006)
    for w, a0, a1 in ((rear, .5, 3.0), (front, .75, 2.9)):  # mudguards
        b.tube([w + Vector((.345 * cos(a), 0, .345 * sin(a))) if 0 else w + Vector((.338 * cos(a), 0, .338 * sin(a))) for a in np.linspace(a0, a1, 14)], .008, m, 8)
    obj('bicycle_01_tubing_1', b.mesh('bike_frame', 50), (0, 0, 0), P)
    b = MB().tube([st, Vector((-.292, 0, .90))], .012, 'steel', 10)
    b.lathe([(.095, -.004), (.095, .004)], 'steel', bb + Vector((0, -.055, 0)), 28, 'Y').lathe([(.04, -.004), (.04, .004)], 'steel', rear + Vector((0, -.055, 0)), 16, 'Y')
    for s in (-1, 1):
        e = bb + Vector((s * .12, s * -.075, s * -.11))
        b.tube([bb + Vector((0, -s * .075, 0)), e], .009, 'steel', 8); b.box(e + Vector((0, -s * .05, 0)), (.085, .08, .022), 'rubber', .005)
    b.tube([bb + Vector((0, -.08, 0)), bb + Vector((0, .08, 0))], .015, 'steel', 10)
    for s in (-1, 1): b.tube([bb + Vector((0, -.055, s * .095)), rear + Vector((0, -.055, s * .04))], .005, 'iron', 6)
    b.tube([(-.2, .05, .27), (-.27, .17, .005)], .008, 'steel', 8)      # stand
    obj('bicycle_01_drivetrain_1', b.mesh('bike_drivetrain'), (0, 0, 0), P)
    b = MB(); L = [(-.135, .07, .0), (-.10, .085, .004), (-.03, .06, .0), (.04, .03, .0), (.10, .02, -.004), (.13, .012, -.012)]
    i0 = len(b.v)                                              # saddle loft
    for x, hw, dz in L:
        for a in np.linspace(0, 2 * pi, 13)[:-1]: b.v.append(Vector((x, hw * cos(a), dz + .028 * sin(a))))
    for i in range(len(L) - 1):
        for q in range(12):
            a, c = i0 + i * 12 + q, i0 + i * 12 + (q + 1) % 12
            b.f.append((a, a + 12, c + 12, c)); b.m.append(b.mi('red_wood'))
    b.f.append(tuple(range(i0, i0 + 12))); b.f.append(tuple(reversed(range(i0 + 60, i0 + 72)))); b.m += [0, 0]
    me = b.mesh('bike_saddle', 70); bm = bmesh.new(); bm.from_mesh(me); bmesh.ops.recalc_face_normals(bm, faces=bm.faces); bm.to_mesh(me); bm.free()
    obj('bicycle_01_saddle_1', me, (-.30, 0, .925), P)
    b = MB().tube([ht, (.32, 0, .95), (.36, 0, 1.0)], .013, 'steel', 10)
    y = [(.22, .29, 1.03), (.30, .27, 1.036), (.37, .2, 1.036), (.38, .1, 1.01), (.36, 0, 1.0), (.38, -.1, 1.01), (.37, -.2, 1.036), (.30, -.27, 1.036), (.22, -.29, 1.03)]
    b.tube(y, .011, 'steel', 10)
    for s in (-1, 1): b.tube([(.27, s * .278, 1.034), (.18, s * .296, 1.028)], .0165, 'red_wood', 10)
    b.ball((.43, 0, .93), (.04, .045, .045), 'headlight', 12, 6).tube([(.345, 0, .93), (.42, 0, .93)], .008, 'steel', 6)
    obj('bicycle_01_handlebar_1', b.mesh('bike_handlebar', 50), (0, 0, 0), P)

# ------------------------------------------------------------------ cars
CT = np.array([  # x, half width, bottom, top  (front is +X)
 (-2.09, .60, .40, .74), (-2.05, .73, .32, .85), (-1.94, .82, .25, .925), (-1.7, .875, .21, .955), (-1.35, .893, .2, .96), (-.6, .90, .2, .945),
 (.3, .90, .2, .925), (.9, .895, .2, .895), (1.35, .885, .2, .845), (1.7, .855, .21, .785), (1.92, .79, .25, .72), (2.04, .71, .31, .65), (2.09, .60, .38, .58)])
RT = [(0, .86), (.10, .955), (.25, .985), (.45, 1.0), (.62, 1.0), (.74, .985), (.85, .955), (.94, .89), (1, .76)]
def car_at(x): return [float(np.interp(x, CT[:, 0], CT[:, i])) for i in (1, 2, 3)]
def side_y(x, z):
    w, zb, zt = car_at(x); return w * float(np.interp((z - zb) / (zt - zb), [r[0] for r in RT], [r[1] for r in RT]))

def car_body(paint):
    b = MB(); b.mi(paint); b.mi('rubber')
    xs = sorted(set(np.round(np.concatenate([CT[:, 0], np.linspace(-1.9, 1.9, 24)]), 3)))
    rings = []
    for x in xs:
        # smooth the table slightly so highlights flow
        s = np.mean([car_at(np.clip(x + o, -2.09, 2.09)) for o in (-.06, 0, .06)], 0) if abs(x) < 1.85 else car_at(x)
        w, zb, zt = s
        half = [(w * f, zb + (zt - zb) * t) for t, f in RT] + [(w * .4, zt + .022)]
        ring = [(0, zb)] + half + [(0, zt + .03)] + [(-y, z) for y, z in reversed(half)]
        rings.append([(x, y, z) for y, z in ring])
    n = len(rings[0]); i0 = 0
    for r in rings: b.v += [Vector(p) for p in r]
    for i in range(len(rings) - 1):
        for k in range(n):
            a, c = i * n + k, i * n + (k + 1) % n
            b.f.append((a, c, c + n, a + n)); b.m.append(0)
    b.f.append(tuple(reversed(range(n)))); b.f.append(tuple(range((len(rings) - 1) * n, len(rings) * n))); b.m += [0, 0]
    me = b.mesh('car_shell', 40, merge=False)
    bm = bmesh.new(); bm.from_mesh(me); bmesh.ops.recalc_face_normals(bm, faces=bm.faces); bm.to_mesh(me); bm.free()
    o = obj('tmp_shell', me)
    c = MB(); c.mi(paint); c.mi('rubber')
    for x in (-1.35, 1.35):
        for s in (-1, 1): c.lathe([(.385, s * .84 - .24), (.385, s * .84 + .24)], 'rubber', (x, 0, .33), 40, 'Y')
    cm = c.mesh('car_cut')
    bm = bmesh.new(); bm.from_mesh(cm); bmesh.ops.recalc_face_normals(bm, faces=bm.faces); bm.to_mesh(cm); bm.free()
    co = obj('tmp_cut', cm)
    md = o.modifiers.new('b', 'BOOLEAN'); md.object = co; md.operation = 'DIFFERENCE'; md.solver = 'EXACT'
    bpy.context.view_layer.update()
    res = bpy.data.meshes.new_from_object(o.evaluated_get(bpy.context.evaluated_depsgraph_get()))
    bpy.data.objects.remove(o); bpy.data.objects.remove(co); bpy.data.meshes.remove(me); bpy.data.meshes.remove(cm)
    finish(res, 38); res.name = 'car_body'
    return res

GZ0, GZ1 = .86, 1.41
def gh(z):   # greenhouse section at height z: rear x, front x, half width
    t = (z - GZ0) / (GZ1 - GZ0)
    return -1.92 + .42 * t, 1.02 - .86 * t, .815 - .175 * t

def car(name, x, y, rot, paint):
    P = obj(name, None, (x, y, 0), rot=(0, 0, rot))
    obj(name + '_body_1', car_body(paint), (0, 0, 0), P)
    # cabin
    b = MB(); rings = []
    for z, ins, cr in ((GZ0, 0, .1), (GZ1, 0, .1), (1.45, .035, .11), (1.48, .11, .14), (1.495, .25, .2)):
        r, f, w = gh(min(z, GZ1)); r += ins; f -= ins; w -= ins * .8
        ring = []
        for sx, sy, a0 in ((1, 1, 0), (-1, 1, 1), (-1, -1, 2), (1, -1, 3)):
            cx, cy = (f - cr) if sx > 0 else (r + cr), sy * (w - cr)
            for q in range(5): a = (a0 + q / 4) * pi / 2; ring.append((cx + cr * cos(a), cy + cr * sin(a), z))
        rings.append(ring)
    n = 20
    for r in rings: b.v += [Vector(p) for p in r]
    for i in range(len(rings) - 1):
        for k in range(n):
            a, c = i * n + k, i * n + (k + 1) % n
            b.f.append((a, c, c + n, a + n)); b.m.append(b.mi(paint))
    b.f.append(tuple(range((len(rings) - 1) * n, len(rings) * n))); b.m.append(0)
    obj(name + '_cabin_1', b.mesh('car_cabin', 50), (0, 0, 0), P)
    # glazing
    b = MB()
    for s in (-1, 1):
        def pt(px, z): return (px, s * (gh(z)[2] + .004), z)
        zl, zh = .955, 1.375
        f0, f1, r0, r1 = gh(zl)[1] - .20, gh(zh)[1] - .10, gh(zl)[0] + .26, gh(zh)[0] + .20
        b.face([pt(-.235, zl), pt(f0, zl), pt(f0 - .03, zl + .05), pt(f1, zh), pt(-.235, zh)], 'glass', (0, s, 0))
        b.face([pt(r0, zl), pt(-.315, zl), pt(-.315, zh), pt(r1 + .06, zh), pt(r1, zh - .05), pt(r0 - .0, zl + .06)], 'glass', (0, s, 0))
    zl, zh = 1.0, 1.375
    b.face([(gh(zl)[0] - .005, -.64, zl), (gh(zl)[0] - .005, .64, zl), (gh(zh)[0] - .005, .54, zh), (gh(zh)[0] - .005, -.54, zh)], 'glass', (-1, 0, .3))
    obj(name + '_glazing_1', b.mesh('car_glazing'), (0, 0, 0), P)
    b = MB(); zl, zh = .925, 1.385
    fr = [Vector((gh(z)[1] + .006, yy, z)) for yy, z in ((-.70, zl), (.70, zl), (.565, zh), (-.565, zh))]
    b.face(fr, 'glass', (1, 0, 1))
    bk = [p + Vector((-.02, 0, -.012)) for p in fr]
    for i in range(4): b.face([fr[i], fr[(i+1) % 4], bk[(i+1) % 4], bk[i]], 'rubber', (fr[i] + fr[(i+1) % 4]) / 2 - sum(fr, Vector()) / 4)
    obj(name + '_windshield_1', b.mesh('car_windshield'), (0, 0, 0), P)
    # wheels
    b = MB()
    b.lathe([(.20, -.12), (.30, -.12), (.325, -.10), (.33, -.06), (.33, .06), (.325, .10), (.30, .12), (.20, .08)], 'rubber', n=28, axis='Y', caps=False)
    b.lathe([(.215, -.118), (.205, -.06), (.002, -.06)], 'iron', n=28, axis='Y', caps=False)
    b.lathe([(.225, -.121), (.205, -.121), (.200, -.09)], 'steel', n=28, axis='Y', caps=False)
    for k in range(5):
        for dd in (-.17, .17):
            a = k * 2 * pi / 5 + dd
            R = Matrix.Rotation(-a, 3, 'Y'); 
            b.box(R @ Vector((.125, -.092, 0)), (.18, .03, .032), 'steel', 0, R)
    b.lathe([(.045, -.118), (.055, -.112), (.055, -.06)], 'steel', n=16, axis='Y')
    b.lathe([(.002, .08), (.20, .08)], 'iron', n=28, axis='Y', caps=False)
    me = b.mesh('car_wheel', 40)
    bm = bmesh.new(); bm.from_mesh(me); bm.faces.ensure_lookup_table(); bm.to_mesh(me); bm.free()
    for i, (wx, wy) in enumerate(((-1.35, -.8), (1.35, -.8), (-1.35, .8), (1.35, .8)), 1):
        obj(f'{name}_wheel_{i}', me, (wx, wy, .33), P, (0, 0, 0 if wy < 0 else pi))
    # lights
    hl = MB().ball((0, 0, 0), (.125, .15, .075), 'headlight', 20, 10).mesh('car_headlight', 80)
    for i, s in enumerate((-1, 1), 1): obj(f'{name}_headlight_{i}', hl, (1.985, s * .565, .575), P, (0, 0, s * .45))
    b = MB()
    for s in (-1, 1): b.ball((-1.98, s * .66, .72), (.085, .13, .11), 'paint_red' if paint != 'paint_red' else 'fabric_red', 16, 8)
    b.box((2.075, 0, .575), (.05, .72, .10), 'iron', .01).box((2.085, 0, .58), (.05, .70, .012), 'steel')
    b.box((2.075, 0, .37), (.06, 1.02, .10), 'iron', .02)
    b.box((-2.075, 0, .40), (.05, 1.05, .12), 'iron', .02)
    b.box((2.11, 0, .46), (.012, .5, .1), 'white_paint').box((-2.10, 0, .60), (.012, .5, .1), 'white_paint')
    def strip(pts, w, m, off=.003):          # thin line following the body side
        for s in (-1, 1):
            for (x0, z0), (x1, z1) in zip(pts, pts[1:]):
                d = Vector((x1 - x0, 0, z1 - z0)).normalized() * 1; nx, nz = -d.z * w / 2, d.x * w / 2
                b.face([(px, s * (side_y(px, pz) + off), pz) for px, pz in ((x0 - nx, z0 - nz), (x1 - nx, z1 - nz), (x1 + nx, z1 + nz), (x0 + nx, z0 + nz))], m, (0, s, 0))
    zz = [.30, .38, .46, .53, .60, .66, .73, .80, .86]
    strip([(.72, z) for z in zz], .009, 'rubber'); strip([(-.275, z) for z in zz], .009, 'rubber')
    strip([(-.93 if z > .7 else -.93 + (0.7 - z) * .35, z) for z in zz], .009, 'rubber')
    strip([(px, .30) for px in np.linspace(-.80, .80, 9)], .009, 'rubber')
    strip([(px, .24) for px in np.linspace(-.92, .92, 9)], .06, 'rubber')
    for s in (-1, 1):
        for hx in (-.12, -.82): b.box((hx, s * (side_y(hx, .76) + .012), .76), (.17, .03, .028), 'steel', .008)
        b.ball((.66, s * .885, .985), (.06, .075, .055), paint, 14, 8)       # mirrors
        b.box((.66, s * .81, .955), (.05, .1, .025), 'rubber')
    obj(name + '_trim_1', b.mesh('car_trim', 40), (0, 0, 0), P)

# ------------------------------------------------------------------ build
ground()
for args in BUILD: building(*args)
lamps(); benches(); bins_bollards(); trees(); cafe(); awning(); stairs(); bicycle()
car('car_01', -10, -3, 0, 'paint_red')
car('car_02', 18, 3, pi, 'paint_blue')
for me in list(bpy.data.meshes):
    if me.users == 0: bpy.data.meshes.remove(me)
for m in list(bpy.data.materials):
    if m.users == 0: print('unused material', m.name); bpy.data.materials.remove(m)
bpy.context.view_layer.update()

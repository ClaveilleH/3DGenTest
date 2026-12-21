"""European city-centre street, generated from an empty file. Blender 4.5, headless.

North is +Y, Z is up, units are metres. Everything (meshes, textures) is created here.
"""
import math
import random

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree

random.seed(7)
PI = math.pi

# --------------------------------------------------------------------------- reset
bpy.ops.wm.read_factory_settings(use_empty=True)
for coll in (bpy.data.objects, bpy.data.meshes, bpy.data.materials, bpy.data.images,
             bpy.data.curves, bpy.data.cameras, bpy.data.lights, bpy.data.worlds):
    for block in list(coll):
        coll.remove(block)
SCENE = bpy.context.scene
SCENE.unit_settings.system = 'METRIC'
SCENE.unit_settings.scale_length = 1.0


# --------------------------------------------------------------------------- textures (numpy)
RNG = np.random.default_rng(11)


def noise(n, beta, lo=1, hi=None):
    """Tileable noise in -1..1 with a 1/f^beta spectrum."""
    f = np.fft.fftfreq(n) * n
    r = np.hypot(*np.meshgrid(f, f))
    amp = np.where(r >= lo, 1.0 / np.maximum(r, 1) ** beta, 0)
    if hi:
        amp = np.where(r <= hi, amp, 0)
    a = np.fft.ifft2(np.fft.fft2(RNG.standard_normal((n, n))) * amp).real
    return a / np.abs(a).max()


def to_srgb(c):
    c = np.clip(c, 0, 1)
    return np.where(c <= 0.0031308, c * 12.92, 1.055 * c ** (1 / 2.4) - 0.055)


def make_image(name, rgb, data=False):
    h, w = rgb.shape[:2]
    img = bpy.data.images.new(name, w, h, alpha=False, is_data=data)
    px = np.ones((h, w, 4), np.float32)
    px[..., :3] = rgb if data else to_srgb(rgb)
    img.pixels.foreach_set(px.ravel())
    img.update()
    img.pack()
    return img


def normal_image(name, height, metres):
    """height in metres, texture covers metres x metres."""
    n = height.shape[0]
    d = 2 * metres / n
    gx = (np.roll(height, -1, 1) - np.roll(height, 1, 1)) / d
    gy = (np.roll(height, -1, 0) - np.roll(height, 1, 0)) / d
    v = np.dstack([-gx, -gy, np.ones_like(gx)])
    v /= np.linalg.norm(v, axis=2, keepdims=True)
    # quantising keeps the PNG small in the .glb
    return make_image(name, np.round((v * 0.5 + 0.5) * 127) / 127, data=True)


def bond(n, cols, rows, joint_px, offset=0.5):
    """Running bond: returns (joint distance 0..1 ramp, random value per unit)."""
    y, x = np.mgrid[0:n, 0:n] + 0.5
    ch, cw = n / rows, n / cols
    r = (y // ch).astype(int)
    xs = (x + (r % 2) * cw * offset) % n
    c = (xs // cw).astype(int)
    dx = np.minimum(xs % cw, cw - xs % cw)
    dy = np.minimum(y % ch, ch - y % ch)
    ramp = np.clip(np.minimum(dx, dy) / joint_px, 0, 1)
    return ramp, RNG.random((rows, cols))[r, c]


def tint(base, factor):
    return np.array(base)[None, None, :] * factor[..., None]


def build_textures():
    t = {}
    n = 512
    # asphalt, 4 m tile
    fine, big = noise(n, 0.15, 40), noise(n, 1.6, 1, 24)
    t['asphalt_c'] = make_image('asphalt_color', tint((0.066, 0.067, 0.071), np.round((1 + 0.50 * fine + 0.16 * big) * 60) / 60))
    t['asphalt_n'] = normal_image('asphalt_normal', 0.004 * fine, 4)
    # paving slabs, 2.4 m tile, 0.6 x 0.4 slabs
    ramp, rnd = bond(n, 4, 6, 2.6)
    k = (0.86 + 0.24 * rnd + 0.07 * noise(n, 0.5, 8) + 0.10 * noise(n, 1.6, 1, 16)) * (0.50 + 0.50 * ramp)
    t['paving_c'] = make_image('paving_color', tint((0.36, 0.335, 0.295), np.round(k * 90) / 90))
    t['paving_n'] = normal_image('paving_normal', 0.006 * ramp + 0.002 * rnd, 2.4)
    # brick, 1 m tile, 0.25 x 0.0833 bricks
    ramp, rnd = bond(n, 4, 12, 5)
    t['brick_n'] = normal_image('brick_normal', 0.007 * ramp + 0.003 * rnd + 0.0006 * noise(n, 0.6, 6), 1)
    # stucco, 2 m tile
    t['stucco_n'] = normal_image('stucco_normal', 0.0065 * noise(256, 0.7, 6), 2)
    # clay roof tiles, 2 m tile
    y, x = np.mgrid[0:n, 0:n] / n
    rows, cols = 8, 10
    fy = (y * rows) % 1
    wave = np.abs(np.sin(PI * x * cols))
    rnd = RNG.random((rows, cols))[(y * rows).astype(int), (x * cols).astype(int)]
    k = (0.70 + 0.5 * rnd) * (0.45 + 0.55 * wave ** 0.6) * np.where(fy < 0.07, 0.55, 1.0)
    t['tile_c'] = make_image('tile_color', tint((0.40, 0.135, 0.065), np.round(k * 70) / 70))
    t['tile_n'] = normal_image('tile_normal', 0.045 * wave ** 0.7 + 0.03 * (1 - fy), 2)
    # window glass, 3 m tile: soft diagonal sky reflections
    y, x = np.mgrid[0:256, 0:256] / 256
    d = (x * 2 + y + 0.05 * noise(256, 1.8, 1, 8)) % 1
    band = np.exp(-((d - .35) / .10) ** 2) + .7 * np.exp(-((d - .60) / .035) ** 2)
    k = np.round((0.75 + 2.1 * band + .35 * noise(256, 1.8, 1, 8)) * 40) / 40
    t['glass_c'] = make_image('glass_color', tint((0.035, 0.050, 0.064), k))
    # wood grain, 1 m tile, grain along U
    g = noise(256, 0.9, 2)
    g = np.repeat(g[:, ::8], 8, axis=1)
    for _ in range(3):
        g = (g + np.roll(g, 4, 1) + np.roll(g, -4, 1)) / 3
    t['wood_c'] = make_image('wood_color', tint((0.30, 0.135, 0.050), np.round((1 + 0.75 * g) * 50) / 50))
    return t


TEX = build_textures()

# --------------------------------------------------------------------------- materials
MATS = {}
TILE = {}


def mat(key, color, rough=0.6, metal=0.0, emit=None, strength=0.0, alpha=1.0,
        cimg=None, nimg=None, nstr=1.0, tile=1.0, coat=0.0, spec=0.5, cull=False):
    m = bpy.data.materials.new(key)
    m.use_nodes = True
    nt = m.node_tree
    b = nt.nodes['Principled BSDF']
    b.inputs['Base Color'].default_value = (*color, 1)
    b.inputs['Roughness'].default_value = rough
    b.inputs['Metallic'].default_value = metal
    b.inputs['Specular IOR Level'].default_value = spec
    if coat:
        b.inputs['Coat Weight'].default_value = coat
        b.inputs['Coat Roughness'].default_value = 0.04
    if emit:
        b.inputs['Emission Color'].default_value = (*emit, 1)
        b.inputs['Emission Strength'].default_value = strength
    if alpha < 1:
        b.inputs['Alpha'].default_value = alpha
        m.surface_render_method = 'BLENDED'
    if cimg:
        n = nt.nodes.new('ShaderNodeTexImage')
        n.image = TEX[cimg]
        n.location = (-600, 200)
        nt.links.new(n.outputs['Color'], b.inputs['Base Color'])
    if nimg:
        n = nt.nodes.new('ShaderNodeTexImage')
        n.image = TEX[nimg]
        n.location = (-700, -200)
        nm = nt.nodes.new('ShaderNodeNormalMap')
        nm.location = (-300, -200)
        nm.inputs['Strength'].default_value = nstr
        nt.links.new(n.outputs['Color'], nm.inputs['Color'])
        nt.links.new(nm.outputs['Normal'], b.inputs['Normal'])
    m.diffuse_color = (*color, 1)
    MATS[key] = m
    TILE[key] = tile


OCHRE, CREAM, BRICK = (0.55, 0.33, 0.09), (0.72, 0.62, 0.42), (0.33, 0.07, 0.04)
SLATE, SAGE = (0.12, 0.18, 0.3), (0.2, 0.3, 0.18)
mat('wall_ochre', OCHRE, 0.88, nimg='stucco_n', tile=2)
mat('wall_cream', CREAM, 0.88, nimg='stucco_n', tile=2)
mat('wall_brick', BRICK, 0.82, nimg='brick_n', tile=1)
mat('wall_slate', SLATE, 0.85, nimg='stucco_n', tile=2)
mat('wall_sage', SAGE, 0.88, nimg='stucco_n', tile=2)
mat('stone', (0.60, 0.55, 0.46), 0.8, nimg='stucco_n', nstr=0.6, tile=1.2)
mat('plinth', (0.27, 0.255, 0.235), 0.85, nimg='stucco_n', nstr=1.0, tile=1.2)
mat('white_paint', (0.74, 0.73, 0.69), 0.45)
mat('glass', (0.035, 0.05, 0.062), 0.06, spec=0.9, cimg='glass_c', tile=3)
mat('curtain', (0.50, 0.48, 0.43), 0.22)
mat('lit_window', (0.8, 0.55, 0.25), 0.25, emit=(1.0, 0.62, 0.28), strength=1.1)
mat('shop_glass', (0.12, 0.16, 0.17), 0.04, alpha=0.12)
mat('shop_interior', (0.22, 0.105, 0.05), 0.8, emit=(1.0, 0.50, 0.20), strength=0.075)
mat('bread', (0.66, 0.31, 0.085), 0.6, emit=(0.9, 0.42, 0.11), strength=0.30)
mat('iron', (0.022, 0.024, 0.027), 0.42, metal=0.5)
mat('steel', (0.62, 0.63, 0.65), 0.28, metal=0.95)
mat('asphalt', (0.066, 0.067, 0.071), 0.9, cimg='asphalt_c', nimg='asphalt_n', nstr=0.8, tile=4)
mat('paving', (0.33, 0.31, 0.27), 0.82, cimg='paving_c', nimg='paving_n', tile=2.4)
mat('granite', (0.40, 0.395, 0.385), 0.75, nimg='stucco_n', nstr=0.6, tile=1)
mat('road_paint', (0.78, 0.78, 0.75), 0.65, nimg='asphalt_n', nstr=0.8, tile=4)
mat('wood', (0.30, 0.135, 0.05), 0.5, cimg='wood_c', tile=1)
mat('green_enamel', (0.022, 0.085, 0.05), 0.38)
mat('bark', (0.135, 0.092, 0.060), 0.95, nimg='stucco_n', nstr=2.0, tile=0.6)
mat('leaf_dark', (0.034, 0.080, 0.019), 0.85)
mat('leaf_mid', (0.065, 0.165, 0.026), 0.6)
mat('leaf_light', (0.150, 0.285, 0.045), 0.55)
mat('car_red', (0.42, 0.018, 0.016), 0.28, coat=1.0)
mat('car_blue', (0.035, 0.13, 0.30), 0.28, coat=1.0)
mat('rubber', (0.018, 0.018, 0.019), 0.75)
mat('headlight', (0.85, 0.88, 0.90), 0.08, emit=(1, 0.97, 0.9), strength=0.35)
mat('red_lens', (0.45, 0.01, 0.01), 0.15, emit=(1, 0.03, 0.02), strength=0.15)
mat('awning_red', (0.50, 0.030, 0.028), 0.8)
mat('awning_cream', (0.80, 0.74, 0.60), 0.8)
mat('roof_tile', (0.40, 0.135, 0.065), 0.85, cimg='tile_c', nimg='tile_n', tile=2)
mat('roof_zinc', (0.21, 0.235, 0.265), 0.45, metal=0.35)
mat('paint_burgundy', (0.150, 0.016, 0.020), 0.35)
mat('paint_navy', (0.020, 0.050, 0.110), 0.35)
mat('paint_shutter', (0.12, 0.23, 0.24), 0.55)
mat('gold', (0.95, 0.66, 0.22), 0.35, metal=0.35, emit=(1, 0.7, 0.25), strength=0.12)
mat('lamp_glow', (1.0, 0.9, 0.7), 0.4, emit=(1.0, 0.80, 0.50), strength=3.0)
assert len(MATS) <= 40, len(MATS)


# --------------------------------------------------------------------------- mesh builder
class MB:
    def __init__(self):
        self.v, self.f, self.m = [], [], []
        self.mats = []

    def mi(self, key):
        if key not in self.mats:
            self.mats.append(key)
        return self.mats.index(key)

    def add(self, verts, faces, key, M=None):
        o = len(self.v)
        vs = [Vector(p) for p in verts]
        if M is not None:
            vs = [M @ p for p in vs]
        self.v += [tuple(p) for p in vs]
        i = self.mi(key)
        for f in faces:
            self.f.append([a + o for a in f])
            self.m.append(i)

    def box(self, x0, x1, y0, y1, z0, z1, key, c=0.0, M=None):
        """Axis-aligned box, c = chamfer."""
        x0, x1 = min(x0, x1), max(x0, x1)
        y0, y1 = min(y0, y1), max(y0, y1)
        z0, z1 = min(z0, z1), max(z0, z1)
        if c <= 0:
            vs = [(x0, y0, z0), (x1, y0, z0), (x1, y1, z0), (x0, y1, z0),
                  (x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1)]
            fs = [(3, 2, 1, 0), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]
            return self.add(vs, fs, key, M)
        c = min(c, (x1 - x0) * .45, (y1 - y0) * .45, (z1 - z0) * .45)
        lo, hi = (x0, y0, z0), (x1, y1, z1)
        idx, vs = {}, []
        for sx in (0, 1):
            for sy in (0, 1):
                for sz in (0, 1):
                    s = (sx, sy, sz)
                    for ax in range(3):
                        p = [(hi[k] if s[k] else lo[k]) if k == ax else
                             (hi[k] - c if s[k] else lo[k] + c) for k in range(3)]
                        idx[s, ax] = len(vs)
                        vs.append(p)
        fs = []
        ctr = Vector([(lo[k] + hi[k]) / 2 for k in range(3)])

        def face(ids):
            ps = [Vector(vs[i]) for i in ids]
            n = (ps[1] - ps[0]).cross(ps[2] - ps[0])
            fc = sum(ps, Vector()) / len(ps) - ctr
            fs.append(ids if n.dot(fc) > 0 else ids[::-1])
        for ax in range(3):
            a, b = [k for k in range(3) if k != ax]
            for s in (0, 1):
                q = []
                for u, w in ((0, 0), (1, 0), (1, 1), (0, 1)):
                    t = [0, 0, 0]
                    t[ax], t[a], t[b] = s, u, w
                    q.append(idx[tuple(t), ax])
                face(q)
            # edges parallel to ax
            for u in (0, 1):
                for w in (0, 1):
                    t0, t1 = [0, 0, 0], [0, 0, 0]
                    t0[a] = t1[a] = u
                    t0[b] = t1[b] = w
                    t1[ax] = 1
                    t0, t1 = tuple(t0), tuple(t1)
                    face([idx[t0, a], idx[t1, a], idx[t1, b], idx[t0, b]])
        for sx in (0, 1):
            for sy in (0, 1):
                for sz in (0, 1):
                    face([idx[(sx, sy, sz), k] for k in range(3)])
        self.add(vs, fs, key, M)

    def lathe(self, prof, key, seg=24, M=None, cap0=True, cap1=True):
        """prof: (radius, z) from bottom to top, around Z. key: str or one key per band."""
        vs = []
        for r, z in prof:
            for i in range(seg):
                a = 2 * PI * i / seg
                vs.append((r * math.cos(a), r * math.sin(a), z))
        bands = [key] * (len(prof) - 1) if isinstance(key, str) else key
        o = len(self.v)
        self.add(vs, [], bands[0], M)
        for j in range(len(prof) - 1):
            mi = self.mi(bands[j])
            for i in range(seg):
                k = (i + 1) % seg
                self.f.append([o + j * seg + i, o + j * seg + k, o + (j + 1) * seg + k, o + (j + 1) * seg + i])
                self.m.append(mi)
        if cap0 and prof[0][0] > 1e-4:
            self.f.append([o + i for i in range(seg)][::-1])
            self.m.append(self.mi(bands[0]))
        if cap1 and prof[-1][0] > 1e-4:
            self.f.append([o + (len(prof) - 1) * seg + i for i in range(seg)])
            self.m.append(self.mi(bands[-1]))

    def tube(self, pts, r, key, seg=8, caps=True):
        """Tube along a polyline, r float or list."""
        pts = [Vector(p) for p in pts]
        rs = r if isinstance(r, (list, tuple)) else [r] * len(pts)
        vs, up = [], None
        for i, p in enumerate(pts):
            t = (pts[min(i + 1, len(pts) - 1)] - pts[max(i - 1, 0)]).normalized()
            if up is None:
                up = Vector((0, 0, 1)) if abs(t.z) < 0.9 else Vector((0, 1, 0))
            a = t.cross(up).normalized()
            b = a.cross(t).normalized()
            up = b
            for k in range(seg):
                q = 2 * PI * k / seg + PI / seg
                vs.append(p + a * (rs[i] * math.cos(q)) + b * (rs[i] * math.sin(q)))
        fs = []
        for i in range(len(pts) - 1):
            for k in range(seg):
                n = (k + 1) % seg
                fs.append((i * seg + k, i * seg + n, (i + 1) * seg + n, (i + 1) * seg + k))
        if caps:
            fs.append(tuple(range(seg))[::-1])
            fs.append(tuple((len(pts) - 1) * seg + k for k in range(seg)))
        self.add(vs, fs, key)

    def torus(self, R, r, key, seg=32, sub=8, M=None):
        vs, fs = [], []
        for i in range(seg):
            a = 2 * PI * i / seg
            for j in range(sub):
                b = 2 * PI * j / sub
                vs.append(((R + r * math.cos(b)) * math.cos(a), (R + r * math.cos(b)) * math.sin(a), r * math.sin(b)))
                n, k = (i + 1) % seg, (j + 1) % sub
                fs.append((i * sub + j, n * sub + j, n * sub + k, i * sub + k))
        self.add(vs, fs, key, M)

    def sphere(self, c, rad, key, seg=16, rings=8):
        rx, ry, rz = rad if isinstance(rad, (tuple, list)) else (rad,) * 3
        prof = [(max(math.cos(a), 1e-3), math.sin(a)) for a in [(-0.5 + i / rings) * PI for i in range(rings + 1)]]
        self.lathe(prof, key, seg, Matrix.Translation(c) @ Matrix.Diagonal((rx, ry, rz, 1)))

    def extrude_x(self, prof, x0, x1, key):
        """Closed (y, z) profile extruded along X."""
        n = len(prof)
        area = sum(prof[i][0] * prof[(i + 1) % n][1] - prof[(i + 1) % n][0] * prof[i][1] for i in range(n))
        if area < 0:
            prof = prof[::-1]
        vs = [(x0, y, z) for y, z in prof] + [(x1, y, z) for y, z in prof]
        fs = [(i, (i + 1) % n, n + (i + 1) % n, n + i) for i in range(n)]
        fs += [tuple(range(n))[::-1], tuple(range(n, 2 * n))]
        self.add(vs, fs, key)

    def grid(self, rows, key, flip=False):
        """rows: list of equal-length point lists."""
        n = len(rows[0])
        vs = [p for r in rows for p in r]
        fs = []
        for i in range(len(rows) - 1):
            for j in range(n - 1):
                q = (i * n + j, i * n + j + 1, (i + 1) * n + j + 1, (i + 1) * n + j)
                fs.append(q[::-1] if flip else q)
        self.add(vs, fs, key)

    def mesh(self, name, smooth=35, clean=False):
        me = bpy.data.meshes.new(name)
        me.from_pydata(self.v, [], self.f)
        for k in self.mats:
            me.materials.append(MATS[k])
        me.polygons.foreach_set('material_index', self.m)
        if clean:
            bm = bmesh.new()
            bm.from_mesh(me)
            bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=2e-4)
            bmesh.ops.dissolve_degenerate(bm, edges=bm.edges, dist=1e-5)
            bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
            bm.to_mesh(me)
            bm.free()
        # box-projected UVs in metres / tile size
        uv = me.uv_layers.new(name='UVMap').data
        for p in me.polygons:
            s = 1.0 / TILE[self.mats[p.material_index]]
            n = p.normal
            ax = max(range(3), key=lambda k: abs(n[k]) + (0.001 if k == 2 else 0))
            for li in p.loop_indices:
                c = me.vertices[me.loops[li].vertex_index].co
                if ax == 2:
                    q = (c.x, c.y)
                elif ax == 1:
                    q = (c.x if n.y < 0 else -c.x, c.z)
                else:
                    q = (c.y if n.x > 0 else -c.y, c.z)
                uv[li].uv = (q[0] * s, q[1] * s)
        if smooth:
            me.shade_smooth()
            me.set_sharp_from_angle(angle=math.radians(smooth))
        me.update()
        return me


def build(name, fn, *a, smooth=35, clean=False, **k):
    b = MB()
    fn(b, *a, **k)
    return b.mesh(name, smooth, clean)


def obj(name, data, loc=(0, 0, 0), rot=0.0, parent=None, scale=None):
    o = bpy.data.objects.new(name, data)
    SCENE.collection.objects.link(o)
    o.location = loc
    o.rotation_euler = rot if isinstance(rot, (tuple, list)) else (0, 0, rot)
    if scale:
        o.scale = scale
    if parent:
        o.parent = parent
    if data is None:
        o.empty_display_size = 0.3
    return o


def box_mesh(name, sx, sy, sz, key, c=0.0):
    b = MB()
    b.box(-sx / 2, sx / 2, -sy / 2, sy / 2, -sz / 2, sz / 2, key, c)
    return b.mesh(name)


# --------------------------------------------------------------------------- ground
def build_ground():
    b = MB()
    b.box(-30, 30, -4, 4, -0.25, 0, 'asphalt')
    obj('roadway', b.mesh('roadway'))

    def sidewalk(b):
        # paving, inner side towards the buildings (+Y local)
        b.box(-30, 30, -1.28, 1.5, -0.25, 0.15, 'paving')
        # granite kerb stones, 1 m long with fine joints
        b.box(-30, 30, -1.47, -1.28, -0.25, 0.135, 'plinth')
        for i in range(40):
            b.box(-30 + i * 1.5 + 0.004, -28.5 + i * 1.5 - 0.004, -1.5, -1.284, -0.2, 0.15, 'granite', 0.014)
    me = build('sidewalk', sidewalk)
    obj('sidewalk_N', me, (0, 5.5, 0))
    obj('sidewalk_S', me, (0, -5.5, 0), PI)

    dash = MB()
    dash.box(-1.5, 1.5, -0.075, 0.075, 0.001, 0.009, 'road_paint')
    dash = dash.mesh('marking_dash')
    for i in range(10):
        obj(f'marking_dash_{i + 1:02d}', dash, (-27 + 6 * i, 0, 0))
    st = MB()
    st.box(-1.5, 1.5, -0.25, 0.25, 0.001, 0.009, 'road_paint')
    st = st.mesh('crosswalk_stripe')
    for i in range(6):
        obj(f'crosswalk_stripe_{i + 1}', st, (12, -2.75 + 1.1 * i, 0))

    # surroundings outside the street itself, all below eye level at the ends
    b = MB()
    b.box(-110, 110, -90, 90, -.5, -.06, 'paving')
    b.box(-110, -30, -4, 4, -.3, -.005, 'asphalt')
    b.box(30, 110, -4, 4, -.3, -.005, 'asphalt')
    for q in (-1, 1):
        for x0, x1 in ((-110, -30), (30, 110)):
            b.box(x0, x1, q * 4.2, q * 7, -.3, .145, 'paving')
            b.box(x0, x1, q * 4, q * 4.2, -.3, .145, 'granite')
        b.box(-30, 30, q * 15, q * 23.8, -.1, -.03, 'leaf_dark')
        for i, x in enumerate(range(-24, 25, 12)):
            px = x - q * 1.4
            b.box(px - .5, px + .5, q * 15, q * 21.5, -.1, -.015, 'granite')
            if (i + (q > 0)) % 2 == 0:      # garden shed
                b.box(x + 2.6, x + 5.2, q * 21.2, q * 23.4, -.1, 2.1, 'wood')
                b.extrude_x([(q * 20.9, 2.05), (q * 22.3, 2.95), (q * 23.7, 2.05)], x + 2.4, x + 5.4, 'roof_tile')
                b.box(x + 3.4, x + 4.3, q * 21.15, q * 21.3, -.1, 1.85, 'paint_shutter')
            else:                            # raised beds
                for k in range(3):
                    b.box(x + 2 + k * 1.2, x + 2.9 + k * 1.2, q * 18.5, q * 22.5, -.1, .18, 'wood')
                    b.box(x + 2.06 + k * 1.2, x + 2.84 + k * 1.2, q * 18.56, q * 22.44, .1, .20 + .08 * k, ('bark', 'leaf_mid', 'leaf_light')[k])
        for x in range(-30, 31, 12):
            b.box(x - .12, x + .12, q * 13, q * 24, -.1, 1.7, 'stone')
            b.box(x - .17, x + .17, q * 13, q * 24.05, 1.7, 1.78, 'plinth')
        b.box(-30, 30, q * 23.8, q * 24, -.1, 1.7, 'stone')
        b.box(-30.05, 30.05, q * 23.75, q * 24.05, 1.7, 1.78, 'plinth')
    obj('surroundings', b.mesh('surroundings'))

    def gutter(b):
        for i in range(60):
            b.box(-30 + i + .008, -29 + i - .008, -0.125, 0.125, -0.02, 0.006, 'plinth')
    g = build('gutter', gutter)
    obj('gutter_N', g, (0, 3.87, 0))
    obj('gutter_S', g, (0, -3.87, 0))

    def drain(b):
        b.box(-.3, .3, -.13, .13, 0, .009, 'rubber')
        for i in range(9):
            b.box(-.29 + i * .0688, -.26 + i * .0688, -.125, .125, .005, .016, 'iron')
        b.box(-.3, .3, -.14, -.115, 0, .016, 'iron')
        b.box(-.3, .3, .115, .14, 0, .016, 'iron')
    d = build('drain', drain)
    for i, (x, y) in enumerate([(-22, 3.86), (-22, -3.86), (5, 3.86), (5, -3.86), (25, 3.86), (25, -3.86)]):
        obj(f'drain_{i + 1:02d}', d, (x, y, 0))

    def manhole(b):
        b.lathe([(.36, 0), (.36, .008), (.33, .008), (.33, .004), (.31, .004), (.31, .008)], 'iron', 32)
        for i in range(-3, 4):
            w = math.sqrt(.29 ** 2 - (i * .08) ** 2)
            b.box(-w, w, i * .08 - .018, i * .08 + .018, .006, .012, 'iron')
    mh = build('manhole', manhole)
    for i, (x, y) in enumerate([(-17.5, 1.3), (4.5, -1.4), (22.5, 1.2)]):
        obj(f'manhole_{i + 1:02d}', mh, (x, y, 0), 0.3 * i)

    # tactile paving on both sides of the crossing
    def tactile(b):
        b.box(-1.5, 1.5, -.2, .2, 0, .006, 'awning_cream')
        for i in range(24):
            for j in range(3):
                M = Matrix.Translation((-1.4375 + i * .125, -.13 + j * .13, .006))
                b.lathe([(.028, 0), (.016, .007)], 'awning_cream', 6, M, cap0=False)
    t = build('tactile', tactile)
    obj('tactile_N', t, (12, 4.5, .15))
    obj('tactile_S', t, (12, -4.5, .15))


# --------------------------------------------------------------------------- buildings
FACADE = {}


def wall_with_openings(b, W, D, H, openings, key):
    """Body: closed box whose front (y = 0) has recessed openings (x0, x1, z0, z1, depth)."""
    xs = sorted({-W / 2, W / 2, *[round(o[k], 4) for o in openings for k in (0, 1)]})
    zs = sorted({0.0, 4.0, H, *[round(o[k], 4) for o in openings for k in (2, 3)]})
    vs = [(x, 0, z) for z in zs for x in xs]
    n = len(xs)
    fs = []
    for j in range(len(zs) - 1):
        for i in range(n - 1):
            cx, cz = (xs[i] + xs[i + 1]) / 2, (zs[j] + zs[j + 1]) / 2
            if any(o[0] < cx < o[1] and o[2] < cz < o[3] for o in openings):
                continue
            fs.append((j * n + i, j * n + i + 1, (j + 1) * n + i + 1, (j + 1) * n + i))
    b.add(vs, fs, key)
    for x0, x1, z0, z1, d in openings:
        b.add([(x0, 0, z0), (x1, 0, z0), (x1, 0, z1), (x0, 0, z1), (x0, d, z0), (x1, d, z0), (x1, d, z1), (x0, d, z1)],
              [(0, 4, 5, 1), (1, 5, 6, 2), (2, 6, 7, 3), (3, 7, 4, 0), (4, 7, 6, 5)], key)
    h = W / 2
    b.add([(-h, 0, 0), (h, 0, 0), (h, D, 0), (-h, D, 0), (-h, 0, H), (h, 0, H), (h, D, H), (-h, D, H)],
          [(3, 2, 1, 0), (4, 5, 6, 7), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)], key)


def ring(b, w, h, t, y0, y1, key, bottom=True, c=0.0):
    """Rectangular ring, outer size w x h, band t, centred on the origin in XZ."""
    b.box(-w / 2, -w / 2 + t, y0, y1, -h / 2, h / 2, key, c)
    b.box(w / 2 - t, w / 2, y0, y1, -h / 2, h / 2, key, c)
    b.box(-w / 2 + t, w / 2 - t, y0, y1, h / 2 - t, h / 2, key)
    if bottom:
        b.box(-w / 2 + t, w / 2 - t, y0, y1, -h / 2, -h / 2 + t, key)


def window(b, variant, w=1.2, h=1.6, paint='white_paint'):
    """Casement window in the wall opening; curtains are painted on the pane itself."""
    y = 0.06
    hw, hh = w / 2 - .03, h / 2 - .03

    def pane(x0, x1, z0, z1, k, dy=0.0):
        b.add([(x0, y - dy, z0), (x1, y - dy, z0), (x1, y - dy, z1), (x0, y - dy, z1)], [(0, 1, 2, 3)], k)
    if variant == 'lit':
        pane(-hw, hw, -hh, hh, 'lit_window')
        for s in (-1, 1):
            pane(*sorted((s * hw, s * hw * .62)), -hh, hh, 'curtain', .003)
    else:
        pane(-hw, hw, -hh, hh, 'glass')
    if variant == 'curtain':
        for s in (-1, 1):   # gathered curtains, narrower at the tie
            pts = [(hw, -hh), (hw, hh), (hw * .34, hh), (hw * .42, hh * .4), (hw * .54, -hh * .2), (hw * .58, -hh)]
            q = [(s * a, y - .003, c) for a, c in pts]
            b.add(q, [tuple(range(6))[::-1 if s < 0 else 1]], 'curtain')
    elif variant == 'blind':
        pane(-hw, hw, hh * .05, hh, 'curtain', .003)
    ring(b, w, h, .055, .005, .07, paint)
    b.box(-.04, .04, 0, .06, -h / 2 + .05, h / 2 - .05, paint)
    z = h * .22
    b.box(-w / 2 + .05, w / 2 - .05, .01, .06, z - .025, z + .025, paint)


def shutter(b):
    """One open louvred leaf, 0.56 x 1.72."""
    k = 'paint_shutter'
    w, h, y0, y1 = .56, 1.72, -.055, -.012
    ring(b, w, h, .06, y0, y1, k)
    b.box(-w / 2 + .06, w / 2 - .06, y0, y1, -.04, .04, k)
    b.add([(-w / 2, -.016, -h / 2), (w / 2, -.016, -h / 2), (w / 2, -.016, h / 2), (-w / 2, -.016, h / 2)], [(0, 1, 2, 3)], k)
    for z0, z1 in ((-h / 2 + .06, -.04), (.04, h / 2 - .06)):
        n = 9
        for i in range(n):
            a, c = z0 + (z1 - z0) * i / n, z0 + (z1 - z0) * (i + 1) / n
            x = w / 2 - .06
            b.add([(-x, -.048, a), (x, -.048, a), (x, -.022, c), (-x, -.022, c)], [(0, 1, 2, 3)], k)


def door(b, w, h, paint, glazed):
    """Panelled door, origin at the middle of the sill."""
    top = h - .48
    b.box(-w / 2, w / 2, .05, .10, 0, h, paint)
    for x in (-w / 2, w / 2 - .07):
        b.box(x, x + .07, .0, .06, 0, h, 'white_paint' if glazed else paint)
    b.box(-w / 2 + .07, w / 2 - .07, 0, .06, h - .06, h, 'white_paint' if glazed else paint)
    b.box(-w / 2 + .07, w / 2 - .07, 0, .06, top, top + .06, 'white_paint' if glazed else paint)
    x = w / 2 - .07
    b.add([(-x, .045, top + .06), (x, .045, top + .06), (x, .045, h - .06), (-x, .045, h - .06)], [(0, 1, 2, 3)], 'glass')
    if glazed:
        b.add([(-x + .1, .045, .75), (x - .1, .045, .75), (x - .1, .045, top - .12), (-x + .1, .045, top - .12)], [(0, 1, 2, 3)], 'glass')
        b.box(-x + .1, x - .1, .03, .06, .18, .62, paint, .02)
    else:
        for s in (-1, 1):
            for z0, z1 in ((.12, .62), (.74, 1.34), (1.46, top - .10)):
                b.box(s * .05, s * (x - .06), .022, .06, z0, z1, paint, .025)
        b.box(-.012, .012, .03, .06, 0, top, 'iron')
    # handle + plate
    hx = -x + .06 if glazed else .09
    b.box(hx - .022, hx + .022, .02, .055, .92, 1.14, 'gold', .004)
    b.tube([(hx, .03, 1.03), (hx, -.025, 1.03), (hx + (.10 if glazed else .08), -.03, 1.03)], .011, 'gold', 6)


def cornice(b):
    prof = [(0, 0), (0, -.30), (-.06, -.30), (-.06, -.24), (-.10, -.22), (-.14, -.16), (-.24, -.12), (-.24, -.07), (-.30, -.05), (-.30, 0)]
    b.extrude_x(prof, -6.1, 6.1, 'stone')


def roof_tile(b, chim, wall):
    k = 'roof_tile'
    e, r = -.34, 2.1       # eave overhang, ridge height
    sl = r / (3 - e)
    end = r + .06 - 3.05 * sl
    b.extrude_x([(e, .06), (3, r + .06), (6.05, end), (6.05, 0), (e, 0)], -5.8, 5.8, k)
    for q in (-1, 1):      # party walls rising above the tiles
        b.extrude_x([(0, 0), (0, .06 - e * sl + .13), (3, r + .19), (6, end + .16), (6, 0)], q * 5.78 - .22 * (q < 0), q * 5.78 + .22 * (q > 0), wall)
        b.extrude_x([(-.03, .19 - e * sl - .03), (3, r + .19), (6.03, end + .15), (6.03, end + .20), (3, r + .25), (-.03, .25 - e * sl - .03)],
                    q * 5.76 - .26 * (q < 0), q * 5.76 + .26 * (q > 0), 'stone')
    b.extrude_x([(3 + .13 * math.cos(a), r + .05 + .11 * math.sin(a)) for a in [PI * i / 6 for i in range(7)]], -5.8, 5.8, k)
    # gutter
    g = [(-.40 + .075 * math.cos(a), .05 + .075 * math.sin(a)) for a in [PI + PI * i / 6 for i in range(7)]]
    b.extrude_x(g, -6.0, 6.0, 'roof_zinc')
    chimney(b, chim, 2.2, r + .75)


def chimney(b, x, y, top):
    b.box(x - .55, x + .55, y - .28, y + .28, 0, top, 'wall_brick')
    b.box(x - .61, x + .61, y - .34, y + .34, top - .02, top + .10, 'stone', .02)
    for i in (-1, 0, 1):
        b.lathe([(.10, top + .1), (.085, top + .38), (.115, top + .45), (.07, top + .45)], 'roof_tile', 8,
                Matrix.Translation((x + i * .33, y, 0)))


def roof_mansard(b, chim, wall):
    k = 'roof_zinc'
    prof = [(-.18, .0), (-.18, .10), (.05, .12), (.75, 1.95), (.68, 2.02), (.80, 2.10), (3, 2.55), (5.25, 2.10), (5.95, .12), (6.05, .10), (6.05, 0)]
    b.extrude_x(prof, -5.8, 5.8, k)
    for q in (-1, 1):      # party walls
        for pr, w, key in (([(0, 0), (0, .15), (.60, 2.12), (3, 2.68), (5.4, 2.18), (6, .15), (6, 0)], .22, wall),
                           ([(.56, 2.10), (3, 2.68), (5.44, 2.17), (5.44, 2.24), (3, 2.75), (.56, 2.18)], .25, 'stone')):
            b.extrude_x(pr, q * (6 - w) if q > 0 else -6.0, 6.0 if q > 0 else -6 + w, key)
    # standing seams
    for i in range(20):
        x = -5.51 + i * .58
        s = .016
        b.add([(x - s, .04, .12), (x + s, .04, .12), (x + s, .74, 1.95), (x - s, .74, 1.95),
               (x - s, .005, .135), (x + s, .005, .135), (x + s, .705, 1.965), (x - s, .705, 1.965)],
              [(4, 5, 6, 7), (0, 4, 7, 3), (5, 1, 2, 6)], k)
        b.add([(x - s, .8, 2.09), (x + s, .8, 2.09), (x + s, 3, 2.54), (x - s, 3, 2.54),
               (x - s, .8, 2.13), (x + s, .8, 2.13), (x + s, 3, 2.58), (x - s, 3, 2.58)],
              [(4, 5, 6, 7), (0, 4, 7, 3), (5, 1, 2, 6), (0, 1, 5, 4)], k)
        b.add([(x + s, 5.25, 2.13), (x - s, 5.25, 2.13), (x - s, 3, 2.58), (x + s, 3, 2.58),
               (x + s, 5.99, .14), (x - s, 5.99, .14)], [(0, 1, 2, 3), (4, 5, 1, 0)], k)
    chimney(b, chim, 3.3, 3.1)


def dormer(b, variant):
    """Dormer with a small window, origin at roof base, face at y = 0.08."""
    w, h = 1.12, 1.62
    b.box(-w / 2, w / 2, .10, 1.2, .12, h, 'roof_zinc')
    o = MB()
    window(o, variant, .82, 1.10)
    b_off = Matrix.Translation((0, .03, .87))
    base = len(b.v)
    b.v += [tuple(b_off @ Vector(p)) for p in o.v]
    for f, m in zip(o.f, o.m):
        b.f.append([i + base for i in f])
        b.m.append(b.mi(o.mats[m]))
    for s in (-1, 1):
        b.box(s * .41, s * .56, .0, .12, .12, h, 'white_paint')
    b.box(-.41, .41, .0, .12, 1.42, h, 'white_paint')
    b.box(-.62, .62, -.05, .12, .22, .32, 'white_paint', .01)
    # segmental hood
    arc = [(.68 * math.sin(a) / math.sin(.9), h + (math.cos(a) - math.cos(.9)) * .62) for a in [-.9 + 1.8 * i / 8 for i in range(9)]]
    vs = [(x, -.08, z) for x, z in arc] + [(x, 1.4, z) for x, z in arc]
    fs = [(i, i + 1, 10 + i, 9 + i) for i in range(8)] + [tuple(range(9))[::-1], (0, 9, 17, 8)]
    b.add(vs, [f[::-1] for f in fs[:8]] + [(8, 7, 6, 5, 4, 3, 2, 1, 0)][:0] + [tuple(range(9))], 'roof_zinc')
    b.box(-.68, .68, -.08, .5, h - .05, h + .005, 'white_paint')


def foliage_quads(b, n, sample, size, keys, rnd):
    """Kite-shaped leaves facing outward. sample() -> (position, outward normal)."""
    normals = []
    for _ in range(n):
        p, out = sample()
        p, out = Vector(p), Vector(out).normalized()
        d = (out + Vector([rnd.uniform(-.75, .75) for _ in range(3)])).normalized()
        a = d.cross(Vector([rnd.uniform(-1, 1) for _ in range(3)])).normalized()
        c = d.cross(a)
        L = size * rnd.uniform(.75, 1.25)
        W = L * .36
        q = [p - a * L * .5, p + c * W - a * L * .02 + d * L * .06, p + a * L * .5 - d * L * .05, p - c * W - a * L * .02 + d * L * .06]
        nrm = (q[1] - q[0]).cross(q[2] - q[0])
        if nrm.dot(out) < 0:
            q = q[::-1]
        b.add(q, [(0, 1, 2, 3)], rnd.choice(keys))
        normals += [tuple((out * 1.0 + d * .35).normalized())] * 4
    return normals


def planter(b):
    rnd = random.Random(3)
    b.box(-.52, .52, -.27, -.06, 0, .17, 'paint_shutter', .012)

    def s():
        x, y, z = rnd.uniform(-.52, .52), rnd.uniform(-.30, -.05), rnd.uniform(0, 1)
        return (x, y - .03 * z, .17 + .16 * z), (x * .4, -.5, .7)
    foliage_quads(b, 70, s, .12, ['leaf_mid', 'leaf_light', 'leaf_dark'], rnd)

    def s2():
        x = rnd.uniform(-.5, .5)
        return (x, rnd.uniform(-.34, -.10), rnd.uniform(.20, .37)), (0, -.8, .6)
    foliage_quads(b, 55, s2, .085, ['awning_red'], rnd)


def quoins(b, H):
    z, i = .78, 0
    while z + .36 < H - .3:
        if not (3.55 < z + .36 and z < 4.15):
            w = .52 if i % 2 else .34
            for s in (-1, 1):
                b.box(s * 5.985, s * (6 - w), -.035, .01, z, z + .36, 'stone')
        else:
            pass
        z += .385
        i += 1


def rear(b, H, n, gable):
    """Plain rear elevation (local y = 6) and, on the street ends, the free gable wall."""
    def opening(M, w, h):
        def q(x0, x1, z0, z1, y, key):
            b.add([(x0, y, z0), (x1, y, z0), (x1, y, z1), (x0, y, z1)], [(0, 1, 2, 3)], key, M)
        b.box(-w / 2 - .09, w / 2 + .09, -.04, .01, -h / 2 - .09, h / 2 + .09, 'stone', 0, M)
        b.box(-w / 2 - .14, w / 2 + .14, -.12, .01, -h / 2 - .16, -h / 2 - .07, 'stone', 0, M)
        q(-w / 2, w / 2, -h / 2, h / 2, -.045, 'white_paint')
        for s in (-1, 1):
            x0, x1 = sorted((s * .035, s * (w / 2 - .06)))
            q(x0, x1, -h / 2 + .06, h * .2, -.05, 'glass')
            q(x0, x1, h * .2 + .06, h / 2 - .06, -.05, 'glass')
    B = Matrix.Translation((0, 6, 0)) @ Matrix.Rotation(PI, 4, 'Z')
    for f in range(n + 1):
        z = 2.1 if f == 0 else 5.6 + 3 * (f - 1)
        for x in (-4.2, -1.4, 1.4, 4.2):
            if f or x != 1.4:
                opening(B @ Matrix.Translation((x, 0, z)), 1.05, 1.45)
        if gable:
            G = Matrix.Translation((6 * gable, 3, 0)) @ Matrix.Rotation(PI / 2 * gable, 4, 'Z')
            for x in (-1.3, 1.3):
                opening(G @ Matrix.Translation((x, 0, z)), .85, 1.35)
    b.box(.9, 1.9, -.05, .01, .1, 2.35, 'stone', 0, B)
    b.box(1.0, 1.8, -.07, .01, .1, 2.25, 'paint_shutter', 0, B)
    b.box(-6, 6, -.05, .01, -.2, .55, 'plinth', 0, B)
    b.box(-6, 6, -.06, .01, 3.95, 4.10, 'stone', 0, B)
    b.box(-6, 6, -.12, .01, H - .18, H, 'stone', 0, B)
    if gable:
        b.box(-3, 3, -.05, .01, -.2, .55, 'plinth', 0, G)
        b.box(-3.05, 3.05, -.06, .01, 3.95, 4.10, 'stone', 0, G)


def shared_facade():
    F = FACADE
    for v in ('plain', 'curtain', 'blind', 'lit'):
        F['win_' + v] = build('window_' + v, window, v)
        F['dormer_' + v] = build('dormer_' + v, dormer, v)
    F['frame'] = build('window_frame', lambda b: ring(b, 1.36, 1.76, .08, -.055, .02, 'stone'))
    F['frame_w'] = build('window_frame_white', lambda b: ring(b, 1.36, 1.76, .08, -.055, .02, 'white_paint'))
    F['sill'] = build('window_sill', lambda b: b.box(-.75, .75, -.16, .02, -.05, .05, 'stone'))
    F['cornice'] = build('cornice', cornice)
    F['shutter'] = build('shutter', shutter)
    F['planter'] = build('planter', planter)

    def hood(b):
        b.box(-.78, .78, -.10, 0, 0, .09, 'stone')
        b.box(-.86, .86, -.16, 0, .09, .16, 'stone')
    F['hood'] = build('window_hood', hood)

    def pediment(b):
        hood(b)
        b.add([(-.82, -.10, .16), (.82, -.10, .16), (0, -.10, .46), (-.82, 0, .16), (.82, 0, .16), (0, 0, .46)],
              [(0, 1, 2), (1, 4, 5, 2), (3, 0, 2, 5)], 'stone')
        for s in (-1, 1):
            b.add([(s * .90, -.17, .16), (0, -.17, .49), (0, -.17, .56), (s * .90, -.17, .225),
                   (s * .90, 0, .16), (0, 0, .49), (0, 0, .56), (s * .90, 0, .225)],
                  [f if s > 0 else f[::-1] for f in [(0, 3, 2, 1), (3, 7, 6, 2), (0, 1, 5, 4), (0, 4, 7, 3)]], 'stone')
    F['pediment'] = build('window_pediment', pediment)

    def lintel(b):     # flat arch in stone with a keystone
        n = 7
        for i in range(n):
            a0, a1 = -1 + 2 * i / n, -1 + 2 * (i + 1) / n
            e = .008
            key = i == n // 2
            y = -.07 if key else -.04
            h = .36 if key else .28
            q = [(a0 * .70 + e, 0), (a1 * .70 - e, 0), (a1 * .84 - e, h), (a0 * .84 + e, h)]
            b.add([(x, y, z) for x, z in q] + [(x, 0, z) for x, z in q],
                  [(0, 1, 2, 3), (0, 4, 5, 1), (1, 5, 6, 2), (2, 6, 7, 3), (3, 7, 4, 0)], 'stone')
    F['lintel'] = build('window_lintel', lintel)

    F['balcony'] = build('balcony_slab', lambda b: b.box(-.8, .8, -.3, .3, -.05, .05, 'stone', .012))

    def corbel(b):
        b.extrude_x([(0, 0), (-.42, 0), (-.40, -.07), (-.16, -.14), (-.08, -.32), (0, -.36)], -.06, .06, 'stone')
    F['corbel'] = build('balcony_corbel', corbel)

    F['baluster'] = build('baluster', lambda b: (b.tube([(0, 0, -.45), (0, 0, .45)], .012, 'iron', 8),
                                                 b.sphere((0, 0, 0), (.026, .026, .04), 'iron', 6, 4)))
    F['rail'] = build('balcony_rail', lambda b: b.box(-.8, .8, -.025, .025, -.02, .02, 'iron', .006))

    def returns(b):    # side returns of the guard rail + bottom rail, origin at slab centre
        for s in (-1, 1):
            b.box(s * .76, s * .80, -.25, .30, .95, .985, 'iron')
            b.box(s * .77, s * .79, -.25, .30, .12, .14, 'iron')
            for y in (-.245, -.07, .11):
                b.tube([(s * .78, y, .05), (s * .78, y, .95)], .012, 'iron', 6)
        b.box(-.78, .78, -.262, -.238, .12, .14, 'iron')
    F['returns'] = build('balcony_returns', returns)

    def grille(b):
        for i in range(8):
            b.tube([(-.52 + i * .1486, -.09, -.84), (-.52 + i * .1486, -.09, .84)], .010, 'iron', 6)
        for z in (-.7, 0, .7):
            b.box(-.62, .62, -.098, -.082, z - .015, z + .015, 'iron')
            for s in (-1, 1):
                b.box(s * .62, s * .60, -.09, 0, z - .012, z + .012, 'iron')
    F['grille'] = build('window_grille', grille)


def bay(b, w, h, paint):
    """Large ground-floor glazed bay, origin at bottom centre of the opening."""
    b.add([(-w / 2, .10, .5), (w / 2, .10, .5), (w / 2, .10, h), (-w / 2, .10, h)], [(0, 1, 2, 3)], 'glass')
    # half-height sheer curtain so that the pane does not read as a black hole
    b.add([(-w / 2, .097, .5), (w / 2, .097, .5), (w / 2, .097, 1.15), (-w / 2, .097, 1.15)], [(0, 1, 2, 3)], 'curtain')
    b.box(-w / 2, w / 2, .02, .12, 0, .5, paint)
    n = 3
    for i in range(n):
        x0 = -w / 2 + w * i / n
        b.box(x0 + .10, x0 + w / n - .10, -.005, .03, .10, .40, paint, .02)
    for i in range(n + 1):
        x = -w / 2 + .035 + (w - .07) * i / n
        b.box(x - .035, x + .035, .0, .12, 0, h, paint)
    b.box(-w / 2, w / 2, .0, .12, h - .07, h, paint)
    b.box(-w / 2, w / 2, .0, .12, h - .62, h - .56, paint)
    b.box(-w / 2, w / 2, -.03, .12, .47, .53, paint, .01)


def bay_surround(b, w, h, z0):
    for s in (-1, 1):
        b.box(s * w / 2, s * (w / 2 + .16), -.06, .01, z0, h, 'stone', .01)
    b.box(-w / 2 - .16, w / 2 + .16, -.06, .01, h, h + .18, 'stone', .01)
    b.box(-w / 2 - .22, w / 2 + .22, -.13, .01, h + .18, h + .25, 'stone', .01)
    b.box(-.11, .11, -.10, .01, h - .02, h + .19, 'stone', .015)


def text_mesh_obj(name, body, loc, size, parent):
    cu = bpy.data.curves.new(name, 'FONT')
    cu.body = body
    cu.align_x = 'CENTER'
    cu.align_y = 'BOTTOM_BASELINE'
    cu.size = size
    cu.extrude = .018
    cu.offset = .006
    cu.space_character = 1.12
    cu.resolution_u = 4
    cu.materials.append(MATS['gold'])
    return obj(name, cu, loc, (PI / 2, 0, 0), parent)


def shopfront(b, paint, s):
    """Painted timber shopfront; the main pane is centred on x = -1.5 s, a side pane at 1.6 s."""
    def bx(x0, x1, *a, **k):
        b.box(s * x0, s * x1, *a, **k)
    # posts and rails around the panes (-3.25..0.25 and 0.65..2.75), z 0.6..2.6
    for x0, x1 in ((-3.55, -3.25), (.25, .65), (2.9, 3.18)):
        bx(x0, x1, -.09, .02, .15, 3.0, paint, c=.012)
        bx(x0 + .06, x1 - .06, -.11, -.08, .75, 2.45, paint, c=.012)
        bx(x0 - .02, x1 + .02, -.12, 0, .15, .42, paint, c=.012)
        bx(x0 - .02, x1 + .02, -.12, 0, 2.62, 2.74, paint, c=.012)
    for x0, x1 in ((-3.25, .25), (.65, 2.9)):
        bx(x0, x1, -.05, .02, .15, .60, paint)
        n = 3 if x1 - x0 > 3 else 2
        for i in range(n):
            w = (x1 - x0) / n
            bx(x0 + i * w + .09, x0 + (i + 1) * w - .09, -.075, -.04, .24, .50, paint, c=.018)
        bx(x0, x1, -.13, .03, .56, .60, paint, c=.01)
        bx(x0, x1, -.09, .02, 2.6, 3.0, paint)
    # fascia and its moulding
    bx(-3.6, 3.23, -.10, .02, 3.42, 3.90, paint)
    bx(-3.66, 3.29, -.18, .02, 3.90, 3.96, paint, c=.012)
    bx(-3.66, 3.29, -.14, .02, 3.40, 3.425, paint, c=.008)
    bx(-3.55, 3.18, -.07, .02, 3.0, 3.41, paint)


def bakery_goods(b, s):
    rnd = random.Random(5)
    b.box(-3.25, .25, .06, .75, .52, .60, 'wood')
    for z in (.62, 1.18, 1.72):
        if z > .7:
            b.box(-3.2, .2, .45, .85, z - .03, z, 'wood')
        x = -3.1
        while x < .02:
            t = rnd.random()
            y = .32 if z < .7 else .62
            if t < .45:       # loaf
                b.sphere((x + .13, y, z + .07), (.14, .11, .085), 'bread', 8, 5)
                x += .32
            elif t < .75:     # bun pile
                for dx, dz in ((0, 0), (.13, 0), (.065, .085)):
                    b.sphere((x + .07 + dx, y, z + .045 + dz), (.07, .07, .052), 'bread', 6, 4)
                x += .31
            else:             # baguettes standing in a basket
                b.box(x, x + .24, y - .1, y + .1, z, z + .16, 'wood', .01)
                for i in range(4):
                    b.tube([(x + .04 + i * .053, y, z + .05), (x + .035 + i * .058, y + .03, z + .42)], [.03, .024], 'bread', 5)
                x += .33


def book_goods(b, s):
    rnd = random.Random(8)
    cols = ['paint_burgundy', 'paint_navy', 'green_enamel', 'awning_cream', 'awning_red', 'gold', 'wall_ochre', 'paint_shutter', 'white_paint']
    b.box(-.25, 3.25, .06, .85, .52, .60, 'wood')
    for z in (.60, 1.12, 1.62, 2.12):
        if z > .7:
            b.box(-.2, 3.2, .45, .85, z - .03, z, 'wood')
        x = -.15
        while x < 3.1:
            if z < .7:        # face-out books on the display table
                w = rnd.uniform(.17, .24)
                M = Matrix.Translation((x + w / 2, .28, z)) @ Matrix.Rotation(-.28, 4, 'X')
                b.box(-w / 2, w / 2, -.015, .015, 0, w * 1.4, rnd.choice(cols), 0, M)
                b.box(-w * .3, w * .3, -.018, -.014, w * .9, w * 1.1, 'awning_cream', 0, M)
                x += w + .07
            else:
                w, h = rnd.uniform(.03, .065), rnd.uniform(.25, .38)
                if rnd.random() < .06:
                    x += .12
                b.box(x, x + w, .50, .70, z, z + h, rnd.choice(cols))
                x += w + .003


BUILDINGS = {
    # name: cx, side, H, floors, wall, door paint, frame, extras
    'N1': dict(x=-24, s=1, n=2, wall='wall_ochre', door='green_enamel', deco='shutter', planters=True, roof='tile', ground='win'),
    'N2': dict(x=-12, s=1, n=3, wall='wall_cream', door='paint_navy', deco='hood', roof='mansard', ground='bay', balcony=True),
    'N3': dict(x=0, s=1, n=2, wall='wall_brick', door='paint_burgundy', deco='lintel', roof='tile', ground='shop', shop='paint_burgundy', sign='BOULANGERIE'),
    'N4': dict(x=12, s=1, n=4, wall='wall_slate', door='paint_burgundy', deco='pediment', roof='mansard', ground='bay'),
    'N5': dict(x=24, s=1, n=3, wall='wall_sage', door='wood', deco='shutter', roof='tile', ground='grille'),
    'S1': dict(x=-24, s=-1, n=3, wall='wall_brick', door='green_enamel', deco='lintel', roof='mansard', ground='grille', quoins=True),
    'S2': dict(x=-12, s=-1, n=2, wall='wall_slate', door='paint_navy', deco='hood', roof='tile', ground='shop', shop='green_enamel', sign='LIBRAIRIE'),
    'S3': dict(x=0, s=-1, n=4, wall='wall_cream', door='green_enamel', deco='pediment', roof='mansard', ground='bay', balcony=True, quoins=True),
    'S4': dict(x=12, s=-1, n=2, wall='wall_sage', door='paint_burgundy', deco='hood', planters=True, roof='tile', ground='win', sill=.6),
    'S5': dict(x=24, s=-1, n=3, wall='wall_ochre', door='paint_navy', deco='shutter', roof='tile', ground='win'),
}


def build_building(code, B):
    F = FACADE
    rnd = random.Random(code)
    s, n = B['s'], B['n']
    H = 4 + 3 * n
    name = f'building_{code}'
    # local frame: facade in the plane y = 0, outside is -Y; the south side is turned by 180 degrees
    root = obj(name, None, (B['x'], 7 * s, 0), 0 if s > 0 else PI)

    def part(p, me, x=0, y=0, z=0):
        return obj(f'{name}_{p}', me, (x, y, z), 0, root)

    sill = B.get('sill', .15)
    dw, dh = 1.2, 2.45
    dx = 4 * s
    openings = [(dx - dw / 2, dx + dw / 2, sill, sill + dh, .22)]
    wins = [(s * x, 5.6 + 3 * f) for f in range(n) for x in (-4.5, -1.5, 1.5, 4.5)]
    openings += [(x - .6, x + .6, z - .8, z + .8, .2) for x, z in wins]
    g = B['ground']
    plinth_gaps = [(dx - .78, dx + .78)]
    gw = []
    if g in ('win', 'grille'):
        gw = [s * -4.5, s * -1.5, s * 1.35]
        openings += [(x - .6, x + .6, 1.3, 2.9, .2) for x in gw]
    elif g == 'bay':
        gw = [s * -3.9, s * -.25]
        openings += [(x - 1.35, x + 1.35, .15, 2.95, .2) for x in gw]
        plinth_gaps += [(x - 1.52, x + 1.52) for x in gw]
    else:
        openings += [(*sorted((s * -3.25, s * .25)), .6, 2.6, .95), (*sorted((s * .65, s * 2.9)), .6, 2.6, .2)]
        plinth_gaps += [tuple(sorted((s * -3.6, s * 3.22)))]
    part('body', build(f'{name}_body', wall_with_openings, 12, 6, H, openings, B['wall'], smooth=0))

    # windows, frames, sills
    white = B['deco'] == 'shutter'
    for i, (x, z) in enumerate(wins, 1):
        v = rnd.choices(['plain', 'curtain', 'blind', 'lit'], [4, 5, 2, 1])[0]
        part(f'window_{i}', F['win_' + v], x, 0, z)
        part(f'frame_{i}', F['frame_w' if white else 'frame'], x, 0, z)
        part(f'sill_{i}', F['sill'], x, 0, z - .86)
        if B['deco'] == 'shutter':
            part(f'shutter_{2 * i - 1}', F['shutter'], x - .98, 0, z)
            part(f'shutter_{2 * i}', F['shutter'], x + .98, 0, z)
        elif B['deco'] == 'pediment' and z > 6:
            part(f'hood_{i}', F['hood'], x, 0, z + .92)
        else:
            part(f'hood_{i}', F[B['deco']], x, 0, z + (.88 if B['deco'] == 'lintel' else .92))
        if B.get('planters') and z < 6:
            part(f'planter_{i}', F['planter'], x, 0, z - .81)
    part('cornice_1', F['cornice'], 0, 0, H)

    # door and its stone surround
    kind = f"door_{B['door']}_{g == 'shop'}"
    if kind not in F:
        F[kind] = build(kind, door, dw, dh, B['door'], g == 'shop')
    part('door_1', F[kind], dx, 0, sill)

    def surround(b):
        for q in (-1, 1):
            b.box(q * .6, q * .78, -.07, .01, sill, sill + dh + .0, 'stone', .012)
            b.box(q * .58, q * .80, -.09, .01, sill, sill + .3, 'stone', .012)
        b.box(-.78, .78, -.07, .01, sill + dh, sill + dh + .18, 'stone', .012)
        b.box(-.88, .88, -.17, .01, sill + dh + .18, sill + dh + .26, 'stone', .012)
        b.box(-.10, .10, -.11, .01, sill + dh - .03, sill + dh + .20, 'stone', .015)
        if sill < .2:
            b.box(-.66, .66, -.10, .22, .10, .19, 'granite', .012)
        else:
            b.box(-.8, .8, -.012, .22, .15, sill + .004, 'granite')
    part('surround_1', build(f'{name}_surround', surround), dx)

    # ground-floor openings
    if g in ('win', 'grille'):
        for i, x in enumerate(gw, 1):
            part(f'groundpane_{i}', F['win_' + ('curtain' if i % 2 else 'blind')], x, 0, 2.1)
            part(f'groundtrim_{i}', F['frame_w' if white else 'frame'], x, 0, 2.1)
            part(f'groundledge_{i}', F['sill'], x, 0, 1.24)
            if g == 'grille':
                part(f'grille_{i}', F['grille'], x, 0, 2.1)
            part(f'groundhood_{i}', F['hood' if B['deco'] != 'lintel' else 'lintel'], x, 0, 3.02 if B['deco'] != 'lintel' else 2.98)
    elif g == 'bay':
        me = build(f'{name}_bay', bay, 2.7, 2.8, B['door'])
        sr = build(f'{name}_baytrim', bay_surround, 2.7, 2.8, 0)
        for i, x in enumerate(gw, 1):
            part(f'bay_{i}', me, x, 0, .15)
            part(f'baytrim_{i}', sr, x, 0, .15)
    else:
        part('shopfront_1', build(f'{name}_shopfront', shopfront, B['shop'], s))

        def pane(b):
            b.box(-1.75, 1.75, -.012, .012, -1, 1, 'shop_glass')
        part('shopwindow_1', build(f'{name}_shopwindow', pane), s * -1.5, .0, 1.6)

        def side_pane(b):
            x0, x1 = sorted((s * .65, s * 2.9))
            b.add([(x0, .05, .6), (x1, .05, .6), (x1, .05, 2.6), (x0, .05, 2.6)], [(0, 1, 2, 3)], 'glass')
            b.add([(x0, .046, .6), (x1, .046, .6), (x1, .046, 1.3), (x0, .046, 1.3)], [(0, 1, 2, 3)], 'curtain')
            xm = (x0 + x1) / 2
            b.box(xm - .03, xm + .03, 0, .06, .6, 2.6, B['shop'])
            b.box(x0, x1, 0, .06, 1.28, 1.33, B['shop'])
        part('sidepane_1', build(f'{name}_sidepane', side_pane))

        def interior(b):   # lining of the display recess, open to the street
            x0, x1 = sorted((s * -3.248, s * .248))
            y0, y1, z0, z1 = .0, .93, .602, 2.598
            b.add([(x0, y0, z0), (x1, y0, z0), (x1, y0, z1), (x0, y0, z1), (x0, y1, z0), (x1, y1, z0), (x1, y1, z1), (x0, y1, z1)],
                  [(0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7), (4, 5, 6, 7)], 'shop_interior')
            (bakery_goods if code == 'N3' else book_goods)(b, s)
        part('display_1', build(f'{name}_display', interior))
        text_mesh_obj(f'{name}_sign_text', B['sign'], (-.18 * s, -.118, 3.50), .46, root)

    # balconies
    if B.get('balcony'):
        k = 0
        for j, x in enumerate((-1.5, 1.5), 1):
            part(f'balcony_{j}', F['balcony'], s * x, -.30, 7.65)
            part(f'rail_{j}', F['rail'], s * x, -.55, 8.62)
            part(f'guard_{j}', F['returns'], s * x, -.30, 7.65)
            for q in (-.55, .55):
                part(f'corbel_{2 * j - (q < 0)}', F['corbel'], s * x + q, 0, 7.60)
            for i in range(8):
                k += 1
                part(f'baluster_{k}', F['baluster'], s * (x - .7 + .2 * i), -.55, 8.15)

    # plinth, string course, quoins, downpipe
    def trims(b):
        x = -6.0
        for a, c in sorted(plinth_gaps) + [(6.0, 6.0)]:
            if a - x > .05:
                b.box(x, a, -.06, .01, .10, .72, 'plinth', .015)
                b.box(x, a, -.075, .01, .72, .78, 'stone', .01)
            x = max(x, c)
        b.box(-6, 6, -.10, .01, 3.98, 4.10, 'stone', .015)
        b.box(-6, 6, -.05, .01, 4.10, 4.18, 'stone', .01)
        if B.get('quoins'):
            quoins(b, H)
    part('trim_1', build(f'{name}_trim', trims))

    def pipe(b):
        x = 5.86
        b.tube([(x, -.11, .2), (x, -.11, 3.8), (x, -.19, 3.95), (x, -.19, 4.2), (x, -.11, 4.35), (x, -.11, H - .55), (x, -.38, H - .22), (x, -.40, H)],
               .045, 'roof_zinc', 10)
        for z in (.9, 2.6, 5.2, H - 1.2):
            b.box(x - .06, x + .06, -.16, .0, z, z + .04, 'iron')
    part('downpipe_1', build(f'{name}_downpipe', pipe))

    gable = {'N1': -1, 'N5': 1, 'S1': 1, 'S5': -1}.get(code, 0)
    part('rear_1', build(f'{name}_rear', rear, H, n, gable, smooth=0))

    # roof
    chim = rnd.choice((-4.6, 4.2))
    part('roof_1', build(f'{name}_roof', roof_mansard if B['roof'] == 'mansard' else roof_tile, chim, B['wall'], smooth=30), 0, 0, H)
    if B['roof'] == 'mansard':
        for i, x in enumerate((-4.5, -1.5, 1.5, 4.5), 1):
            part(f'dormer_{i}', F['dormer_' + rnd.choice(['plain', 'curtain', 'blind'])], x, 0, H)


# --------------------------------------------------------------------------- street furniture
def build_lamps():
    def pole(b):
        b.lathe([(.10, 0), (.10, .10), (.085, .13), (.085, .55), (.095, .60), (.06, .70), (.050, .80),
                 (.042, 2.4), (.055, 2.42), (.055, 2.47), (.040, 2.50), (.034, 3.55), (.050, 3.57), (.050, 3.63),
                 (.030, 3.68), (.026, 3.84), (.045, 3.90), (.003, 4.0)], 'iron', 24)

    def arm(b):
        pts = [(0, 0, 3.52)]
        for i in range(11):
            a = PI * i / 10
            pts.append((0, -.365 + .365 * math.cos(a), 3.60 + .24 * math.sin(a)))
        pts.append((0, -.73, 3.56))
        b.tube(pts, .021, 'iron', 10)
        sc = [(0, -.03 - .15 * t - .06 * math.sin(3 * t), 3.38 + .30 * t) for t in [i / 8 for i in range(9)]]
        b.tube(sc, .011, 'iron', 6)

    def head(b):
        M = Matrix.Translation((0, 0, 0))
        b.lathe([(.03, .62), (.05, .60), (.055, .55), (.15, .46), (.17, .42), (.17, .395), (.155, .39)][::-1], 'iron', 16, M)
        b.lathe([(.07, .10), (.10, .13), (.135, .24), (.15, .39)], 'lamp_glow', 16, M)
        b.lathe([(.0015, .03), (.02, .05), (.025, .07), (.075, .085), (.075, .11)], 'iron', 16, M)
        for i in range(6):
            a = 2 * PI * i / 6
            c, s = math.cos(a), math.sin(a)
            b.tube([(.075 * c, .075 * s, .10), (.107 * c, .107 * s, .13), (.142 * c, .142 * s, .24), (.158 * c, .158 * s, .40)], .008, 'iron', 5)
    mp, ma, mh = build('lamp_pole', pole), build('lamp_arm', arm), build('lamp_head', head)
    for i, (x, y) in enumerate([(-20, 4.5), (-20, -4.5), (0, 4.5), (0, -4.5), (20, 4.5), (20, -4.5)], 1):
        n = f'lamp_{i:02d}'
        r = obj(n, None, (x, y, .15), 0 if y > 0 else PI)
        obj(n + '_pole_1', mp, (0, .40, 0), 0, r)
        obj(n + '_arm_1', ma, (0, .40, 0), 0, r)
        obj(n + '_head_1', mh, (0, -.33, 2.98), 0, r)


def build_benches():
    # local: front is -Y, box 1.8 x 0.6 x 0.9
    slat = box_mesh('bench_slat', 1.8, .112, .035, 'wood', .008)
    pos = [((0, -.215, .435), 0), ((0, -.070, .428), 0), ((0, .075, .420), 0), ((0, .205, .60), 1.30), ((0, .253, .80), 1.30)]

    def leg(b):
        for y0, y1, z0, z1 in ((-.24, -.27, 0, .40), (.12, .20, 0, .40)):
            b.tube([(0, y1, .012), (0, y1 * .93, .10), (0, y0, .28), (0, y0, .40)], [.026, .020, .019, .022], 'iron', 8)
        b.box(-.022, .022, -.28, .15, .385, .412, 'iron', .006)
        b.tube([(0, .14, .39), (0, .20, .52), (0, .275, .885)], [.022, .019, .015], 'iron', 8)
        b.tube([(0, -.24, .16), (0, 0, .25), (0, .17, .16)], .013, 'iron', 6)
        for y in (-.27, .20):
            b.box(-.035, .035, y - .03, y + .03, 0, .015, 'iron')

    def arm(b):
        b.tube([(0, .225, .64), (0, .10, .665), (0, -.12, .66), (0, -.245, .635), (0, -.275, .59), (0, -.265, .53), (0, -.245, .40)], .017, 'iron', 8)
    ml, ma = build('bench_leg', leg), build('bench_armrest', arm)
    for i, (x, y) in enumerate([(-18, 6.3), (8, -6.3), (22, 6.3)], 1):
        n = f'bench_{i:02d}'
        r = obj(n, None, (x, y, .15), 0 if y > 0 else PI)
        for j, (p, a) in enumerate(pos, 1):
            obj(f'{n}_slat_{j}', slat, p, (a, 0, 0), r)
        for j, q in enumerate((-.72, .72), 1):
            obj(f'{n}_leg_{j}', ml, (q, 0, 0), 0, r)
            obj(f'{n}_armrest_{j}', ma, (q, 0, 0), 0, r)


def build_bins():
    def body(b):
        b.lathe([(.20, 0), (.21, .03), (.21, .06), (.235, .07), (.235, .10), (.225, .11), (.232, .74), (.25, .75), (.25, .80), (.235, .81), (.215, .81), (.21, .72)],
                ['iron'] * 5 + ['green_enamel'] + ['iron'] * 5, 32, cap1=True)
        for i in range(20):     # vertical ribs
            a = 2 * PI * i / 20
            M = Matrix.Rotation(a, 4, 'Z')
            b.box(.222, .243, -.014, .014, .10, .75, 'green_enamel', 0, M)

    def lid(b):
        for i in range(4):
            a = PI / 4 + PI / 2 * i
            b.tube([(.215 * math.cos(a), .215 * math.sin(a), -.01), (.215 * math.cos(a), .215 * math.sin(a), .07)], .012, 'iron', 6)
        b.lathe([(.22, .062), (.245, .065), (.245, .085), (.20, .125), (.12, .155), (.04, .168), (.03, .18), (.002, .19)], 'green_enamel', 24)
    mb, ml = build('bin_body', body), build('bin_lid', lid)
    for i, (x, y) in enumerate([(-16, 6.4), (10.2, -6.4), (-4, -4.6), (24, 6.4)], 1):
        o = obj(f'bin_{i:02d}', mb, (x, y, .15))
        obj(f'bin_{i:02d}_lid_1', ml, (0, 0, .81), 0, o)


def build_bollards():
    def f(b):
        b.lathe([(.075, 0), (.075, .05), (.058, .08), (.055, .60), (.055, .70), (.066, .715), (.066, .735), (.050, .75),
                 (.064, .81), (.055, .87), (.002, .90)],
                ['iron'] * 3 + ['white_paint'] + ['iron'] * 6, 24)
    me = build('bollard', f)
    for i in range(8):
        obj(f'bollard_{i + 1:02d}', me, ((9, 10, 14, 15)[i // 2], 4.25 if i % 2 == 0 else -4.25, .15))


CLUMPS = [  # centre, radii
    ((.80, .20, 2.92), (.68, .68, .56)),
    ((-.22, .84, 3.12), (.68, .64, .55)),
    ((-.84, -.16, 2.86), (.64, .68, .54)),
    ((.18, -.84, 3.04), (.68, .64, .54)),
    ((.52, -.36, 3.92), (.60, .60, .50)),
    ((-.50, .30, 3.98), (.60, .60, .50)),
    ((.03, .04, 4.52), (.56, .56, .46)),
]


def build_trees():
    def trunk(b):
        b.lathe([(.155, 0), (.125, .10), (.105, .35), (.095, 1.2), (.085, 2.2), (.068, 2.9), (.045, 3.6), (.025, 4.35)], 'bark', 24)

    def branch(b, i):
        c = Vector(CLUMPS[i][0])
        z0 = (1.95, 2.15, 1.85, 2.05)[i]
        a = Vector((0, 0, z0))
        mid = Vector((c.x * .45, c.y * .45, z0 + (c.z - z0) * .34))
        b.tube([a, mid, Vector((c.x * .8, c.y * .8, z0 + (c.z - z0) * .72)), c], [.055, .042, .030, .014], 'bark', 8)
        up = {0: 4, 2: 5}.get(i)
        if up:                 # fork that carries an upper clump
            u = Vector(CLUMPS[up][0])
            b.tube([mid, mid.lerp(u, .45) + Vector((0, 0, .10)), u], [.034, .026, .012], 'bark', 8)
        else:                  # side twig
            b.tube([mid, mid + Vector((c.y * .3, -c.x * .3, .35)), c + Vector((c.y * .3, -c.x * .3, .1))], [.026, .018, .008], 'bark', 6)

    def clump(i):
        rnd = random.Random(100 + i)
        rad = CLUMPS[i][1]
        lumps = [(Vector([rnd.gauss(0, 1) for _ in range(3)]).normalized(), rnd.uniform(.05, .13)) for _ in range(9)]

        def R(d):              # lumpy ellipsoid
            return .84 + sum(h * max(0, d.dot(q)) ** 5 for q, h in lumps)
        bm = bmesh.new()
        bmesh.ops.create_icosphere(bm, subdivisions=2, radius=1)
        b = MB()
        vs, normals = [], []
        for v in bm.verts:
            d = v.co.normalized()
            k = R(d) * .80
            vs.append((d.x * rad[0] * k, d.y * rad[1] * k, d.z * rad[2] * k))
            normals.append(tuple(d))
        b.add(vs, [[v.index for v in f.verts] for f in bm.faces], 'leaf_dark')
        bm.free()

        def s():
            d = Vector([rnd.gauss(0, 1) for _ in range(3)]).normalized()
            k = R(d) * rnd.uniform(.80, 1.0)
            return (d.x * rad[0] * k, d.y * rad[1] * k, d.z * rad[2] * k), (d.x, d.y, d.z + .15)
        normals += foliage_quads(b, 490, s, .195, ['leaf_mid', 'leaf_mid', 'leaf_light', 'leaf_dark'], rnd)
        me = b.mesh(f'tree_clump_{i + 1}', smooth=0)
        me.shade_smooth()
        me.normals_split_custom_set_from_vertices(normals)
        return me
    mt = build('tree_trunk', trunk)
    mbr = [build(f'tree_branch_{i + 1}', branch, i) for i in range(4)]
    mcl = [clump(i) for i in range(7)]

    def pit(b):
        b.box(-.6, .6, -.6, .6, 0, .006, 'bark')
        for r0, r1 in ((.24, .27), (.57, .60)):
            for s in (-1, 1):
                b.box(-r1, r1, s * r0, s * r1, .004, .014, 'iron')
                b.box(s * r0, s * r1, -r0, r0, .004, .014, 'iron')
        for i in range(-6, 7):
            for s in (-1, 1):
                b.box(i * .085 - .012, i * .085 + .012, s * .26, s * .58, .004, .013, 'iron')
                if abs(i) < 3:
                    b.box(s * .26, s * .58, i * .085 - .012, i * .085 + .012, .004, .013, 'iron')
    mp = build('tree_grate', pit)
    for i, (x, y, r) in enumerate([(-14, 5.5, 0), (-6, -5.5, 1), (6.5, 5.5, 2), (18, -5.5, 3), (27, 5.5, 1)], 1):
        n = f'tree_{i:02d}'
        o = obj(n, None, (x, y, .15), r * PI / 2)
        obj(n + '_trunk_1', mt, (0, 0, 0), 0, o)
        for j in range(4):
            obj(f'{n}_branch_{j + 1}', mbr[j], (0, 0, 0), 0, o)
        for j in range(7):
            obj(f'{n}_clump_{j + 1}', mcl[j], CLUMPS[j][0], 0, o)
        obj(f'grate_{i:02d}', mp, (x, y, .15))


# --------------------------------------------------------------------------- cars
def smooth_interp(x, xs, ys):
    """Monotone-ish cubic (Catmull-Rom on irregular knots)."""
    x = min(max(x, xs[0]), xs[-1])
    i = max(0, min(len(xs) - 2, next((k for k in range(len(xs) - 1) if x <= xs[k + 1]), len(xs) - 2)))
    h = xs[i + 1] - xs[i]

    def slope(k):
        if k in (0, len(xs) - 1):
            a = (0, 1) if k == 0 else (k - 1, k)
            return (ys[a[1]] - ys[a[0]]) / (xs[a[1]] - xs[a[0]])
        d0 = (ys[k] - ys[k - 1]) / (xs[k] - xs[k - 1])
        d1 = (ys[k + 1] - ys[k]) / (xs[k + 1] - xs[k])
        return 0 if d0 * d1 <= 0 else 2 * d0 * d1 / (d0 + d1)
    t = (x - xs[i]) / h
    return ((2 * t ** 3 - 3 * t * t + 1) * ys[i] + (t ** 3 - 2 * t * t + t) * h * slope(i)
            + (-2 * t ** 3 + 3 * t * t) * ys[i + 1] + (t ** 3 - t * t) * h * slope(i + 1))


CX = [-2.10, -2.06, -1.95, -1.70, .80, 1.10, 1.55, 1.88, 2.04, 2.10]
CZT = [.72, .84, .93, .955, .945, .915, .84, .74, .64, .54]
CHW = [.70, .77, .835, .885, .895, .895, .875, .81, .73, .64]
ARCH = .385


def c_zt(x): return smooth_interp(x, CX, CZT)
def c_hw(x): return smooth_interp(x, CX, CHW)


def c_zb(x):
    z = .19 + .10 * max(0, (abs(x) - 1.85) / .25) ** 1.5
    for xc in (-1.35, 1.35):
        if abs(x - xc) < ARCH - 1e-5:
            z = max(z, .33 + math.sqrt(ARCH ** 2 - (x - xc) ** 2))
    return z


def c_side(x, z):
    """Half width of the lower body at height z."""
    zt, hw = c_zt(x), c_hw(x)
    f = (z - .19) / (zt - .19)
    pts = [(0, -.055), (.12, -.02), (.35, 0), (.60, -.002), (.66, -.016), (.80, -.020), (.90, -.036), (.97, -.070), (1, -.115)]
    f = min(max(f, 0), 1)
    for (a, p), (c, q) in zip(pts, pts[1:]):
        if f <= c:
            return hw + p + (q - p) * (f - a) / (c - a)
    return hw + pts[-1][1]


def cab(t):
    """Greenhouse at relative height t: x front, x rear, half width, z."""
    return (1.02 - .74 * t - .10 * t * t, -1.93 + .20 * t + .16 * t * t, .800 - .13 * t - .055 * t * t, .90 + .555 * t)


def build_car(name, loc, rot, paint):
    root = obj(name, None, loc, rot)

    def shell(b):
        xs = set(CX) | {-2.09, -2.0, -1.82, -.6, 0, .4, .95, 1.8, 1.97, 2.08}
        for xc in (-1.35, 1.35):
            xs |= {round(xc + ARCH * math.sin(PI / 2 * k / 9), 5) for k in range(-9, 10)}
            xs |= {xc - ARCH + 2e-5, xc + ARCH - 2e-5}
        fr = [0, .12, .22, .35, .50, .60, .66, .80, .90, .97, 1]
        rows = []
        for x in sorted(xs):
            zt, zb = c_zt(x), c_zb(x)
            half = []
            for f in fr:
                z = max(.19 + f * (zt - .19), zb)
                half.append((c_side(x, z), z))
            w = half[-1][0]
            half += [(w * .7, zt + .014), (w * .35, zt + .024)]
            rows.append([(x, -y, z) for y, z in half] + [(x, 0, zt + .027)] + [(x, y, z) for y, z in half[::-1]])
        b.grid(rows, paint, flip=False)
        b.add(rows[0], [tuple(range(len(rows[0])))], paint)
        b.add(rows[-1], [tuple(range(len(rows[0])))[::-1]], paint)
        # greenhouse
        rc, seg = .13, 5

        def ringpts(xf, xr, hw, z, r):
            pts = []
            for cx, cy, a0 in ((xf - r, hw - r, 0), (xr + r, hw - r, PI / 2), (xr + r, -hw + r, PI), (xf - r, -hw + r, 1.5 * PI)):
                for k in range(seg + 1):
                    a = a0 + PI / 2 * k / seg
                    pts.append((cx + r * math.cos(a), cy + r * math.sin(a), z))
            return pts + [pts[0]]
        rr = []
        for k in range(9):
            xf, xr, hw, z = cab(k / 8)
            rr.append(ringpts(xf, xr, hw, z, rc))
        xf, xr, hw, z = cab(1)
        for ins, dz in ((.022, .016), (.055, .028), (.11, .036), (.25, .043)):
            rr.append(ringpts(xf - ins * 1.4, xr + ins * 1.2, hw - ins, z + dz, rc))
        b.grid(rr, paint)
        b.add(rr[-1][:-1], [tuple(range(len(rr[-1]) - 1))], paint)
    shell_me = build(f'{name}_shell', shell, smooth=38, clean=True)
    obj(f'{name}_shell_1', shell_me, (0, 0, 0), 0, root)
    bvh = BVHTree.FromPolygons([v.co for v in shell_me.vertices], [tuple(f.vertices) for f in shell_me.polygons])

    def lens(b, end, cy, cz, ry, rz, key, power=2.0, skew=0.0):
        """Lamp lens following the bodywork: a superellipse projected along X onto the shell."""
        def hit(y, z, off):
            p, nrm, _, _ = bvh.ray_cast(Vector((3 * end, y, z)), Vector((-end, 0, 0)))
            return (p.x + end * off, y, z)
        def loop(k, off):
            pts = []
            for i in range(28):
                a = 2 * PI * i / 28
                c, q = math.cos(a), math.sin(a)
                u = math.copysign(abs(c) ** (2 / power), c) * ry * k
                w = math.copysign(abs(q) ** (2 / power), q) * rz * k
                pts.append(hit(cy + u, cz + w + skew * u * (1 if cy > 0 else -1), off))
            return pts
        rings = [(loop(1.10, .001), loop(1.08, .012), 'rubber'), (loop(1.08, .012), loop(1.0, .013), 'rubber'),
                 (loop(1.0, .013), loop(.86, .024), key), (loop(.86, .024), loop(.45, .030), key)]
        for o, i, k in rings:
            b.grid([o + o[:1], i + i[:1]], k, flip=end < 0)
        b.add(loop(.45, .030), [tuple(range(28))[::1 if end > 0 else -1]], key)

    def pt_side(x, z, off, s):
        return (x, s * (c_side(x, z) + off), z)

    def windshield(b, front=True):
        rows = []
        for k in range(7):
            t = .07 + .86 * k / 6
            xf, xr, hw, z = cab(t)
            w = hw - .075
            x = xf if front else xr
            o = .012 if front else -.012
            rows.append([(x + o - (0 if abs(q) < .9 else (.03 if front else -.03)), w * q, z + .004)
                         for q in ((-1, -.88, -.5, 0, .5, .88, 1) if front else (1, .88, .5, 0, -.5, -.88, -1))])
        b.grid(rows, 'glass')
    obj(f'{name}_windshield_1', build(f'{name}_windshield', windshield), (0, 0, 0), 0, root)

    def glazing(b):
        windshield(b, False)
        for s in (-1, 1):
            for a, c in ((lambda xf, xr: xr + .30, lambda xf, xr: -.42), (lambda xf, xr: -.32, lambda xf, xr: xf - .20)):
                rows = []
                for k in range(5):
                    t = .10 + .80 * k / 4
                    xf, xr, hw, z = cab(t)
                    x0, x1 = a(xf, xr), c(xf, xr)
                    rows.append([(x0 + (x1 - x0) * q / 4, s * (hw + .006), z) for q in range(5)])
                b.grid(rows, 'glass', flip=s > 0)
    obj(f'{name}_glazing_1', build(f'{name}_glazing', glazing), (0, 0, 0), 0, root)

    def details(b):
        # underbody and wheel wells
        b.box(-1.98, 1.98, -.655, .655, .16, .60, 'rubber')
        b.box(-1.8, 1.05, -.60, .60, .55, .84, 'rubber')
        b.box(1.0, 1.78, -.60, .60, .55, .70, 'rubber')
        for s in (-1, 1):
            # sill strip
            b.box(-.95, .95, s * .80, s * .875, .165, .235, 'rubber', .01)
            # wheel-arch lips
            for xc in (-1.35, 1.35):
                inner, outer = [], []
                for k in range(17):
                    a = PI * k / 16
                    for lst, r in ((inner, ARCH - .004), (outer, ARCH + .032)):
                        x, z = xc + r * math.cos(a), .33 + r * math.sin(a)
                        lst.append(pt_side(x, z, .006, s))
                b.grid([inner, outer], 'rubber', flip=s < 0)
            # door shut lines
            for x, z0 in ((.80, .26), (-.37, .26), (-.90, .72)):
                rows = [[pt_side(x - .006, z, .006, s), pt_side(x + .006, z, .006, s)] for z in [z0 + (.915 - z0) * k / 8 for k in range(9)]]
                b.grid(rows, 'rubber', flip=s > 0)
            for x0, x1, z in ((-.37, .80, .26), (-.90, -.37, .26 + 0)):
                if x0 < -.8:
                    continue
                b.grid([[pt_side(x0, q, .006, s), pt_side(x1, q, .006, s)] for q in (z, z + .012)], 'rubber', flip=s > 0)
            # belt line trim
            rows = []
            for k in range(12):
                x = -1.62 + 2.40 * k / 11
                rows.append([(x, s * .812, .930), (x, s * .803, .958)])
            b.grid(rows, 'steel', flip=s > 0)
            # handles
            for x in (-.22, -.78):
                y = c_side(x, .76)
                b.box(x - .08, x + .08, s * (y + .004), s * (y + .028), .75, .775, 'steel', .006)
            # mirrors
            b.box(.60, .68, s * .76, s * .86, .955, .985, 'rubber')
            b.sphere((.63, s * .885, 1.005), (.065, .075, .058), paint, 12, 8)
            lens(b, -1, s * .625, .70, .105, .115, 'red_lens', 3.2)
            # fog lights
            b.lathe([(.045, 0), (.045, .02), (.03, .024)], 'steel', 12,
                    Matrix.Translation((2.075, s * .52, .36)) @ Matrix.Rotation(PI / 2, 4, 'Y'))
            # wipers
        b.tube([(1.01, -.45, .945), (.93, .10, .995)], .008, 'rubber', 5)
        b.tube([(1.01, .10, .945), (.93, .62, .995)], .008, 'rubber', 5)
        # front: grille, bumper intake, plate, badge
        b.box(2.03, 2.112, -.38, .38, .455, .535, 'rubber', .01)
        for z in (.475, .497, .518):
            b.box(2.08, 2.118, -.36, .36, z - .003, z + .003, 'steel')
        b.box(2.00, 2.112, -.46, .46, .29, .375, 'rubber', .012)
        b.box(2.09, 2.122, -.26, .26, .385, .445, 'white_paint', .004)
        b.box(1.98, 2.085, -.62, .62, .20, .27, 'rubber', .02)
        # rear: bumper, plate, exhaust, hatch line
        b.box(-2.115, -1.98, -.66, .66, .30, .44, 'rubber', .02)
        b.box(-2.115, -2.08, -.26, .26, .52, .62, 'white_paint', .004)
        b.box(-2.112, -2.07, -.22, .22, .635, .655, 'steel', .004)
        b.tube([(-2.09, .42, .22), (-1.8, .42, .22)], .03, 'steel', 10)
    obj(f'{name}_details_1', build(f'{name}_details', details), (0, 0, 0), 0, root)

    if 'wheel' not in FACADE:
        def wheel(b):
            M = Matrix.Rotation(PI / 2, 4, 'X')
            b.lathe([(.205, -.105), (.225, -.117), (.285, -.12), (.315, -.108), (.33, -.075), (.33, .075), (.315, .108), (.285, .12), (.225, .117), (.205, .105)],
                    'rubber', 28, M, False, False)
            b.lathe([(.205, -.10), (.001, -.10)], 'rubber', 28, M, False, False)
            for N in (M,):
                b.lathe([(.207, .108), (.195, .106), (.185, .06)], 'steel', 28, N, False, False)
                b.lathe([(.19, .055), (.001, .055)], 'rubber', 28, N, False, False)
                b.lathe([(.05, .05), (.05, .09), (.035, .098), (.001, .098)], 'steel', 16, N, False, False)
                for i in range(5):
                    R = N @ Matrix.Rotation(2 * PI * i / 5, 4, 'Z')
                    b.add([(.03, -.036, .092), (.19, -.026, .080), (.19, .026, .080), (.03, .036, .092),
                           (.03, -.045, .056), (.19, -.034, .056), (.19, .034, .056), (.03, .045, .056)],
                          [(0, 1, 2, 3), (4, 5, 1, 0), (3, 2, 6, 7)], 'steel', R)
        FACADE['wheel'] = build('car_wheel', wheel, smooth=40)
    for i, y in enumerate((-.60, .60), 1):
        me = build(f'{name}_headlight_{i}', lens, 1, y * .93, .585, .150, .062, 'headlight', 2.5, .16, smooth=50)
        obj(f'{name}_headlight_{i}', me, (0, 0, 0), 0, root)
    k = 0
    for x in (-1.35, 1.35):
        for y in (-.8, .8):
            k += 1
            obj(f'{name}_wheel_{k}', FACADE['wheel'], (x, y, .33), 0 if y < 0 else PI, root)


# --------------------------------------------------------------------------- bicycle
def build_bicycle():
    n = 'bicycle_01'
    root = obj(n, None, (6.5, 6.5, .15))
    M = Matrix.Rotation(PI / 2, 4, 'X')

    def wheel(b):
        b.torus(.313, .017, 'rubber', 40, 8, M)
        b.lathe([(.302, -.011), (.287, -.009), (.287, .009), (.302, .011)], 'steel', 40, M, False, False)
    mw = build('bicycle_wheel', wheel)
    ms = build('bicycle_spoke', lambda b: b.tube([(-.14, 0, 0), (.14, 0, 0)], .0028, 'steel', 5))
    k = 0
    for i, x in enumerate((-.55, .55), 1):
        obj(f'{n}_wheel_{i}', mw, (x, 0, .33), 0, root)
        for j in range(12):
            k += 1
            a = math.radians(15 + 30 * j)
            obj(f'{n}_spoke_{k}', ms, (x + .17 * math.cos(a), 0, .33 + .17 * math.sin(a)), (0, -a, 0), root)

    def frame(b):
        p = 'car_blue'
        rh, fh = Vector((-.55, 0, .33)), Vector((.55, 0, .33))
        bb, st = Vector((-.10, 0, .28)), Vector((-.255, 0, .80))
        h0, h1 = Vector((.385, 0, .70)), Vector((.345, 0, .85))
        b.tube([bb, st], .017, p, 10)
        b.tube([st + (bb - st) * .07, h1 + (h0 - h1) * .25], .016, p, 10)
        b.tube([bb, h0 + (h1 - h0) * .2], .019, p, 10)
        b.tube([h0 + (h0 - h1) * .12, h1], .021, p, 12)
        for s in (-1, 1):
            o = Vector((0, s * .045, 0))
            b.tube([st + (bb - st) * .08, (st + rh) / 2 + o, rh + o], .009, p, 8)
            b.tube([bb, (bb + rh) / 2 + o, rh + o], .010, p, 8)
            b.tube([h0 + Vector((.004, s * .02, -.02)), Vector((.43, s * .045, .62)), Vector((.50, s * .045, .43)), fh + o], .010, p, 8)
        for h in (rh, fh):
            b.tube([h - Vector((0, .055, 0)), h + Vector((0, .055, 0))], .009, 'steel', 8)
            b.lathe([(.032, -.03), (.032, -.022), (.017, -.018), (.017, .018), (.032, .022), (.032, .03)], 'steel', 16, Matrix.Translation(h) @ M)
        # seat post, stem
        b.tube([st, Vector((-.285, 0, .90))], .012, 'steel', 8)
        b.tube([h1, Vector((.325, 0, .945)), Vector((.36, 0, .965))], .013, 'steel', 8)
        # chainring, cranks, pedals, chain
        c = bb + Vector((0, -.045, 0))
        b.torus(.085, .006, 'steel', 24, 6, Matrix.Translation(c) @ M)
        for i in range(5):
            a = 2 * PI * i / 5
            b.tube([c, c + Vector((.085 * math.cos(a), 0, .085 * math.sin(a)))], .006, 'steel', 5)
        for s, a in ((-1, -.5), (1, PI - .5)):
            q = bb + Vector((0, s * .06, 0))
            e = q + Vector((.165 * math.cos(a), s * .02, .165 * math.sin(a)))
            b.tube([bb + Vector((0, s * .03, 0)), q, e], .009, 'steel', 6)
            b.box(e.x - .045, e.x + .045, e.y, e.y + s * .09, e.z - .012, e.z + .012, 'rubber', .004)
        for z in (-1, 1):
            b.tube([c + Vector((0, 0, z * .085)), rh + Vector((0, -.045, z * .035))], .005, 'rubber', 5)
        # mudguards
        for h, a0, a1 in ((rh, .15, 3.0), (fh, .75, 2.75)):
            rows = []
            for i in range(19):
                a = a0 + (a1 - a0) * i / 18
                rows.append([h + Vector((r * math.cos(a), y, r * math.sin(a))) for r, y in ((.338, -.026), (.350, -.014), (.353, 0), (.350, .014), (.338, .026))])
            b.grid(rows, p, flip=True)
        # rear rack
        for s in (-1, 1):
            b.tube([Vector((-.27, s * .05, .70)), Vector((-.78, s * .05, .715))], .006, 'iron', 6)
            b.tube([Vector((-.70, s * .05, .712)), rh + Vector((0, s * .05, 0))], .005, 'iron', 6)
        for x in (-.36, -.48, -.60, -.72):
            b.tube([Vector((x, -.05, .708)), Vector((x, .05, .708))], .005, 'iron', 6)
        # kick stand, front lamp, brake cables
        b.tube([Vector((-.24, .03, .27)), Vector((-.30, .17, .005))], .008, 'steel', 6)
        b.sphere((.415, 0, .80), (.035, .035, .035), 'headlight', 12, 8)
        b.tube([Vector((.37, .16, 1.0)), Vector((.47, .06, .93)), Vector((.40, .01, .78))], .003, 'rubber', 5)
    obj(f'{n}_frame_1', build('bicycle_frame', frame, smooth=50), (0, 0, 0), 0, root)

    def saddle(b):
        rows = []
        for x, w, z in ((-.14, .02, .0), (-.135, .065, .012), (-.09, .080, .016), (-.03, .058, .012), (.05, .026, .008), (.11, .020, .006), (.13, .008, -.004)):
            rows.append([(x, -w, z - .035), (x, -w, z - .012), (x, -w * .6, z), (x, 0, z + .002), (x, w * .6, z), (x, w, z - .012), (x, w, z - .035)])
        b.grid(rows, 'wood', flip=False)
        b.box(-.10, .06, -.02, .02, -.035, -.012, 'iron')
    obj(f'{n}_saddle_1', build('bicycle_saddle', saddle, smooth=60), (-.29, 0, .935), 0, root)

    def bar(b):
        pts = [(-.10, .27, .035), (-.02, .265, .045), (.04, .22, .055), (.055, .12, .02), (.04, .04, -.02), (.04, -.04, -.02), (.055, -.12, .02), (.04, -.22, .055), (-.02, -.265, .045), (-.10, -.27, .035)]
        b.tube(pts, .011, 'steel', 8)
        for s in (-1, 1):
            b.tube([(-.13, s * .272, .030), (-.03, s * .266, .045)], .017, 'rubber', 10)
            b.tube([(.02, s * .235, .05), (.035, s * .25, .025), (-.06, s * .262, .005)], .005, 'steel', 6)
        b.sphere((.03, .17, .066), (.026, .026, .020), 'steel', 12, 6)
    obj(f'{n}_handlebar_1', build('bicycle_handlebar', bar, smooth=60), (.32, 0, .966), 0, root)


# --------------------------------------------------------------------------- awning, stairs, terrace
def build_awning():
    n = 'awning_01'
    root = obj(n, None, (0, 6.4, 0))
    w = 5 / 9

    def stripe(b, key):
        # sloped canvas (y .6 z 3.4 at the wall -> y -.6 z 3.08) and scalloped valance down to 2.9
        t = .014
        xs = [-w / 2 + w * i / 8 for i in range(9)]
        top = [(x, .6, 3.4) for x in xs]
        mid = [(x, .0, 3.4 - .33 * .5 - .012) for x in xs]
        low = [(x, -.585, 3.075) for x in xs]
        ed = [(x, -.6, 3.055) for x in xs]
        val = [(x, -.6, 2.96 - .06 * math.sqrt(max(0, 1 - (2 * x / w) ** 2))) for x in xs]
        b.grid([val, ed, low, mid, top], key)
        off = lambda r, dy, dz: [(x, y + dy, z + dz) for x, y, z in r]
        b.grid([off(val, t, 0), off(ed, t, -t), off(low, t, -t), off(mid, 0, -t), off(top, 0, -t)], key, flip=True)
        b.grid([off(val, t, 0), val], key)
    ma = build('awning_stripe_red', stripe, 'awning_red', smooth=30)
    mb = build('awning_stripe_cream', stripe, 'awning_cream', smooth=30)
    for i in range(9):
        obj(f'{n}_stripe_{i + 1}', mb if i % 2 else ma, (-2.5 + w * (i + .5), 0, 0), 0, root)

    def arms(b):
        for x in (-2.44, 0, 2.44):
            b.tube([(x, .58, 2.95), (x, -.56, 3.045)], .014, 'iron', 6)
        b.tube([(-2.47, -.57, 3.045), (2.47, -.57, 3.045)], .016, 'iron', 8)
        b.box(-2.5, 2.5, .53, .6, 3.30, 3.375, 'iron')
    obj(f'{n}_bracket_1', build('awning_bracket', arms), (0, 0, 0), 0, root)


def build_stairs():
    n = 'stairs_01'
    root = obj(n, None, (16, -6.55, .15))
    for i, (y, h) in enumerate(((.30, .15), (0, .30), (-.30, .45)), 1):
        def step(b):
            b.box(-.785, .785, -.15, .125, 0, h - .04, 'plinth')
            b.box(-.8, .8, -.15, .15, h - .045, h, 'granite', .010)
        obj(f'{n}_step_{i}', build(f'stairs_step_{i}', step), (0, y, 0), 0, root)

    def rail(b):
        pts = [(0, .41, .15), (0, .41, 1.02), (0, .36, 1.075), (0, -.30, 1.405), (0, -.43, 1.42)]
        b.tube(pts, .020, 'iron', 10)
        b.tube([(0, .41, .55), (0, -.30, .90), (0, -.43, .915)], .012, 'iron', 8)
        for y, z0, z1 in ((.06, .30, 1.225), (-.30, .45, 1.40)):
            b.tube([(0, y, z0), (0, y, z1)], .014, 'iron', 8)
        for y, z in ((.41, .15), (.06, .30), (-.30, .45)):
            b.lathe([(.035, z), (.035, z + .012), (.02, z + .02)], 'iron', 12, Matrix.Translation((0, y, 0)))
    mr = build('stairs_handrail', rail, smooth=50)
    for i, x in enumerate((-.74, .74), 1):
        obj(f'{n}_handrail_{i}', mr, (x, 0, 0), 0, root)


def build_terrace():
    top = build('table_top', lambda b: b.lathe([(.33, .715), (.348, .722), (.35, .735), (.345, .748), (.335, .75)], ['steel', 'steel', 'steel', 'white_paint'], 40))

    def leg(b):
        b.lathe([(.05, .03), (.03, .07), (.024, .12), (.024, .66), (.04, .69), (.10, .716)], 'iron', 16)
        for i in range(3):
            a = 2 * PI * i / 3 + .5
            c, s = math.cos(a), math.sin(a)
            b.tube([(.02 * c, .02 * s, .09), (.14 * c, .14 * s, .055), (.25 * c, .25 * s, .015)], [.02, .017, .015], 'iron', 8)
    ml = build('table_leg', leg)
    # chair, front is +X, box 0.45 x 0.45 x 0.9
    def seat(b):
        b.box(-.205, .225, -.215, .215, .435, .447, 'iron', .005)
        for i in range(7):
            y = -.186 + i * .062
            b.box(-.20, .225, y - .026, y + .026, .445, .463, 'wood', .005)

    def back(b):
        b.tube([(-.20, -.205, .44), (-.215, -.205, .82), (-.213, -.17, .885), (-.213, .17, .885), (-.215, .205, .82), (-.20, .205, .44)], .012, 'iron', 8)
        for z in (.60, .69, .78):
            b.box(-.219, -.203, -.20, .20, z - .031, z + .031, 'wood', .005)

    def cleg(b):
        b.tube([(0, 0, 0), (0, 0, .44)], [.011, .014], 'iron', 8)
    ms, mb, mc = build('chair_seat', seat), build('chair_back', back), build('chair_leg', cleg)

    def cup(b):
        b.lathe([(.03, 0), (.062, .008), (.065, .012), (.03, .008), (.022, .012), (.032, .035), (.038, .062), (.034, .062), (.026, .02), (.001, .02)], 'white_paint', 12)
        b.lathe([(.034, .052), (.001, .0521)], 'bark', 12)
        b.torus(.016, .004, 'white_paint', 8, 4, Matrix.Translation((.048, 0, .036)) @ Matrix.Rotation(PI / 2, 4, 'X'))
    mcup = build('cup', cup, smooth=50)

    def chair(i, x, y, r):
        n = f'chair_{i:02d}'
        o = obj(n, None, (x, y, .15), r)
        obj(n + '_seat_1', ms, (0, 0, 0), 0, o)
        obj(n + '_back_1', mb, (0, 0, 0), 0, o)
        for j, (a, c) in enumerate(((-.205, -.205), (-.205, .205), (.205, -.205), (.205, .205)), 1):
            obj(f'{n}_leg_{j}', mc, (a, c, 0), 0, o)
    for t, x in ((1, -3.0), (2, 2.0)):
        n = f'table_{t:02d}'
        o = obj(n, None, (x, 5.6, .15))
        obj(n + '_top_1', top, (0, 0, 0), 0, o)
        obj(n + '_leg_1', ml, (0, 0, 0), 0, o)
        chair(2 * t - 1, x - .65, 5.6, 0)
        chair(2 * t, x + .65, 5.6, PI)
        obj(f'cup_{2 * t - 1:02d}', mcup, (x - .17, 5.52, .90), .8)
        obj(f'cup_{2 * t:02d}', mcup, (x + .16, 5.70, .90), 2.6)


# --------------------------------------------------------------------------- assemble
build_ground()
shared_facade()
for _code, _b in BUILDINGS.items():
    build_building(_code, _b)
build_lamps()
build_benches()
build_bins()
build_bollards()
build_trees()
build_car('car_01', (-10, -3, 0), 0, 'car_red')
build_car('car_02', (18, 3, 0), PI, 'car_blue')
build_bicycle()
build_awning()
build_stairs()
build_terrace()

for _me in list(bpy.data.meshes):
    if _me.users == 0:
        bpy.data.meshes.remove(_me)
bpy.context.view_layer.update()

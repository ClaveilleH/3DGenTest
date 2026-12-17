"""Scène témoin schématique (des boîtes) qui respecte tout le cahier des charges."""
import json
from dataclasses import asdict

from bench3d import brief

SCRIPT = '''
import bpy, json, math
ITEMS = json.loads(%r)
meshes, materials = {}, {}

def material(color):
    key = tuple(color)
    if key not in materials:
        m = materials[key] = bpy.data.materials.new("m%%d" %% len(materials))
        m.use_nodes = True
        m.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (*color, 1)
    return materials[key]

def box(name, centre, size, parent=None, color=(0.3, 0.3, 0.3)):
    key = (tuple(round(v, 3) for v in size), tuple(color))
    if key not in meshes:
        x, y, z = (v / 2 for v in size)
        verts = [(a, b, c) for a in (-x, x) for b in (-y, y) for c in (-z, z)]
        faces = [(0,1,3,2),(4,6,7,5),(0,4,5,1),(2,3,7,6),(0,2,6,4),(1,5,7,3)]
        mesh = meshes[key] = bpy.data.meshes.new("mesh%%d" %% len(meshes))
        mesh.from_pydata(verts, [], faces)
        mesh.materials.append(material(color))
    obj = bpy.data.objects.new(name, meshes[key])
    obj.location = centre
    bpy.context.scene.collection.objects.link(obj)
    obj.parent = parent
    return obj

def cylinder(name, centre, size, parent, axis="Z"):
    key = ("cyl", tuple(round(v, 3) for v in size), axis)
    if key not in meshes:
        a = "XYZ".index(axis)
        u, v = [i for i in range(3) if i != a]
        verts = []
        for end in (-1, 1):
            for i in range(32):
                p = [0, 0, 0]
                p[a] = end * size[a] / 2
                p[u] = size[u] / 2 * math.cos(i * math.pi / 16)
                p[v] = size[v] / 2 * math.sin(i * math.pi / 16)
                verts.append(p)
        faces = [(i, (i + 1) %% 32, 32 + (i + 1) %% 32, 32 + i) for i in range(32)]
        mesh = meshes[key] = bpy.data.meshes.new("mesh%%d" %% len(meshes))
        mesh.from_pydata(verts, [], faces)
        mesh.materials.append(material((0.2, 0.2, 0.2)))
    obj = bpy.data.objects.new(name, meshes[key])
    obj.location = centre
    bpy.context.scene.collection.objects.link(obj)
    obj.parent = parent
    return obj

def empty(name):
    obj = bpy.data.objects.get(name)
    if obj is None:
        obj = bpy.data.objects.new(name, None)
        bpy.context.scene.collection.objects.link(obj)
    return obj

for item in ITEMS:
    name, size = item["name"], item["size"]
    root = empty(name)
    rounded, placed = item["round"], item["placed"]
    color = tuple(item["color"] or (0.3, 0.3, 0.3))
    low = item["base"]
    if low is None:
        low = -0.1 if name == "roadway" else 0.0
    default_height = 0.1 if name == "roadway" else 0.15 if name.startswith("sidewalk") else 0.01 if name.startswith(("marking", "crosswalk")) else 0.45
    sx, sy, sz = size[0] or 0.4, size[1] or 0.4, size[2] or default_height
    x, y = item["at"] or (0, 0)
    for part, places in placed.items():
        for i, (centre, dims) in enumerate(places):
            front = 6.95 if name.startswith("building_N") else -6.95
            at = [c if c is not None else (x, front, 0)[a] for a, c in enumerate(centre)]
            dims = [d if d is not None else 0.04 for d in (dims or (None, None, None))]
            label = "%%s_%%s_%%d" %% (name, part, i + 1)
            if part in rounded:
                cylinder(label, at, (dims[0], dims[1] if dims[1] > 0.05 else 0.1, dims[2]), root, "Y")
            else:
                box(label, at, dims, root)
    if item["at"] is None:
        continue
    main = name + ("_body" if item["body"] else "_mesh")
    if "" in rounded:
        cylinder(main, (x, y, low + sz / 2), (sx, sy, sz), root)
    else:
        box(main, (x, y, low + sz / 2), (sx, sy, sz), root, color)
    front = y - 3 if y > 0 else y + 3  # face avant d'un immeuble
    for i, (wx, wz) in enumerate(item["windows"]):
        box("%%s_window_%%d" %% (name, i + 1), (wx, front, wz), (1.2, 0.1, 1.6), root, (0.05, 0.1, 0.2))
    for part, count in item["parts"].items():
        for i in range(len(placed.get(part, [])), count):
            label = "%%s_%%s_%%d" %% (name, part, i + 1)
            small = (min(sx, 0.05), min(sy, 0.05), min(sz, 0.05))
            if part == "door":
                box(label, (x + 4, front, 1.2), (1.2, 0.1, 2.4), root)
            elif part in rounded:
                cylinder(label, (x, y, low + sz / 2), small, root)
            else:
                box(label, (x, y, low + sz / 2), small, root)
    if item["sign"]:
        curve = bpy.data.curves.new(name + "_sign", "FONT")
        curve.body, curve.size, curve.align_x = item["sign"], 0.6, "CENTER"
        text = bpy.data.objects.new(name + "_sign_text", curve)
        text.location, text.rotation_euler = (x, front + (-0.1 if y > 0 else 0.1), 3.6), (1.5708, 0, 0 if y > 0 else 3.1416)
        bpy.context.scene.collection.objects.link(text)
        text.parent = root
'''


def script():
    return SCRIPT % json.dumps([asdict(item) for item in brief.ITEMS])

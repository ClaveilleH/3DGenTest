"""Exécuté dans Blender : construit scene.py, impose caméras et lumière, rend.

blender -b --factory-startup -P render.py -- scene.py dossier_sortie preview|final
"""
import json
import os
import sys
import traceback

import bpy
from mathutils import Vector

# nom, position, point visé, focale
VIEWS = [
    ("1_start", (-31, -1.5, 1.7), (10, 0, 3.0), 24),
    ("2_end", (31, 1.5, 1.7), (-10, 0, 3.0), 24),
    ("3_sidewalk", (-5, -5, 1.65), (10, 8, 2.5), 26),
    ("4_aerial", (-55, -37, 40), (0, 0, 1.0), 38),
    ("5_shopfront", (1.8, -3.5, 1.7), (-0.3, 8, 2.8), 22),
]


def add_lighting(scene):
    for obj in [o for o in scene.objects if o.type in {"CAMERA", "LIGHT"}]:
        bpy.data.objects.remove(obj, do_unlink=True)
    world = bpy.data.worlds.new("bench_sky")
    world.use_nodes = True
    background = world.node_tree.nodes["Background"]
    background.inputs["Color"].default_value = (0.55, 0.70, 0.95, 1)
    background.inputs["Strength"].default_value = 0.7
    scene.world = world
    light = bpy.data.lights.new("bench_sun", "SUN")
    light.energy = 3.5
    light.color = (1.0, 0.95, 0.86)
    light.angle = 0.02
    sun = bpy.data.objects.new("bench_sun", light)
    sun.rotation_euler = (0.75, 0.15, 0.6)
    scene.collection.objects.link(sun)


def statistics(scene):
    graph = bpy.context.evaluated_depsgraph_get()
    triangles = instances = 0
    for item in graph.object_instances:
        obj = item.object
        if obj.type not in {"MESH", "CURVE", "SURFACE", "FONT", "META"}:
            continue
        try:
            mesh = obj.to_mesh()
        except RuntimeError:
            continue
        if mesh:
            mesh.calc_loop_triangles()
            triangles += len(mesh.loop_triangles)
            instances += 1
            obj.to_mesh_clear()
    return {"objects": instances, "triangles": triangles, "materials": len(bpy.data.materials)}


def dump_objects(scene):
    """Ce que les contrôles lisent : emprise, parenté, maillage, couleur, texte."""
    graph = bpy.context.evaluated_depsgraph_get()
    out = {}
    for obj in scene.objects:
        evaluated = obj.evaluated_get(graph)
        low = high = None
        if obj.type in {"MESH", "CURVE", "SURFACE", "FONT", "META"}:
            corners = [evaluated.matrix_world @ Vector(c) for c in evaluated.bound_box]
            low = [round(min(c[a] for c in corners), 4) for a in range(3)]
            high = [round(max(c[a] for c in corners), 4) for a in range(3)]
        color = None
        material = obj.active_material
        if material and material.use_nodes:
            shader = next((n for n in material.node_tree.nodes if n.type == "BSDF_PRINCIPLED"), None)
            if shader:
                color = [round(v, 4) for v in shader.inputs["Base Color"].default_value[:3]]
        out[obj.name] = {"min": low, "max": high, "type": obj.type, "color": color,
                         "parent": obj.parent.name if obj.parent else None,
                         "mesh": obj.data.name if obj.data else None,
                         "verts": len(evaluated.data.vertices) if obj.type == "MESH" else 999,
                         "text": obj.data.body if obj.type == "FONT" else None}
    return out


def export_glb(path):
    """Taille du .glb, ou None si la scène ne s'exporte pas."""
    try:
        bpy.ops.export_scene.gltf(filepath=path, export_format="GLB")
        return os.path.getsize(path)
    except Exception:
        traceback.print_exc()
        return None


def main():
    source, out, mode = sys.argv[sys.argv.index("--") + 1:]
    bpy.ops.wm.read_factory_settings(use_empty=True)
    with open(source) as handle:
        code = compile(handle.read(), "scene.py", "exec")
    exec(code, {"__name__": "__main__", "__file__": source})

    scene = bpy.context.scene
    stats = statistics(scene)
    if stats["triangles"] == 0:
        raise SystemExit("scene.py created no geometry")
    scene.frame_set(scene.frame_start)
    bpy.context.view_layer.update()
    stats["objects"] = dump_objects(scene)
    if mode == "final":  # avant l'éclairage du banc : le .glb ne contient que la scène
        for obj in [o for o in scene.objects if o.type in {"CAMERA", "LIGHT"}]:
            bpy.data.objects.remove(obj, do_unlink=True)
        stats["glb_bytes"] = export_glb(f"{out}/scene.glb")
    add_lighting(scene)
    scene.render.engine = "BLENDER_EEVEE_NEXT"
    scene.eevee.taa_render_samples = 16 if mode == "preview" else 64
    scene.eevee.use_shadows = True
    scene.render.resolution_x, scene.render.resolution_y = (960, 540) if mode == "preview" else (1600, 900)
    scene.render.image_settings.file_format = "PNG"

    camera = bpy.data.objects.new("bench_camera", bpy.data.cameras.new("bench_camera"))
    scene.collection.objects.link(camera)
    scene.camera = camera
    for name, position, target, lens in VIEWS:
        camera.location = position
        camera.rotation_euler = (Vector(target) - Vector(position)).to_track_quat("-Z", "Y").to_euler()
        camera.data.lens = lens
        camera.data.clip_end = 500
        scene.render.filepath = f"{out}/{name}.png"
        bpy.ops.render.render(write_still=True)
        if mode == "final":  # version réduite transmise à l'étape suivante
            image = bpy.data.images.load(f"{out}/{name}.png")
            image.scale(960, 540)
            image.filepath_raw = f"{out}/small/{name}.png"
            image.file_format = "PNG"
            image.save()
            os.makedirs(f"{out}/thumb", exist_ok=True)  # vignettes du rapport
            image.scale(640, 360)
            image.filepath_raw = f"{out}/thumb/{name}.jpg"
            image.file_format = "JPEG"
            image.save()
            bpy.data.images.remove(image)
    with open(f"{out}/stats.json", "w") as handle:
        json.dump(stats, handle)
    print("STATS", json.dumps({k: v for k, v in stats.items() if k != "objects"}))


try:
    main()
except SystemExit as error:
    print(error)
    sys.exit(1)
except BaseException:  # sans cela Blender sort avec le code 0
    traceback.print_exc()
    sys.stdout.flush()
    sys.exit(1)

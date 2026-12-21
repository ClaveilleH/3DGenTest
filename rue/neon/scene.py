import math
import bpy
import bmesh
from mathutils import Vector, Matrix, Euler


# ==============================================================================
# Scene Reset
# ==============================================================================

def clear_scene():
    bpy.ops.object.select_all(action='SELECT')
    bpy.ops.object.delete(use_global=False)

    for collection in (
        bpy.data.meshes,
        bpy.data.curves,
        bpy.data.materials,
        bpy.data.lights,
        bpy.data.cameras,
        bpy.data.worlds,
        bpy.data.images,
        bpy.data.node_groups,
    ):
        for block in list(collection):
            if block.users == 0:
                collection.remove(block)


# ==============================================================================
# Material Helpers (<= 40 materials total; exact linear RGB where required)
# ==============================================================================

def make_principled_mat(
    name,
    base_color,
    roughness=0.5,
    metallic=0.0,
    specular=0.5,
    coat=0.0,
    coat_roughness=0.1,
    subsurface=0.0,
    emission_color=None,
    emission_strength=0.0,
    bump_type=None,
    bump_scale=10.0,
    bump_strength=0.15,
    use_bump=False,
    rough_var=0.0,
    color_var=0.0,
    brick_params=None,
    link_color=True,
    wall_xz=False,
):
    """Create a Principled BSDF material.
    When link_color=False, Base Color is left unlinked with the exact linear RGB tuple.
    """
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    nt = mat.node_tree
    nodes = nt.nodes
    links = nt.links
    nodes.clear()

    out = nodes.new("ShaderNodeOutputMaterial")
    out.location = (600, 0)

    bsdf = nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.location = (250, 0)
    bsdf.inputs["Base Color"].default_value = (*base_color, 1.0)
    bsdf.inputs["Roughness"].default_value = roughness
    bsdf.inputs["Metallic"].default_value = metallic
    if "Specular IOR Level" in bsdf.inputs:
        bsdf.inputs["Specular IOR Level"].default_value = specular
    if coat > 0.0 and "Coat Weight" in bsdf.inputs:
        bsdf.inputs["Coat Weight"].default_value = coat
        bsdf.inputs["Coat Roughness"].default_value = coat_roughness
    if subsurface > 0.0 and "Subsurface Weight" in bsdf.inputs:
        bsdf.inputs["Subsurface Weight"].default_value = subsurface
    if emission_color is not None and emission_strength > 0.0:
        bsdf.inputs["Emission Color"].default_value = (*emission_color, 1.0)
        bsdf.inputs["Emission Strength"].default_value = emission_strength

    links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    if (use_bump and bump_type is not None) or rough_var > 0.0 or (color_var > 0.0 and link_color):
        tex_coord = nodes.new("ShaderNodeTexCoord")
        tex_coord.location = (-800, 0)
        vec_out = tex_coord.outputs["Object"]

        if wall_xz:
            # Map XZ facade plane into XY for 2D procedural textures (e.g., Brick)
            mp = nodes.new("ShaderNodeMapping")
            mp.location = (-620, 120)
            mp.inputs["Rotation"].default_value = (math.pi * 0.5, 0.0, 0.0)
            links.new(vec_out, mp.inputs["Vector"])
            vec_out = mp.outputs["Vector"]

        height_socket = None

        if bump_type == "brick":
            bp = brick_params or {}
            brick = nodes.new("ShaderNodeTexBrick")
            brick.location = (-400, 120)
            brick.offset = bp.get("offset", 0.5)
            brick.inputs["Scale"].default_value = bp.get("scale", 5.0)
            brick.inputs["Mortar Size"].default_value = bp.get("mortar_size", 0.025)
            brick.inputs["Mortar Smooth"].default_value = bp.get("mortar_smooth", 0.1)
            brick.inputs["Brick Width"].default_value = bp.get("brick_width", 0.5)
            brick.inputs["Row Height"].default_value = bp.get("row_height", 0.22)
            brick.inputs["Color1"].default_value = (0.78, 0.78, 0.78, 1.0)
            brick.inputs["Color2"].default_value = (1.0, 1.0, 1.0, 1.0)
            brick.inputs["Mortar"].default_value = (0.18, 0.18, 0.18, 1.0)
            links.new(vec_out, brick.inputs["Vector"])
            height_socket = brick.outputs["Color"]
            var_socket = brick.outputs["Color"]

        elif bump_type == "wood":
            mapping = nodes.new("ShaderNodeMapping")
            mapping.location = (-580, 0)
            mapping.inputs["Scale"].default_value = (1.0, 8.0, 8.0)
            links.new(vec_out, mapping.inputs["Vector"])

            noise = nodes.new("ShaderNodeTexNoise")
            noise.location = (-360, 0)
            noise.inputs["Scale"].default_value = bump_scale
            noise.inputs["Detail"].default_value = 2.0
            noise.inputs["Distortion"].default_value = 1.2
            links.new(mapping.outputs["Vector"], noise.inputs["Vector"])
            height_socket = noise.outputs["Fac"]
            var_socket = noise.outputs["Fac"]

        elif bump_type == "weave":
            wave1 = nodes.new("ShaderNodeTexWave")
            wave1.location = (-400, 0)
            wave1.wave_type = 'BANDS'
            wave1.bands_direction = 'DIAGONAL'
            wave1.inputs["Scale"].default_value = bump_scale
            links.new(vec_out, wave1.inputs["Vector"])
            height_socket = wave1.outputs["Fac"]
            var_socket = wave1.outputs["Fac"]

        else:
            noise = nodes.new("ShaderNodeTexNoise")
            noise.location = (-400, 0)
            noise.inputs["Scale"].default_value = bump_scale
            noise.inputs["Detail"].default_value = 2.0
            noise.inputs["Roughness"].default_value = 0.6
            links.new(vec_out, noise.inputs["Vector"])
            height_socket = noise.outputs["Fac"]
            var_socket = noise.outputs["Fac"]

        if use_bump and bump_type is not None and bump_strength > 0.0:
            bump = nodes.new("ShaderNodeBump")
            bump.location = (20, -220)
            bump.inputs["Strength"].default_value = bump_strength
            bump.inputs["Distance"].default_value = 0.02
            links.new(height_socket, bump.inputs["Height"])
            links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])

        if rough_var > 0.0:
            mr = nodes.new("ShaderNodeMapRange")
            mr.location = (0, -40)
            mr.inputs["To Min"].default_value = max(0.02, roughness - rough_var)
            mr.inputs["To Max"].default_value = min(0.98, roughness + rough_var)
            links.new(var_socket, mr.inputs["Value"])
            links.new(mr.outputs["Result"], bsdf.inputs["Roughness"])

        if color_var > 0.0 and link_color:
            c_dark = tuple(max(0.0, c * (1.0 - color_var)) for c in base_color)
            c_light = tuple(min(1.0, c * (1.0 + color_var)) for c in base_color)
            mix_c = nodes.new("ShaderNodeMix")
            mix_c.data_type = 'RGBA'
            mix_c.location = (0, 180)
            mix_c.inputs["A"].default_value = (*c_dark, 1.0)
            mix_c.inputs["B"].default_value = (*c_light, 1.0)
            links.new(var_socket, mix_c.inputs["Factor"])
            links.new(mix_c.outputs["Result"], bsdf.inputs["Base Color"])

    return mat


def build_materials():
    m = {}

    # Street & ground (3)
    m["asphalt"] = make_principled_mat(
        "mat_asphalt", (0.048, 0.050, 0.055),
        roughness=0.88, specular=0.25,
        bump_type="noise", bump_scale=24.0, bump_strength=0.28, use_bump=True,
        rough_var=0.08, color_var=0.22,
    )
    m["sidewalk"] = make_principled_mat(
        "mat_sidewalk", (0.34, 0.32, 0.29),
        roughness=0.78, specular=0.35,
        bump_type="brick", bump_scale=12.0, bump_strength=0.25, use_bump=True,
        rough_var=0.08, color_var=0.15,
        brick_params={"scale": 1.6, "mortar_size": 0.018, "brick_width": 0.9, "row_height": 0.65, "offset": 0.5},
    )
    m["marking"] = make_principled_mat(
        "mat_road_marking", (0.82, 0.80, 0.76),
        roughness=0.68, specular=0.30,
        bump_type="noise", bump_scale=25.0, rough_var=0.08, color_var=0.06,
    )

    # 5 building body materials — EXACT linear RGB, Base Color UNLINKED
    m["bldg_ochre"] = make_principled_mat(
        "mat_bldg_ochre", (0.55, 0.33, 0.09),
        roughness=0.82, specular=0.30,
        bump_type="noise", bump_scale=10.0, rough_var=0.07, link_color=False,
    )
    m["bldg_cream"] = make_principled_mat(
        "mat_bldg_cream", (0.72, 0.62, 0.42),
        roughness=0.80, specular=0.32,
        bump_type="brick", bump_scale=10.0, bump_strength=0.14, use_bump=True,
        rough_var=0.06, link_color=False, wall_xz=True,
        brick_params={"scale": 1.4, "mortar_size": 0.014, "brick_width": 1.2, "row_height": 0.55, "offset": 0.5},
    )
    m["bldg_brick"] = make_principled_mat(
        "mat_bldg_brick", (0.33, 0.07, 0.04),
        roughness=0.84, specular=0.28,
        bump_type="brick", bump_scale=18.0, bump_strength=0.32, use_bump=True,
        rough_var=0.10, link_color=False, wall_xz=True,
        brick_params={"scale": 5.0, "mortar_size": 0.032, "brick_width": 0.55, "row_height": 0.20, "offset": 0.5},
    )
    m["bldg_slate"] = make_principled_mat(
        "mat_bldg_slate", (0.12, 0.18, 0.30),
        roughness=0.80, specular=0.32,
        bump_type="noise", bump_scale=10.0, rough_var=0.07, link_color=False,
    )
    m["bldg_sage"] = make_principled_mat(
        "mat_bldg_sage", (0.20, 0.30, 0.18),
        roughness=0.82, specular=0.30,
        bump_type="noise", bump_scale=10.0, rough_var=0.07, link_color=False,
    )

    # Architectural trim & openings (9)
    m["stone_trim"] = make_principled_mat(
        "mat_stone_trim", (0.62, 0.58, 0.50),
        roughness=0.74, specular=0.35,
        bump_type="noise", bump_scale=10.0, rough_var=0.07, color_var=0.08,
    )
    m["window_frame"] = make_principled_mat(
        "mat_window_frame", (0.78, 0.76, 0.71),
        roughness=0.45, specular=0.45,
    )
    m["window_glass"] = make_principled_mat(
        "mat_window_glass", (0.025, 0.050, 0.085),
        roughness=0.05, metallic=0.18, specular=0.90, coat=1.0, coat_roughness=0.02,
    )
    m["window_lit"] = make_principled_mat(
        "mat_window_lit", (0.78, 0.56, 0.28),
        roughness=0.12, specular=0.70, coat=0.8,
        emission_color=(1.0, 0.72, 0.34), emission_strength=1.45,
    )
    m["shop_glass"] = make_principled_mat(
        "mat_shop_glass", (0.14, 0.20, 0.26),
        roughness=0.04, metallic=0.10, specular=0.95, coat=1.0, coat_roughness=0.02,
    )
    # Smooth blended alpha so 3D bakery / bookstore displays shine clearly through glossy glass
    m["shop_glass"].surface_render_method = 'BLENDED'
    sg_bsdf = [n for n in m["shop_glass"].node_tree.nodes if n.type == 'BSDF_PRINCIPLED'][0]
    sg_bsdf.inputs["Alpha"].default_value = 0.20
    m["roof_zinc"] = make_principled_mat(
        "mat_roof_zinc", (0.11, 0.125, 0.145),
        roughness=0.52, metallic=0.45, specular=0.45,
        bump_type="noise", bump_scale=8.0, rough_var=0.10, color_var=0.12,
    )
    m["door_wood"] = make_principled_mat(
        "mat_door_wood", (0.14, 0.065, 0.03),
        roughness=0.46, specular=0.45,
        bump_type="wood", bump_scale=10.0, rough_var=0.08, color_var=0.16,
    )
    m["shop_burgundy"] = make_principled_mat(
        "mat_shopfront_burgundy", (0.19, 0.03, 0.035),
        roughness=0.38, specular=0.50,
    )
    m["shop_navy"] = make_principled_mat(
        "mat_shopfront_navy", (0.035, 0.085, 0.15),
        roughness=0.38, specular=0.50,
    )
    m["brass"] = make_principled_mat(
        "mat_brass", (0.76, 0.56, 0.18),
        roughness=0.24, metallic=0.92, specular=0.60,
    )

    # Street furniture & foliage (9)
    m["cast_iron"] = make_principled_mat(
        "mat_cast_iron", (0.035, 0.045, 0.042),
        roughness=0.38, metallic=0.78, specular=0.50,
    )
    m["lamp_emissive"] = make_principled_mat(
        "mat_lamp_emissive", (0.96, 0.90, 0.72),
        roughness=0.18, specular=0.60,
        emission_color=(1.0, 0.88, 0.62), emission_strength=4.5,
    )
    m["bench_wood"] = make_principled_mat(
        "mat_bench_wood", (0.28, 0.14, 0.055),
        roughness=0.48, specular=0.42,
        bump_type="wood", bump_scale=10.0, rough_var=0.08, color_var=0.16,
    )
    m["awning_red"] = make_principled_mat(
        "mat_awning_red", (0.42, 0.035, 0.045),
        roughness=0.86, specular=0.22,
    )
    m["awning_cream"] = make_principled_mat(
        "mat_awning_cream", (0.78, 0.72, 0.58),
        roughness=0.86, specular=0.22,
    )
    m["bark"] = make_principled_mat(
        "mat_bark", (0.14, 0.095, 0.06),
        roughness=0.90, specular=0.20,
        bump_type="wood", bump_scale=12.0, bump_strength=0.35, use_bump=True,
        rough_var=0.08, color_var=0.22,
    )
    m["foliage_dark"] = make_principled_mat(
        "mat_foliage_dark", (0.065, 0.175, 0.038),
        roughness=0.68, specular=0.35, subsurface=0.14,
        bump_type="noise", bump_scale=14.0, rough_var=0.10, color_var=0.20,
    )
    m["foliage_light"] = make_principled_mat(
        "mat_foliage_light", (0.115, 0.255, 0.052),
        roughness=0.64, specular=0.35, subsurface=0.18,
        bump_type="noise", bump_scale=14.0, rough_var=0.10, color_var=0.20,
    )
    m["bin_metal"] = make_principled_mat(
        "mat_bin_metal", (0.055, 0.085, 0.065),
        roughness=0.40, metallic=0.72, specular=0.50,
    )

    # Vehicles & cafe (10) -> total 36 materials (<= 40)
    m["car_paint_1"] = make_principled_mat(
        "mat_car_paint_red", (0.38, 0.03, 0.04),
        roughness=0.18, metallic=0.65, specular=0.65, coat=1.0, coat_roughness=0.04,
    )
    m["car_paint_2"] = make_principled_mat(
        "mat_car_paint_blue", (0.14, 0.22, 0.34),
        roughness=0.18, metallic=0.65, specular=0.65, coat=1.0, coat_roughness=0.04,
    )
    m["rubber"] = make_principled_mat(
        "mat_rubber", (0.028, 0.028, 0.032),
        roughness=0.74, specular=0.30,
    )
    m["chrome"] = make_principled_mat(
        "mat_chrome", (0.78, 0.80, 0.83),
        roughness=0.14, metallic=0.96, specular=0.70,
    )
    m["car_glass"] = make_principled_mat(
        "mat_car_glass", (0.025, 0.045, 0.065),
        roughness=0.05, metallic=0.12, specular=0.90, coat=1.0, coat_roughness=0.02,
    )
    m["headlight"] = make_principled_mat(
        "mat_headlight", (0.95, 0.94, 0.88),
        roughness=0.10, specular=0.80,
        emission_color=(1.0, 0.96, 0.86), emission_strength=3.5,
    )
    m["taillight"] = make_principled_mat(
        "mat_taillight", (0.55, 0.02, 0.02),
        roughness=0.14, specular=0.75,
        emission_color=(0.85, 0.03, 0.02), emission_strength=0.9,
    )
    m["bike_frame"] = make_principled_mat(
        "mat_bike_frame", (0.045, 0.23, 0.19),
        roughness=0.22, metallic=0.55, specular=0.60, coat=0.8, coat_roughness=0.06,
    )
    m["table_marble"] = make_principled_mat(
        "mat_table_marble", (0.78, 0.75, 0.70),
        roughness=0.24, specular=0.55, coat=0.4, coat_roughness=0.12,
        bump_type="noise", bump_scale=7.0, rough_var=0.05, color_var=0.10,
    )
    m["rattan"] = make_principled_mat(
        "mat_rattan", (0.52, 0.36, 0.16),
        roughness=0.62, specular=0.35,
        bump_type="weave", bump_scale=30.0, color_var=0.14,
    )

    assert len(bpy.data.materials) <= 40, f"Too many materials: {len(bpy.data.materials)}"
    return m


# ==============================================================================
# BMesh & Object Helpers
# ==============================================================================

def link_obj(obj, parent=None, location=(0, 0, 0), rotation=(0, 0, 0)):
    bpy.context.scene.collection.objects.link(obj)
    obj.location = location
    obj.rotation_euler = rotation
    if parent is not None:
        obj.parent = parent
    return obj


def make_empty(name, location=(0, 0, 0), rotation=(0, 0, 0), parent=None):
    obj = bpy.data.objects.new(name, None)
    obj.empty_display_type = 'PLAIN_AXES'
    obj.empty_display_size = 0.25
    return link_obj(obj, parent=parent, location=location, rotation=rotation)


def finish_mesh(bm, name, materials=None, smooth_angle=None):
    """Convert bmesh to Mesh datablock, optionally splitting sharp edges and smoothing curves."""
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    if smooth_angle is not None:
        thresh = math.radians(smooth_angle)
        sharp_edges = [
            e for e in bm.edges
            if len(e.link_faces) == 2 and e.calc_face_angle(0.0) > thresh
        ]
        if sharp_edges:
            bmesh.ops.split_edges(bm, edges=sharp_edges)
        for f in bm.faces:
            f.smooth = True

    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()

    if materials:
        for mat in materials:
            mesh.materials.append(mat)
    mesh.update()
    return mesh


def bm_add_box(bm, center, size, mat_idx=0, rot_euler=(0, 0, 0), bevel=0.0):
    cx, cy, cz = center
    sx, sy, sz = size
    mat = (
        Matrix.Translation((cx, cy, cz))
        @ Euler(rot_euler, 'XYZ').to_matrix().to_4x4()
        @ Matrix.Diagonal((sx, sy, sz, 1.0))
    )
    ret = bmesh.ops.create_cube(bm, size=1.0, matrix=mat)
    verts = ret["verts"]
    vset = set(verts)
    faces = [f for f in bm.faces if all(v in vset for v in f.verts)]
    for f in faces:
        f.material_index = mat_idx
    if bevel > 0.0:
        edges = [e for e in bm.edges if e.verts[0] in vset and e.verts[1] in vset]
        bmesh.ops.bevel(bm, geom=edges, offset=bevel, segments=1, affect='EDGES', clamp_overlap=True)
    return verts


def bm_add_cylinder(bm, center, radius1, radius2, depth, segments=24, mat_idx=0, rot_euler=(0, 0, 0), cap_ends=True):
    mat = (
        Matrix.Translation(center)
        @ Euler(rot_euler, 'XYZ').to_matrix().to_4x4()
    )
    ret = bmesh.ops.create_cone(
        bm,
        cap_ends=cap_ends,
        cap_tris=False,
        segments=segments,
        radius1=radius1,
        radius2=radius2,
        depth=depth,
        matrix=mat,
    )
    vset = set(ret["verts"])
    for f in bm.faces:
        if all(v in vset for v in f.verts):
            f.material_index = mat_idx
    return ret["verts"]


def bm_add_tube(bm, p0, p1, r0, r1=None, segments=12, mat_idx=0, cap_ends=True):
    """Add a tapered cylinder/tube connecting 3D points p0 -> p1."""
    if r1 is None:
        r1 = r0
    v0 = Vector(p0)
    v1 = Vector(p1)
    diff = v1 - v0
    length = diff.length
    if length < 1e-6:
        return []
    mid = (v0 + v1) * 0.5
    quat = Vector((0, 0, 1)).rotation_difference(diff.normalized())
    mat = Matrix.Translation(mid) @ quat.to_matrix().to_4x4()
    ret = bmesh.ops.create_cone(
        bm,
        cap_ends=cap_ends,
        cap_tris=False,
        segments=segments,
        radius1=r0,
        radius2=r1,
        depth=length,
        matrix=mat,
    )
    vset = set(ret["verts"])
    for f in bm.faces:
        if all(v in vset for v in f.verts):
            f.material_index = mat_idx
    return ret["verts"]


def bm_add_lathe(bm, profile, segments=24, center=(0, 0, 0), mat_idx=0, cap_bottom=True, cap_top=True):
    """Revolve a list of (radius, z) pairs around Z axis centred at center=(cx, cy, cz)."""
    cx, cy, cz = center
    rings = []
    for r, z in profile:
        if r <= 1e-6:
            v = bm.verts.new((cx, cy, cz + z))
            rings.append([v])
        else:
            ring = []
            for i in range(segments):
                ang = 2.0 * math.pi * i / segments
                v = bm.verts.new((cx + r * math.cos(ang), cy + r * math.sin(ang), cz + z))
                ring.append(v)
            rings.append(ring)

    created_faces = []
    for k in range(len(rings) - 1):
        r0 = rings[k]
        r1 = rings[k + 1]
        if len(r0) == 1 and len(r1) == 1:
            continue
        elif len(r0) == 1:
            apex = r0[0]
            for i in range(segments):
                f = bm.faces.new((apex, r1[(i + 1) % segments], r1[i]))
                created_faces.append(f)
        elif len(r1) == 1:
            apex = r1[0]
            for i in range(segments):
                f = bm.faces.new((r0[i], r0[(i + 1) % segments], apex))
                created_faces.append(f)
        else:
            for i in range(segments):
                ni = (i + 1) % segments
                f = bm.faces.new((r0[i], r0[ni], r1[ni], r1[i]))
                created_faces.append(f)

    if cap_bottom and len(rings[0]) > 2:
        f = bm.faces.new(list(reversed(rings[0])))
        created_faces.append(f)
    if cap_top and len(rings[-1]) > 2:
        f = bm.faces.new(rings[-1])
        created_faces.append(f)

    for f in created_faces:
        f.material_index = mat_idx
    return rings


def bm_add_sweep_tube(bm, points, radii, segments=10, mat_idx=0, cap_start=True, cap_end=True):
    """Sweep a circular tube along a 3D polyline with per-point radii."""
    pts = [Vector(p) for p in points]
    n = len(pts)
    if n < 2:
        return []
    rings = []
    prev_nrm = None
    for idx in range(n):
        if idx == 0:
            tang = (pts[1] - pts[0]).normalized()
        elif idx == n - 1:
            tang = (pts[-1] - pts[-2]).normalized()
        else:
            t1 = (pts[idx] - pts[idx - 1]).normalized()
            t2 = (pts[idx + 1] - pts[idx]).normalized()
            tang = (t1 + t2)
            tang = tang.normalized() if tang.length > 1e-6 else t1

        if prev_nrm is None:
            ref = Vector((1, 0, 0)) if abs(tang.x) < 0.85 else Vector((0, 1, 0))
            nrm = tang.cross(ref).normalized()
        else:
            nrm = prev_nrm - tang * prev_nrm.dot(tang)
            if nrm.length < 1e-6:
                ref = Vector((1, 0, 0)) if abs(tang.x) < 0.85 else Vector((0, 1, 0))
                nrm = tang.cross(ref).normalized()
            else:
                nrm.normalize()
        prev_nrm = nrm
        binrm = tang.cross(nrm).normalized()
        r = radii[idx]
        ring = []
        for s in range(segments):
            ang = 2.0 * math.pi * s / segments
            offset = (math.cos(ang) * nrm + math.sin(ang) * binrm) * r
            ring.append(bm.verts.new(pts[idx] + offset))
        rings.append(ring)

    faces = []
    for k in range(n - 1):
        r0, r1 = rings[k], rings[k + 1]
        for s in range(segments):
            ns = (s + 1) % segments
            faces.append(bm.faces.new((r0[s], r0[ns], r1[ns], r1[s])))
    if cap_start:
        faces.append(bm.faces.new(list(reversed(rings[0]))))
    if cap_end:
        faces.append(bm.faces.new(rings[-1]))
    for f in faces:
        f.material_index = mat_idx
    return rings


def bm_add_torus(bm, center, major_r, minor_r, major_seg=32, minor_seg=10, axis='Y', mat_idx=0):
    """Add a ring/torus whose plane is perpendicular to `axis` ('X', 'Y', or 'Z')."""
    cx, cy, cz = center
    rings = []
    for i in range(major_seg):
        theta = 2.0 * math.pi * i / major_seg
        ct, st = math.cos(theta), math.sin(theta)
        ring = []
        for j in range(minor_seg):
            phi = 2.0 * math.pi * j / minor_seg
            cp, sp = math.cos(phi), math.sin(phi)
            rad = major_r + minor_r * cp
            off = minor_r * sp
            if axis == 'Y':
                x, y, z = cx + rad * ct, cy + off, cz + rad * st
            elif axis == 'Z':
                x, y, z = cx + rad * ct, cy + rad * st, cz + off
            else:
                x, y, z = cx + off, cy + rad * ct, cz + rad * st
            ring.append(bm.verts.new((x, y, z)))
        rings.append(ring)

    for i in range(major_seg):
        ni = (i + 1) % major_seg
        for j in range(minor_seg):
            nj = (j + 1) % minor_seg
            f = bm.faces.new((rings[i][j], rings[ni][j], rings[ni][nj], rings[i][nj]))
            f.material_index = mat_idx
    return rings


# ==============================================================================
# Part A: Street, Sidewalks & Markings
# ==============================================================================

def build_street(mats):
    # Roadway: centre (0, 0), X=60, Y=8, top at z=0
    bm = bmesh.new()
    bm_add_box(bm, (0.0, 0.0, -0.10), (60.0, 8.0, 0.20), mat_idx=0)
    road_mesh = finish_mesh(bm, "mesh_roadway", [mats["asphalt"]])
    link_obj(bpy.data.objects.new("roadway", road_mesh))

    # Sidewalk N & S: centre (0, ±5.5), X=60, Y=3, top at z=0.15
    for name, cy, curb_sign in (("sidewalk_N", 5.5, -1.0), ("sidewalk_S", -5.5, 1.0)):
        bm = bmesh.new()
        # Slightly chamfered curb edge along |y| = 4.0 while keeping exact AABB X=60, Y=3, Z=[0, 0.15]
        # Build profile in YZ and extrude along X from -30 to +30
        c_y = cy + curb_sign * 1.5   # ±4.0 (curb edge)
        b_y = cy - curb_sign * 1.5   # ±7.0 (building edge)
        bevel_y = c_y - curb_sign * 0.02
        prof = [
            (c_y, 0.0),
            (c_y, 0.13),
            (bevel_y, 0.15),
            (b_y, 0.15),
            (b_y, 0.0),
        ]
        if curb_sign > 0:
            prof = list(reversed(prof))
        v_left = [bm.verts.new((-30.0, y, z)) for y, z in prof]
        v_right = [bm.verts.new((30.0, y, z)) for y, z in prof]
        n = len(prof)
        for i in range(n):
            ni = (i + 1) % n
            bm.faces.new((v_left[i], v_right[i], v_right[ni], v_left[ni]))
        bm.faces.new(list(reversed(v_left)))
        bm.faces.new(v_right)
        sw_mesh = finish_mesh(bm, f"mesh_{name}", [mats["sidewalk"]])
        link_obj(bpy.data.objects.new(name, sw_mesh))

    # Shared road marking meshes (just above roadway: z in [0.002, 0.010])
    bm_d = bmesh.new()
    bm_add_box(bm_d, (0.0, 0.0, 0.006), (3.0, 0.15, 0.008), mat_idx=0)
    dash_mesh = finish_mesh(bm_d, "mesh_marking_dash", [mats["marking"]])

    dash_xs = [-27, -21, -15, -9, -3, 3, 9, 15, 21, 27]
    for idx, x in enumerate(dash_xs, start=1):
        obj = bpy.data.objects.new(f"marking_dash_{idx:02d}", dash_mesh)
        link_obj(obj, location=(float(x), 0.0, 0.0))

    bm_c = bmesh.new()
    bm_add_box(bm_c, (0.0, 0.0, 0.006), (3.0, 0.50, 0.008), mat_idx=0)
    cw_mesh = finish_mesh(bm_c, "mesh_crosswalk_stripe", [mats["marking"]])

    cw_ys = [-2.75, -1.65, -0.55, 0.55, 1.65, 2.75]
    for idx, y in enumerate(cw_ys, start=1):
        obj = bpy.data.objects.new(f"crosswalk_stripe_{idx}", cw_mesh)
        link_obj(obj, location=(12.0, float(y), 0.0))


# ==============================================================================
# Shared Building Part Meshes (Part A + Part B)
# ==============================================================================

def create_building_shared_meshes(mats):
    shared = {}

    # Window mesh (1.20 x 0.04 x 1.60), facing -Y in local space (outward = -Y)
    # Local Y spans [-0.045, -0.005] so behind frame front (-0.09) and clear of wall (0.0)
    for key, glass_mat in (("window_dark", mats["window_glass"]), ("window_lit", mats["window_lit"])):
        bm = bmesh.new()
        # Glass pane: full 1.20 x 1.60, slightly recessed
        bm_add_box(bm, (0.0, -0.022, 0.0), (1.20, 0.014, 1.60), mat_idx=0)
        # Inner sash border + French casement muntins (within exact 1.20 x 1.60)
        bm_add_box(bm, (0.0, -0.032, 0.0), (0.045, 0.026, 1.60), mat_idx=1)      # central vertical mullion
        bm_add_box(bm, (0.0, -0.032, 0.28), (1.20, 0.026, 0.042), mat_idx=1)     # upper transom bar
        bm_add_box(bm, (0.0, -0.030, -0.26), (1.20, 0.020, 0.028), mat_idx=1)    # lower crossbar
        bm_add_box(bm, (-0.58, -0.032, 0.0), (0.04, 0.026, 1.60), mat_idx=1)     # left stile
        bm_add_box(bm, (0.58, -0.032, 0.0), (0.04, 0.026, 1.60), mat_idx=1)      # right stile
        bm_add_box(bm, (0.0, -0.032, 0.78), (1.20, 0.026, 0.04), mat_idx=1)      # top rail
        bm_add_box(bm, (0.0, -0.032, -0.78), (1.20, 0.026, 0.04), mat_idx=1)     # bottom rail
        shared[key] = finish_mesh(bm, f"mesh_{key}", [glass_mat, mats["window_frame"]])

    # Window frame: 1.36 x 1.76 (X x Z), hollow surround around 1.20 x 1.60 opening, Y in [-0.09, 0.0]
    bm = bmesh.new()
    # Left & right jambs (width 0.08 each, height 1.76)
    bm_add_box(bm, (-0.64, -0.045, 0.0), (0.08, 0.09, 1.76), mat_idx=0)
    bm_add_box(bm, (0.64, -0.045, 0.0), (0.08, 0.09, 1.76), mat_idx=0)
    # Top & bottom rails (width 1.20 between jambs, height 0.08)
    bm_add_box(bm, (0.0, -0.045, 0.84), (1.20, 0.09, 0.08), mat_idx=0)
    bm_add_box(bm, (0.0, -0.045, -0.84), (1.20, 0.09, 0.08), mat_idx=0)
    # Subtle projecting lintel moulding lip on top (stays strictly within 1.36 x 1.76)
    bm_add_box(bm, (0.0, -0.055, 0.855), (1.36, 0.11, 0.05), mat_idx=1)
    shared["window_frame"] = finish_mesh(bm, "mesh_window_frame", [mats["window_frame"], mats["stone_trim"]])

    # Window sill: 1.50 x 0.16 x 0.10 centred at local (0, -0.08, 0)
    bm = bmesh.new()
    bm_add_box(bm, (0.0, -0.08, 0.015), (1.50, 0.16, 0.07), mat_idx=0)
    bm_add_box(bm, (0.0, -0.065, -0.035), (1.44, 0.13, 0.03), mat_idx=0)
    shared["window_sill"] = finish_mesh(bm, "mesh_window_sill", [mats["stone_trim"]])

    # Cornice: 12.20 x 0.32 x 0.30, top at local z=0, bottom at z=-0.30, Y in [-0.32, 0.0]
    bm = bmesh.new()
    # Lower bed mould
    bm_add_box(bm, (0.0, -0.07, -0.255), (12.04, 0.14, 0.09), mat_idx=0)
    # Middle frieze / ovolo step
    bm_add_box(bm, (0.0, -0.11, -0.16), (12.12, 0.22, 0.10), mat_idx=0)
    # Upper projecting corona (full 12.20 width, top at z=0.0)
    bm_add_box(bm, (0.0, -0.16, -0.055), (12.20, 0.32, 0.11), mat_idx=0)
    # Dentil blocks underneath corona for rich classical shadow line
    for i in range(30):
        dx = -5.8 + i * 0.4
        bm_add_box(bm, (dx, -0.23, -0.145), (0.14, 0.08, 0.06), mat_idx=0)
    shared["cornice"] = finish_mesh(bm, "mesh_cornice", [mats["stone_trim"]])

    # Residential entrance door: width 1.24, height 2.35 (local z from 0.0 to 2.35), facing -Y
    bm = bmesh.new()
    # Outer stone surround
    bm_add_box(bm, (-0.58, -0.045, 1.175), (0.08, 0.09, 2.35), mat_idx=3)
    bm_add_box(bm, (0.58, -0.045, 1.175), (0.08, 0.09, 2.35), mat_idx=3)
    bm_add_box(bm, (0.0, -0.055, 2.30), (1.24, 0.11, 0.10), mat_idx=3)
    # Door recessed wood leaf
    bm_add_box(bm, (0.0, -0.025, 1.125), (1.08, 0.04, 2.25), mat_idx=0)
    # Raised decorative wooden panels (2 lower, 2 middle)
    for sx in (-0.25, 0.25):
        bm_add_box(bm, (sx, -0.048, 0.48), (0.36, 0.025, 0.56), mat_idx=0)
        bm_add_box(bm, (sx, -0.048, 1.28), (0.36, 0.025, 0.72), mat_idx=0)
    # Upper transom fanlight glass
    bm_add_box(bm, (0.0, -0.042, 1.98), (0.94, 0.02, 0.36), mat_idx=1)
    bm_add_box(bm, (-0.28, -0.050, 1.98), (0.03, 0.022, 0.36), mat_idx=0)
    bm_add_box(bm, (0.28, -0.050, 1.98), (0.03, 0.022, 0.36), mat_idx=0)
    # Brass handle & kickplate
    bm_add_box(bm, (0.38, -0.068, 1.00), (0.04, 0.035, 0.18), mat_idx=2)
    bm_add_box(bm, (0.0, -0.048, 0.06), (1.02, 0.015, 0.10), mat_idx=2)
    shared["door"] = finish_mesh(
        bm, "mesh_door",
        [mats["door_wood"], mats["window_glass"], mats["brass"], mats["stone_trim"]],
    )

    # Shop window helper: builds 3.50 x 0.08 x 2.00 glazed showcase with real 3D interior display
    def _make_shopwindow(mesh_name, kind):
        bm = bmesh.new()
        # Mat slots:
        # 0: shop_glass (transparent glossy outer pane)
        # 1: window_frame (painted cream mullions)
        # 2: window_lit (warm backlit interior backdrop)
        # 3: bench_wood (display shelves / golden bread)
        # 4: door_wood (dark walnut shelves / crust)
        # 5: bldg_ochre (golden loaves / yellow books)
        # 6: shop_burgundy (red books / pastry box)
        # 7: shop_navy (navy books / menu)
        # 8: bldg_sage (green books)
        # 9: bldg_cream (light bread / cream books)

        # Warm cozy interior back-wall right in front of building wall (d = 0.008..0.016)
        # Use warm cream back wall + recessed warm backlit canopy glow strip along top
        bm_add_box(bm, (0.0, -0.012, -0.15), (3.40, 0.008, 1.62), mat_idx=9)
        bm_add_box(bm, (0.0, -0.012,  0.80), (3.40, 0.010, 0.28), mat_idx=2)
        # Warm glowing under-shelf cove strips for inviting interior illumination
        for sz in (-0.54, -0.04, 0.42):
            bm_add_box(bm, (0.0, -0.020, sz - 0.022), (3.32, 0.012, 0.016), mat_idx=2)

        # Wooden interior display shelves inside the 7 cm recess (d = 0.016..0.058)
        for sz in (-0.52, -0.02, 0.44):
            bm_add_box(bm, (0.0, -0.036, sz), (3.36, 0.044, 0.036), mat_idx=4)

        if kind == "bakery":
            # Lower & middle shelves: rich golden round boules, crusty loaves, upright baguettes & patisserie cakes!
            for shelf_z in (-0.50, 0.00):
                for bx in (-1.34, -0.92, -0.26, 0.18, 0.88, 1.32):
                    # Golden crusty boule loaf with darker base
                    bm_add_box(bm, (bx, -0.036, shelf_z + 0.085), (0.30, 0.038, 0.14), mat_idx=5, bevel=0.035)
                # Upright golden baguettes in dark wicker baskets
                for bx in (-1.56, -0.74, 0.42, 1.54):
                    bm_add_box(bm, (bx, -0.036, shelf_z + 0.07), (0.14, 0.036, 0.13), mat_idx=4, bevel=0.01)
                    bm_add_box(bm, (bx - 0.02, -0.036, shelf_z + 0.20), (0.055, 0.028, 0.26), mat_idx=5, bevel=0.014)
                    bm_add_box(bm, (bx + 0.03, -0.036, shelf_z + 0.22), (0.055, 0.028, 0.28), mat_idx=3, bevel=0.014)
                # Patisserie cake stands & burgundy pastry boxes
                for bx in (-0.04, 1.10):
                    bm_add_box(bm, (bx, -0.036, shelf_z + 0.095), (0.24, 0.036, 0.16), mat_idx=6, bevel=0.01)
                    bm_add_box(bm, (bx, -0.036, shelf_z + 0.20), (0.18, 0.032, 0.07), mat_idx=9, bevel=0.012)
            # Upper shelf: rustic pastry baskets & warm jars
            for bx in (-1.28, -0.82, -0.22, 0.24, 0.86, 1.30):
                bm_add_box(bm, (bx, -0.036, 0.58), (0.26, 0.034, 0.22), mat_idx=3, bevel=0.02)
                bm_add_box(bm, (bx, -0.036, 0.71), (0.20, 0.030, 0.06), mat_idx=5, bevel=0.012)
        else:
            # Bookstore shelves packed with colourful upright & tilted books!
            book_mats = [6, 7, 8, 5, 4, 3, 6, 8, 7, 5]
            for s_idx, shelf_z in enumerate((-0.50, 0.00, 0.46)):
                x_cur = -1.62
                b_i = s_idx * 5
                while x_cur < 1.54:
                    bw = 0.058 + 0.026 * ((b_i * 7) % 3)
                    bh = 0.25 + 0.06 * ((b_i * 11) % 4)
                    if x_cur + bw > 1.62:
                        break
                    if b_i % 9 == 4:
                        x_cur += 0.08
                        b_i += 1
                        continue
                    bm_add_box(bm, (x_cur + bw * 0.5, -0.036, shelf_z + bh * 0.5 + 0.01), (bw * 0.92, 0.038, bh), mat_idx=book_mats[b_i % len(book_mats)])
                    x_cur += bw + 0.006
                    b_i += 1

        # Outer semi-transparent glossy glass pane (d = 0.064)
        bm_add_box(bm, (0.0, -0.064, 0.0), (3.44, 0.006, 1.94), mat_idx=0)

        # Outer frame & crisp mullions spanning EXACTLY 3.50 x 2.00 (d = 0.005..0.080)
        bm_add_box(bm, (0.0, -0.042, 0.97), (3.50, 0.075, 0.06), mat_idx=1)
        bm_add_box(bm, (0.0, -0.042, -0.97), (3.50, 0.075, 0.06), mat_idx=1)
        bm_add_box(bm, (-1.72, -0.042, 0.0), (0.06, 0.075, 2.00), mat_idx=1)
        bm_add_box(bm, (1.72, -0.042, 0.0), (0.06, 0.075, 2.00), mat_idx=1)
        # Vertical pane dividers (3 bays) + upper transom bar
        bm_add_box(bm, (-0.58, -0.068, 0.0), (0.045, 0.024, 1.94), mat_idx=1)
        bm_add_box(bm, (0.58, -0.068, 0.0), (0.045, 0.024, 1.94), mat_idx=1)
        bm_add_box(bm, (0.0, -0.068, 0.45), (3.44, 0.024, 0.045), mat_idx=1)

        return finish_mesh(
            bm, mesh_name,
            [
                mats["shop_glass"], mats["window_frame"], mats["window_lit"],
                mats["bench_wood"], mats["door_wood"], mats["bldg_ochre"],
                mats["shop_burgundy"], mats["shop_navy"], mats["bldg_sage"], mats["bldg_cream"],
            ],
        )

    shared["shopwindow_bakery"] = _make_shopwindow("mesh_shopwindow_bakery", "bakery")
    shared["shopwindow_books"] = _make_shopwindow("mesh_shopwindow_books", "books")

    # Balcony slab: 1.60 x 0.60 x 0.10 centred at (0, 0, 0)
    bm = bmesh.new()
    bm_add_box(bm, (0.0, 0.0, 0.015), (1.60, 0.60, 0.07), mat_idx=0)
    bm_add_box(bm, (0.0, 0.015, -0.035), (1.52, 0.56, 0.03), mat_idx=0)
    shared["balcony_slab"] = finish_mesh(bm, "mesh_balcony_slab", [mats["stone_trim"]])

    # Balcony baluster: vertical bar 0.90 m tall centred at (0, 0, 0)
    bm = bmesh.new()
    bm_add_cylinder(bm, (0.0, 0.0, 0.0), 0.013, 0.013, 0.90, segments=10, mat_idx=0)
    # Decorative wrought-iron centre ring collar
    bm_add_cylinder(bm, (0.0, 0.0, 0.0), 0.022, 0.022, 0.06, segments=10, mat_idx=0)
    shared["baluster"] = finish_mesh(bm, "mesh_baluster", [mats["cast_iron"]], smooth_angle=40)

    # Balcony handrail: 1.60 m long along X, centred at (0, 0, 0)
    bm = bmesh.new()
    bm_add_box(bm, (0.0, 0.0, 0.0), (1.60, 0.055, 0.04), mat_idx=0, bevel=0.008)
    shared["balcony_rail"] = finish_mesh(bm, "mesh_balcony_rail", [mats["cast_iron"]])

    # Balcony side return bar (connects front handrail to wall, non-checked decorative accent)
    bm = bmesh.new()
    bm_add_box(bm, (0.0, 0.275, 0.0), (0.04, 0.55, 0.035), mat_idx=0)
    bm_add_cylinder(bm, (0.0, 0.25, -0.47), 0.012, 0.012, 0.90, segments=8, mat_idx=0)
    shared["balcony_side"] = finish_mesh(bm, "mesh_balcony_side", [mats["cast_iron"]], smooth_angle=40)

    # Ground-floor architectural parlour casement bay (non-window accent for residential facades)
    bm = bmesh.new()
    # Stone surround
    bm_add_box(bm, (0.0, -0.04, 0.0), (1.38, 0.08, 1.88), mat_idx=0)
    # Recessed dark glass
    bm_add_box(bm, (0.0, -0.055, 0.0), (1.16, 0.06, 1.66), mat_idx=1)
    # Muntins
    bm_add_box(bm, (0.0, -0.068, 0.0), (0.045, 0.045, 1.66), mat_idx=2)
    bm_add_box(bm, (0.0, -0.068, 0.25), (1.16, 0.045, 0.045), mat_idx=2)
    bm_add_box(bm, (0.0, -0.068, -0.25), (1.16, 0.045, 0.045), mat_idx=2)
    # Sill & lintel
    bm_add_box(bm, (0.0, -0.075, -0.96), (1.50, 0.15, 0.09), mat_idx=0)
    bm_add_box(bm, (0.0, -0.07, 0.96), (1.46, 0.14, 0.10), mat_idx=0)
    shared["gf_bay"] = finish_mesh(
        bm, "mesh_gf_bay",
        [mats["stone_trim"], mats["window_glass"], mats["window_frame"]],
    )

    return shared


def build_buildings(mats, shared):
    # Deterministic lit-window pattern (building_name, window_1based_index)
    lit_windows = {
        ("building_N1", 2), ("building_N1", 7),
        ("building_N2", 3), ("building_N2", 6), ("building_N2", 10),
        ("building_N3", 1), ("building_N3", 4), ("building_N3", 6),
        ("building_N4", 2), ("building_N4", 8), ("building_N4", 11), ("building_N4", 15),
        ("building_N5", 4), ("building_N5", 9),
        ("building_S1", 3), ("building_S1", 8), ("building_S1", 10),
        ("building_S2", 2), ("building_S2", 5),
        ("building_S3", 1), ("building_S3", 7), ("building_S3", 12), ("building_S3", 14),
        ("building_S4", 3), ("building_S4", 6),
        ("building_S5", 2), ("building_S5", 5), ("building_S5", 11),
    }

    specs = [
        # (name, cx, cy, height, upper_floors, mat_key, shop_info, balconies, door_z)
        ("building_N1", -24.0,  10.0, 10.0, 2, "bldg_ochre", None, False, 0.15),
        ("building_N2", -12.0,  10.0, 13.0, 3, "bldg_cream", None, True,  0.15),
        ("building_N3",   0.0,  10.0, 10.0, 2, "bldg_brick", ("BOULANGERIE", -1.5, "shop_burgundy"), False, 0.15),
        ("building_N4",  12.0,  10.0, 16.0, 4, "bldg_slate", None, False, 0.15),
        ("building_N5",  24.0,  10.0, 13.0, 3, "bldg_sage",  None, False, 0.15),
        ("building_S1", -24.0, -10.0, 13.0, 3, "bldg_brick", None, False, 0.15),
        ("building_S2", -12.0, -10.0, 10.0, 2, "bldg_slate", ("LIBRAIRIE", -13.5, "shop_navy"), False, 0.15),
        ("building_S3",   0.0, -10.0, 16.0, 4, "bldg_cream", None, True,  0.15),
        ("building_S4",  12.0, -10.0, 10.0, 2, "bldg_sage",  None, False, 0.60),
        ("building_S5",  24.0, -10.0, 13.0, 3, "bldg_ochre", None, False, 0.15),
    ]

    for name, cx, cy, height, upper_floors, mat_key, shop_info, has_balconies, door_z in specs:
        side = 1.0 if cy > 0 else -1.0  # +1 North, -1 South
        front_y = side * 7.0
        out_y = -side                   # -1 on North (faces -Y), +1 on South (faces +Y)
        rot_z = 0.0 if side > 0 else math.pi

        parent = make_empty(name, location=(cx, cy, 0.0))

        # 1. Body: exact 12 x 6 x height, bottom at z=0, single material with exact linear RGB
        bm_body = bmesh.new()
        bm_add_box(bm_body, (0.0, 0.0, height * 0.5), (12.0, 6.0, height), mat_idx=0)
        body_mesh = finish_mesh(bm_body, f"mesh_{name}_body", [mats[mat_key]])
        link_obj(bpy.data.objects.new(f"{name}_body", body_mesh), parent=parent)

        # Local facade Y offset relative to parent (cx, cy, 0): front face is at local y = -3.0*side
        fy_local = front_y - cy  # -3.0 for North, +3.0 for South

        # 2. Door: centred +4 m along X from building centre
        door_obj = bpy.data.objects.new(f"{name}_door_1", shared["door"])
        link_obj(
            door_obj, parent=parent,
            location=(4.0, fy_local, door_z),
            rotation=(0.0, 0.0, rot_z),
        )

        # 3. Upper floor windows, frames & sills
        win_idx = 0
        for fl in range(upper_floors):
            wz = 5.6 + 3.0 * fl
            for dx in (-4.5, -1.5, 1.5, 4.5):
                win_idx += 1
                w_key = "window_lit" if (name, win_idx) in lit_windows else "window_dark"
                w_obj = bpy.data.objects.new(f"{name}_window_{win_idx}", shared[w_key])
                link_obj(w_obj, parent=parent, location=(dx, fy_local, wz), rotation=(0.0, 0.0, rot_z))

                f_obj = bpy.data.objects.new(f"{name}_frame_{win_idx}", shared["window_frame"])
                link_obj(f_obj, parent=parent, location=(dx, fy_local, wz), rotation=(0.0, 0.0, rot_z))

                s_obj = bpy.data.objects.new(f"{name}_sill_{win_idx}", shared["window_sill"])
                link_obj(s_obj, parent=parent, location=(dx, fy_local, wz - 0.86), rotation=(0.0, 0.0, rot_z))

        # 4. Cornice: 12.2 x 0.3 whose top is at z = height
        c_obj = bpy.data.objects.new(f"{name}_cornice_1", shared["cornice"])
        link_obj(c_obj, parent=parent, location=(0.0, fy_local, height), rotation=(0.0, 0.0, rot_z))

        # 5. Architectural plinth & horizontal stringcourse belt between ground & upper floors
        bm_trim = bmesh.new()
        # Belt course at z = 3.94..4.08 (for shopfronts put just above fascia at 3.98..4.10)
        belt_z = 4.04 if shop_info else 3.98
        bm_add_box(bm_trim, (0.0, -0.055, belt_z), (12.0, 0.11, 0.14), mat_idx=0)
        # Subtle mid-height cornice line on taller 3-4 upper floor buildings
        if upper_floors >= 3:
            bm_add_box(bm_trim, (0.0, -0.035, 7.0), (12.0, 0.07, 0.08), mat_idx=0)
        # Stone plinth base course along bottom of facade (left of door and right of door)
        # Door is at local x = +4.0 (world +4), which in rotated local space (South rot_z=pi) flips X!
        # So build plinth in unrotated building-parent coordinates instead!
        bm_trim.free()

        bm_trim = bmesh.new()
        # Horizontal belt course in building-parent space
        bm_add_box(bm_trim, (0.0, fy_local + out_y * 0.055, belt_z), (12.0, 0.11, 0.14), mat_idx=0)
        if upper_floors >= 3:
            bm_add_box(bm_trim, (0.0, fy_local + out_y * 0.035, 7.0), (12.0, 0.07, 0.08), mat_idx=0)
        # Plinth segments avoiding the door opening (x in [3.35, 4.65])
        if shop_info is None:
            bm_add_box(bm_trim, (-1.325, fy_local + out_y * 0.025, 0.38), (9.35, 0.05, 0.46), mat_idx=0)
            bm_add_box(bm_trim, (5.325, fy_local + out_y * 0.025, 0.38), (1.35, 0.05, 0.46), mat_idx=0)
            # If raised entrance (building_S4), add solid stone foundation panel under door sill
            if door_z > 0.2:
                bm_add_box(bm_trim, (4.0, fy_local + out_y * 0.03, 0.375), (1.30, 0.06, 0.45), mat_idx=0)
            # Corner quoins / vertical pilasters at edges of each building for crisp separation
            for qx in (-5.90, 5.90):
                bm_add_box(bm_trim, (qx, fy_local + out_y * 0.02, height * 0.5), (0.20, 0.04, height - 0.32), mat_idx=0)
        trim_mesh = finish_mesh(bm_trim, f"mesh_{name}_trim", [mats["stone_trim"]])
        link_obj(bpy.data.objects.new(f"{name}_trim_1", trim_mesh), parent=parent)

        # 6. Residential ground-floor parlour bays OR Shopfront + _shopwindow_1 + _sign_text
        if shop_info is None:
            for b_idx, dx in enumerate((-4.2, -1.5, 1.2), start=1):
                bay_obj = bpy.data.objects.new(f"{name}_gf_bay_{b_idx}", shared["gf_bay"])
                link_obj(
                    bay_obj, parent=parent,
                    location=(dx, fy_local, 1.85),
                    rotation=(0.0, 0.0, rot_z),
                )
        else:
            sign_label, shop_wx, shop_mat_key = shop_info
            shop_dx = shop_wx - cx  # -1.5 for both N3 and S2

            # Glazed _shopwindow_1: 3.5 x 2.0 centred at (shop_wx, front_y, 1.6)
            sw_key = "shopwindow_bakery" if sign_label == "BOULANGERIE" else "shopwindow_books"
            sw_obj = bpy.data.objects.new(f"{name}_shopwindow_1", shared[sw_key])
            link_obj(
                sw_obj, parent=parent,
                location=(shop_dx, fy_local, 1.60),
                rotation=(0.0, 0.0, rot_z),
            )

            # Full-width Parisian wooden shopfront boiserie & fascia panel
            bm_sf = bmesh.new()
            # Mat slots: 0=shop_mat, 1=brass, 2=cast_iron (chalk menu board), 3=stone_trim (base plinth)
            # Low stone kerb plinth under full shopfront (avoiding door at x=4.0)
            bm_add_box(bm_sf, (-1.28, fy_local + out_y * 0.04, 0.22), (9.04, 0.08, 0.14), mat_idx=3)
            bm_add_box(bm_sf, (5.26, fy_local + out_y * 0.04, 0.22), (1.08, 0.08, 0.14), mat_idx=3)

            # Left full wood boiserie wall panel (x from -5.75 to -3.25)
            bm_add_box(bm_sf, (-4.50, fy_local + out_y * 0.032, 1.84), (2.50, 0.064, 3.16), mat_idx=0)
            # Outer gold-trimmed boiserie panel matching right side + tasteful framed chalkboard menu inside
            bm_add_box(bm_sf, (-4.50, fy_local + out_y * 0.070, 2.05), (1.76, 0.022, 1.68), mat_idx=1)
            bm_add_box(bm_sf, (-4.50, fy_local + out_y * 0.074, 2.05), (1.64, 0.020, 1.56), mat_idx=0)
            # Framed slate menu plaque centred on left boiserie with decorative gold header & chalk lines
            bm_add_box(bm_sf, (-4.50, fy_local + out_y * 0.088, 2.05), (0.96, 0.020, 1.12), mat_idx=1)
            bm_add_box(bm_sf, (-4.50, fy_local + out_y * 0.092, 2.05), (0.86, 0.018, 1.02), mat_idx=2)
            bm_add_box(bm_sf, (-4.50, fy_local + out_y * 0.104, 2.40), (0.56, 0.008, 0.055), mat_idx=1)
            for mz in (2.22, 2.06, 1.90, 1.74):
                bm_add_box(bm_sf, (-4.50, fy_local + out_y * 0.103, mz), (0.62, 0.006, 0.022), mat_idx=3)
            bm_add_box(bm_sf, (-4.50, fy_local + out_y * 0.070, 0.65), (1.76, 0.022, 0.66), mat_idx=1)
            bm_add_box(bm_sf, (-4.50, fy_local + out_y * 0.074, 0.65), (1.64, 0.020, 0.54), mat_idx=0)

            # Right boiserie wall panel between shop window and door (x from +0.25 to +3.36)
            bm_add_box(bm_sf, (1.805, fy_local + out_y * 0.032, 1.84), (3.11, 0.064, 3.16), mat_idx=0)
            # Two elegant vertical framed boiserie panels between window and door (behind right cafe table!)
            for px in (1.06, 2.55):
                bm_add_box(bm_sf, (px, fy_local + out_y * 0.070, 2.05), (1.14, 0.022, 1.68), mat_idx=1)
                bm_add_box(bm_sf, (px, fy_local + out_y * 0.074, 2.05), (1.02, 0.020, 1.56), mat_idx=0)
                bm_add_box(bm_sf, (px, fy_local + out_y * 0.070, 0.65), (1.14, 0.022, 0.66), mat_idx=1)
                bm_add_box(bm_sf, (px, fy_local + out_y * 0.074, 0.65), (1.02, 0.020, 0.54), mat_idx=0)

            # Far-right boiserie strip beside door (x from +4.64 to +5.75)
            bm_add_box(bm_sf, (5.195, fy_local + out_y * 0.032, 1.84), (1.11, 0.064, 3.16), mat_idx=0)

            # Stallriser below shop window (z = 0.22..0.60)
            bm_add_box(bm_sf, (shop_dx, fy_local + out_y * 0.045, 0.41), (3.60, 0.09, 0.38), mat_idx=0)
            for px in (shop_dx - 1.15, shop_dx, shop_dx + 1.15):
                bm_add_box(bm_sf, (px, fy_local + out_y * 0.092, 0.41), (0.95, 0.018, 0.24), mat_idx=1)
                bm_add_box(bm_sf, (px, fy_local + out_y * 0.096, 0.41), (0.85, 0.016, 0.16), mat_idx=0)

            # Fluted classical pilasters framing bays & door
            for px in (-5.72, -3.32, 0.32, 1.805, 3.30, 4.70, 5.72):
                bm_add_box(bm_sf, (px, fy_local + out_y * 0.060, 1.80), (0.20, 0.12, 3.24), mat_idx=0)
                # Capital & base blocks
                bm_add_box(bm_sf, (px, fy_local + out_y * 0.072, 3.34), (0.26, 0.14, 0.12), mat_idx=0)
                bm_add_box(bm_sf, (px, fy_local + out_y * 0.072, 0.30), (0.26, 0.14, 0.22), mat_idx=0)

            # Spandrel above shop window (z = 2.60..3.42) & above door (z = 2.50..3.42)
            bm_add_box(bm_sf, (shop_dx, fy_local + out_y * 0.042, 3.01), (3.80, 0.084, 0.82), mat_idx=0)
            bm_add_box(bm_sf, (4.0, fy_local + out_y * 0.042, 2.96), (1.60, 0.084, 0.92), mat_idx=0)

            # Full fascia signboard backing panel (z = 3.42..3.98, strictly above z = 3.4)
            bm_add_box(bm_sf, (0.0, fy_local + out_y * 0.070, 3.70), (11.68, 0.14, 0.56), mat_idx=0)
            # Moulded projecting timber shopfront cornice above fascia
            bm_add_box(bm_sf, (0.0, fy_local + out_y * 0.105, 3.99), (11.84, 0.21, 0.08), mat_idx=0)
            # Brass decorative top & bottom moulding rails on fascia
            bm_add_box(bm_sf, (0.0, fy_local + out_y * 0.142, 3.94), (11.60, 0.03, 0.035), mat_idx=1)
            bm_add_box(bm_sf, (0.0, fy_local + out_y * 0.142, 3.46), (11.60, 0.03, 0.035), mat_idx=1)

            sf_mesh = finish_mesh(
                bm_sf, f"mesh_{name}_shopfront",
                [mats[shop_mat_key], mats["brass"], mats["cast_iron"], mats["stone_trim"]],
            )
            link_obj(bpy.data.objects.new(f"{name}_shopfront_1", sf_mesh), parent=parent)

            # Blender Text object <building>_sign_text above z = 3.4
            font_curve = bpy.data.curves.new(name=f"curve_{name}_sign_text", type='FONT')
            font_curve.body = sign_label
            font_curve.size = 0.44
            font_curve.space_character = 1.08
            font_curve.extrude = 0.026
            font_curve.bevel_depth = 0.005
            font_curve.bevel_resolution = 1
            font_curve.align_x = 'CENTER'
            font_curve.align_y = 'CENTER'
            font_curve.materials.append(mats["brass"])

            sign_obj = bpy.data.objects.new(f"{name}_sign_text", font_curve)
            sign_rot = (math.pi * 0.5, 0.0, 0.0 if side > 0 else math.pi)
            link_obj(
                sign_obj, parent=parent,
                location=(0.0, fy_local + out_y * 0.155, 3.70),
                rotation=sign_rot,
            )

        # 6b. European wooden shutters on ochre & sage facades (N1, N5, S4, S5)
        if name in ("building_N1", "building_N5", "building_S4", "building_S5"):
            shutter_mat = mats["shop_navy"] if name in ("building_N1", "building_S5") else mats["door_wood"]
            bm_sh = bmesh.new()
            for fl in range(upper_floors):
                wz = 5.6 + 3.0 * fl
                for dx in (-4.5, -1.5, 1.5, 4.5):
                    for s_side in (-1.0, 1.0):
                        sx = dx + s_side * 0.89  # sits right beside 1.36m frame edge (0.68..1.10)
                        bm_add_box(bm_sh, (sx, fy_local + out_y * 0.04, wz), (0.40, 0.04, 1.66), mat_idx=0)
                        # Recessed shutter panels (top & bottom louver frames)
                        bm_add_box(bm_sh, (sx, fy_local + out_y * 0.062, wz + 0.38), (0.28, 0.014, 0.64), mat_idx=1)
                        bm_add_box(bm_sh, (sx, fy_local + out_y * 0.062, wz - 0.38), (0.28, 0.014, 0.64), mat_idx=1)
            sh_mesh = finish_mesh(bm_sh, f"mesh_{name}_shutters", [shutter_mat, mats["cast_iron"]])
            link_obj(bpy.data.objects.new(f"{name}_shutters_1", sh_mesh), parent=parent)

        # 6c. Rooftop zinc deck + stone coping + skylights (stays <= H + 0.035, well within 0.06 m!)
        bm_roof = bmesh.new()
        # Dark zinc flat roof deck slightly recessed inside coping
        bm_add_box(bm_roof, (0.0, 0.0, height + 0.004), (11.50, 5.50, 0.008), mat_idx=0)
        # Standing-seam zinc ribs running front-to-back
        for rx in (-4.8, -3.2, -1.6, 0.0, 1.6, 3.2, 4.8):
            bm_add_box(bm_roof, (rx, 0.0, height + 0.012), (0.06, 5.45, 0.014), mat_idx=0)
        # Pale stone coping perimeter parapet (top at height + 0.032)
        bm_add_box(bm_roof, (0.0,  2.86, height + 0.016), (12.00, 0.28, 0.032), mat_idx=1)
        bm_add_box(bm_roof, (0.0, -2.86, height + 0.016), (12.00, 0.28, 0.032), mat_idx=1)
        bm_add_box(bm_roof, (-5.86, 0.0, height + 0.016), (0.28, 5.44, 0.032), mat_idx=1)
        bm_add_box(bm_roof, ( 5.86, 0.0, height + 0.016), (0.28, 5.44, 0.032), mat_idx=1)
        # Two low architectural glazed skylights
        for skx in (-2.8, 2.8):
            bm_add_box(bm_roof, (skx, 0.0, height + 0.018), (1.80, 1.20, 0.028), mat_idx=1)
            bm_add_box(bm_roof, (skx, 0.0, height + 0.034), (1.64, 1.04, 0.008), mat_idx=2)
        roof_mesh = finish_mesh(bm_roof, f"mesh_{name}_roof", [mats["roof_zinc"], mats["stone_trim"], mats["window_glass"]])
        link_obj(bpy.data.objects.new(f"{name}_roof_1", roof_mesh), parent=parent)

        # 6d. Back-wall courtyard architecture (visible in aerial view!)
        back_y_local = -fy_local  # +3.0 for North, -3.0 for South
        back_out = -out_y         # +1 for North, -1 for South
        bm_back = bmesh.new()
        # Back top coping cornice & ground/floor stone belt courses
        bm_add_box(bm_back, (0.0, back_y_local + back_out * 0.04, height - 0.12), (12.0, 0.08, 0.24), mat_idx=0)
        bm_add_box(bm_back, (0.0, back_y_local + back_out * 0.03, 4.00), (12.0, 0.06, 0.14), mat_idx=0)
        bm_add_box(bm_back, (0.0, back_y_local + back_out * 0.02, 0.40), (12.0, 0.04, 0.50), mat_idx=0)
        # Simple courtyard casements on back face (NOT named _window_!)
        for fl in range(upper_floors):
            wz = 5.6 + 3.0 * fl
            for dx in (-4.0, -1.3, 1.3, 4.0):
                bm_add_box(bm_back, (dx, back_y_local + back_out * 0.025, wz), (1.22, 0.05, 1.62), mat_idx=1)
                bm_add_box(bm_back, (dx, back_y_local + back_out * 0.040, wz), (1.06, 0.03, 1.46), mat_idx=2)
                bm_add_box(bm_back, (dx, back_y_local + back_out * 0.050, wz - 0.84), (1.32, 0.10, 0.08), mat_idx=0)
        # Back courtyard ground-floor openings
        for dx in (-3.5, 0.0):
            bm_add_box(bm_back, (dx, back_y_local + back_out * 0.025, 1.85), (1.26, 0.05, 1.72), mat_idx=1)
            bm_add_box(bm_back, (dx, back_y_local + back_out * 0.040, 1.85), (1.10, 0.03, 1.56), mat_idx=2)
        bm_add_box(bm_back, (3.6, back_y_local + back_out * 0.025, 1.25), (1.12, 0.05, 2.20), mat_idx=3)
        back_mesh = finish_mesh(
            bm_back, f"mesh_{name}_back",
            [mats["stone_trim"], mats["window_frame"], mats["window_glass"], mats["door_wood"]],
        )
        link_obj(bpy.data.objects.new(f"{name}_back_1", back_mesh), parent=parent)

        # 7. Balconies on building_N2 and building_S3
        if has_balconies:
            bal_y = side * 6.70      # +6.70 on N2, -6.70 on S3
            rail_y = side * 6.45     # +6.45 on N2, -6.45 on S3
            bal_xs = (-1.5, 1.5)     # world x = -13.5,-10.5 for N2; -1.5, 1.5 for S3
            baluster_idx = 0
            side_idx = 0
            for b_idx, bdx in enumerate(bal_xs, start=1):
                # Balcony slab: 1.6 x 0.6 x 0.1 centred at (cx+bdx, bal_y, 7.65)
                b_obj = bpy.data.objects.new(f"{name}_balcony_{b_idx}", shared["balcony_slab"])
                link_obj(
                    b_obj, parent=parent,
                    location=(bdx, bal_y - cy, 7.65),
                    rotation=(0.0, 0.0, rot_z),
                )

                # 8 vertical balusters: 0.9 m tall every 0.2 m from bdx - 0.7, at rail_y, z = 8.15
                for i in range(8):
                    baluster_idx += 1
                    bx = bdx - 0.7 + i * 0.2
                    bar_obj = bpy.data.objects.new(f"{name}_baluster_{baluster_idx}", shared["baluster"])
                    link_obj(bar_obj, parent=parent, location=(bx, rail_y - cy, 8.15))

                # Handrail: 1.6 m long above them at z = 8.62
                r_obj = bpy.data.objects.new(f"{name}_rail_{b_idx}", shared["balcony_rail"])
                link_obj(r_obj, parent=parent, location=(bdx, rail_y - cy, 8.62))

                # Subtle side return rails back to facade wall (separate name, stays inside slab X/Y)
                for s_sign in (-1.0, 1.0):
                    side_idx += 1
                    sr_obj = bpy.data.objects.new(f"{name}_balcony_side_{side_idx}", shared["balcony_side"])
                    link_obj(
                        sr_obj, parent=parent,
                        location=(bdx + s_sign * 0.77, rail_y - cy, 8.62),
                        rotation=(0.0, 0.0, rot_z),
                    )


# ==============================================================================
# Part B: Repeated Street Furniture (LINKED DUPLICATES!)
# ==============================================================================

def build_lamps(mats):
    """6 European street lamps, linked duplicates.
    Local AABB: X in [-0.14, 0.14], Y in [-0.38, 0.38] (centre 0), Z in [0.0, 4.0].
    North lamps: rot_z=0 (pole at +0.28, arm/head extends toward -Y street).
    South lamps: rot_z=pi (pole at -0.28, arm/head extends toward +Y street).
    """
    pole_y = 0.28
    head_y = -0.24

    # _pole (round, 24 segments per ring)
    bm_pole = bmesh.new()
    profile = [
        (0.100, 0.00),
        (0.100, 0.12),
        (0.088, 0.16),
        (0.082, 0.65),
        (0.095, 0.70),
        (0.068, 0.76),
        (0.064, 1.50),
        (0.056, 2.60),
        (0.066, 2.65),
        (0.048, 2.70),
        (0.042, 3.55),
        (0.058, 3.60),
        (0.032, 3.66),
        (0.000, 3.76),
    ]
    bm_add_lathe(bm_pole, profile, segments=24, center=(0.0, pole_y, 0.0), mat_idx=0, cap_bottom=True, cap_top=False)
    mesh_pole = finish_mesh(bm_pole, "mesh_lamp_pole", [mats["cast_iron"]], smooth_angle=38)

    # _arm (curved European swan-neck bracket + ornamental inner scroll)
    bm_arm = bmesh.new()
    arm_pts = [
        (0.0, pole_y, 3.45),
        (0.0, pole_y - 0.12, 3.64),
        (0.0, pole_y - 0.28, 3.80),
        (0.0, head_y + 0.06, 3.88),
        (0.0, head_y, 3.85),
    ]
    bm_add_sweep_tube(bm_arm, arm_pts, [0.026, 0.022, 0.020, 0.018, 0.018], segments=10, mat_idx=0)
    # Decorative lower scroll brace
    brace_pts = [
        (0.0, pole_y, 3.12),
        (0.0, pole_y - 0.12, 3.24),
        (0.0, pole_y - 0.18, 3.42),
        (0.0, pole_y - 0.24, 3.62),
        (0.0, pole_y - 0.30, 3.74),
    ]
    bm_add_sweep_tube(bm_arm, brace_pts, [0.014] * len(brace_pts), segments=8, mat_idx=0)
    mesh_arm = finish_mesh(bm_arm, "mesh_lamp_arm", [mats["cast_iron"]], smooth_angle=40)

    # _head (classic European lantern with emissive glass, reaching z=4.00 & y=-0.38)
    bm_head = bmesh.new()
    # Lower decorative finial & base ring
    bm_add_lathe(
        bm_head,
        [(0.0, 3.44), (0.045, 3.48), (0.095, 3.53), (0.095, 3.56)],
        segments=12, center=(0.0, head_y, 0.0), mat_idx=0, cap_bottom=False, cap_top=True,
    )
    # Emissive glazed lantern chamber (tapered hexagonal/dodecagonal glass)
    bm_add_lathe(
        bm_head,
        [(0.090, 3.56), (0.125, 3.82)],
        segments=8, center=(0.0, head_y, 0.0), mat_idx=1, cap_bottom=True, cap_top=True,
    )
    # Lantern corner ribs (4 dark cast-iron struts)
    for k in range(4):
        ang = math.radians(45 + 90 * k)
        p0 = (0.094 * math.cos(ang), head_y + 0.094 * math.sin(ang), 3.55)
        p1 = (0.130 * math.cos(ang), head_y + 0.130 * math.sin(ang), 3.83)
        bm_add_tube(bm_head, p0, p1, 0.008, 0.008, segments=6, mat_idx=0)
    # Dome hood & finial reaching EXACTLY z = 4.00 and radius 0.14 (min Y = -0.24 - 0.14 = -0.38)
    bm_add_lathe(
        bm_head,
        [(0.140, 3.82), (0.140, 3.845), (0.090, 3.91), (0.032, 3.94), (0.018, 3.97), (0.0, 4.00)],
        segments=16, center=(0.0, head_y, 0.0), mat_idx=0, cap_bottom=True, cap_top=False,
    )
    mesh_head = finish_mesh(bm_head, "mesh_lamp_head", [mats["cast_iron"], mats["lamp_emissive"]], smooth_angle=35)

    lamp_specs = [
        ("lamp_01", -20.0,  4.5, 0.0),
        ("lamp_02", -20.0, -4.5, math.pi),
        ("lamp_03",   0.0,  4.5, 0.0),
        ("lamp_04",   0.0, -4.5, math.pi),
        ("lamp_05",  20.0,  4.5, 0.0),
        ("lamp_06",  20.0, -4.5, math.pi),
    ]
    for name, cx, cy, rot_z in lamp_specs:
        parent = make_empty(name, location=(cx, cy, 0.15), rotation=(0.0, 0.0, rot_z))
        link_obj(bpy.data.objects.new(f"{name}_pole_1", mesh_pole), parent=parent)
        link_obj(bpy.data.objects.new(f"{name}_arm_1", mesh_arm), parent=parent)
        link_obj(bpy.data.objects.new(f"{name}_head_1", mesh_head), parent=parent)


def build_benches(mats):
    """3 European park benches, linked duplicates.
    Local AABB: X [-0.90, 0.90] (1.8), Y [-0.30, 0.30] (0.6), Z [0.0, 0.90] (0.9).
    Faces -Y in local space (backrest at +Y).
    """
    # Shared slat mesh: 1.80 x 0.095 x 0.034 centred at origin
    bm_slat = bmesh.new()
    bm_add_box(bm_slat, (0.0, 0.0, 0.0), (1.80, 0.095, 0.034), mat_idx=0, bevel=0.006)
    mesh_slat = finish_mesh(bm_slat, "mesh_bench_slat", [mats["bench_wood"]])

    # Shared cast-iron leg frame (centred at local x=0, placed at x = ±0.72)
    bm_leg = bmesh.new()
    # Front leg curving slightly forward
    bm_add_sweep_tube(
        bm_leg,
        [(0.0, -0.26, 0.0), (0.0, -0.23, 0.22), (0.0, -0.25, 0.42)],
        [0.024, 0.020, 0.020], segments=8, mat_idx=0,
    )
    # Rear leg rising into slanted backrest support
    bm_add_sweep_tube(
        bm_leg,
        [(0.0, 0.22, 0.0), (0.0, 0.16, 0.22), (0.0, 0.13, 0.42), (0.0, 0.20, 0.65), (0.0, 0.26, 0.86)],
        [0.024, 0.020, 0.020, 0.018, 0.016], segments=8, mat_idx=0,
    )
    # Seat carrier bar connecting front & rear legs
    bm_add_sweep_tube(
        bm_leg,
        [(0.0, -0.27, 0.42), (0.0, -0.06, 0.405), (0.0, 0.13, 0.415)],
        [0.018, 0.018, 0.018], segments=8, mat_idx=0,
    )
    # Decorative lower brace & foot pads
    bm_add_tube(bm_leg, (0.0, -0.24, 0.16), (0.0, 0.18, 0.16), 0.014, 0.014, segments=8, mat_idx=0)
    bm_add_box(bm_leg, (0.0, -0.26, 0.012), (0.07, 0.08, 0.024), mat_idx=0)
    bm_add_box(bm_leg, (0.0, 0.22, 0.012), (0.07, 0.08, 0.024), mat_idx=0)
    mesh_leg = finish_mesh(bm_leg, "mesh_bench_leg", [mats["cast_iron"]], smooth_angle=45)

    # Shared curved wrought-iron armrest (placed at x = ±0.72)
    bm_arm = bmesh.new()
    bm_add_sweep_tube(
        bm_arm,
        [(0.0, -0.24, 0.42), (0.0, -0.25, 0.58), (0.0, -0.20, 0.64), (0.0, 0.02, 0.64), (0.0, 0.19, 0.62)],
        [0.016, 0.016, 0.018, 0.018, 0.016], segments=8, mat_idx=0,
    )
    mesh_arm = finish_mesh(bm_arm, "mesh_bench_armrest", [mats["cast_iron"]], smooth_angle=45)

    # Exact slat transforms so combined Y hits [-0.30, +0.30] and Z hits 0.90
    # Slat 1 (front seat): y = -0.2525 -> front edge = -0.2525 - 0.0475 = -0.3000
    # Slat 5 (top back, tilted 18 deg): top reaches z = 0.900, back reaches y = +0.300
    tilt_back = math.radians(74.0)  # slat width (0.095) oriented mostly along Z, tilted back 16 deg
    slat_specs = [
        ((0.0, -0.2525, 0.445), (math.radians(-4.0), 0.0, 0.0)),
        ((0.0, -0.120,  0.435), (0.0, 0.0, 0.0)),
        ((0.0,  0.015,  0.430), (math.radians(5.0), 0.0, 0.0)),
        ((0.0,  0.195,  0.665), (tilt_back, 0.0, 0.0)),
        ((0.0,  0.268,  0.848), (tilt_back, 0.0, 0.0)),
    ]

    bench_specs = [
        ("bench_01", -18.0,  6.3, 0.0),
        ("bench_02",   8.0, -6.3, math.pi),
        ("bench_03",  22.0,  6.3, 0.0),
    ]
    for name, cx, cy, rot_z in bench_specs:
        parent = make_empty(name, location=(cx, cy, 0.15), rotation=(0.0, 0.0, rot_z))
        for idx, (loc, rot) in enumerate(slat_specs, start=1):
            link_obj(bpy.data.objects.new(f"{name}_slat_{idx}", mesh_slat), parent=parent, location=loc, rotation=rot)
        for idx, lx in enumerate((-0.72, 0.72), start=1):
            link_obj(bpy.data.objects.new(f"{name}_leg_{idx}", mesh_leg), parent=parent, location=(lx, 0.0, 0.0))
            link_obj(bpy.data.objects.new(f"{name}_armrest_{idx}", mesh_arm), parent=parent, location=(lx, 0.0, 0.0))


def build_bins(mats):
    """4 European cylindrical street bins, linked duplicates.
    bin_XX is a round Mesh (>=24 verts, X=0.5, Y=0.5, Z=0.92), parent of bin_XX_lid_1 (Z=0.86..1.00).
    Combined AABB: X=0.50, Y=0.50, Z=1.00, bottom z=0.15.
    """
    bm_body = bmesh.new()
    body_profile = [
        (0.21, 0.00),
        (0.23, 0.06),
        (0.215, 0.10),
        (0.225, 0.28),
        (0.242, 0.30),
        (0.228, 0.32),
        (0.236, 0.62),
        (0.248, 0.64),
        (0.238, 0.66),
        (0.250, 0.86),
        (0.250, 0.92),
        (0.220, 0.92),
        (0.215, 0.76),
    ]
    bm_add_lathe(bm_body, body_profile, segments=24, mat_idx=0, cap_bottom=True, cap_top=True)
    # 4 vertical support posts rising slightly inside rim to hold domed lid
    for k in range(4):
        ang = math.radians(45 + 90 * k)
        px, py = 0.225 * math.cos(ang), 0.225 * math.sin(ang)
        bm_add_cylinder(bm_body, (px, py, 0.88), 0.012, 0.012, 0.08, segments=8, mat_idx=1)
    mesh_body = finish_mesh(bm_body, "mesh_bin_body", [mats["bin_metal"], mats["cast_iron"]], smooth_angle=35)

    bm_lid = bmesh.new()
    lid_profile = [
        (0.250, 0.89),
        (0.250, 0.92),
        (0.225, 0.955),
        (0.165, 0.985),
        (0.080, 0.996),
        (0.000, 1.000),
    ]
    bm_add_lathe(bm_lid, lid_profile, segments=24, mat_idx=0, cap_bottom=True, cap_top=False)
    # Brass ashtray / crown accent ring on top
    bm_add_lathe(
        bm_lid,
        [(0.065, 0.993), (0.065, 0.999), (0.045, 0.999)],
        segments=16, mat_idx=1, cap_bottom=False, cap_top=True,
    )
    mesh_lid = finish_mesh(bm_lid, "mesh_bin_lid", [mats["cast_iron"], mats["brass"]], smooth_angle=35)

    bin_specs = [
        ("bin_01", -16.0,  6.4),
        ("bin_02",  10.2, -6.4),
        ("bin_03",  -4.0, -4.6),
        ("bin_04",  24.0,  6.4),
    ]
    for name, cx, cy in bin_specs:
        body_obj = link_obj(bpy.data.objects.new(name, mesh_body), location=(cx, cy, 0.15))
        link_obj(bpy.data.objects.new(f"{name}_lid_1", mesh_lid), parent=body_obj)


def build_bollards(mats):
    """8 Parisian cast-iron bollards, linked duplicates.
    Single round Mesh (>=24 verts), X=0.15, Y=0.15, Z=0.90, bottom z=0.15.
    """
    bm = bmesh.new()
    profile = [
        (0.075, 0.00),
        (0.075, 0.05),
        (0.062, 0.08),
        (0.058, 0.22),
        (0.066, 0.24),
        (0.055, 0.26),
        (0.052, 0.68),
        (0.064, 0.70),
        (0.052, 0.72),
        (0.046, 0.77),
        (0.062, 0.80),
        (0.066, 0.835),
        (0.056, 0.870),
        (0.032, 0.892),
        (0.000, 0.900),
    ]
    bm_add_lathe(bm, profile, segments=24, mat_idx=0, cap_bottom=True, cap_top=False)
    # Subtle brass collar band near top for daylight visual pop
    bm_add_lathe(
        bm,
        [(0.054, 0.722), (0.054, 0.752)],
        segments=24, mat_idx=1, cap_bottom=False, cap_top=False,
    )
    mesh_bollard = finish_mesh(bm, "mesh_bollard", [mats["cast_iron"], mats["brass"]], smooth_angle=35)

    bollard_specs = [
        ("bollard_01",  9.0,  4.25),
        ("bollard_02",  9.0, -4.25),
        ("bollard_03", 10.0,  4.25),
        ("bollard_04", 10.0, -4.25),
        ("bollard_05", 14.0,  4.25),
        ("bollard_06", 14.0, -4.25),
        ("bollard_07", 15.0,  4.25),
        ("bollard_08", 15.0, -4.25),
    ]
    for name, cx, cy in bollard_specs:
        link_obj(bpy.data.objects.new(name, mesh_bollard), location=(cx, cy, 0.15))


def _make_organic_clump_mesh(name, center, radii, seed, mat):
    """Create a lush, billowing multi-lobe organic foliage clump (9 overlapping sculpted leaf puffs)."""
    bm = bmesh.new()
    rx, ry, rz = radii
    cx, cy, cz = center

    # 1 core puff + 8 surrounding ruffled sub-lobes (each subdiv=2 icosphere = 80 tris -> 720 tris/clump)
    # Using deterministic golden-angle + layered offsets so every clump has a rich leafy cumulus silhouette
    sub_lobes = [
        ((0.0, 0.0, 0.04), (0.68, 0.68, 0.66)),
    ]
    for k in range(8):
        ang = seed * 1.7 + k * (2.0 * math.pi / 8.0) + 0.25 * math.sin(seed + k)
        elev = -0.22 if (k % 2 == 0) else 0.34
        r_xy = 0.44 + 0.08 * math.cos(seed * 2.3 + k * 1.9)
        ox = r_xy * math.cos(ang)
        oy = r_xy * math.sin(ang)
        oz = elev + 0.06 * math.sin(seed * 1.3 + k * 2.7)
        sr = 0.44 + 0.09 * math.sin(seed * 3.1 + k * 1.5)
        sub_lobes.append(((ox, oy, oz), (sr, sr * 0.96, sr * 0.88)))

    for idx, ((ox, oy, oz), (srx, sry, srz)) in enumerate(sub_lobes):
        ret = bmesh.ops.create_icosphere(bm, subdivisions=2, radius=1.0)
        s_seed = seed + idx * 1.37
        for v in ret["verts"]:
            p = v.co
            n1 = math.sin(p.x * 3.4 + s_seed) * math.cos(p.y * 3.1 - s_seed * 0.8) * math.sin(p.z * 3.6 + s_seed)
            n2 = math.cos((p.x - p.y) * 5.0 + s_seed * 1.9) * math.sin((p.y + p.z) * 4.5)
            disp = 1.0 + 0.14 * n1 + 0.07 * n2
            v.co = Vector((
                (ox + p.x * srx * disp) * rx,
                (oy + p.y * sry * disp) * ry,
                (oz + p.z * srz * disp) * rz,
            ))

    # Normalize exact outer bounds to [-rx, rx], [-ry, ry], [-rz, rz] and translate to center
    xs = [v.co.x for v in bm.verts]
    ys = [v.co.y for v in bm.verts]
    zs = [v.co.z for v in bm.verts]
    sx = (2.0 * rx) / max(1e-5, max(xs) - min(xs))
    sy = (2.0 * ry) / max(1e-5, max(ys) - min(ys))
    sz = (2.0 * rz) / max(1e-5, max(zs) - min(zs))
    mx = 0.5 * (max(xs) + min(xs))
    my = 0.5 * (max(ys) + min(ys))
    mz = 0.5 * (max(zs) + min(zs))
    for v in bm.verts:
        v.co = Vector((
            cx + (v.co.x - mx) * sx,
            cy + (v.co.y - my) * sy,
            cz + (v.co.z - mz) * sz,
        ))
    return finish_mesh(bm, name, [mat], smooth_angle=85)


def build_trees(mats):
    """5 European street trees, linked duplicates.
    Local AABB: X [-1.5, 1.5] (3), Y [-1.5, 1.5] (3), Z [0.0, 5.0] (5), bottom z=0.15.
    Parts: 1 x _trunk (round, >=24 verts), 4 x _branch (clearly visible), 7 x _clump (distinct).
    """
    # _trunk (24 segments per ring, flared root base + cast-iron Parisian tree grate flush at z=0)
    bm_trunk = bmesh.new()
    trunk_pts = [
        (0.00,  0.00, 0.00),
        (0.00,  0.00, 0.18),
        (0.02, -0.01, 0.75),
        (0.03,  0.01, 1.45),
        (0.01,  0.02, 2.05),
        (0.00,  0.00, 2.55),
    ]
    trunk_radii = [0.24, 0.19, 0.155, 0.140, 0.125, 0.105]
    bm_add_sweep_tube(bm_trunk, trunk_pts, trunk_radii, segments=24, mat_idx=0, cap_start=True, cap_end=True)
    # Flatten bottom ring strictly to z = 0.0
    for v in bm_trunk.verts:
        if v.co.z < 0.02:
            v.co.z = 0.0
    # Flush Parisian cast-iron tree pit grate around base (radius 0.46, height 0.018)
    bm_add_lathe(
        bm_trunk,
        [(0.23, 0.000), (0.46, 0.000), (0.46, 0.016), (0.23, 0.016)],
        segments=24, mat_idx=1, cap_bottom=False, cap_top=False,
    )
    mesh_trunk = finish_mesh(bm_trunk, "mesh_tree_trunk", [mats["bark"], mats["cast_iron"]], smooth_angle=50)

    # 4 visible spreading branches reaching into the canopy clumps
    branch_paths = [
        ([(0.01, 0.02, 2.05), (0.34, 0.22, 2.52), (0.68, 0.44, 2.96), (0.94, 0.60, 3.35)], [0.085, 0.068, 0.050, 0.032]),
        ([(0.01, 0.02, 2.18), (-0.30, 0.34, 2.66), (-0.58, 0.64, 3.08), (-0.82, 0.86, 3.45)], [0.082, 0.065, 0.048, 0.030]),
        ([(0.01, 0.01, 2.00), (-0.36, -0.26, 2.48), (-0.68, -0.48, 2.92), (-0.92, -0.64, 3.30)], [0.085, 0.068, 0.050, 0.032]),
        ([(0.00, 0.01, 2.22), (0.32, -0.34, 2.70), (0.60, -0.64, 3.12), (0.80, -0.86, 3.48)], [0.082, 0.065, 0.048, 0.030]),
    ]
    branch_meshes = []
    for idx, (pts, rads) in enumerate(branch_paths, start=1):
        bm_br = bmesh.new()
        bm_add_sweep_tube(bm_br, pts, rads, segments=10, mat_idx=0)
        # Small secondary fork twig for realism
        p_mid = Vector(pts[1])
        p_end = Vector(pts[2])
        p_up = (p_mid + p_end) * 0.5 + Vector((0.0, 0.0, 0.65))
        bm_add_sweep_tube(bm_br, [pts[1], tuple(p_up)], [0.045, 0.024], segments=8, mat_idx=0)
        branch_meshes.append(finish_mesh(bm_br, f"mesh_tree_branch_{idx}", [mats["bark"]], smooth_angle=50))

    # 7 distinct foliage clumps placed on the branches & crown; exact outer bounds = [-1.5, 1.5] x [-1.5, 1.5] x [.., 5.0]
    clump_specs = [
        # (center, radii, seed, mat_key)
        (( 0.00,  0.00, 4.32), (0.78, 0.76, 0.68), 1.1, "foliage_light"),  # Crown top -> z_max = 5.00
        (( 0.88,  0.56, 3.45), (0.62, 0.58, 0.54), 2.3, "foliage_dark"),   # Branch 1 -> x_max = +1.50
        ((-0.74,  0.88, 3.55), (0.62, 0.62, 0.55), 3.7, "foliage_light"),  # Branch 2 -> y_max = +1.50
        ((-0.88, -0.58, 3.42), (0.62, 0.58, 0.54), 4.9, "foliage_dark"),   # Branch 3 -> x_min = -1.50
        (( 0.72, -0.88, 3.58), (0.62, 0.62, 0.55), 6.2, "foliage_light"),  # Branch 4 -> y_min = -1.50
        (( 0.44,  0.06, 3.96), (0.58, 0.56, 0.50), 7.5, "foliage_dark"),   # Upper East-North
        ((-0.44, -0.08, 3.94), (0.58, 0.56, 0.50), 8.8, "foliage_dark"),   # Upper West-South
    ]
    clump_meshes = [
        _make_organic_clump_mesh(f"mesh_tree_clump_{idx}", c, r, seed, mats[mk])
        for idx, (c, r, seed, mk) in enumerate(clump_specs, start=1)
    ]

    # Rotate trees by multiples of 90 deg for organic variety while preserving EXACT 3x3 AABB
    tree_specs = [
        ("tree_01", -14.0,  5.5, 0.0),
        ("tree_02",  -6.0, -5.5, math.pi * 0.5),
        ("tree_03",   6.5,  5.5, math.pi),
        ("tree_04",  18.0, -5.5, math.pi * 1.5),
        ("tree_05",  27.0,  5.5, math.pi * 0.5),
    ]
    for name, cx, cy, rot_z in tree_specs:
        parent = make_empty(name, location=(cx, cy, 0.15), rotation=(0.0, 0.0, rot_z))
        link_obj(bpy.data.objects.new(f"{name}_trunk_1", mesh_trunk), parent=parent)
        for idx, bmesh_data in enumerate(branch_meshes, start=1):
            link_obj(bpy.data.objects.new(f"{name}_branch_{idx}", bmesh_data), parent=parent)
        for idx, cmesh_data in enumerate(clump_meshes, start=1):
            link_obj(bpy.data.objects.new(f"{name}_clump_{idx}", cmesh_data), parent=parent)


def build_cafe_furniture(mats):
    """2 Parisian bistro tables (linked) + 4 cafe chairs (linked duplicates)."""
    # --- Bistro Table (X=0.70, Y=0.70, Z=0.75, bottom z=0.15) ---
    # _top_1 (round, 32 segments, diameter 0.70, z in [0.71, 0.75])
    bm_top = bmesh.new()
    bm_add_lathe(
        bm_top,
        [(0.344, 0.715), (0.344, 0.750)],
        segments=32, mat_idx=0, cap_bottom=True, cap_top=True,
    )
    # Brass rim band around marble tabletop (exact radius 0.350 -> diameter 0.700)
    bm_add_lathe(
        bm_top,
        [(0.350, 0.710), (0.350, 0.750), (0.342, 0.750), (0.342, 0.710)],
        segments=32, mat_idx=1, cap_bottom=False, cap_top=False,
    )
    mesh_table_top = finish_mesh(bm_top, "mesh_table_top", [mats["table_marble"], mats["brass"]], smooth_angle=35)

    # _leg_1 (cast-iron pedestal column with 3 curved feet reaching z=0.0)
    bm_tleg = bmesh.new()
    bm_add_lathe(
        bm_tleg,
        [
            (0.085, 0.08), (0.060, 0.14), (0.034, 0.18),
            (0.028, 0.54), (0.044, 0.58), (0.030, 0.62), (0.055, 0.71),
        ],
        segments=16, mat_idx=0, cap_bottom=True, cap_top=True,
    )
    # 3 gracefully curved bistro claw feet
    for k in range(3):
        ang = math.radians(30 + 120 * k)
        ca, sa = math.cos(ang), math.sin(ang)
        pts = [
            (0.06 * ca, 0.06 * sa, 0.12),
            (0.15 * ca, 0.15 * sa, 0.09),
            (0.22 * ca, 0.22 * sa, 0.03),
            (0.24 * ca, 0.24 * sa, 0.012),
        ]
        bm_add_sweep_tube(bm_tleg, pts, [0.022, 0.018, 0.015, 0.012], segments=8, mat_idx=0)
        bm_add_cylinder(bm_tleg, (0.24 * ca, 0.24 * sa, 0.008), 0.022, 0.018, 0.016, segments=10, mat_idx=0)
    # Under-table spider arms
    for k in range(4):
        ang = math.radians(45 + 90 * k)
        bm_add_tube(bm_tleg, (0, 0, 0.69), (0.20 * math.cos(ang), 0.20 * math.sin(ang), 0.71), 0.012, 0.010, segments=6, mat_idx=0)
    mesh_table_leg = finish_mesh(bm_tleg, "mesh_table_leg", [mats["cast_iron"]], smooth_angle=40)

    for name, cx, cy in (("table_01", -3.0, 5.6), ("table_02", 2.0, 5.6)):
        parent = make_empty(name, location=(cx, cy, 0.15))
        link_obj(bpy.data.objects.new(f"{name}_top_1", mesh_table_top), parent=parent)
        link_obj(bpy.data.objects.new(f"{name}_leg_1", mesh_table_leg), parent=parent)

    # --- Bistro Chair (LINKED DUPLICATES! X=0.45, Y=0.45, Z=0.90, bottom z=0.15) ---
    # Local orientation: faces +X (front at +X, backrest at -X)
    # _seat_1: bentwood hoop + woven rattan seat (X in [-0.225, +0.225], Y in [-0.225, +0.225], Z in [0.43, 0.475])
    bm_seat = bmesh.new()
    bm_add_box(bm_seat, (0.0, 0.0, 0.452), (0.42, 0.42, 0.036), mat_idx=0, bevel=0.012)
    # Outer bentwood seat frame reaching exact ±0.225 in X and Y
    bm_add_box(bm_seat, (0.0, -0.208, 0.452), (0.45, 0.034, 0.042), mat_idx=1, bevel=0.008)
    bm_add_box(bm_seat, (0.0,  0.208, 0.452), (0.45, 0.034, 0.042), mat_idx=1, bevel=0.008)
    bm_add_box(bm_seat, ( 0.208, 0.0, 0.452), (0.034, 0.45, 0.042), mat_idx=1, bevel=0.008)
    bm_add_box(bm_seat, (-0.208, 0.0, 0.452), (0.034, 0.45, 0.042), mat_idx=1, bevel=0.008)
    mesh_chair_seat = finish_mesh(bm_seat, "mesh_chair_seat", [mats["rattan"], mats["bench_wood"]])

    # _back_1: Parisian arched bentwood backrest rising from rear (-X) up to z = 0.90
    bm_back = bmesh.new()
    arch_pts = []
    # Left upright -> curved top arch -> right upright
    arch_pts.append((-0.185, -0.195, 0.46))
    arch_pts.append((-0.205, -0.195, 0.72))
    for i in range(9):
        t = i / 8.0
        ang = math.pi * (1.0 - t)  # pi -> 0
        y = 0.195 * math.cos(ang)
        z = 0.74 + 0.144 * math.sin(ang)  # peak z = 0.884 + radius 0.016 = 0.900 EXACT!
        x = -0.205 - 0.004 * math.sin(ang)
        arch_pts.append((x, y, z))
    arch_pts.append((-0.205, 0.195, 0.72))
    arch_pts.append((-0.185, 0.195, 0.46))
    bm_add_sweep_tube(bm_back, arch_pts, [0.016] * len(arch_pts), segments=8, mat_idx=0)
    # Woven rattan backrest panel inside arch
    bm_add_box(bm_back, (-0.202, 0.0, 0.69), (0.022, 0.31, 0.24), mat_idx=1, bevel=0.006)
    mesh_chair_back = finish_mesh(bm_back, "mesh_chair_back", [mats["bench_wood"], mats["rattan"]], smooth_angle=45)

    # _leg_1..4: shared single tapered bistro leg mesh (z = 0.0 to 0.45)
    bm_cleg = bmesh.new()
    bm_add_cylinder(bm_cleg, (0.0, 0.0, 0.225), 0.014, 0.019, 0.45, segments=10, mat_idx=0)
    mesh_chair_leg = finish_mesh(bm_cleg, "mesh_chair_leg", [mats["bench_wood"]], smooth_angle=45)

    leg_positions = [
        ( 0.185, -0.185, 0.0),
        ( 0.185,  0.185, 0.0),
        (-0.185, -0.185, 0.0),
        (-0.185,  0.185, 0.0),
    ]
    chair_specs = [
        ("chair_01", -3.65, 5.6, 0.0),
        ("chair_02", -2.35, 5.6, math.pi),
        ("chair_03",  1.35, 5.6, 0.0),
        ("chair_04",  2.65, 5.6, math.pi),
    ]
    for name, cx, cy, rot_z in chair_specs:
        parent = make_empty(name, location=(cx, cy, 0.15), rotation=(0.0, 0.0, rot_z))
        link_obj(bpy.data.objects.new(f"{name}_seat_1", mesh_chair_seat), parent=parent)
        link_obj(bpy.data.objects.new(f"{name}_back_1", mesh_chair_back), parent=parent)
        for idx, lpos in enumerate(leg_positions, start=1):
            link_obj(bpy.data.objects.new(f"{name}_leg_{idx}", mesh_chair_leg), parent=parent, location=lpos)


# ==============================================================================
# Part B: Hero Props (Cars, Bicycle, Awning, Stairs)
# ==============================================================================

def _build_car_body_mesh(name, paint_mat, mats):
    """Sculpted European compact hatchback/sedan body in local space.
    Length X in [-2.10, +2.10] (4.2), Y in [-0.89, +0.89], Z in [0.22, 1.50].
    Faces +X (front at +2.10, rear at -2.10).
    Wheel arches clear local wheels at x=±1.35, y=±0.80, z=0.33, r=0.33.
    """
    bm = bmesh.new()

    # Lofted sculpted lower body shell along X
    lower_slices = [
        # (x, half_w_lo, half_w_hi, z_lo, z_hi)
        (-2.10, 0.68, 0.74, 0.30, 0.66),
        (-2.00, 0.78, 0.84, 0.24, 0.86),
        (-1.74, 0.84, 0.87, 0.23, 0.91),
        (-1.62, 0.60, 0.88, 0.68, 0.93),   # rear wheel arch clearance
        (-1.35, 0.58, 0.88, 0.72, 0.94),   # directly over rear wheel
        (-1.05, 0.60, 0.88, 0.68, 0.94),
        (-0.94, 0.84, 0.88, 0.22, 0.94),   # mid rocker sill
        ( 0.94, 0.84, 0.88, 0.22, 0.93),
        ( 1.05, 0.60, 0.88, 0.68, 0.91),   # front wheel arch clearance
        ( 1.35, 0.58, 0.88, 0.72, 0.87),   # directly over front wheel
        ( 1.62, 0.60, 0.86, 0.68, 0.82),
        ( 1.78, 0.80, 0.84, 0.25, 0.75),
        ( 2.02, 0.74, 0.78, 0.26, 0.64),
        ( 2.10, 0.64, 0.68, 0.33, 0.54),
    ]

    rings = []
    for x, hw_lo, hw_hi, z_lo, z_hi in lower_slices:
        z_mid = z_lo + 0.56 * (z_hi - z_lo)
        hw_mid = max(hw_lo, hw_hi)
        pts = [
            (x, -hw_lo * 0.88, z_lo),
            (x, -hw_mid,       z_mid),
            (x, -hw_hi * 0.96, z_hi),
            (x, -hw_hi * 0.62, z_hi + 0.03),
            (x,  hw_hi * 0.62, z_hi + 0.03),
            (x,  hw_hi * 0.96, z_hi),
            (x,  hw_mid,       z_mid),
            (x,  hw_lo * 0.88, z_lo),
        ]
        rings.append([bm.verts.new(p) for p in pts])

    m_pts = len(rings[0])
    for i in range(len(rings) - 1):
        r0, r1 = rings[i], rings[i + 1]
        for j in range(m_pts):
            nj = (j + 1) % m_pts
            f = bm.faces.new((r0[j], r1[j], r1[nj], r0[nj]))
            f.material_index = 0
    bm.faces.new(list(reversed(rings[0]))).material_index = 0
    bm.faces.new(rings[-1]).material_index = 0

    # Inner dark chassis floor box connecting axles cleanly behind wheel wells
    bm_add_box(bm, (0.0, 0.0, 0.44), (3.65, 1.20, 0.42), mat_idx=1)

    # Greenhouse / Cabin roof loft (X from -1.86 to +0.96, Z from 0.91 up to 1.50 EXACT!)
    cabin_slices = [
        # (x, hw_bot, hw_top, z_bot, z_top)
        (-1.86, 0.77, 0.61, 0.89, 1.32),   # rear hatch bottom-to-top
        (-1.45, 0.80, 0.64, 0.92, 1.45),   # C-pillar / roof rear
        (-0.35, 0.81, 0.65, 0.92, 1.50),   # B-pillar / roof peak EXACTLY 1.50
        ( 0.36, 0.80, 0.64, 0.92, 1.45),   # A-pillar / roof front
        ( 0.96, 0.77, 0.64, 0.91, 0.94),   # windshield base cowl
    ]
    c_rings = []
    for x, hwb, hwt, zb, zt in cabin_slices:
        pts = [
            (x, -hwb, zb),
            (x, -hwt, zt - 0.025),
            (x, -hwt * 0.55, zt),
            (x,  hwt * 0.55, zt),
            (x,  hwt, zt - 0.025),
            (x,  hwb, zb),
        ]
        c_rings.append([bm.verts.new(p) for p in pts])

    cm = len(c_rings[0])
    for i in range(len(c_rings) - 1):
        r0, r1 = c_rings[i], c_rings[i + 1]
        for j in range(cm):
            nj = (j + 1) % cm
            f = bm.faces.new((r0[j], r1[j], r1[nj], r0[nj]))
            # Side glass faces on j=0 (left side) and j=4 (right side), segments 1 & 2
            if j in (0, 4) and i in (1, 2):
                f.material_index = 2  # car_glass
            else:
                f.material_index = 0  # car_paint
    bm.faces.new(list(reversed(c_rings[0]))).material_index = 2  # rear window glass
    bm.faces.new(c_rings[-1]).material_index = 0

    # Flush B-pillars & C-pillars leaning INWARD cleanly along the exact cabin tumblehome!
    # Cabin side goes from y=±0.81 at z=0.92 to y=±0.65 at z=1.475 -> inward tilt = +s_y * 16.0 deg!
    for s_y in (-1.0, 1.0):
        # B-pillar flush against side glass (never protruding above roof!)
        bm_add_tube(
            bm,
            (-0.35, s_y * 0.805, 0.93),
            (-0.35, s_y * 0.655, 1.46),
            0.036, 0.030, segments=6, mat_idx=1,
        )
        # Rear quarter C-pillar strip flush along cabin side
        bm_add_tube(
            bm,
            (-1.45, s_y * 0.798, 0.93),
            (-1.42, s_y * 0.648, 1.43),
            0.055, 0.045, segments=6, mat_idx=0,
        )
        # Chrome window beltline trim strip
        bm_add_box(bm, (-0.54, s_y * 0.815, 0.935), (1.84, 0.02, 0.025), mat_idx=3)
        # Side wing mirrors mounted neatly on slim stalks (|y| <= 0.89)
        bm_add_tube(bm, (0.64, s_y * 0.79, 0.94), (0.64, s_y * 0.85, 0.97), 0.015, 0.015, segments=6, mat_idx=1)
        bm_add_box(bm, (0.62, s_y * 0.855, 0.98), (0.11, 0.07, 0.065), mat_idx=0, bevel=0.018)
        # Door handles
        bm_add_box(bm, (0.08, s_y * 0.882, 0.80), (0.14, 0.025, 0.032), mat_idx=3)
        bm_add_box(bm, (-0.75, s_y * 0.882, 0.80), (0.14, 0.025, 0.032), mat_idx=3)
        # Subtle dark rocker side-skirt molding between wheel arches
        bm_add_box(bm, (0.0, s_y * 0.835, 0.25), (1.82, 0.06, 0.065), mat_idx=1)

    # Front & rear sculpted dark bumpers + radiator grille + chrome accents
    bm_add_box(bm, (2.06, 0.0, 0.35), (0.08, 1.48, 0.16), mat_idx=1, bevel=0.025)
    bm_add_box(bm, (2.04, 0.0, 0.54), (0.09, 0.84, 0.15), mat_idx=1, bevel=0.015)   # front grille
    bm_add_box(bm, (2.075, 0.0, 0.54), (0.035, 0.76, 0.024), mat_idx=3)            # chrome grille bar
    bm_add_box(bm, (2.075, 0.0, 0.54), (0.04, 0.10, 0.09), mat_idx=3)              # front emblem
    bm_add_box(bm, (-2.06, 0.0, 0.34), (0.08, 1.48, 0.16), mat_idx=1, bevel=0.025) # rear diffuser bumper
    # Crisp European license plates (front & rear)
    bm_add_box(bm, (2.095, 0.0, 0.37), (0.012, 0.46, 0.11), mat_idx=3)
    bm_add_box(bm, (-2.095, 0.0, 0.48), (0.012, 0.46, 0.11), mat_idx=3)

    # Taillights (rear corners)
    for s_y in (-1.0, 1.0):
        bm_add_box(bm, (-2.02, s_y * 0.62, 0.73), (0.10, 0.30, 0.12), mat_idx=4, bevel=0.018)

    return finish_mesh(
        bm, name,
        [paint_mat, mats["rubber"], mats["car_glass"], mats["chrome"], mats["taillight"]],
        smooth_angle=38,
    )


def build_cars(mats):
    """2 parked European cars (car_01 and car_02).
    Length X=4.2, Y=1.8, Z=1.5, bottom z=0.
    Wheels: 0.66 diameter (r=0.33), 0.24 wide along Y, round (>=24 verts).
    """
    # Shared car wheel mesh (centred at origin, diameter 0.66 in XZ, width 0.24 in Y)
    bm_w = bmesh.new()
    # Outer rubber tire profile revolved around Y (build around Z then rotate 90 deg around X)
    tire_prof = [
        (0.20, -0.115),
        (0.29, -0.120),
        (0.325, -0.100),
        (0.330, -0.055),
        (0.330,  0.055),
        (0.325,  0.100),
        (0.29,  0.120),
        (0.20,  0.115),
    ]
    bm_add_lathe(bm_w, tire_prof, segments=28, mat_idx=0, cap_bottom=True, cap_top=True)
    # Recessed alloy rim & hubcap
    bm_add_cylinder(bm_w, (0.0, 0.0, 0.0), 0.205, 0.205, 0.19, segments=24, mat_idx=1)
    bm_add_cylinder(bm_w, (0.0, 0.0, 0.0), 0.065, 0.065, 0.22, segments=16, mat_idx=1)
    # 5 alloy spokes on both outer faces
    for k in range(5):
        ang = math.radians(72 * k)
        ca, sa = math.cos(ang), math.sin(ang)
        for z_side in (-0.095, 0.095):
            bm_add_tube(bm_w, (0.04 * ca, 0.04 * sa, z_side), (0.195 * ca, 0.195 * sa, z_side), 0.020, 0.016, segments=6, mat_idx=1)
    bmesh.ops.rotate(bm_w, verts=bm_w.verts, matrix=Matrix.Rotation(math.pi * 0.5, 3, 'X'))
    mesh_wheel = finish_mesh(bm_w, "mesh_car_wheel", [mats["rubber"], mats["chrome"]], smooth_angle=38)

    # Shared headlight mesh (local car faces +X, placed at front corners)
    bm_hl = bmesh.new()
    bm_add_box(bm_hl, (0.0, 0.0, 0.0), (0.12, 0.28, 0.13), mat_idx=0, bevel=0.02)
    mesh_headlight = finish_mesh(bm_hl, "mesh_car_headlight", [mats["headlight"]], smooth_angle=45)

    # Shared windshield mesh (raked front glass panel)
    bm_ws = bmesh.new()
    v0 = bm_ws.verts.new((0.97, -0.74, 0.93))
    v1 = bm_ws.verts.new((0.97,  0.74, 0.93))
    v2 = bm_ws.verts.new((0.36,  0.64, 1.45))
    v3 = bm_ws.verts.new((0.36, -0.64, 1.45))
    v4 = bm_ws.verts.new((0.93, -0.74, 0.92))
    v5 = bm_ws.verts.new((0.93,  0.74, 0.92))
    v6 = bm_ws.verts.new((0.32,  0.64, 1.44))
    v7 = bm_ws.verts.new((0.32, -0.64, 1.44))
    for quad in ((v0, v1, v2, v3), (v7, v6, v5, v4), (v0, v4, v5, v1), (v2, v6, v7, v3), (v0, v3, v7, v4), (v1, v5, v6, v2)):
        bm_ws.faces.new(quad)
    mesh_windshield = finish_mesh(bm_ws, "mesh_car_windshield", [mats["car_glass"]])

    body_mesh_1 = _build_car_body_mesh("mesh_car_01_body", mats["car_paint_1"], mats)
    body_mesh_2 = _build_car_body_mesh("mesh_car_02_body", mats["car_paint_2"], mats)

    # Wheel local coordinates: x = ±1.35, y = ±0.80, z = 0.33
    wheel_locals = [
        (-1.35, -0.80, 0.33),
        (-1.35,  0.80, 0.33),
        ( 1.35, -0.80, 0.33),
        ( 1.35,  0.80, 0.33),
    ]
    hl_locals = [
        (1.98, -0.62, 0.62),
        (1.98,  0.62, 0.62),
    ]

    car_specs = [
        ("car_01", -10.0, -3.0, 0.0,     body_mesh_1),
        ("car_02",  18.0,  3.0, math.pi, body_mesh_2),
    ]
    for name, cx, cy, rot_z, bmesh_data in car_specs:
        car_obj = link_obj(bpy.data.objects.new(name, bmesh_data), location=(cx, cy, 0.0), rotation=(0.0, 0.0, rot_z))
        for idx, wloc in enumerate(wheel_locals, start=1):
            link_obj(bpy.data.objects.new(f"{name}_wheel_{idx}", mesh_wheel), parent=car_obj, location=wloc)
        for idx, hloc in enumerate(hl_locals, start=1):
            link_obj(bpy.data.objects.new(f"{name}_headlight_{idx}", mesh_headlight), parent=car_obj, location=hloc)
        link_obj(bpy.data.objects.new(f"{name}_windshield_1", mesh_windshield), parent=car_obj)


def build_bicycle(mats):
    """bicycle_01 at centre (6.5, 6.5), X=1.76, Z=1.05, bottom z=0.15.
    Wheels: 2 ring-shaped wheels 0.66 across in XZ plane, centred at x=5.95 and 7.05, y=6.5, z=0.48.
    Spokes: 12 per wheel (24 total), every 30 deg starting at 15 deg from +X, centre 0.17 m from hub.
    """
    # Parent mesh = tubular bicycle frame + fork + crankset + hubs
    bm_fr = bmesh.new()
    rw = Vector((-0.55, 0.0, 0.33))   # world (5.95, 6.5, 0.48)
    fw = Vector(( 0.55, 0.0, 0.33))   # world (7.05, 6.5, 0.48)
    bb = Vector((-0.10, 0.0, 0.31))
    sc = Vector((-0.26, 0.0, 0.78))
    ht_bot = Vector((0.37, 0.0, 0.72))
    ht_top = Vector((0.31, 0.0, 0.90))

    # Main triangle tubes (mat 0: bike_frame)
    bm_add_tube(bm_fr, bb, sc, 0.017, 0.016, segments=10, mat_idx=0)
    bm_add_tube(bm_fr, bb, ht_bot, 0.018, 0.017, segments=10, mat_idx=0)
    bm_add_tube(bm_fr, sc, ht_top, 0.016, 0.016, segments=10, mat_idx=0)
    bm_add_tube(bm_fr, ht_bot, ht_top, 0.019, 0.019, segments=10, mat_idx=0)
    # Seatstays, chainstays & front fork blades
    for sy in (-0.038, 0.038):
        bm_add_tube(bm_fr, (bb.x, sy * 0.5, bb.z), (rw.x, sy, rw.z), 0.012, 0.010, segments=8, mat_idx=0)
        bm_add_tube(bm_fr, (sc.x, sy * 0.4, sc.z), (rw.x, sy, rw.z), 0.011, 0.009, segments=8, mat_idx=0)
        bm_add_tube(bm_fr, (ht_bot.x, sy * 0.6, ht_bot.z), (fw.x, sy, fw.z), 0.014, 0.010, segments=8, mat_idx=0)
    # Chrome seatpost & handlebar stem (mat 1: chrome)
    bm_add_tube(bm_fr, sc, (-0.29, 0.0, 0.89), 0.013, 0.013, segments=10, mat_idx=1)
    bm_add_tube(bm_fr, ht_top, (0.28, 0.0, 1.00), 0.013, 0.013, segments=10, mat_idx=1)
    # Wheel hubs (mat 1: chrome) — radius 0.042 so spokes from r=0.04 anchor inside hub
    bm_add_cylinder(bm_fr, tuple(rw), 0.042, 0.042, 0.09, segments=16, mat_idx=1, rot_euler=(math.pi * 0.5, 0, 0))
    bm_add_cylinder(bm_fr, tuple(fw), 0.042, 0.042, 0.09, segments=16, mat_idx=1, rot_euler=(math.pi * 0.5, 0, 0))
    # Chainring & pedals
    bm_add_cylinder(bm_fr, (bb.x, 0.045, bb.z), 0.085, 0.085, 0.012, segments=20, mat_idx=1, rot_euler=(math.pi * 0.5, 0, 0))
    bm_add_tube(bm_fr, (bb.x, 0.055, bb.z), (bb.x + 0.04, 0.07, bb.z - 0.14), 0.010, 0.009, segments=6, mat_idx=1)
    bm_add_box(bm_fr, (bb.x + 0.04, 0.11, bb.z - 0.14), (0.08, 0.07, 0.025), mat_idx=2)
    bm_add_tube(bm_fr, (bb.x, -0.055, bb.z), (bb.x - 0.04, -0.07, bb.z + 0.14), 0.010, 0.009, segments=6, mat_idx=1)
    bm_add_box(bm_fr, (bb.x - 0.04, -0.11, bb.z + 0.14), (0.08, 0.07, 0.025), mat_idx=2)

    mesh_frame = finish_mesh(bm_fr, "mesh_bicycle_frame", [mats["bike_frame"], mats["chrome"], mats["rubber"]], smooth_angle=45)
    bike_obj = link_obj(bpy.data.objects.new("bicycle_01", mesh_frame), location=(6.50, 6.50, 0.15))

    # Ring-shaped wheel mesh (torus in XZ plane, outer radius 0.330 -> diameter 0.660)
    bm_wh = bmesh.new()
    # Rubber tire: major_r=0.305, minor_r=0.025 -> outer r=0.330, inner r=0.280
    bm_add_torus(bm_wh, (0.0, 0.0, 0.0), major_r=0.305, minor_r=0.025, major_seg=32, minor_seg=10, axis='Y', mat_idx=0)
    # Inner metallic rim ring: major_r=0.282, minor_r=0.011
    bm_add_torus(bm_wh, (0.0, 0.0, 0.0), major_r=0.282, minor_r=0.011, major_seg=32, minor_seg=8, axis='Y', mat_idx=1)
    mesh_bike_wheel = finish_mesh(bm_wh, "mesh_bicycle_wheel", [mats["rubber"], mats["chrome"]], smooth_angle=50)

    # Shared spoke mesh: length 0.26 along X (r from 0.04 to 0.30 -> midpoint at 0.17 m from hub!)
    bm_sp = bmesh.new()
    bm_add_cylinder(bm_sp, (0.0, 0.0, 0.0), 0.0035, 0.0035, 0.26, segments=6, mat_idx=0, rot_euler=(0.0, math.pi * 0.5, 0.0))
    mesh_spoke = finish_mesh(bm_sp, "mesh_bicycle_spoke", [mats["chrome"]], smooth_angle=60)

    spoke_idx = 0
    for w_idx, wx in enumerate((-0.55, 0.55), start=1):
        link_obj(bpy.data.objects.new(f"bicycle_01_wheel_{w_idx}", mesh_bike_wheel), parent=bike_obj, location=(wx, 0.0, 0.33))
        for k in range(12):
            spoke_idx += 1
            ang = math.radians(15.0 + 30.0 * k)
            sx = wx + 0.17 * math.cos(ang)
            sz = 0.33 + 0.17 * math.sin(ang)
            link_obj(
                bpy.data.objects.new(f"bicycle_01_spoke_{spoke_idx}", mesh_spoke),
                parent=bike_obj,
                location=(sx, 0.0, sz),
                rotation=(0.0, -ang, 0.0),
            )

    # Saddle (classic brown leather)
    bm_sad = bmesh.new()
    bm_add_box(bm_sad, (-0.34, 0.0, 0.91), (0.14, 0.14, 0.045), mat_idx=0, bevel=0.015)
    bm_add_box(bm_sad, (-0.23, 0.0, 0.912), (0.13, 0.065, 0.038), mat_idx=0, bevel=0.012)
    mesh_saddle = finish_mesh(bm_sad, "mesh_bicycle_saddle", [mats["door_wood"]], smooth_angle=45)
    link_obj(bpy.data.objects.new("bicycle_01_saddle_1", mesh_saddle), parent=bike_obj)

    # Handlebar (cruiser bar rising to z = 1.05 EXACT -> world z = 1.20)
    bm_hb = bmesh.new()
    hb_pts = [
        (0.20, -0.24, 1.036),
        (0.28, -0.17, 1.036),
        (0.30, -0.06, 1.005),
        (0.28,  0.00, 1.000),
        (0.30,  0.06, 1.005),
        (0.28,  0.17, 1.036),
        (0.20,  0.24, 1.036),
    ]
    bm_add_sweep_tube(bm_hb, hb_pts, [0.011] * len(hb_pts), segments=8, mat_idx=0)
    # Rubber hand grips reaching z = 1.050 EXACT (1.036 + 0.014 = 1.050)
    bm_add_tube(bm_hb, (0.20, -0.24, 1.036), (0.25, -0.195, 1.036), 0.014, 0.014, segments=10, mat_idx=1)
    bm_add_tube(bm_hb, (0.20,  0.24, 1.036), (0.25,  0.195, 1.036), 0.014, 0.014, segments=10, mat_idx=1)
    # Tiny brass bell on handlebar
    bm_add_cylinder(bm_hb, (0.29, 0.11, 1.035), 0.018, 0.014, 0.022, segments=12, mat_idx=2)
    mesh_hb = finish_mesh(bm_hb, "mesh_bicycle_handlebar", [mats["chrome"], mats["rubber"], mats["brass"]], smooth_angle=45)
    link_obj(bpy.data.objects.new("bicycle_01_handlebar_1", mesh_hb), parent=bike_obj)


def build_awning(mats):
    """awning_01: centre (0, 6.4), size X 5, Y 1.2, Z 0.5, bottom z=2.9.
    9 stripes (_stripe_1..9) sloping down toward the street, two alternating colours.
    """
    # Parent mesh = dark iron wall roller & side folding arms (strictly inside X[-2.5,2.5], Y[5.8,7.0], Z[2.9,3.4])
    bm_fr = bmesh.new()
    bm_add_cylinder(bm_fr, (0.0, 0.56, 0.46), 0.035, 0.035, 4.96, segments=12, mat_idx=0, rot_euler=(0.0, math.pi * 0.5, 0.0))
    for sx in (-2.44, 2.44):
        bm_add_tube(bm_fr, (sx, 0.58, 0.08), (sx, -0.58, 0.14), 0.018, 0.016, segments=8, mat_idx=0)
        bm_add_tube(bm_fr, (sx, 0.58, 0.44), (sx, -0.58, 0.14), 0.016, 0.016, segments=8, mat_idx=0)
    mesh_aw_frame = finish_mesh(bm_fr, "mesh_awning_frame", [mats["cast_iron"]], smooth_angle=45)
    aw_obj = link_obj(bpy.data.objects.new("awning_01", mesh_aw_frame), location=(0.0, 6.40, 2.90))

    # 9 stripes spanning local X [-2.5, +2.5], Y [-0.60, +0.60], Z [0.00, 0.50]
    n_stripes = 9
    w = 5.0 / n_stripes
    # Build two shared stripe meshes (red and cream)
    stripe_meshes = {}
    for key, mat in (("red", mats["awning_red"]), ("cream", mats["awning_cream"])):
        bm = bmesh.new()
        hw = w * 0.5
        thick = 0.022
        # Main sloped canopy: back at y=+0.60, z=0.50; front at y=-0.60, z=0.14
        # Front hanging valance flap: y=-0.60, z from 0.14 down to 0.00 (with subtle scallop dip)
        pts_top = [
            (-hw,  0.60, 0.50),
            ( hw,  0.60, 0.50),
            ( hw, -0.60, 0.14),
            (-hw, -0.60, 0.14),
        ]
        pts_bot = [
            (-hw,  0.60, 0.50 - thick),
            ( hw,  0.60, 0.50 - thick),
            ( hw, -0.58, 0.14 - thick),
            (-hw, -0.58, 0.14 - thick),
        ]
        vt = [bm.verts.new(p) for p in pts_top]
        vb = [bm.verts.new(p) for p in pts_bot]
        bm.faces.new(vt)
        bm.faces.new(list(reversed(vb)))
        for k in range(4):
            nk = (k + 1) % 4
            bm.faces.new((vt[k], vb[k], vb[nk], vt[nk]))

        # Scalloped front valance flap at y in [-0.60, -0.58], z in [0.00, 0.14]
        val_segs = 6
        val_front_top = []
        val_front_bot = []
        val_back_top = []
        val_back_bot = []
        for s in range(val_segs + 1):
            u = s / val_segs
            x = -hw + u * w
            # Gentle rounded scallop bottom: lowest at centre (z=0.00), slightly higher at edges (z=0.04)
            zb = 0.04 * (2.0 * u - 1.0) ** 2
            val_front_top.append(bm.verts.new((x, -0.60, 0.14)))
            val_front_bot.append(bm.verts.new((x, -0.60, zb)))
            val_back_top.append(bm.verts.new((x, -0.58, 0.14)))
            val_back_bot.append(bm.verts.new((x, -0.58, zb)))
        for s in range(val_segs):
            bm.faces.new((val_front_top[s], val_front_bot[s], val_front_bot[s + 1], val_front_top[s + 1]))
            bm.faces.new((val_back_top[s + 1], val_back_bot[s + 1], val_back_bot[s], val_back_top[s]))
            bm.faces.new((val_front_bot[s], val_back_bot[s], val_back_bot[s + 1], val_front_bot[s + 1]))
        bm.faces.new((val_front_top[0], val_back_top[0], val_back_bot[0], val_front_bot[0]))
        bm.faces.new((val_front_top[-1], val_front_bot[-1], val_back_bot[-1], val_back_top[-1]))

        stripe_meshes[key] = finish_mesh(bm, f"mesh_awning_stripe_{key}", [mat])

    for i in range(n_stripes):
        sx = -2.5 + (i + 0.5) * w
        m_key = "red" if (i % 2 == 0) else "cream"
        link_obj(
            bpy.data.objects.new(f"awning_01_stripe_{i + 1}", stripe_meshes[m_key]),
            parent=aw_obj,
            location=(sx, 0.0, 0.0),
        )


def build_stairs(mats):
    """stairs_01: centre (16, -6.55), size X 1.6, Y 0.9, bottom z=0.15.
    3 solid steps 1.6 wide x 0.3 deep at y = -6.25, -6.55, -6.85 with tops at z = 0.30, 0.45, 0.60.
    2 handrails (_handrail_1, _handrail_2).
    """
    parent = make_empty("stairs_01", location=(16.0, -6.55, 0.15))

    step_specs = [
        # (idx, local_y, height) -> world y = -6.25, -6.55, -6.85; world top = 0.30, 0.45, 0.60
        (1,  0.30, 0.15),
        (2,  0.00, 0.30),
        (3, -0.30, 0.45),
    ]
    for idx, ly, h in step_specs:
        bm = bmesh.new()
        bm_add_box(bm, (0.0, 0.0, h * 0.5), (1.60, 0.30, h), mat_idx=0, bevel=0.008)
        mesh_step = finish_mesh(bm, f"mesh_stairs_step_{idx}", [mats["stone_trim"]])
        link_obj(bpy.data.objects.new(f"stairs_01_step_{idx}", mesh_step), parent=parent, location=(0.0, ly, 0.0))

    # Shared wrought-iron stair handrail (placed at local x = -0.75 and +0.75, stays inside Y[-0.45, +0.45])
    bm_hr = bmesh.new()
    # Two vertical posts anchored into steps 1 and 3
    bm_add_cylinder(bm_hr, (0.0,  0.36, 0.57), 0.018, 0.018, 0.84, segments=10, mat_idx=0)
    bm_add_cylinder(bm_hr, (0.0, -0.38, 0.88), 0.018, 0.018, 0.86, segments=10, mat_idx=0)
    # Middle baluster post on step 2
    bm_add_cylinder(bm_hr, (0.0,  0.00, 0.72), 0.013, 0.013, 0.84, segments=8, mat_idx=0)
    # Sloped top handrail & mid-rail
    bm_add_sweep_tube(
        bm_hr,
        [(0.0, 0.42, 0.96), (0.0, 0.36, 0.99), (0.0, -0.38, 1.31), (0.0, -0.44, 1.31)],
        [0.022, 0.022, 0.022, 0.022], segments=10, mat_idx=0,
    )
    bm_add_tube(bm_hr, (0.0, 0.36, 0.56), (0.0, -0.38, 0.88), 0.012, 0.012, segments=8, mat_idx=0)
    # Brass ball finials on top of end posts
    bmesh.ops.create_uvsphere(bm_hr, u_segments=12, v_segments=8, radius=0.028, matrix=Matrix.Translation((0.0, 0.36, 1.005)))
    for f in bm_hr.faces:
        if f.calc_center_median().z > 0.995 and f.calc_center_median().y > 0.32:
            f.material_index = 1
    mesh_hr = finish_mesh(bm_hr, "mesh_stairs_handrail", [mats["cast_iron"], mats["brass"]], smooth_angle=45)

    for idx, hx in enumerate((-0.75, 0.75), start=1):
        link_obj(bpy.data.objects.new(f"stairs_01_handrail_{idx}", mesh_hr), parent=parent, location=(hx, 0.0, 0.0))


# ==============================================================================
# Main Build Entrypoint
# ==============================================================================

def build_scene():
    clear_scene()
    mats = build_materials()

    # Part A: Layout
    build_street(mats)
    shared_bldg = create_building_shared_meshes(mats)
    build_buildings(mats, shared_bldg)

    # Part B: Details & Props
    build_lamps(mats)
    build_benches(mats)
    build_bins(mats)
    build_bollards(mats)
    build_trees(mats)
    build_cars(mats)
    build_bicycle(mats)
    build_awning(mats)
    build_stairs(mats)
    build_cafe_furniture(mats)

    # Ensure depsgraph & transforms are fresh
    bpy.context.view_layer.update()


if __name__ == "__main__":
    build_scene()

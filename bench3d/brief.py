"""Le cahier des charges : une seule source pour le texte envoyé aux modèles et pour les contrôles."""
import math
import re
from dataclasses import dataclass, field

POSITION_TOL = 0.25  # m
SIZE_TOL = 0.10  # relatif
SIZE_MIN_TOL = 0.08  # m
BASE_TOL = 0.06
COLOR_TOL = 0.08
PLACE_TOL = 0.08  # m, parties à position imposée
PLACE_SIZE_TOL = 0.15
ROUND_VERTICES = 24
MAX_TRIANGLES = 200_000
MAX_MATERIALS = 40
MAX_GLB = 10_000_000
SIDEWALK_Z = 0.15


@dataclass
class Item:
    name: str
    category: str  # "layout" (gros œuvre) ou "detail"
    at: tuple | None  # centre (x, y) de l'emprise ; None : pas de contrôle
    size: tuple = (None, None, None)  # None : libre
    base: float | None = None  # altitude du dessous
    parts: dict = field(default_factory=dict)  # suffixe -> nombre
    body: str | None = None  # partie qui porte position, taille et couleur
    color: tuple | None = None
    windows: list = field(default_factory=list)  # centres (x, z)
    sign: str | None = None
    note: str = ""
    placed: dict = field(default_factory=dict)  # suffixe -> [(centre xyz, taille xyz ou None)]
    round: tuple = ()  # suffixes qui doivent être ronds ("" : l'objet lui-même)


# nom, étages au-dessus du rez-de-chaussée, couleur de façade
COLORS = {"ochre": (0.55, 0.33, 0.09), "brick": (0.33, 0.07, 0.04), "cream": (0.72, 0.62, 0.42),
          "sage": (0.20, 0.30, 0.18), "slate blue": (0.12, 0.18, 0.30)}
BUILDINGS = {
    "N": [(2, "ochre"), (3, "cream"), (2, "brick"), (4, "slate blue"), (3, "sage")],
    "S": [(3, "brick"), (2, "slate blue"), (4, "cream"), (2, "sage"), (3, "ochre")],
}
SIGNS = {"building_N3": "BOULANGERIE", "building_S2": "LIBRAIRIE"}
COLUMNS = (-4.5, -1.5, 1.5, 4.5)


def _number(value):
    return f"{round(value, 3):g}"


def _buildings():
    for side, sign_y in (("N", 1), ("S", -1)):
        for i, (floors, color) in enumerate(BUILDINGS[side]):
            x = -24 + 12 * i
            name = f"building_{side}{i + 1}"
            windows = [(x + dx, 4 + 3 * f + 1.6) for f in range(floors) for dx in COLUMNS]
            yield Item(name, "layout", at=(x, 10 * sign_y), size=(12, 6, 4 + 3 * floors), base=0, body="body",
                       color=COLORS[color], windows=windows, parts={"door": 1}, sign=SIGNS.get(name),
                       note=f"{floors} upper floors, {color}" + ("; the sign is above z = 3.4" if name in SIGNS else "")
                       + ("; raised entrance with its door sill at z = 0.6, reached by `stairs_01`"
                          if name == "building_S4" else ""))


BALCONIES = ("building_N2", "building_S3")


def _trims():
    for building in _buildings():
        name, x = building.name, building.at[0]
        front = 7 if building.at[1] > 0 else -7
        out = -1 if front > 0 else 1  # vers la rue
        top = building.size[2]
        placed = {
            "frame": [((wx, None, wz), (1.36, None, 1.76)) for wx, wz in building.windows],
            "sill": [((wx, None, wz - 0.86), (1.5, None, 0.1)) for wx, wz in building.windows],
            "cornice": [((x, None, top - 0.15), (12.2, None, 0.3))],
        }
        note = (f"per window, a `_frame_<n>` 1.36 × 1.76 (X × Z) centred on it and a `_sill_<n>` 1.5 × 0.1 "
                f"centred 0.86 m below its centre; a `_cornice_1` 12.2 × 0.3 whose top is at z = {_number(top)}")
        if name in BALCONIES:
            centres = [x - 1.5, x + 1.5]
            placed["balcony"] = [((bx, front + out * 0.3, 7.65), (1.6, 0.6, 0.1)) for bx in centres]
            placed["baluster"] = [((bx - 0.7 + 0.2 * i, front + out * 0.55, 8.15), (None, None, 0.9))
                                  for bx in centres for i in range(8)]
            placed["rail"] = [((bx, front + out * 0.55, 8.62), (1.6, None, None)) for bx in centres]
            note += (f"; two balconies: slabs `_balcony_<n>` 1.6 × 0.6 × 0.1 centred at x = "
                     f"{_number(centres[0])} and {_number(centres[1])}, y = {_number(front + out * 0.3)}, z = 7.65; "
                     f"on each, 8 vertical bars `_baluster_<n>` 0.9 m tall every 0.2 m along X from "
                     f"0.7 m left of the slab centre, at y = {_number(front + out * 0.55)}, z = 8.15, and a handrail "
                     f"`_rail_<n>` 1.6 m long above them at z = 8.62")
        if building.sign:
            placed["shopwindow"] = [((x - 1.5, None, 1.6), (3.5, None, 2.0))]
            note += f"; a glazed `_shopwindow_1` 3.5 × 2.0 centred at x = {_number(x - 1.5)}, z = 1.6"
        yield Item(name, "detail", at=None, placed=placed, note=note)


def _spokes(wheels, radius):
    return [((wx + radius * math.cos(math.radians(15 + 30 * i)), y, wz + radius * math.sin(math.radians(15 + 30 * i))),
             None) for wx, y, wz in wheels for i in range(12)]


def _items():
    yield Item("roadway", "layout", at=(0, 0), size=(60, 8, None))
    yield Item("sidewalk_N", "layout", at=(0, 5.5), size=(60, 3, None))
    yield Item("sidewalk_S", "layout", at=(0, -5.5), size=(60, 3, None))
    yield from _buildings()
    yield from _trims()
    for i in range(10):
        yield Item(f"marking_dash_{i + 1:02}", "layout", at=(-27 + 6 * i, 0), size=(3, 0.15, None))
    for i in range(6):
        yield Item(f"crosswalk_stripe_{i + 1}", "layout", at=(12, -2.75 + 1.1 * i), size=(3, 0.5, None))

    def on_sidewalk(name, x, y, size, parts=None, note="", round=()):
        return Item(name, "detail", at=(x, y), size=size, base=SIDEWALK_Z, parts=parts or {}, note=note,
                    round=round)

    for i, (x, y) in enumerate([(x, y) for x in (-20, 0, 20) for y in (4.5, -4.5)]):
        yield on_sidewalk(f"lamp_{i + 1:02}", x, y, (None, None, 4.0), {"pole": 1, "arm": 1, "head": 1},
                          round=("pole",))
    for i, (x, y) in enumerate([(-18, 6.3), (8, -6.3), (22, 6.3)]):
        yield on_sidewalk(f"bench_{i + 1:02}", x, y, (1.8, 0.6, 0.9), {"slat": 5, "leg": 2, "armrest": 2})
    for i, (x, y) in enumerate([(-16, 6.4), (10.2, -6.4), (-4, -4.6), (24, 6.4)]):
        yield on_sidewalk(f"bin_{i + 1:02}", x, y, (0.5, 0.5, 1.0), {"lid": 1}, round=("",))
    for i, (x, y) in enumerate([(x, y) for x in (9, 10, 14, 15) for y in (4.25, -4.25)]):
        yield on_sidewalk(f"bollard_{i + 1:02}", x, y, (0.15, 0.15, 0.9), round=("",))
    for i, (x, y) in enumerate([(-14, 5.5), (-6, -5.5), (6.5, 5.5), (18, -5.5), (27, 5.5)]):
        yield on_sidewalk(f"tree_{i + 1:02}", x, y, (3, 3, 5), {"trunk": 1, "branch": 4, "clump": 7},
                          note="foliage made of 7 distinct clumps on visible branches", round=("trunk",))
    for i, (x, y) in enumerate([(-10, -3), (18, 3)]):
        yield Item(f"car_{i + 1:02}", "detail", at=(x, y), size=(4.2, 1.8, 1.5), base=0,
                   parts={"wheel": 4, "headlight": 2, "windshield": 1}, round=("wheel",),
                   placed={"wheel": [((x + dx, y + dy, 0.33), (0.66, 0.24, 0.66))
                                     for dx in (-1.35, 1.35) for dy in (-0.8, 0.8)]},
                   note=f"parked, length along X; wheels 0.66 across and 0.24 wide, centred at x = "
                        f"{_number(x - 1.35)} and {_number(x + 1.35)}, y = {_number(y - 0.8)} and "
                        f"{_number(y + 0.8)}, z = 0.33")
    wheels = [(5.95, 6.5, 0.48), (7.05, 6.5, 0.48)]
    yield Item("bicycle_01", "detail", at=(6.5, 6.5), size=(1.76, None, 1.05), base=SIDEWALK_Z,
               parts={"wheel": 2, "spoke": 24, "saddle": 1, "handlebar": 1}, round=("wheel",),
               placed={"wheel": [(w, (0.66, None, 0.66)) for w in wheels], "spoke": _spokes(wheels, 0.17)},
               note="ring-shaped wheels 0.66 across in the XZ plane, centred at x = 5.95 and 7.05, y = 6.5, "
                    "z = 0.48; each wheel has 12 spokes `_spoke_<n>` from hub to rim, every 30 degrees starting "
                    "at 15 degrees from +X, each one with its own centre 0.17 m from the hub")
    yield Item("awning_01", "detail", at=(0, 6.4), size=(5, 1.2, 0.5), base=2.9, parts={"stripe": 9},
               note="sloping down towards the street, above the BOULANGERIE shopfront, two alternating colours")
    yield Item("stairs_01", "detail", at=(16, -6.55), size=(1.6, 0.9, None), base=SIDEWALK_Z,
               parts={"step": 3, "handrail": 2},
               placed={"step": [((16, -6.25 - 0.3 * i, 0.15 + 0.075 * (i + 1)), (1.6, 0.3, 0.15 * (i + 1)))
                                for i in range(3)]},
               note="3 solid steps `_step_<n>` 1.6 wide and 0.3 deep, from the sidewalk, centred at y = -6.25, "
                    "-6.55 and -6.85 with tops at z = 0.3, 0.45 and 0.6, up to the door sill of building_S4")
    for i, x in enumerate((-3, 2)):
        yield on_sidewalk(f"table_{i + 1:02}", x, 5.6, (0.7, 0.7, 0.75), {"top": 1, "leg": 1}, round=("top",))
        for j, dx in enumerate((-0.65, 0.65)):
            yield on_sidewalk(f"chair_{2 * i + j + 1:02}", x + dx, 5.6, (0.45, 0.45, 0.9),
                              {"seat": 1, "back": 1, "leg": 4})


ITEMS = list(_items())
FAMILIES = ("lamp", "bench", "bin", "bollard", "tree", "chair")  # à instancier


def _describe(item):
    if item.at is None:
        return f"- Facade of `{item.name}`: {item.note}."
    parts = [f"`{item.name}` centre ({_number(item.at[0])}, {_number(item.at[1])})"]
    sizes = [f"{axis} {_number(v)}" for axis, v in zip("XYZ", item.size) if v is not None]
    if sizes:
        parts.append("size " + ", ".join(sizes))
    if item.base is not None:
        parts.append(f"bottom at z = {_number(item.base)}")
    if item.parts:
        parts.append("parts: " + ", ".join(f"{n} × `_{k}`" for k, n in item.parts.items()))
    if item.color:
        parts.append(f"body Base Color ({', '.join(_number(c) for c in item.color)})")
    if item.sign:
        parts.append(f'shopfront with a Blender text object `_sign_text` reading "{item.sign}"')
    if item.round:
        parts.append("round: " + ", ".join(f"`_{p}`" if p else "the item itself" for p in item.round))
    if item.note:
        parts.append(item.note)
    return "- " + "; ".join(parts) + "."


def text():
    layout = "\n".join(_describe(i) for i in ITEMS if i.category == "layout")
    detail = "\n".join(_describe(i) for i in ITEMS if i.category == "detail")
    return f"""# Scene
A European city-centre street in daylight, for an online video game. North is +Y. Follow this brief exactly: it is checked object by object. Where it says nothing (shape, trim, materials), aim for a believable, well-finished result.

# Naming and checks
- Each item is the object with exactly that name, or a parent (empty or mesh) with that name whose children form it. Its parts are objects named `<item>_<part>_<n>`, for example `bench_01_slat_3`.
- Positions and sizes are those of the axis-aligned bounding box, in metres. Tolerances: {POSITION_TOL} m on centres, {int(SIZE_TOL * 100)} % on sizes, {BASE_TOL} m on heights.
- Colours are linear RGB, set as the Base Color of a Principled BSDF.
- Parts given with coordinates are checked one by one: {PLACE_TOL} m on their centre, {int(PLACE_SIZE_TOL * 100)} % on their size.
- "Round" means a real circular shape, with at least {ROUND_VERTICES} vertices per object.
- The roadway top is at z = 0 and the sidewalk tops at z = {SIDEWALK_Z}. Road markings lie just above the roadway.

# Game constraints
- At most {MAX_TRIANGLES:,} triangles and {MAX_MATERIALS} materials in total.
- Repeated items ({", ".join(f"`{f}`" for f in FAMILIES)}) must be linked duplicates: separate named objects that share the same `obj.data`. Use no collection instances and no geometry nodes, which the checks cannot see.
- The scene must export to glTF (.glb) under {MAX_GLB // 1_000_000} MB.

# Part A: layout
Buildings are 12 m wide and 6 m deep, with their front face at |y| = 7. Each has a body named `<building>_body` (the size and colour below apply to it), a ground floor 4 m high with one door `<building>_door_1`, and upper floors of 3 m. Every upper floor has 4 windows named `<building>_window_<n>` on the front face, 1.2 m wide and 1.6 m high, centred {", ".join(_number(c) for c in COLUMNS)} m from the building centre along X, at z = 5.6 + 3 × (floor index from 0). Doors are centred 4 m towards +X from the building centre.
{layout}

# Part B: details
{detail}"""


# -- contrôles --

def _tree(dump):
    children = {}
    for name, data in dump.items():
        children.setdefault(data.get("parent"), []).append(name)
    return children


def _members(name, dump, children):
    """L'objet et tous ses descendants."""
    found, todo = [], [name] if name in dump else []
    while todo:
        current = todo.pop()
        found.append(current)
        todo.extend(children.get(current, []))
    return found


def _box(names, dump):
    boxes = [(dump[n]["min"], dump[n]["max"]) for n in names if dump[n]["min"] is not None]
    if not boxes:
        return None
    return ([min(b[0][a] for b in boxes) for a in range(3)], [max(b[1][a] for b in boxes) for a in range(3)])


def _named(prefix, dump):
    """Parties `<prefix>`, `<prefix>_3`, `<prefix>.001` ayant une géométrie."""
    pattern = re.compile(re.escape(prefix) + r"(_\d+)?(\.\d+)?$")
    return [n for n, d in dump.items() if d["min"] is not None and pattern.match(n)]


def _placed_share(names, places, dump):
    """Part des emplacements attendus occupés, chaque objet ne servant qu'une fois."""
    free, found = set(names), 0
    for centre, size in places:
        best = None
        for name in sorted(free):
            lo, hi = dump[name]["min"], dump[name]["max"]
            gaps = [abs((lo[a] + hi[a]) / 2 - c) for a, c in enumerate(centre) if c is not None]
            if any(g > PLACE_TOL for g in gaps):
                continue
            if size and any(v is not None and abs(hi[a] - lo[a] - v) > max(v * PLACE_SIZE_TOL, 0.06)
                            for a, v in enumerate(size)):
                continue
            if best is None or sum(gaps) < best[0]:
                best = (sum(gaps), name)
        if best:
            free.remove(best[1])
            found += 1
    return found / len(places)


def check_item(item, dump, children=None):
    children = _tree(dump) if children is None else children
    members = _members(item.name, dump, children)
    if item.body:
        members = _named(f"{item.name}_{item.body}", dump)
    box = _box(members, dump)
    result = {}
    for part, places in item.placed.items():
        result[f"place_{part}"] = _placed_share(_named(f"{item.name}_{part}", dump), places, dump)
    for part in item.round:
        if part:
            names = _named(f"{item.name}_{part}", dump)
        else:  # l'objet lui-même : on juge sa plus grosse pièce
            solid = [n for n in members if dump[n]["mesh"] and dump[n]["min"] is not None]
            names = sorted(solid, key=lambda n: -math.prod(
                dump[n]["max"][a] - dump[n]["min"][a] for a in range(3)))[:1]
        result[f"round_{part}"] = int(any(names) and all((dump[n].get("verts") or 0) >= ROUND_VERTICES
                                                         for n in names if dump[n]["mesh"]))
    if item.at is not None:
        result["position"] = box is not None and all(
            abs((box[0][a] + box[1][a]) / 2 - item.at[a]) <= POSITION_TOL for a in range(2))
    if any(v is not None for v in item.size):
        result["size"] = box is not None and all(
            abs(box[1][a] - box[0][a] - v) <= max(v * SIZE_TOL, SIZE_MIN_TOL)
            for a, v in enumerate(item.size) if v is not None)
    if item.base is not None:
        result["base"] = box is not None and abs(box[0][2] - item.base) <= BASE_TOL
    if item.color:
        result["color"] = any(dump[n]["color"] is not None and
                              all(abs(a - b) <= COLOR_TOL for a, b in zip(dump[n]["color"], item.color))
                              for n in members)
    if item.windows:
        centres = []
        for name in _named(f"{item.name}_window", dump):
            lo, hi = dump[name]["min"], dump[name]["max"]
            centres.append(((lo[0] + hi[0]) / 2, (lo[2] + hi[2]) / 2))
        result["windows"] = len(centres) >= len(item.windows) and all(
            any(abs(x - cx) <= POSITION_TOL and abs(z - cz) <= POSITION_TOL for cx, cz in centres)
            for x, z in item.windows)
    if item.parts:
        result["parts"] = all(len(_named(f"{item.name}_{part}", dump)) == n for part, n in item.parts.items())
    if item.sign:
        result["sign"] = any((dump[n]["text"] or "").strip() == item.sign
                             for n in _named(f"{item.name}_sign_text", dump))
    return result


def check_game(stats):
    dump = stats.get("objects") or {}
    children = _tree(dump)
    glb = stats.get("glb_bytes")
    result = {"triangles": 0 < stats.get("triangles", 0) <= MAX_TRIANGLES,
              "materials": 0 < stats.get("materials", 0) <= MAX_MATERIALS,
              "export": glb is not None and glb <= MAX_GLB}
    for family in FAMILIES:
        meshes = []
        for item in ITEMS:
            if item.name.startswith(family + "_"):
                members = _members(item.name, dump, children)
                used = frozenset(dump[n]["mesh"] for n in members if dump[n]["mesh"])
                if used:
                    meshes.append(used)
        result[f"instancing_{family}"] = len(meshes) > 1 and len(set(meshes)) == 1
    return result


def score(stats):
    """Chaque objet compte pour un, quel que soit son nombre de contrôles."""
    dump = stats.get("objects") or {}
    children = _tree(dump)
    per_category, failed = {"layout": [], "detail": []}, []
    for item in ITEMS:
        checks = check_item(item, dump, children)
        per_category[item.category].append(sum(checks.values()) / len(checks))
        failed += [f"{item.name}:{key}" for key, ok in checks.items() if ok < 1]
    game = check_game(stats)
    values = per_category["layout"] + per_category["detail"]
    return {"total": sum(values) / len(values),
            "layout": sum(per_category["layout"]) / len(per_category["layout"]),
            "detail": sum(per_category["detail"]) / len(per_category["detail"]),
            "game": sum(game.values()) / len(game),
            "failed": failed + [f"game:{key}" for key, ok in game.items() if not ok]}

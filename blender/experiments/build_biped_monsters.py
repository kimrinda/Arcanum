"""Build four original Arcanum biped monsters as Blender GLB assets.

Run headless:
  blender -b --factory-startup --python build_biped_monsters.py
  blender -b --factory-startup --python build_biped_monsters.py -- --only goblin
  blender -b --factory-startup --python build_biped_monsters.py -- --out <dir>

Outputs goblin.glb, skeleton-enemy.glb, dark-mage.glb and orc.glb.
Conventions match build_skeleton.py: meters, Z up, character faces -Y,
left side is +X, clips are keyframed on every bone with quaternion sign
continuity, and the armature stays in POSE position for glTF export so
actions do not collapse to the frozen bind pose. All models, rigs, clips
and painted textures are original Arcanum work. No third party assets.
"""
import bpy
import json
import math
import os
import sys
from mathutils import Vector, Matrix, Quaternion, Euler

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
PROJECT_DIR = os.path.dirname(os.path.dirname(SCRIPT_DIR))


def parse_args():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    out = os.path.join(PROJECT_DIR, "assets", "models")
    only = None
    for i, a in enumerate(argv):
        if a == "--out" and i + 1 < len(argv):
            out = os.path.expanduser(argv[i + 1])
        if a == "--only" and i + 1 < len(argv):
            only = set(argv[i + 1].split(","))
    return out, only


OUT_DIR, ONLY = parse_args()
os.makedirs(OUT_DIR, exist_ok=True)

# ---------------------------------------------------------------- utilities


def clean_scene():
    bpy.ops.object.select_all(action="SELECT")
    bpy.ops.object.delete()
    for block in (bpy.data.meshes, bpy.data.armatures, bpy.data.actions,
                  bpy.data.materials, bpy.data.images, bpy.data.cameras,
                  bpy.data.lights):
        for item in list(block):
            block.remove(item)


def v3(p):
    return Vector((float(p[0]), float(p[1]), float(p[2])))


def clamp(x, a, b):
    return max(a, min(b, x))


def lerp(a, b, t):
    return a + (b - a) * t


def smooth(t):
    t = clamp(t, 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


def smoother(t):
    t = clamp(t, 0.0, 1.0)
    return t * t * t * (t * (t * 6.0 - 15.0) + 10.0)


def W(group):
    return [(group, 1.0)]


def blend_w(pairs):
    total = sum(w for _, w in pairs)
    if total <= 0:
        return [(pairs[0][0], 1.0)]
    return [(g, w / total) for g, w in pairs if w > 0.001]


# ------------------------------------------------- painted original textures


def _hash2(x, y, seed):
    n = math.sin(x * 127.1 + y * 311.7 + seed * 74.7) * 43758.5453
    return n - math.floor(n)


def _value_noise(x, y, seed):
    xi, yi = math.floor(x), math.floor(y)
    xf, yf = x - xi, y - yi
    u = xf * xf * (3 - 2 * xf)
    w = yf * yf * (3 - 2 * yf)
    a = _hash2(xi % 64, yi % 64, seed)
    b = _hash2((xi + 1) % 64, yi % 64, seed)
    c = _hash2(xi % 64, (yi + 1) % 64, seed)
    d = _hash2((xi + 1) % 64, (yi + 1) % 64, seed)
    return lerp(lerp(a, b, u), lerp(c, d, u), w)


def painted_texture(name, base, dark, light, seed, mode="blotch", size=128):
    """Small hand painted style tile generated from value noise."""
    img = bpy.data.images.new(name, size, size, alpha=False)
    px = [0.0] * (size * size * 4)
    for y in range(size):
        for x in range(size):
            u, w = x / size, y / size
            n = (0.55 * _value_noise(u * 6, w * 6, seed)
                 + 0.30 * _value_noise(u * 14, w * 14, seed + 3)
                 + 0.15 * _value_noise(u * 34, w * 34, seed + 7))
            if mode == "wood":
                grain = 0.5 + 0.5 * math.sin((u * 26 + n * 3.2) * math.pi)
                n = clamp(n * 0.72 + grain * 0.34, 0.0, 1.0)
            elif mode == "cloth":
                weave = 0.5 + 0.5 * math.sin(u * size * 1.57) * \
                    math.sin(w * size * 1.57)
                n = clamp(n * 0.86 + weave * 0.10, 0.0, 1.0)
            elif mode == "bone":
                crack = _value_noise(u * 22, w * 22, seed + 11)
                if abs(crack - 0.5) < 0.012:
                    n *= 0.55
            elif mode == "skin":
                pore = _value_noise(u * 46, w * 46, seed + 5)
                n = clamp(n * 0.88 + pore * 0.16, 0.0, 1.0)
            if n < 0.5:
                t = n * 2.0
                col = [lerp(dark[i], base[i], t) for i in range(3)]
            else:
                t = (n - 0.5) * 2.0
                col = [lerp(base[i], light[i], t) for i in range(3)]
            i = (y * size + x) * 4
            px[i], px[i + 1], px[i + 2], px[i + 3] = col[0], col[1], col[2], 1.0
    img.pixels = px
    img.pack()
    return img


MATS = {}
PREFIX = ""


def make_materials(defs):
    """defs: list of (name, base, rough, metallic, tex_mode, emission, estr).
    tex_mode None means a flat PBR color with no texture."""
    MATS.clear()
    seed = 3
    for name, base, rough, metallic, tex_mode, emission, estr in defs:
        full = PREFIX + name
        m = bpy.data.materials.new(full)
        m.use_nodes = True
        bsdf = m.node_tree.nodes["Principled BSDF"]
        bsdf.inputs["Base Color"].default_value = (*base, 1.0)
        bsdf.inputs["Roughness"].default_value = rough
        bsdf.inputs["Metallic"].default_value = metallic
        if tex_mode:
            dark = tuple(c * 0.45 for c in base)
            light = tuple(min(1.0, c * 1.45 + 0.06) for c in base)
            tex = painted_texture(PREFIX.lower() + name.lower() + "_painted",
                                  base, dark, light, seed, tex_mode)
            seed += 4
            node = m.node_tree.nodes.new("ShaderNodeTexImage")
            node.image = tex
            node.interpolation = "Linear"
            m.node_tree.links.new(node.outputs["Color"],
                                  bsdf.inputs["Base Color"])
        if emission is not None:
            bsdf.inputs["Emission Color"].default_value = (*emission, 1.0)
            bsdf.inputs["Emission Strength"].default_value = estr
        MATS[name] = m


# ------------------------------------------------------------ mesh building
# Every part is its own object with vertex groups, then all parts join into
# one skinned mesh per monster. DETAIL scales segment counts per monster so
# triangle budgets can be tuned without rewriting geometry.

PARTS = []
DETAIL = 1.0


def _seg(n, minimum=5):
    return max(minimum, int(round(n * DETAIL)))


def add_part(name, verts, faces, mat_name, weights, uvs=None,
             smooth_shading=True):
    """weights: list of (group, weight) for all verts, or callable(vert)."""
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata([tuple(v) for v in verts], [], faces)
    mesh.update()
    if uvs is None:
        uvs = [(0.5, 0.5)] * len(verts)
    uv_layer = mesh.uv_layers.new(name="UVMap")
    for loop in mesh.loops:
        uv_layer.data[loop.index].uv = uvs[loop.vertex_index]
    for poly in mesh.polygons:
        poly.use_smooth = smooth_shading
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    if mat_name:
        mesh.materials.append(MATS[mat_name])
    groups = {}
    for i, vert in enumerate(verts):
        wlist = weights(vert) if callable(weights) else weights
        for gname, w in wlist:
            if w <= 0.001:
                continue
            if gname not in groups:
                groups[gname] = obj.vertex_groups.new(name=gname)
            groups[gname].add([i], float(w), "REPLACE")
    PARTS.append(obj)
    return obj


def ellipsoid(name, center, radii, mat_name, weights, seg=14, rings=10,
              deform=None, rot=None):
    seg = _seg(seg, 6)
    rings = _seg(rings, 4)
    center = v3(center)
    radii = v3(radii)
    verts, faces, uvs = [], [], []
    rot_m = Euler(rot).to_matrix() if rot else Matrix.Identity(3)
    for r in range(rings + 1):
        phi = math.pi * r / rings
        for s in range(seg):
            theta = 2 * math.pi * s / seg
            d = Vector((math.sin(phi) * math.cos(theta),
                        math.sin(phi) * math.sin(theta),
                        math.cos(phi)))
            p = Vector((d.x * radii.x, d.y * radii.y, d.z * radii.z))
            if deform:
                p = deform(p, d)
            p = rot_m @ p + center
            verts.append(p)
            uvs.append((s / seg * 2.0, r / rings))
    for r in range(rings):
        for s in range(seg):
            a = r * seg + s
            b = r * seg + (s + 1) % seg
            c = (r + 1) * seg + (s + 1) % seg
            d = (r + 1) * seg + s
            faces.append((a, b, c, d))
    return add_part(name, verts, faces, mat_name, weights, uvs)


def catmull(points, samples_per_span=3):
    pts = [v3(p) for p in points]
    if len(pts) < 3:
        out = []
        n = max(2, samples_per_span * (len(pts) - 1))
        for i in range(n + 1):
            t = i / n * (len(pts) - 1)
            k = min(int(t), len(pts) - 2)
            out.append(pts[k].lerp(pts[k + 1], t - k))
        return out
    ext = [pts[0] * 2 - pts[1]] + pts + [pts[-1] * 2 - pts[-2]]
    out = []
    for k in range(len(pts) - 1):
        p0, p1, p2, p3 = ext[k], ext[k + 1], ext[k + 2], ext[k + 3]
        steps = samples_per_span if k < len(pts) - 2 else samples_per_span + 1
        for i in range(steps):
            t = i / samples_per_span
            t2, t3 = t * t, t * t * t
            out.append(0.5 * ((2 * p1) + (-p0 + p2) * t
                              + (2 * p0 - 5 * p1 + 4 * p2 - p3) * t2
                              + (-p0 + 3 * p1 - 3 * p2 + p3) * t3))
    return out


def tube(name, points, radius, mat_name, weights, sides=8,
         samples_per_span=3, cap=True, radius_fn=None, flat=1.0):
    """Tube along a curve. radius is a float or (start, end)."""
    sides = _seg(sides, 5)
    samples_per_span = max(1, int(round(samples_per_span * DETAIL)))
    path = catmull(points, samples_per_span)
    if isinstance(radius, (tuple, list)):
        r0, r1 = radius
    else:
        r0 = r1 = radius
    verts, faces, uvs = [], [], []
    up = Vector((0, 0, 1))
    prev_n = None
    for i, p in enumerate(path):
        t = i / max(1, len(path) - 1)
        if i == 0:
            tangent = (path[1] - path[0]).normalized()
        elif i == len(path) - 1:
            tangent = (path[-1] - path[-2]).normalized()
        else:
            tangent = (path[i + 1] - path[i - 1]).normalized()
        ref = up if abs(tangent.z) < 0.92 else Vector((0, 1, 0))
        n = tangent.cross(ref).normalized()
        if prev_n is not None and n.dot(prev_n) < 0:
            n = -n
        prev_n = n
        b = tangent.cross(n).normalized()
        r = lerp(r0, r1, t)
        if radius_fn:
            r *= radius_fn(t)
        for s in range(sides):
            a = 2 * math.pi * s / sides
            off = n * (math.cos(a) * r) + b * (math.sin(a) * r * flat)
            verts.append(p + off)
            uvs.append((s / sides * 2.0, t * 3.0))
    for i in range(len(path) - 1):
        for s in range(sides):
            a = i * sides + s
            bb = i * sides + (s + 1) % sides
            c = (i + 1) * sides + (s + 1) % sides
            d = (i + 1) * sides + s
            faces.append((a, bb, c, d))
    if cap:
        for end_i, flip in ((0, True), (len(path) - 1, False)):
            ci = len(verts)
            verts.append(path[end_i])
            uvs.append((0.5, 0.0 if flip else 1.0))
            base = end_i * sides
            for s in range(sides):
                a = base + s
                bb = base + (s + 1) % sides
                faces.append((ci, bb, a) if flip else (ci, a, bb))
    return add_part(name, verts, faces, mat_name, weights, uvs)


def limb(name, points, r0, r1, mat_name, weights, sides=9, bulge=0.18):
    """Fleshy limb segment with a muscle belly near the start."""
    def profile(t):
        return 1.0 + bulge * math.exp(-(((t - 0.30) / 0.26) ** 2)) \
            - 0.10 * smooth(clamp((t - 0.8) / 0.2, 0, 1))
    return tube(name, points, (r0, r1), mat_name, weights, sides=sides,
                samples_per_span=3, radius_fn=profile)


def bone_between(name, a, b, r_shaft, mat_name, weights, sides=7,
                 knobs=True):
    """Long bone: tapered shaft with paired knobs at both ends."""
    a, b = v3(a), v3(b)
    mid = a.lerp(b, 0.5)

    def profile(t):
        end = min(t, 1 - t)
        return 0.82 + 0.55 * math.exp(-((end / 0.10) ** 2))

    tube(name + "_shaft", [a, mid, b], r_shaft, mat_name, weights,
         sides=sides, samples_per_span=3, radius_fn=profile)
    if not knobs:
        return
    axis = (b - a).normalized()
    ref = Vector((0, 0, 1)) if abs(axis.z) < 0.9 else Vector((1, 0, 0))
    side = axis.cross(ref).normalized()
    for end_p, inward in ((a, axis), (b, -axis)):
        for sgn in (-1, 1):
            c = end_p + side * (sgn * r_shaft * 0.85) + inward * r_shaft * 0.4
            ellipsoid(name + "_knob", c,
                      (r_shaft * 1.5, r_shaft * 1.38, r_shaft * 1.58),
                      mat_name, weights, seg=7, rings=5)


def rounded_box(name, center, size, mat_name, weights, rot=None,
                bevel=0.008):
    bpy.ops.mesh.primitive_cube_add(location=v3(center))
    obj = bpy.context.active_object
    obj.name = name
    obj.dimensions = v3(size)
    if rot:
        obj.rotation_euler = Euler(rot)
    bpy.ops.object.transform_apply(location=False, rotation=True, scale=True)
    mod = obj.modifiers.new("bev", "BEVEL")
    mod.width = min(bevel, min(size) * 0.42)
    mod.segments = 1
    bpy.context.view_layer.objects.active = obj
    bpy.ops.object.modifier_apply(modifier=mod.name)
    # The cube primitive ships a UV layer; keep it.
    if mat_name:
        obj.data.materials.append(MATS[mat_name])
    groups = {}
    for i, vert in enumerate(obj.data.vertices):
        wpos = obj.matrix_world @ vert.co
        wlist = weights(wpos) if callable(weights) else weights
        for gname, w in wlist:
            if gname not in groups:
                groups[gname] = obj.vertex_groups.new(name=gname)
            groups[gname].add([i], float(w), "REPLACE")
    PARTS.append(obj)
    return obj


def lathe(name, center, profile, mat_name, weights, sides=20,
          ellipse=(1.0, 1.0), fold_amp=0.0, fold_count=7, torn=0.0,
          cap_top=False, front_lift=0.0):
    """Profile is a list of (radius, z) from bottom to top, around center.
    front_lift raises the bottom hem on the facing side (-Y)."""
    sides = _seg(sides, 8)
    center = v3(center)
    verts, faces, uvs = [], [], []
    rows = len(profile)
    for ri, (rad, z) in enumerate(profile):
        for s in range(sides):
            a = 2 * math.pi * s / sides
            fold = 1.0 + fold_amp * math.sin(a * fold_count + z * 9.0)
            zz = z
            if ri == 0 and torn:
                zz = z - torn * (0.5 + 0.5 * math.sin(a * 5 + 1.3)) \
                    - torn * 0.6 * (0.5 + 0.5 * math.sin(a * 11))
            if ri == 0 and front_lift:
                # Facing direction is -Y, which is angle -pi/2 here.
                front = max(0.0, -math.sin(a))
                zz = z + front_lift * (front ** 2)
            p = center + Vector((math.cos(a) * rad * ellipse[0] * fold,
                                 math.sin(a) * rad * ellipse[1] * fold, zz))
            verts.append(p)
            uvs.append((s / sides * 3.0, ri / max(1, rows - 1) * 2.0))
    for ri in range(rows - 1):
        for s in range(sides):
            a = ri * sides + s
            b = ri * sides + (s + 1) % sides
            c = (ri + 1) * sides + (s + 1) % sides
            d = (ri + 1) * sides + s
            faces.append((a, b, c, d))
    if cap_top:
        ci = len(verts)
        verts.append(center + Vector((0, 0, profile[-1][1] + 0.01)))
        uvs.append((0.5, 1.0))
        base = (rows - 1) * sides
        for s in range(sides):
            faces.append((ci, base + s, base + (s + 1) % sides))
    return add_part(name, verts, faces, mat_name, weights, uvs)


def spike(name, base, direction, length, radius, mat_name, weights,
          sides=7, bend=None):
    """Tapered cone: fangs, tusks, claws, crown points."""
    base = v3(base)
    d = v3(direction).normalized()
    mid = base + d * (length * 0.55)
    if bend:
        mid = mid + v3(bend)
    tip = base + d * length
    return tube(name, [base, mid, tip], (radius, 0.0012), mat_name, weights,
                sides=sides, samples_per_span=2)


def blade(name, origin, direction, length, width, thickness, mat_name,
          weights, side_hint=(1, 0, 0), taper=0.82):
    """Flat tapered weapon blade with a pointed tip and a center ridge."""
    origin = v3(origin)
    u = v3(direction).normalized()
    v = v3(side_hint) - u * v3(side_hint).dot(u)
    if v.length < 1e-5:
        v = Vector((0, 0, 1)) - u * u.z
    v = v.normalized()
    w = u.cross(v).normalized()
    sections = [(0.0, width * 0.5), (0.55, width * 0.5 * taper),
                (0.86, width * 0.34 * taper)]
    verts, faces, uvs = [], [], []
    for t, half in sections:
        c = origin + u * (length * t)
        ring = [c - v * half, c + w * (thickness * 0.5), c + v * half,
                c - w * (thickness * 0.5)]
        for p in ring:
            verts.append(p)
            uvs.append((t * 2.0, 0.5))
    tip = origin + u * length
    verts.append(tip)
    uvs.append((2.0, 0.5))
    for i in range(len(sections) - 1):
        for s in range(4):
            a = i * 4 + s
            b = i * 4 + (s + 1) % 4
            c = (i + 1) * 4 + (s + 1) % 4
            d = (i + 1) * 4 + s
            faces.append((a, b, c, d))
    base = (len(sections) - 1) * 4
    for s in range(4):
        faces.append((base + s, base + (s + 1) % 4, len(verts) - 1))
    faces.append((3, 2, 1, 0))
    return add_part(name, verts, faces, mat_name, weights, uvs,
                    smooth_shading=False)


def ring_band(name, center, radius_x, radius_y, height, mat_name, weights,
              sides=20, tilt=0.0):
    """Belt or collar band around the vertical axis."""
    profile = [(1.0, -height * 0.5), (1.03, 0.0), (1.0, height * 0.5)]
    obj = lathe(name, center,
                [(r, z) for r, z in profile], mat_name, weights,
                sides=sides, ellipse=(radius_x, radius_y))
    if tilt:
        # Rebuild with a tilt baked into vertex positions.
        m = Matrix.Rotation(tilt, 4, "X")
        c = v3(center)
        for vert in obj.data.vertices:
            vert.co = c + m @ (vert.co - c)
    return obj


def strap(name, points, width, mat_name, weights):
    return tube(name, points, width, mat_name, weights, sides=8,
                samples_per_span=3, flat=0.32)


# ------------------------------------------------------------------- specs
# A spec carries rest joints, style numbers and key pose overrides. Geometry
# builders and the pose solver both read the same joints so mesh and rig
# always agree. Left is +X, character faces -Y.


def make_joints(hips_z, spine_z, chest_z, neck_z, head_z,
                shoulder_x, shoulder_z, elbow_x, elbow_z,
                wrist_x, wrist_z, hip_x, hip_z, knee_x, knee_z,
                ankle_x, ankle_z, toe_len=0.115):
    j = {
        "hips": (0, 0, hips_z),
        "spine": (0, 0, spine_z),
        "chest": (0, 0, chest_z),
        "neck": (0, 0, neck_z),
        "head": (0, -0.005, head_z),
    }
    for side, sx in (("L", 1), ("R", -1)):
        j["clavicle." + side] = (sx * 0.04, -0.015, shoulder_z + 0.02)
        j["shoulder." + side] = (sx * shoulder_x, 0.0, shoulder_z)
        j["elbow." + side] = (sx * elbow_x, 0.02, elbow_z)
        j["wrist." + side] = (sx * wrist_x, -0.035, wrist_z)
        j["handtip." + side] = (sx * (wrist_x + 0.02), -0.055, wrist_z - 0.11)
        j["hip." + side] = (sx * hip_x, 0.0, hip_z)
        j["knee." + side] = (sx * knee_x, -0.005, knee_z)
        j["ankle." + side] = (sx * ankle_x, 0.01, ankle_z)
        j["toebase." + side] = (sx * ankle_x, 0.01 - toe_len, ankle_z - 0.05)
        j["toetip." + side] = (sx * ankle_x, 0.01 - toe_len - 0.07,
                               ankle_z - 0.065)
    return j


def bone_list(spec):
    j = spec["joints"]
    bones = [
        ("root", (0, 0, 0), (0, 0, 0.18), None),
        ("hips", j["hips"], j["spine"], "root"),
        ("spine", j["spine"], j["chest"], "hips"),
        ("chest", j["chest"], j["neck"], "spine"),
        ("neck", j["neck"], j["head"], "chest"),
        ("head", j["head"], (0, -0.01, j["head"][2] + 0.20), "neck"),
        ("jaw", spec["jaw_head"], spec["jaw_tail"], "head"),
    ]
    for side in ("L", "R"):
        bones.append(("clavicle." + side, j["clavicle." + side],
                      j["shoulder." + side], "chest"))
        bones.append(("upper_arm." + side, j["shoulder." + side],
                      j["elbow." + side], "clavicle." + side))
        bones.append(("forearm." + side, j["elbow." + side],
                      j["wrist." + side], "upper_arm." + side))
        bones.append(("hand." + side, j["wrist." + side],
                      j["handtip." + side], "forearm." + side))
        bones.append(("thigh." + side, j["hip." + side],
                      j["knee." + side], "hips"))
        bones.append(("shin." + side, j["knee." + side],
                      j["ankle." + side], "thigh." + side))
        bones.append(("foot." + side, j["ankle." + side],
                      j["toebase." + side], "shin." + side))
        bones.append(("toe." + side, j["toebase." + side],
                      j["toetip." + side], "foot." + side))
    # One secondary bone per species: pouch, mantle strips, robe hem or
    # loin strips. Head at the anchor, tail down the hanging part, so a
    # small local rotation swings the free end. Local X swings the tip
    # forward and back, local Z swings it side to side.
    if spec.get("secondary"):
        bones.append(spec["secondary"])
    return bones


def build_armature(spec):
    arm_data = bpy.data.armatures.new(spec["rig_name"])
    arm = bpy.data.objects.new(spec["rig_name"], arm_data)
    bpy.context.collection.objects.link(arm)
    bpy.context.view_layer.objects.active = arm
    arm.select_set(True)
    bpy.ops.object.mode_set(mode="EDIT")
    for name, head, tail, parent in bone_list(spec):
        bone = arm_data.edit_bones.new(name)
        bone.head = v3(head)
        bone.tail = v3(tail)
        bone.use_connect = False
        if parent:
            bone.parent = arm_data.edit_bones[parent]
    bpy.ops.object.mode_set(mode="OBJECT")
    for pb in arm.pose.bones:
        pb.rotation_mode = "QUATERNION"
    return arm


def join_parts(name, armature):
    bpy.ops.object.select_all(action="DESELECT")
    for obj in PARTS:
        obj.select_set(True)
    bpy.context.view_layer.objects.active = PARTS[0]
    bpy.ops.object.join()
    joined = bpy.context.active_object
    joined.name = name
    joined.data.name = name
    bpy.context.view_layer.objects.active = joined
    bpy.ops.object.mode_set(mode="WEIGHT_PAINT")
    bpy.ops.object.vertex_group_normalize_all(lock_active=False)
    bpy.ops.object.mode_set(mode="OBJECT")
    mod = joined.modifiers.new("Armature", "ARMATURE")
    mod.object = armature
    joined.parent = armature
    return joined


# -------------------------------------------------------------------- poses
# A pose is a dict of joint targets and torso rotations. solve_pose turns it
# into a desired world matrix per bone with two bone IK for arms and legs,
# the same approach as the player skeleton, so weight shift, counter
# rotation and foot trajectories bake into every clip.


def base_pose(spec):
    j = spec["joints"]
    p = {
        "hips_pos": j["hips"], "hips_rot": (0, 0, 0),
        "spine_rot": (0, 0, 0), "chest_rot": (0, 0, 0),
        "neck_rot": (0, 0, 0), "head_rot": (0, 0, 0),
        "jaw": spec.get("jaw_rest", 0.04), "shrug": 0.0,
        "secondary_rot": (0, 0, 0),
    }
    for side, sx in (("L", 1), ("R", -1)):
        p["hand_" + side] = j["wrist." + side]
        tip = v3(j["handtip." + side])
        wrist = v3(j["wrist." + side])
        p["hand_dir_" + side] = tuple((tip - wrist).normalized())
        p["palm_back_" + side] = (sx * 0.21, 0.97, -0.14)
        p["elbow_pole_" + side] = (sx * 0.55, 0.85, -0.25)
        p["foot_" + side] = j["ankle." + side]
        p["foot_yaw_" + side] = sx * 0.06
        p["foot_pitch_" + side] = 0.0
        p["toe_bend_" + side] = 0.05
    return p


def basis_matrix(head, y_dir, z_ref):
    y = v3(y_dir).normalized()
    z = v3(z_ref) - y * v3(z_ref).dot(y)
    if z.length < 1e-5:
        z = Vector((0, 0, 1)) - y * y.z
    z = z.normalized()
    x = y.cross(z).normalized()
    z = x.cross(y).normalized()
    return Matrix(((x.x, y.x, z.x, head[0]),
                   (x.y, y.y, z.y, head[1]),
                   (x.z, y.z, z.z, head[2]),
                   (0, 0, 0, 1)))


def ik_joint(root, target, l1, l2, pole_dir):
    root, target = v3(root), v3(target)
    delta = target - root
    dist = clamp(delta.length, 0.05, (l1 + l2) * 0.999)
    direction = delta.normalized()
    a = (l1 * l1 - l2 * l2 + dist * dist) / (2 * dist)
    h = math.sqrt(max(l1 * l1 - a * a, 0.0))
    pole = v3(pole_dir)
    perp = pole - direction * pole.dot(direction)
    if perp.length < 1e-5:
        perp = Vector((0, 1, 0)) - direction * direction.y
    perp = perp.normalized()
    return root + direction * a + perp * h, root + direction * dist


def solve_pose(spec, p):
    j = spec["joints"]
    arm_l1 = (v3(j["elbow.L"]) - v3(j["shoulder.L"])).length
    arm_l2 = (v3(j["wrist.L"]) - v3(j["elbow.L"])).length
    leg_l1 = (v3(j["knee.L"]) - v3(j["hip.L"])).length
    leg_l2 = (v3(j["ankle.L"]) - v3(j["knee.L"])).length
    out = {"root": Matrix.Identity(4)}
    hips_pos = v3(p["hips_pos"])
    q_hips = Euler(p["hips_rot"]).to_quaternion()
    hips_m = Matrix.Translation(hips_pos) @ q_hips.to_matrix().to_4x4()
    pos, quat = hips_pos, q_hips
    joints = {"hips": hips_pos}
    quats = {"hips": q_hips}
    for name, rot_key in (("spine", "spine_rot"), ("chest", "chest_rot"),
                          ("neck", "neck_rot"), ("head", "head_rot")):
        prev = {"spine": "hips", "chest": "spine", "neck": "chest",
                "head": "neck"}[name]
        offset = v3(j[name]) - v3(j[prev])
        pos = pos + quat @ offset
        quat = quat @ Euler(p[rot_key]).to_quaternion()
        joints[name] = pos
        quats[name] = quat
    order = ["hips", "spine", "chest", "neck", "head"]
    for i, name in enumerate(order):
        fwd = quats[name] @ Vector((0, -1, 0))
        if name == "head":
            y_dir = quats[name] @ Vector((0, 0.03, 1))
        else:
            y_dir = joints[order[i + 1]] - joints[name]
        out[name] = basis_matrix(joints[name], y_dir, fwd)
    # Jaw rotates around its hinge in head space.
    head_m = Matrix.Translation(joints["head"]) @ \
        quats["head"].to_matrix().to_4x4()
    jaw_local = v3(spec["jaw_head"]) - v3(j["head"])
    chin_local = v3(spec["jaw_tail"]) - v3(j["head"])
    hinge = head_m @ jaw_local
    chin_rel = Matrix.Rotation(p["jaw"], 3, "X") @ (chin_local - jaw_local)
    chin = hinge + quats["head"] @ chin_rel
    jaw_z = quats["head"] @ (Matrix.Rotation(p["jaw"], 3, "X") @
                             Vector((0, 0.59, -0.81)))
    out["jaw"] = basis_matrix(hinge, chin - hinge, jaw_z)
    chest_m = Matrix.Translation(joints["chest"]) @ \
        quats["chest"].to_matrix().to_4x4()
    shoulder_dz = j["shoulder.L"][2] - j["chest"][2]
    for side, sx in (("L", 1), ("R", -1)):
        clav_head = chest_m @ Vector((sx * 0.04, -0.015, shoulder_dz + 0.02))
        shoulder = chest_m @ Vector((sx * j["shoulder.L"][0], 0.0,
                                     shoulder_dz + p["shrug"]))
        out["clavicle." + side] = basis_matrix(
            clav_head, shoulder - clav_head, Vector((0, 0, 1)))
        wrist = v3(p["hand_" + side])
        elbow, wrist = ik_joint(shoulder, wrist, arm_l1, arm_l2,
                                p["elbow_pole_" + side])
        pole = p["elbow_pole_" + side]
        out["upper_arm." + side] = basis_matrix(shoulder, elbow - shoulder,
                                                pole)
        out["forearm." + side] = basis_matrix(elbow, wrist - elbow, pole)
        out["hand." + side] = basis_matrix(wrist, p["hand_dir_" + side],
                                           p["palm_back_" + side])
        hip_joint = hips_m @ Vector((sx * j["hip.L"][0], 0,
                                     j["hip.L"][2] - j["hips"][2]))
        ankle = v3(p["foot_" + side])
        knee, ankle = ik_joint(hip_joint, ankle, leg_l1, leg_l2,
                               (sx * 0.06, -1.0, 0.12))
        back = Vector((sx * 0.05, 1.0, -0.08))
        out["thigh." + side] = basis_matrix(hip_joint, knee - hip_joint, back)
        out["shin." + side] = basis_matrix(knee, ankle - knee, back)
        foot_q = (Quaternion((0, 0, 1), p["foot_yaw_" + side])
                  @ Quaternion((1, 0, 0), p["foot_pitch_" + side]))
        toe_off = v3(j["toebase." + side]) - v3(j["ankle." + side])
        tip_off = v3(j["toetip." + side]) - v3(j["toebase." + side])
        toe_base = ankle + foot_q @ toe_off
        toe_q = foot_q @ Quaternion((1, 0, 0), -p["toe_bend_" + side])
        toe_tip = toe_base + toe_q @ tip_off
        out["foot." + side] = basis_matrix(ankle, toe_base - ankle,
                                           foot_q @ Vector((0, 0.35, -1)))
        out["toe." + side] = basis_matrix(toe_base, toe_tip - toe_base,
                                          toe_q @ Vector((0, 0.25, -1)))
    return out


def apply_pose(spec, armature, desired, pose=None):
    bones = bone_list(spec)
    rest = {name: armature.data.bones[name].matrix_local
            for name, _h, _t, _p in bones}
    secondary = spec["secondary"][0] if spec.get("secondary") else None
    for name, _h, _t, parent in bones:
        pb = armature.pose.bones[name]
        if name == secondary:
            # Pure local rotation about the anchor head. The parent bone
            # carries it, the pose rotation is the lag.
            rot = (pose or {}).get("secondary_rot", (0, 0, 0))
            pb.rotation_quaternion = Euler(rot).to_quaternion()
            pb.location = (0, 0, 0)
            continue
        if parent:
            frame = desired[parent] @ rest[parent].inverted() @ rest[name]
        else:
            frame = rest[name]
        pb.matrix_basis = frame.inverted() @ desired[name]


def keyframe_pose(spec, armature, frame, prev_quats):
    for name, _h, _t, _p in bone_list(spec):
        pb = armature.pose.bones[name]
        q = pb.rotation_quaternion.copy()
        if name in prev_quats and q.dot(prev_quats[name]) < 0:
            pb.rotation_quaternion = -q
            q = -q
        prev_quats[name] = q
        pb.keyframe_insert("rotation_quaternion", frame=frame)
        pb.keyframe_insert("location", frame=frame)


def interp_keys(keys, t):
    """keys: list of (time, pose dict). Smooth interpolation between keys."""
    if t <= keys[0][0]:
        return dict(keys[0][1])
    if t >= keys[-1][0]:
        return dict(keys[-1][1])
    for (t0, p0), (t1, p1) in zip(keys, keys[1:]):
        if t0 <= t <= t1:
            u = smoother((t - t0) / max(1e-6, t1 - t0))
            out = {}
            for k in p0:
                a, b = p0[k], p1[k]
                if isinstance(a, tuple):
                    out[k] = tuple(lerp(a[i], b[i], u) for i in range(len(a)))
                else:
                    out[k] = lerp(a, b, u)
            return out
    return dict(keys[-1][1])


def posed(spec, overrides):
    p = base_pose(spec)
    p.update(overrides)
    return p


# ------------------------------------------------------------- clip poses


def idle_pose(spec, phase):
    j = spec["joints"]
    s = spec["scale"]
    t = phase * 2 * math.pi
    breath = math.sin(t * 2)
    p = base_pose(spec)
    lean = spec.get("idle_lean", 0.05)
    p["hips_pos"] = (0.014 * s * math.sin(t), 0,
                     j["hips"][2] - spec.get("idle_crouch", 0.01) +
                     0.006 * s * breath)
    p["hips_rot"] = (-lean, 0.03 * math.sin(t), 0.03 * math.sin(t))
    p["chest_rot"] = (-lean * 0.7 + 0.02 * breath, 0, -0.04 * math.sin(t))
    p["neck_rot"] = (0.02 * math.sin(t * 2 + 1), 0, 0.04 * math.sin(t + 0.7))
    # Integer loop frequencies only: a half frequency yaw term pops at
    # the loop wrap. The two sine scan stays periodic and organic.
    yaw_amp = spec.get("idle_head_yaw", 0.14)
    p["head_rot"] = (spec.get("idle_head_pitch", 0.05) +
                     0.04 * math.sin(t * 2 + 0.5), 0,
                     yaw_amp * (0.82 * math.sin(t + 0.4) +
                                0.30 * math.sin(t * 2 - 0.7)))
    for side in ("L", "R"):
        hx, hy, hz = spec["idle_hand_" + side]
        sway = 0.016 * s * math.sin(t * 2 + (0 if side == "L" else 1.2))
        p["hand_" + side] = (hx, hy + sway, hz + 0.008 * s * breath)
        if "idle_hand_dir_" + side in spec:
            p["hand_dir_" + side] = spec["idle_hand_dir_" + side]
        if "idle_palm_" + side in spec:
            p["palm_back_" + side] = spec["idle_palm_" + side]
        sx = 1 if side == "L" else -1
        p["foot_" + side] = (sx * j["ankle.L"][0] * 1.08,
                             -0.01 if side == "L" else 0.02,
                             j["ankle.L"][2])
        p["foot_yaw_" + side] = sx * spec.get("idle_foot_yaw", 0.10)
    p["jaw"] = spec.get("jaw_rest", 0.04) + \
        spec.get("jaw_idle", 0.02) * max(0.0, math.sin(t * 2 + 2.0))
    p["shrug"] = 0.008 * s * breath
    amp = spec.get("secondary_idle_amp", 0.10)
    p["secondary_rot"] = (amp * math.sin(t * 2 - 1.2), 0,
                          amp * 0.85 * math.sin(t - 1.0))
    return p


def foot_cycle(spec, s, stride, lift, stance_frac=0.62):
    """Returns (along, ankle_z, pitch, toe_bend). Along is forward offset."""
    ankle_z = spec["joints"]["ankle.L"][2]
    s = s % 1.0
    if s < stance_frac:
        u = s / stance_frac
        along = lerp(stride / 2, -stride / 2, u)
        pitch = lerp(-0.34, 0.0, smooth(clamp(u * 3, 0, 1))) \
            + lerp(0.0, 0.55, smooth(clamp((u - 0.62) * 2.6, 0, 1)))
        toe = lerp(0.05, 0.85, smooth(clamp((u - 0.60) * 2.5, 0, 1)))
        z = ankle_z + 0.028 * smooth(clamp((u - 0.62) * 2.6, 0, 1))
        return along, z, pitch, toe
    u = (s - stance_frac) / (1 - stance_frac)
    along = lerp(-stride / 2, stride / 2, smoother(u))
    z = ankle_z + lift * (math.sin(math.pi * u) ** 0.85)
    pitch = lerp(0.40, -0.30, smooth(u))
    toe = lerp(0.7, 0.08, smooth(u))
    return along, z, pitch, toe


def gait_pose(spec, phase, mode="move"):
    j = spec["joints"]
    s = spec["scale"]
    p = base_pose(spec)
    two_pi = 2 * math.pi
    if mode == "flee":
        stride, lift, stance = spec["stride"] * 1.35, 0.16 * s, 0.44
    elif mode == "strafe":
        stride, lift, stance = spec["stride"] * 0.9, 0.085 * s, 0.60
    else:
        stride, lift, stance = spec["stride"], spec.get("lift", 0.10) * s, 0.62
    bob = spec.get("bob", 0.020) * s * math.sin(two_pi * phase * 2 + 0.6)
    crouch = spec.get("move_crouch", 0.035)
    if mode == "strafe":
        # Strafe toward the left side (+X), lead foot reaches, trail follows.
        for side, off, center, ystag in (
                ("L", 0.0, j["ankle.L"][0] + 0.05, -0.035),
                ("R", 0.5, -(j["ankle.L"][0] + 0.05), 0.045)):
            along, z, pitch, toe = foot_cycle(spec, phase + off, stride,
                                              lift, stance)
            sx = 1 if side == "L" else -1
            p["foot_" + side] = (center + along * 0.52, ystag, z)
            p["foot_yaw_" + side] = 0.58 + sx * 0.05
            p["foot_pitch_" + side] = pitch * 0.55
            p["toe_bend_" + side] = toe * 0.7
        p["hips_pos"] = (0.018 * s * math.sin(two_pi * phase), 0,
                         j["hips"][2] - crouch + bob * 0.7)
        p["hips_rot"] = (-0.10, 0.13, 0.10)
        p["chest_rot"] = (-0.06, 0.05, 0.22)
        p["head_rot"] = (0.06, 0, -0.18)
    else:
        for side, off in (("L", 0.0), ("R", 0.5)):
            along, z, pitch, toe = foot_cycle(spec, phase + off, stride,
                                              lift, stance)
            sx = 1 if side == "L" else -1
            p["foot_" + side] = (sx * j["ankle.L"][0] * 1.05, -along, z)
            p["foot_yaw_" + side] = sx * 0.07
            p["foot_pitch_" + side] = pitch
            p["toe_bend_" + side] = toe
        sway = math.sin(two_pi * phase)
        lean = spec.get("move_lean", 0.10)
        if mode == "flee":
            lean = 0.34
        p["hips_pos"] = (0.022 * s * sway, -0.01,
                         j["hips"][2] - crouch + bob)
        p["hips_rot"] = (-lean, 0.06 * sway,
                         spec.get("move_roll", 0.18) * sway)
        p["chest_rot"] = (-lean * 0.55, -0.02 * sway,
                          -spec.get("move_counter", 0.15) * sway)
        p["head_rot"] = (lean * 0.55, 0, 0.05 * sway)
        if mode == "flee":
            # Glance back over the shoulder while running away.
            p["head_rot"] = (0.18, 0, 0.85 + 0.15 * math.sin(two_pi * phase))
            p["neck_rot"] = (0.05, 0, 0.35)
    # Arms: free arm swings, weapon arm stays in a guarded carry.
    arm = spec.get("arm_swing", 0.16) * s * math.cos(two_pi * phase)
    for side, sign in (("L", 1), ("R", -1)):
        hx, hy, hz = spec.get("gait_hand_" + side, spec["idle_hand_" + side])
        swing = arm * sign * spec.get("gait_swing_" + side, 1.0)
        lift_h = 0.0
        if mode == "flee":
            swing = arm * 1.5 * sign
            lift_h = 0.10 * s * max(0.0, math.sin(two_pi * phase +
                                                   (0 if side == "L"
                                                    else math.pi)))
        p["hand_" + side] = (hx, hy + swing, hz + bob * 0.8 + lift_h)
        if "idle_hand_dir_" + side in spec:
            p["hand_dir_" + side] = spec["idle_hand_dir_" + side]
        if "idle_palm_" + side in spec:
            p["palm_back_" + side] = spec["idle_palm_" + side]
    p["jaw"] = spec.get("jaw_rest", 0.04) + (0.16 if mode == "flee" else 0.03)
    p["shrug"] = 0.006 * s * math.sin(two_pi * phase * 2)
    amp = spec.get("secondary_gait_amp", 0.15)
    if mode == "flee":
        amp *= 1.6
    elif mode == "strafe":
        amp *= 1.2
    p["secondary_rot"] = (
        amp * math.sin(two_pi * phase * 2 - 1.2) +
        (0.22 if mode == "flee" else 0.0), 0,
        amp * 0.9 * math.sin(two_pi * phase - 1.1))
    return p


def windup_pose(spec, phase):
    start = idle_pose(spec, 0.12)
    antic = posed(spec, spec["windup"])
    antic["secondary_rot"] = (-0.18, 0, 0.12)
    deep = posed(spec, spec["windup"])
    hx, hy, hz = deep["hand_R"]
    deep["hand_R"] = (hx, hy + 0.03 * spec["scale"], hz + 0.015)
    deep["jaw"] = deep["jaw"] + 0.08
    deep["secondary_rot"] = (-0.30, 0, 0.19)
    # Anticipation lands by 0.45, then the deep pose holds and trembles
    # with growing amplitude for the rest of the telegraph. Clip length
    # matches the runtime windup state per species, so the hold is part
    # of the clip instead of a frozen clamp at the end.
    p = interp_keys([(0.0, start), (0.45, antic), (1.0, deep)], phase)
    env = smooth(clamp((phase - 0.45) / 0.55, 0.0, 1.0))
    env = env * env
    if env > 0.0:
        s = spec["scale"]
        cycles = spec.get("windup_frames", 15) / 30.0 * 9.0
        tr = math.sin(phase * 2 * math.pi * cycles)
        tr2 = math.sin(phase * 2 * math.pi * cycles * 1.37 + 1.3)
        hx, hy, hz = p["hips_pos"]
        p["hips_pos"] = (hx + 0.0035 * s * env * tr2, hy,
                         hz + 0.005 * s * env * tr)
        hx, hy, hz = p["hand_R"]
        p["hand_R"] = (hx + 0.006 * s * env * tr2,
                       hy + 0.010 * s * env * tr,
                       hz + 0.008 * s * env * tr2)
        cx, cy, cz = p["chest_rot"]
        p["chest_rot"] = (cx + 0.012 * env * tr2, cy, cz + 0.018 * env * tr)
        hx, hy, hz = p["head_rot"]
        p["head_rot"] = (hx + 0.015 * env * tr2, hy, hz + 0.012 * env * tr)
        p["jaw"] = p["jaw"] + 0.03 * env * (0.5 + 0.5 * tr)
        sx, sy, sz = p["secondary_rot"]
        p["secondary_rot"] = (sx + 0.055 * env * tr, sy,
                              sz + 0.045 * env * tr2)
    return p


def attack_pose(spec, phase):
    start = posed(spec, spec["windup"])
    start["secondary_rot"] = (-0.30, 0, 0.19)
    hit = posed(spec, spec["attack"])
    hit["secondary_rot"] = (0.34, 0, -0.20)
    hold = posed(spec, spec["attack"])
    hx, hy, hz = hold["hand_R"]
    hold["hand_R"] = (hx, hy + 0.025, hz - 0.02)
    hold["jaw"] = max(0.05, hold["jaw"] - 0.12)
    hold["secondary_rot"] = (-0.12, 0, 0.09)
    # Hit pose stays at phase 0.34 so runtime contact timing can land
    # damage exactly when the weapon arrives.
    return interp_keys([(0.0, start), (0.34, hit), (0.58, hold),
                        (1.0, idle_pose(spec, 0.30))], phase)


def hurt_pose(spec, phase, big=False):
    j = spec["joints"]
    s = spec["scale"]
    start = idle_pose(spec, 0.2)
    k = 1.7 if big else 1.0
    hit = base_pose(spec)
    hit.update({
        "hips_pos": (0.02 * s * k, 0.075 * s * k,
                     j["hips"][2] - 0.055 * s * k),
        "hips_rot": (0.20 * k, 0.06, -0.14 * k),
        "chest_rot": (0.24 * k, 0, -0.20 * k),
        "head_rot": (0.38 * k, 0, 0.18 * k),
        "jaw": 0.55,
        "shrug": 0.03 * s,
        "secondary_rot": (0.42 * k, 0, -0.30 * k),
    })
    for side, sx in (("L", 1), ("R", -1)):
        hx, hy, hz = spec["idle_hand_" + side]
        hit["hand_" + side] = (hx + sx * 0.10 * s * k, hy + 0.14 * s * k,
                               hz + 0.22 * s * k)
        hit["foot_" + side] = (sx * j["ankle.L"][0] * 1.15,
                               (0.10 if side == "L" else -0.06) * s * k,
                               j["ankle.L"][2])
        if "idle_hand_dir_" + side in spec:
            hit["hand_dir_" + side] = spec["idle_hand_dir_" + side]
    if big:
        # Stagger: recoil, one recovery step back, then settle.
        step = base_pose(spec)
        step.update({
            "hips_pos": (-0.03 * s, 0.10 * s, j["hips"][2] - 0.04 * s),
            "hips_rot": (0.12, -0.05, 0.16),
            "chest_rot": (0.14, 0, 0.18),
            "head_rot": (0.22, 0, -0.12),
            "jaw": 0.40,
            "secondary_rot": (-0.20, 0, 0.22),
        })
        for side, sx in (("L", 1), ("R", -1)):
            hx, hy, hz = spec["idle_hand_" + side]
            step["hand_" + side] = (hx + sx * 0.06 * s, hy + 0.05 * s,
                                    hz + 0.10 * s)
            step["foot_" + side] = (sx * j["ankle.L"][0] * 1.2,
                                    (0.16 if side == "R" else -0.05) * s,
                                    j["ankle.L"][2] +
                                    (0.05 * s if side == "R" else 0))
            step["foot_pitch_R"] = 0.4
            step["toe_bend_R"] = 0.6
            if "idle_hand_dir_" + side in spec:
                step["hand_dir_" + side] = spec["idle_hand_dir_" + side]
        return interp_keys([(0.0, start), (0.20, hit), (0.48, step),
                            (1.0, idle_pose(spec, 0.45))], phase)
    return interp_keys([(0.0, start), (0.22, hit), (0.55, hit),
                        (1.0, idle_pose(spec, 0.45))], phase)


def death_pose(spec, phase):
    j = spec["joints"]
    s = spec["scale"]
    start = idle_pose(spec, 0.15)
    buckle = base_pose(spec)
    buckle.update({
        "hips_pos": (0.01 * s, 0.05 * s, j["hips"][2] * 0.58),
        "hips_rot": (0.34, 0.05, -0.10),
        "chest_rot": (0.22, 0, -0.12),
        "head_rot": (0.42, 0, 0.20),
        "jaw": 0.55,
        "secondary_rot": (0.38, 0, -0.26),
    })
    fallen = base_pose(spec)
    fallen.update({
        "hips_pos": (0.0, 0.30 * s,
                     0.26 * s + 0.04 + spec.get("death_hips_bonus", 0.0)),
        "hips_rot": (1.32, 0.04, -0.06),
        "spine_rot": (0.10, 0, 0), "chest_rot": (0.14, 0, -0.08),
        "neck_rot": (0.18, 0, 0.22), "head_rot": (0.30, 0, 0.48),
        "jaw": 0.72,
        "elbow_pole_L": (0.7, 0.4, -0.6), "elbow_pole_R": (-0.7, 0.4, -0.6),
        "secondary_rot": (-0.24, 0, 0.34),
    })
    for side, sx in (("L", 1), ("R", -1)):
        hx, hy, hz = spec["idle_hand_" + side]
        buckle["hand_" + side] = (hx + sx * 0.08 * s, hy + 0.12 * s,
                                  hz - 0.10 * s)
        buckle["foot_" + side] = (sx * j["ankle.L"][0] * 1.25,
                                  -0.04 * s, j["ankle.L"][2])
        buckle["foot_pitch_" + side] = 0.3
        fallen["hand_" + side] = (sx * (abs(hx) + 0.16 * s),
                                  (0.16 if side == "L" else 0.30) * s,
                                  0.30 * s + 0.05)
        fallen["hand_dir_" + side] = (sx * 0.85, 0.30,
                                      spec.get("death_hand_dir_z", 0.35))
        fallen["palm_back_" + side] = (sx * 0.1, -0.35, 0.9)
        fallen["foot_" + side] = (sx * j["ankle.L"][0] * 1.55,
                                  (-0.10 if side == "L" else -0.02) * s,
                                  j["ankle.L"][2])
        fallen["foot_yaw_" + side] = sx * 0.45
        fallen["foot_pitch_" + side] = -0.35
        fallen["toe_bend_" + side] = 0.3
    return interp_keys([(0.0, start), (0.34, buckle), (0.68, fallen),
                        (1.0, fallen)], phase)


def build_clips(spec, armature):
    scene = bpy.context.scene
    scene.render.fps = 30
    scene.render.fps_base = 1.0
    armature.animation_data_create()
    clips = [
        ("Idle", spec.get("idle_frames", 60), True, 2,
         lambda ph: idle_pose(spec, ph)),
        ("Move", spec.get("move_frames", 24), True, 1,
         lambda ph: gait_pose(spec, ph, "move")),
        # Windup frames match the runtime ENEMY_AI windup state:
        # this exporter does not slide clips to zero, so clip
        # duration is frames / 30 seconds. Goblin 14, skeleton enemy
        # 20, dark mage 23, orc 25 frames against 0.45, 0.68, 0.78
        # and 0.82 second states.
        ("Windup", spec.get("windup_frames", 15), False, 1,
         lambda ph: windup_pose(spec, ph)),
        ("Attack", spec.get("attack_frames", 24), False, 1,
         lambda ph: attack_pose(spec, ph)),
        ("Hurt", 15, False, 1, lambda ph: hurt_pose(spec, ph)),
        ("Death", 54, False, 2, lambda ph: death_pose(spec, ph)),
    ]
    for name in spec.get("extra_clips", []):
        if name == "Strafe":
            clips.append(("Strafe", 24, True, 1,
                          lambda ph: gait_pose(spec, ph, "strafe")))
        elif name == "Flee":
            clips.append(("Flee", 18, True, 1,
                          lambda ph: gait_pose(spec, ph, "flee")))
        elif name == "Stagger":
            clips.append(("Stagger", 30, False, 1,
                          lambda ph: hurt_pose(spec, ph, big=True)))
    for name, frames, loop, step, fn in clips:
        action = bpy.data.actions.new(name)
        action.use_fake_user = True
        # Assign before keyframing so Blender 5 binds the action slot to
        # this armature. Keyframing an unassigned action leaves the slot
        # empty and the exporter writes a still clip.
        armature.animation_data.action = action
        prev_quats = {}
        frame_list = list(range(1, frames + 1, step))
        if frame_list[-1] != frames:
            frame_list.append(frames)
        for frame in frame_list:
            if loop:
                phase = (frame - 1) / frames
            else:
                phase = (frame - 1) / max(1, frames - 1)
            scene.frame_set(frame)
            pose = fn(phase)
            apply_pose(spec, armature, solve_pose(spec, pose), pose)
            keyframe_pose(spec, armature, frame, prev_quats)
    armature.animation_data.action = bpy.data.actions["Idle"]
    scene.frame_set(1)


# ---------------------------------------------------------- shared anatomy


def hand_basis(spec, side):
    j = spec["joints"]
    wrist = v3(j["wrist." + side])
    tip = v3(j["handtip." + side])
    y = (tip - wrist).normalized()
    sx = 1 if side == "L" else -1
    palm = Vector((-sx * 0.85, 0.45, 0.1)).normalized()
    x = palm.cross(y).normalized()
    z = x.cross(y).normalized()
    x = y.cross(z).normalized()
    return Matrix(((x.x, y.x, z.x, wrist.x),
                   (x.y, y.y, z.y, wrist.y),
                   (x.z, y.z, z.z, wrist.z),
                   (0, 0, 0, 1)))


def build_hand(spec, side, mat_name, size=1.0, claw_mat=None, grip=0.55):
    """Palm with four curled fingers and a thumb, weighted to the hand bone.
    grip 0 is an open hand, grip 1 wraps fingers around a weapon haft."""
    sx = 1 if side == "L" else -1
    basis = hand_basis(spec, side)
    w = W("hand." + side)
    palm_c = basis @ Vector((0, 0.045 * size, 0))
    ellipsoid("palm." + side, palm_c,
              (0.042 * size, 0.030 * size, 0.052 * size), mat_name, w,
              seg=11, rings=8, rot=(0.25, 0, sx * 0.12))
    fingers = [("index", 0.030, 0.082, (0.038, 0.027, 0.020)),
               ("middle", 0.010, 0.088, (0.042, 0.029, 0.021)),
               ("ring", -0.010, 0.084, (0.039, 0.027, 0.020)),
               ("pinky", -0.028, 0.072, (0.030, 0.021, 0.016))]
    for name, bx, by, segs in fingers:
        pos = Vector((sx * bx * size, by * size, 0.004 * size))
        direction = Vector((sx * bx * 0.5, 1.0, 0.02)).normalized()
        pts = [basis @ pos]
        ang = 0.25 + grip * 0.85
        for seg_len in segs:
            rot = Matrix.Rotation(ang, 3, Vector((sx * 1.0, 0, 0)))
            d = rot @ direction
            pos = pos + d * (seg_len * size)
            pts.append(basis @ pos)
            ang += 0.35 + grip * 0.75
        tube("finger_" + name + "." + side, pts,
             (0.0095 * size, 0.0068 * size), mat_name, w, sides=6,
             samples_per_span=2)
        if claw_mat:
            tip_dir = (pts[-1] - pts[-2]).normalized()
            spike("claw_" + name + "." + side, pts[-1], tip_dir,
                  0.030 * size, 0.006 * size, claw_mat, w, sides=6)
    # Thumb wraps across the front of the grip.
    pos = Vector((sx * 0.040 * size, 0.026 * size, -0.008 * size))
    direction = Vector((sx * 0.55, 0.82, -0.18)).normalized()
    pts = [basis @ pos]
    ang = 0.3 + grip * 0.7
    for seg_len in (0.034, 0.026):
        rot = Matrix.Rotation(ang, 3, Vector((0, 0, 1)))
        d = rot @ direction
        pos = pos + d * (seg_len * size)
        pts.append(basis @ pos)
        ang += 0.4 + grip * 0.6
    tube("thumb." + side, pts, (0.0105 * size, 0.0075 * size), mat_name, w,
         sides=6, samples_per_span=2)


def build_boot(spec, side, mat_name, sole_mat=None, size=1.0, cuff=True):
    j = spec["joints"]
    sx = 1 if side == "L" else -1
    ankle = v3(j["ankle." + side])
    w = W("foot." + side)

    def toe_deform(p, d):
        if d.y < -0.2:
            p.x *= lerp(1.0, 0.72, clamp(-d.y, 0, 1))
            p.z *= lerp(1.0, 0.78, clamp(-d.y, 0, 1))
        return p

    center = ankle + Vector((0, -0.055 * size, -0.038 * size))
    ellipsoid("boot." + side, center,
              (0.056 * size, 0.115 * size, 0.052 * size), mat_name, w,
              seg=13, rings=9, deform=toe_deform)
    if sole_mat:
        rounded_box("sole." + side,
                    ankle + Vector((0, -0.058 * size, -0.070 * size)),
                    (0.105 * size, 0.235 * size, 0.024 * size), sole_mat, w,
                    bevel=0.010)
    if cuff:
        knee = v3(j["knee." + side])
        cuff_c = ankle.lerp(knee, 0.16)
        ring_band("boot_cuff." + side, cuff_c, 0.062 * size, 0.062 * size,
                  0.055 * size, mat_name, W("shin." + side), sides=14)


def build_ear(side, base, tip, width, mat_name, inner_mat, weights):
    base, tip = v3(base), v3(tip)
    mid = base.lerp(tip, 0.45) + Vector((0, 0.012, width * 0.35))

    def profile(t):
        return math.sin(math.pi * clamp(0.12 + t * 0.88, 0, 1)) ** 0.7

    tube("ear." + side, [base, mid, tip], (width, 0.004), mat_name, weights,
         sides=8, samples_per_span=3, radius_fn=profile, flat=0.42)
    if inner_mat:
        off = Vector((0, -width * 0.30, 0))
        tube("ear_inner." + side, [base + off, mid + off * 0.8,
                                   tip.lerp(base, 0.25) + off * 0.5],
             (width * 0.55, 0.003), inner_mat, weights, sides=7,
             samples_per_span=3, radius_fn=profile, flat=0.30)


def torso_weights(spec, z):
    """Blend hips, spine and chest by height for cloth that spans them."""
    j = spec["joints"]
    hips_z, spine_z, chest_z = j["hips"][2], j["spine"][2], j["chest"][2]
    if z < spine_z:
        t = clamp((z - hips_z) / max(0.01, spine_z - hips_z), 0, 1)
        return blend_w([("hips", 1 - t), ("spine", t)])
    t = clamp((z - spine_z) / max(0.01, chest_z - spine_z), 0, 1)
    return blend_w([("spine", 1 - t), ("chest", t)])


def cloth_weights(spec):
    return lambda p: torso_weights(spec, p.z)


def robe_hem_weights(spec):
    def weights(p):
        hem = clamp((1.02 - p.z) * 1.15, 0.0, 0.85)
        return blend_w([("hips", 1.0 - hem), ("robe_hem", hem)])
    return weights


def weapon_dir(spec, side="R"):
    j = spec["joints"]
    return (v3(j["handtip." + side]) - v3(j["wrist." + side])).normalized()


# ------------------------------------------------------------------- goblin


def goblin_spec():
    j = make_joints(0.60, 0.68, 0.80, 0.94, 1.00,
                    0.155, 0.905, 0.235, 0.68, 0.255, 0.47,
                    0.075, 0.57, 0.085, 0.32, 0.090, 0.075, toe_len=0.085)
    return {
        "key": "goblin", "file": "goblin.glb", "mesh_name": "GoblinBody",
        "rig_name": "GoblinRig", "prefix": "Goblin", "detail": 0.68,
        "joints": j, "scale": 0.72,
        "jaw_head": (0, 0.020, 1.045), "jaw_tail": (0, -0.085, 0.965),
        "jaw_rest": 0.06, "jaw_idle": 0.05,
        "idle_lean": 0.10, "idle_crouch": 0.015, "idle_head_pitch": 0.02,
        "idle_head_yaw": 0.30, "idle_foot_yaw": 0.16,
        "stride": 0.42, "lift": 0.13, "bob": 0.026, "move_crouch": 0.045,
        "move_lean": 0.22, "move_roll": 0.24, "move_counter": 0.20,
        "arm_swing": 0.20, "move_frames": 20, "attack_frames": 20,
        "idle_hand_L": (0.265, -0.05, 0.50), "idle_hand_R": (-0.260, -0.02, 0.48),
        "gait_hand_R": (-0.265, 0.02, 0.50), "gait_swing_R": 0.45,
        "extra_clips": ["Strafe", "Flee"],
        "windup_frames": 14,
        "secondary": ("pouch", (0.150, -0.055, 0.660),
                      (0.178, -0.060, 0.520), "hips"),
        "secondary_idle_amp": 0.12, "secondary_gait_amp": 0.18,
        "windup": {
            "hips_pos": (0, 0.05, 0.525), "hips_rot": (-0.28, 0, -0.16),
            "chest_rot": (-0.16, 0, -0.34), "head_rot": (0.16, 0, 0.22),
            "hand_R": (-0.300, 0.190, 0.560),
            "hand_dir_R": (0.05, 0.55, -0.83),
            "hand_L": (0.240, -0.300, 0.660),
            "hand_dir_L": (0.15, -0.80, -0.45), "jaw": 0.38,
            "foot_L": (0.095, -0.17, 0.075), "foot_R": (-0.095, 0.16, 0.125),
            "foot_pitch_R": 0.4, "toe_bend_R": 0.7,
        },
        "attack": {
            "hips_pos": (0, -0.07, 0.555), "hips_rot": (-0.34, 0, 0.20),
            "chest_rot": (-0.20, 0, 0.38), "head_rot": (0.05, 0, -0.20),
            "hand_R": (-0.120, -0.470, 0.720),
            "hand_dir_R": (0.10, -0.92, -0.30),
            "palm_back_R": (-0.7, 0.25, 0.65),
            "hand_L": (0.330, 0.210, 0.520),
            "hand_dir_L": (0.2, 0.7, -0.65), "jaw": 0.62,
            "foot_L": (0.100, -0.24, 0.075), "foot_R": (-0.100, 0.22, 0.130),
            "foot_pitch_R": 0.55, "toe_bend_R": 0.85,
        },
    }


def build_goblin(spec):
    j = spec["joints"]
    make_materials([
        ("Skin", (0.29, 0.43, 0.18), 0.62, 0.0, "skin", None, 0.0),
        ("SkinDark", (0.22, 0.34, 0.13), 0.68, 0.0, "skin", None, 0.0),
        ("InnerEar", (0.63, 0.46, 0.33), 0.70, 0.0, "skin", None, 0.0),
        ("Tunic", (0.35, 0.20, 0.09), 0.92, 0.0, "cloth", None, 0.0),
        ("ClothDark", (0.24, 0.20, 0.14), 0.95, 0.0, "cloth", None, 0.0),
        ("Leather", (0.30, 0.18, 0.09), 0.74, 0.0, "blotch", None, 0.0),
        ("Metal", (0.52, 0.50, 0.46), 0.36, 0.88, None, None, 0.0),
        ("Teeth", (0.88, 0.82, 0.64), 0.42, 0.0, None, None, 0.0),
        ("Eye", (0.95, 0.55, 0.08), 0.25, 0.0, None, (1.0, 0.45, 0.05), 1.6),
        ("Dark", (0.05, 0.04, 0.03), 0.95, 0.0, None, None, 0.0),
    ])
    head_w = W("head")
    # Head: wide cranium tapering to a pointed chin, heavy brow, long nose.
    def skull_deform(p, d):
        t = clamp((p.z / 0.105) * 0.5 + 0.5, 0.0, 1.0)
        p.x *= lerp(0.72, 1.02, smooth(t))
        if d.y < -0.3 and t < 0.45:
            p.y *= 0.82
        return p

    ellipsoid("skull", (0, 0.005, 1.080), (0.116, 0.100, 0.116), "Skin",
              head_w, seg=16, rings=12, deform=skull_deform)
    ellipsoid("cheeks", (0, -0.050, 1.000), (0.096, 0.070, 0.062), "Skin",
              head_w, seg=14, rings=10)
    brow = []
    for i in range(9):
        a = lerp(-1.1, 1.1, i / 8)
        brow.append((math.sin(a) * 0.092, -0.092 - math.cos(a) * 0.016,
                     1.122 - abs(math.sin(a)) * 0.014))
    tube("brow", brow, 0.020, "SkinDark", head_w, sides=8,
         samples_per_span=2)
    for sx in (1, -1):
        side = "L" if sx > 0 else "R"
        ellipsoid("eye_socket." + side, (sx * 0.046, -0.088, 1.090),
                  (0.028, 0.018, 0.025), "Dark", head_w, seg=10, rings=8)
        ellipsoid("eye." + side, (sx * 0.046, -0.102, 1.090),
                  (0.015, 0.010, 0.015), "Eye", head_w, seg=10, rings=8)
        build_ear(side, (sx * 0.092, 0.010, 1.115),
                  (sx * 0.350, 0.050, 1.205), 0.078, "Skin", "InnerEar",
                  head_w)
        ellipsoid("cheekbone." + side, (sx * 0.080, -0.064, 1.020),
                  (0.031, 0.024, 0.028), "Skin", head_w, seg=10, rings=8)
    # Long hooked nose.
    tube("nose", [(0, -0.092, 1.090), (0, -0.165, 1.055),
                  (0, -0.205, 1.000), (0, -0.195, 0.968)],
         (0.032, 0.018), "Skin", head_w, sides=9, samples_per_span=3)
    ellipsoid("nose_tip", (0, -0.192, 0.976), (0.029, 0.026, 0.024),
              "SkinDark", head_w, seg=10, rings=8)
    for sx in (1, -1):
        ellipsoid("nostril", (sx * 0.015, -0.210, 0.966),
                  (0.007, 0.006, 0.007), "Dark", head_w, seg=7, rings=5)
    # Mouth: dark grin, upper teeth, two lower fangs on the jaw bone.
    ellipsoid("mouth", (0, -0.090, 0.968), (0.062, 0.030, 0.024), "Dark",
              head_w, seg=12, rings=8)
    for i in range(7):
        a = lerp(-0.95, 0.95, i / 6)
        spike("upper_tooth", (math.sin(a) * 0.052, -0.108 - math.cos(a) * 0.008,
                              0.980), (0, -0.15, -1), 0.026, 0.0075, "Teeth",
              head_w, sides=6)
    jaw_w = W("jaw")
    ellipsoid("jaw", (0, -0.050, 0.940), (0.078, 0.064, 0.044), "Skin",
              jaw_w, seg=13, rings=9)
    spike("chin", (0, -0.088, 0.930), (0, -0.35, -1), 0.045, 0.016, "Skin",
          jaw_w, sides=8)
    for sx in (1, -1):
        spike("fang", (sx * 0.050, -0.100, 0.945), (sx * 0.12, -0.10, 1),
              0.068, 0.011, "Teeth", jaw_w, sides=7)
        spike("lower_tooth", (sx * 0.018, -0.098, 0.945), (0, -0.1, 1),
              0.024, 0.006, "Teeth", jaw_w, sides=6)
    # Hair tuft: three swept spikes.
    for dx, tilt in ((-0.035, -0.5), (0.0, -0.15), (0.035, 0.35)):
        spike("hair", (dx, 0.010, 1.165), (tilt, 0.55, 1), 0.085, 0.016,
              "ClothDark", head_w, sides=7)
    # Neck and torso under a torn tunic.
    tube("neck", [(0, 0, 0.90), (0, -0.005, 0.985)], (0.042, 0.038),
         "Skin", W("neck"), sides=9, samples_per_span=2)
    cw = cloth_weights(spec)
    lathe("tunic", (0, 0, 0), [(0.212, 0.455), (0.196, 0.590),
                               (0.178, 0.700), (0.186, 0.810),
                               (0.176, 0.885), (0.108, 0.935)],
          "Tunic", cw, sides=20, ellipse=(1.0, 0.82), fold_amp=0.045,
          fold_count=7, torn=0.035)
    ellipsoid("belly", (0, -0.055, 0.695), (0.148, 0.112, 0.150), "Tunic",
              cw, seg=14, rings=10)
    ring_band("belt", (0, 0, 0.655), 0.198, 0.158, 0.060, "Leather",
              W("hips"), sides=20)
    rounded_box("buckle", (0, -0.166, 0.655), (0.068, 0.020, 0.050),
                "Metal", W("hips"), bevel=0.006)
    strap("chest_strap", [(-0.135, -0.125, 0.895), (-0.02, -0.168, 0.790),
                          (0.115, -0.142, 0.685)], 0.030, "Leather",
          W("chest"))
    # Pouch and a hanging charm on the belt.
    rounded_box("pouch", (0.178, -0.060, 0.580), (0.098, 0.068, 0.120),
                "Leather", W("pouch"), rot=(0.08, 0, -0.12), bevel=0.016)
    rounded_box("pouch_flap", (0.180, -0.068, 0.640), (0.104, 0.072, 0.040),
                "ClothDark", W("pouch"), rot=(0.08, 0, -0.12), bevel=0.010)
    tube("charm_cord", [(-0.120, -0.085, 0.650), (-0.135, -0.095, 0.565)],
         0.006, "ClothDark", W("hips"), sides=6, samples_per_span=2)
    ellipsoid("charm", (-0.137, -0.097, 0.545), (0.016, 0.010, 0.022),
              "Teeth", W("hips"), seg=9, rings=7)
    ring_band("scarf", (0, -0.005, 0.925), 0.098, 0.086, 0.050, "ClothDark",
              W("neck"), sides=16)
    # Arms: long and wiry, bracer on the dagger arm.
    for side, sx in (("L", 1), ("R", -1)):
        shoulder = v3(j["shoulder." + side])
        elbow = v3(j["elbow." + side])
        wrist = v3(j["wrist." + side])
        ellipsoid("shoulder." + side, shoulder + Vector((sx * 0.01, 0, 0.01)),
                  (0.072, 0.064, 0.072), "Skin", W("upper_arm." + side),
                  seg=12, rings=9)
        limb("upper_arm." + side,
             [tuple(shoulder), tuple(shoulder.lerp(elbow, 0.5) +
                                     Vector((sx * 0.012, 0.008, 0))),
              tuple(elbow)],
             0.058, 0.042, "Skin", W("upper_arm." + side), sides=9)
        limb("forearm." + side,
             [tuple(elbow), tuple(elbow.lerp(wrist, 0.5) +
                                  Vector((sx * 0.008, -0.004, 0))),
              tuple(wrist)],
             0.046, 0.032, "Skin", W("forearm." + side), sides=9)
        if side == "R":
            mid = elbow.lerp(wrist, 0.55)
            tube("bracer", [tuple(elbow.lerp(wrist, 0.25)), tuple(mid),
                            tuple(elbow.lerp(wrist, 0.85))],
                 (0.056, 0.046), "Leather", W("forearm.R"), sides=10,
                 samples_per_span=2)
        build_hand(spec, side, "Skin", size=1.18, claw_mat="Teeth",
                   grip=0.9 if side == "R" else 0.35)
    # Legs: short pants, skinny shins, big bare feet with toes.
    for side, sx in (("L", 1), ("R", -1)):
        hip = v3(j["hip." + side])
        knee = v3(j["knee." + side])
        ankle = v3(j["ankle." + side])
        limb("pants_leg." + side,
             [tuple(hip + Vector((0, 0, 0.03))),
              tuple(hip.lerp(knee, 0.55)), tuple(hip.lerp(knee, 0.92))],
             0.090, 0.068, "ClothDark", W("thigh." + side), sides=10,
             bulge=0.08)
        limb("shin." + side,
             [tuple(knee), tuple(knee.lerp(ankle, 0.45) +
                                 Vector((0, 0.014, 0))), tuple(ankle)],
             0.052, 0.034, "Skin", W("shin." + side), sides=9)
        ellipsoid("foot." + side, ankle + Vector((0, -0.050, -0.030)),
                  (0.060, 0.112, 0.044), "Skin", W("foot." + side),
                  seg=12, rings=9)
        for ti, tx in enumerate((-0.030, -0.010, 0.012, 0.032)):
            base = ankle + Vector((tx, -0.125, -0.058))
            tube("toe." + side, [tuple(base),
                                 tuple(base + Vector((tx * 0.3, -0.045,
                                                      -0.006)))],
                 (0.013, 0.010), "Skin", W("toe." + side), sides=7,
                 samples_per_span=2)
            spike("toe_claw." + side, base + Vector((tx * 0.3, -0.045, -0.006)),
                  (tx * 0.4, -1, -0.25), 0.026, 0.006, "Teeth",
                  W("toe." + side), sides=6)
    # Dagger in the right fist, blade along the hand direction.
    wrist = v3(j["wrist.R"])
    d = weapon_dir(spec)
    grip_c = wrist + d * 0.045
    tube("dagger_grip", [tuple(grip_c - d * 0.055), tuple(grip_c + d * 0.055)],
         0.016, "Leather", W("hand.R"), sides=8, samples_per_span=2)
    ellipsoid("dagger_pommel", grip_c - d * 0.065, (0.020, 0.020, 0.020),
               "Metal", W("hand.R"), seg=9, rings=7)
    guard_c = grip_c + d * 0.062
    rounded_box("dagger_guard", guard_c, (0.105, 0.020, 0.024), "Metal",
                W("hand.R"), rot=(0.5, 0, 0.15), bevel=0.006)
    blade("dagger_blade", guard_c + d * 0.012, d, 0.300, 0.052, 0.011,
          "Metal", W("hand.R"), side_hint=(1, 0.2, 0))


# ------------------------------------------------------------ skeleton enemy


def skeleton_enemy_spec():
    j = make_joints(0.96, 1.06, 1.20, 1.38, 1.47,
                    0.210, 1.360, 0.290, 1.100, 0.320, 0.860,
                    0.095, 0.93, 0.100, 0.510, 0.105, 0.095, toe_len=0.115)
    return {
        "key": "skeleton-enemy", "file": "skeleton-enemy.glb",
        "mesh_name": "SkeletonEnemyBody", "rig_name": "SkeletonEnemyRig",
        "prefix": "SkeletonEnemy", "detail": 0.50,
        "joints": j, "scale": 1.0,
        "jaw_head": (0, 0.025, 1.525), "jaw_tail": (0, -0.085, 1.445),
        "jaw_rest": 0.05, "jaw_idle": 0.04,
        "idle_lean": 0.07, "idle_crouch": 0.012, "idle_head_pitch": 0.10,
        "idle_head_yaw": 0.18, "idle_foot_yaw": 0.08,
        "stride": 0.52, "lift": 0.10, "bob": 0.018, "move_crouch": 0.035,
        "move_lean": 0.13, "move_roll": 0.16, "move_counter": 0.14,
        "arm_swing": 0.13, "attack_frames": 26,
        "idle_hand_L": (0.315, -0.090, 0.900),
        "idle_hand_R": (-0.330, -0.020, 0.900),
        "gait_hand_L": (0.315, -0.080, 0.905), "gait_swing_L": 0.35,
        "gait_hand_R": (-0.335, 0.010, 0.910), "gait_swing_R": 0.55,
        "extra_clips": ["Stagger"],
        "windup_frames": 20,
        "secondary": ("mantle", (0, 0.075, 1.390),
                      (0, 0.125, 1.160), "chest"),
        "secondary_idle_amp": 0.09, "secondary_gait_amp": 0.14,
        "windup": {
            "hips_pos": (0, 0.03, 0.905), "hips_rot": (-0.10, 0, -0.14),
            "chest_rot": (-0.06, 0, -0.30), "head_rot": (0.12, 0, 0.18),
            "hand_R": (-0.360, 0.170, 1.520),
            "hand_dir_R": (-0.10, 0.45, 0.89),
            "palm_back_R": (-0.85, 0.35, 0.1),
            "hand_L": (0.260, -0.320, 1.100),
            "hand_dir_L": (0.25, -0.55, -0.80),
            "palm_back_L": (0.85, 0.45, 0.25), "jaw": 0.42,
            "foot_L": (0.115, -0.18, 0.095), "foot_R": (-0.115, 0.17, 0.145),
            "foot_pitch_R": 0.4, "toe_bend_R": 0.7,
        },
        "attack": {
            "hips_pos": (0, -0.06, 0.925), "hips_rot": (-0.24, 0, 0.16),
            "chest_rot": (-0.18, 0, 0.34), "head_rot": (0.02, 0, -0.16),
            "hand_R": (-0.140, -0.480, 1.080),
            "hand_dir_R": (0.08, -0.85, -0.52),
            "palm_back_R": (-0.8, 0.3, 0.5),
            "hand_L": (0.270, -0.300, 1.050),
            "hand_dir_L": (0.25, -0.55, -0.80),
            "palm_back_L": (0.85, 0.45, 0.25), "jaw": 0.58,
            "foot_L": (0.120, -0.23, 0.095), "foot_R": (-0.120, 0.21, 0.150),
            "foot_pitch_R": 0.5, "toe_bend_R": 0.8,
        },
    }


def build_skeleton_enemy(spec):
    j = spec["joints"]
    make_materials([
        ("Bone", (0.66, 0.58, 0.44), 0.62, 0.0, "bone", None, 0.0),
        ("BoneDark", (0.40, 0.34, 0.24), 0.78, 0.0, "bone", None, 0.0),
        ("Teeth", (0.84, 0.78, 0.62), 0.45, 0.0, None, None, 0.0),
        ("Socket", (0.02, 0.015, 0.02), 0.95, 0.0, None, None, 0.0),
        ("EyeGlow", (0.85, 0.08, 0.03), 0.30, 0.0, None,
         (1.0, 0.06, 0.02), 3.2),
        ("Iron", (0.30, 0.29, 0.30), 0.48, 0.85, "blotch", None, 0.0),
        ("IronDark", (0.16, 0.15, 0.16), 0.58, 0.80, "blotch", None, 0.0),
        ("Blade", (0.44, 0.46, 0.48), 0.40, 0.90, None, None, 0.0),
        ("Cloth", (0.30, 0.08, 0.09), 0.94, 0.0, "cloth", None, 0.0),
        ("Leather", (0.26, 0.16, 0.09), 0.76, 0.0, "blotch", None, 0.0),
        ("Emblem", (0.55, 0.10, 0.08), 0.60, 0.30, "blotch", None, 0.0),
    ])
    head_w = W("head")

    def cranium_deform(p, d):
        t = clamp((p.z / 0.115) * 0.5 + 0.5, 0.0, 1.0)
        p.x *= lerp(0.78, 1.0, smooth(t))
        if d.y < -0.35:
            p.y *= lerp(0.70, 0.94, smooth(t))
        if d.y > 0.55 and t < 0.45:
            p.y *= 0.88
        if t < 0.22:
            p.x *= 0.86
            p.y *= 0.90
        return p

    ellipsoid("cranium", (0, 0.012, 1.598), (0.082, 0.104, 0.115), "Bone",
              head_w, seg=22, rings=16, deform=cranium_deform)
    brow = []
    for i in range(9):
        a = lerp(-1.15, 1.15, i / 8)
        brow.append((math.sin(a) * 0.072, -0.088 - math.cos(a) * 0.012,
                     1.615 + math.cos(a * 1.6) * 0.006))
    tube("brow", brow, 0.0145, "Bone", head_w, sides=8, samples_per_span=2)
    for sx in (1, -1):
        c = (sx * 0.034, -0.082, 1.585)
        ellipsoid("socket_dark", (sx * 0.034, -0.068, 1.585),
                  (0.027, 0.020, 0.029), "Socket", head_w, seg=12, rings=9)
        ellipsoid("eye_glow", (sx * 0.034, -0.086, 1.585),
                  (0.010, 0.007, 0.010), "EyeGlow", head_w, seg=9, rings=7)
        rim = []
        for i in range(13):
            a = 2 * math.pi * i / 12
            rim.append((c[0] + math.cos(a) * 0.0295,
                        c[1] - 0.004 - abs(math.sin(a)) * 0.002,
                        c[2] + math.sin(a) * 0.032))
        tube("socket_rim", rim, 0.007, "Bone", head_w, sides=6,
             samples_per_span=2)
        ellipsoid("cheek", (sx * 0.058, -0.068, 1.545),
                  (0.026, 0.020, 0.024), "Bone", head_w, seg=11, rings=8,
                  rot=(0.2, sx * -0.35, sx * 0.3))
        tube("zygomatic",
             [(sx * 0.066, -0.062, 1.552), (sx * 0.082, -0.020, 1.562),
              (sx * 0.078, 0.030, 1.570)],
             0.0075, "Bone", head_w, sides=7, samples_per_span=3)
    ellipsoid("nose_dark", (0, -0.078, 1.548), (0.013, 0.016, 0.024),
              "Socket", head_w, seg=10, rings=8)
    # Crack across the crown.
    tube("skull_crack", [(-0.045, -0.055, 1.665), (-0.010, -0.075, 1.640),
                         (0.028, -0.060, 1.655), (0.052, -0.030, 1.630)],
         0.0035, "BoneDark", head_w, sides=5, samples_per_span=2)
    # Rusted broken crown: band plus uneven spikes, one bent sideways.
    ring_band("crown_band", (0, 0.008, 1.672), 0.084, 0.096, 0.038,
              "IronDark", head_w, sides=18, tilt=0.06)
    for i in range(7):
        a = lerp(-2.6, 2.6, i / 6)
        bx = math.sin(a) * 0.082
        by = 0.008 - math.cos(a) * 0.094
        h = 0.075 if i % 2 == 0 else 0.048
        if i == 5:
            spike("crown_spike", (bx, by, 1.688), (0.85, -0.2, 0.55), h,
                  0.013, "Iron", head_w, sides=6)
        else:
            spike("crown_spike", (bx, by, 1.688),
                  (math.sin(a) * 0.25, -math.cos(a) * 0.25, 1), h,
                  0.013, "Iron", head_w, sides=6)

    def maxilla_deform(p, d):
        t = clamp((p.z / 0.038) * 0.5 + 0.5, 0.0, 1.0)
        p.x *= lerp(0.82, 1.05, t)
        if d.y < 0:
            p.y *= 0.9
        return p

    ellipsoid("maxilla", (0, -0.058, 1.515), (0.046, 0.038, 0.038), "Bone",
              head_w, seg=14, rings=10, deform=maxilla_deform)
    for i in range(9):
        a = lerp(-1.05, 1.05, i / 8)
        spike("upper_tooth",
              (math.sin(a) * 0.040, -0.058 - math.cos(a) * 0.034, 1.488),
              (0, -0.08, -1), 0.022 - abs(a) * 0.005, 0.0055, "Teeth",
              head_w, sides=6)
    jaw_w = W("jaw")
    tube("mandible",
         [(-0.062, 0.028, 1.532), (-0.066, -0.010, 1.492),
          (-0.052, -0.062, 1.464), (0.0, -0.082, 1.457),
          (0.052, -0.062, 1.464), (0.066, -0.010, 1.492),
          (0.062, 0.028, 1.532)],
         0.013, "Bone", jaw_w, sides=8, samples_per_span=3)
    ellipsoid("chin", (0, -0.084, 1.456), (0.024, 0.014, 0.016), "Bone",
              jaw_w, seg=11, rings=8)
    for i in range(8):
        a = lerp(-1.0, 1.0, i / 7)
        spike("lower_tooth",
              (math.sin(a) * 0.036, -0.056 - math.cos(a) * 0.030, 1.462),
              (0, -0.05, 1), 0.018, 0.005, "Teeth", jaw_w, sides=6)
    # Spine, ribcage, pelvis.
    spine_pts = [(0, 0.018, 0.98), (0, 0.026, 1.10), (0, 0.024, 1.22),
                 (0, 0.016, 1.34), (0, 0.008, 1.44)]
    path = catmull(spine_pts, 4)
    for i in range(9):
        t = i / 8
        p = path[i * 2]
        w = torso_weights(spec, p.z)
        r = lerp(0.034, 0.024, t)
        tube("vertebra", [(p.x, p.y, p.z - 0.016), (p.x, p.y, p.z + 0.016)],
             r, "Bone", w, sides=9, samples_per_span=2,
             radius_fn=lambda tt: 0.92 + 0.16 * abs(tt - 0.5) * 2)
        tube("spinous", [(p.x, p.y + r * 0.7, p.z),
                         (p.x, p.y + r + 0.032, p.z - 0.016)],
             0.007, "Bone", w, sides=6, samples_per_span=2)
    rib_specs = [
        (1.375, 0.122, 0.090, 0.030, 0.0095),
        (1.335, 0.148, 0.106, 0.045, 0.0105),
        (1.290, 0.165, 0.116, 0.062, 0.0110),
        (1.242, 0.173, 0.120, 0.080, 0.0110),
        (1.192, 0.170, 0.116, 0.098, 0.0105),
        (1.142, 0.156, 0.104, 0.112, 0.0098),
    ]
    for idx, (z, hw, depth, drop, r) in enumerate(rib_specs):
        w = blend_w([("chest", clamp(1.15 - idx * 0.16, 0.25, 1.0)),
                     ("spine", 1 - clamp(1.15 - idx * 0.16, 0.25, 1.0))])
        for sx in (1, -1):
            pts = [(sx * 0.030, 0.034, z),
                   (sx * hw * 0.78, 0.048, z - drop * 0.18),
                   (sx * hw, 0.006, z - drop * 0.48),
                   (sx * hw * 0.86, -depth * 0.72, z - drop * 0.82),
                   (sx * 0.038, -depth, z - drop)]
            tube("rib", pts, r, "Bone", w, sides=6, samples_per_span=2,
                 flat=0.72)
    ellipsoid("sternum", (0, -0.108, 1.285), (0.020, 0.012, 0.080), "Bone",
              W("chest"), seg=11, rings=9, rot=(0.16, 0, 0))
    for side, sx in (("L", 1), ("R", -1)):
        tube("clavicle." + side,
             [(sx * 0.030, -0.082, 1.390), (sx * 0.100, -0.068, 1.402),
              (sx * 0.160, -0.038, 1.396), (sx * 0.205, -0.004, 1.378)],
             0.0095, "Bone", W("clavicle." + side), sides=7,
             samples_per_span=3)
    hips_w = W("hips")
    for sx in (1, -1):
        def ilium_deform(p, d):
            p.x *= 0.42
            if p.z > 0:
                p.y *= lerp(1.0, 0.72, clamp(p.z / 0.075, 0, 1))
            return p

        ellipsoid("ilium", (sx * 0.105, 0.004, 0.975),
                  (0.052, 0.088, 0.078), "Bone", hips_w, seg=14, rings=10,
                  deform=ilium_deform, rot=(0.06, sx * -0.30, sx * 0.16))
        tube("iliac_crest",
             [(sx * 0.045, -0.070, 1.015), (sx * 0.120, -0.058, 1.048),
              (sx * 0.142, 0.010, 1.042), (sx * 0.095, 0.072, 1.015)],
             0.0105, "Bone", hips_w, sides=7, samples_per_span=3)
        ellipsoid("hip_socket", (sx * 0.098, 0.0, 0.915),
                  (0.034, 0.034, 0.036), "Bone", hips_w, seg=11, rings=8)
        tube("pubic_ramus",
             [(sx * 0.088, -0.018, 0.898), (sx * 0.058, -0.068, 0.862),
              (sx * 0.012, -0.078, 0.850)],
             0.0105, "Bone", hips_w, sides=7, samples_per_span=3)
    ellipsoid("sacrum", (0, 0.052, 0.955), (0.052, 0.030, 0.062), "Bone",
              hips_w, seg=13, rings=9, rot=(0.28, 0, 0))
    # Tattered cloth: shoulder mantle strips and a torn hip wrap.
    for i, dx in enumerate((-0.16, -0.08, 0.0, 0.09, 0.17)):
        length = 0.20 + 0.05 * math.sin(i * 2.1)
        tube("mantle_strip",
             [(dx, 0.075, 1.385), (dx * 1.12, 0.115, 1.385 - length * 0.55),
              (dx * 1.18, 0.125, 1.385 - length)],
             (0.034, 0.020), "Cloth", W("mantle"), sides=7,
             samples_per_span=2, flat=0.30)
    lathe("hip_wrap", (0, 0, 0), [(0.155, 0.800), (0.150, 0.890),
                                  (0.138, 0.960)],
          "Cloth", hips_w, sides=18, ellipse=(1.0, 0.76), fold_amp=0.05,
          fold_count=8, torn=0.045)
    ring_band("belt", (0, 0, 0.955), 0.150, 0.115, 0.045, "Leather",
              hips_w, sides=18)
    # Pauldron on the sword shoulder, layered iron shells.
    for i, (dz, r) in enumerate(((0.055, 0.105), (0.005, 0.115),
                                 (-0.045, 0.108))):
        def shell_deform(p, d):
            if p.z < 0:
                p.z *= 0.35
            return p

        ellipsoid("pauldron", (-0.225, 0.0, 1.375 + dz), (r, r * 0.92, 0.055),
                  "Iron" if i == 0 else "IronDark", W("upper_arm.R"),
                  seg=14, rings=9, deform=shell_deform)
    spike("pauldron_spike", (-0.285, 0.02, 1.430), (-0.45, 0.1, 1), 0.085,
          0.016, "Iron", W("upper_arm.R"), sides=7)
    # Arms and legs as long bones, finger and toe bones as slim tubes.
    for side, sx in (("L", 1), ("R", -1)):
        shoulder = j["shoulder." + side]
        elbow = j["elbow." + side]
        wrist = j["wrist." + side]
        ellipsoid("humeral_head." + side, shoulder, (0.031, 0.031, 0.033),
                  "Bone", W("upper_arm." + side), seg=11, rings=8)
        bone_between("humerus." + side, shoulder, elbow, 0.0165, "Bone",
                     W("upper_arm." + side))
        e, wpt = v3(elbow), v3(wrist)
        side_dir = Vector((sx * 0.016, 0.004, 0))
        bone_between("ulna." + side, tuple(e - side_dir * 0.7),
                     tuple(wpt - side_dir), 0.0105, "Bone",
                     W("forearm." + side), knobs=False)
        bone_between("radius." + side, tuple(e + side_dir * 0.7),
                     tuple(wpt + side_dir), 0.0095, "Bone",
                     W("forearm." + side), knobs=False)
        basis = hand_basis(spec, side)
        ellipsoid("carpus." + side, basis @ Vector((0, 0.030, 0)),
                  (0.034, 0.024, 0.038), "Bone", W("hand." + side),
                  seg=10, rings=8)
        for name, bx, by, segs in (("index", 0.028, 0.075, (0.036, 0.026)),
                                   ("middle", 0.009, 0.082, (0.040, 0.028)),
                                   ("ring", -0.009, 0.078, (0.037, 0.026)),
                                   ("pinky", -0.026, 0.066, (0.028, 0.020))):
            grip = 0.95 if side == "R" else 0.45
            pos = Vector((sx * bx, by, 0.002))
            direction = Vector((sx * bx * 0.5, 1.0, 0.02)).normalized()
            pts = [basis @ pos]
            ang = 0.25 + grip * 0.9
            for seg_len in segs:
                rot = Matrix.Rotation(ang, 3, Vector((sx * 1.0, 0, 0)))
                pos = pos + (rot @ direction) * seg_len
                pts.append(basis @ pos)
                ang += 0.4 + grip * 0.8
            tube("finger_" + name + "." + side, pts, (0.0075, 0.0055),
                 "Bone", W("hand." + side), sides=6, samples_per_span=2)
        hip = j["hip." + side]
        knee = j["knee." + side]
        ankle = j["ankle." + side]
        bone_between("femur." + side, hip, knee, 0.019, "Bone",
                     W("thigh." + side))
        ellipsoid("patella." + side, (knee[0], knee[1] - 0.028, knee[2]),
                  (0.024, 0.014, 0.028), "Bone", W("shin." + side),
                  seg=10, rings=8)
        bone_between("tibia." + side, knee, ankle, 0.015, "Bone",
                     W("shin." + side))
        bone_between("fibula." + side,
                     (knee[0] + sx * 0.026, knee[1] + 0.010, knee[2] - 0.03),
                     (ankle[0] + sx * 0.024, ankle[1] + 0.008, ankle[2] + 0.02),
                     0.0075, "Bone", W("shin." + side), knobs=False)
        # Foot bones: heel, arch and three toe rows.
        a = v3(ankle)
        ellipsoid("heel." + side, a + Vector((0, 0.030, -0.052)),
                  (0.026, 0.034, 0.028), "Bone", W("foot." + side),
                  seg=10, rings=8)
        tube("arch." + side, [tuple(a + Vector((0, 0.015, -0.045))),
                              tuple(a + Vector((0, -0.075, -0.062))),
                              tuple(a + Vector((0, -0.120, -0.058)))],
             (0.020, 0.015), "Bone", W("foot." + side), sides=7,
             samples_per_span=2, flat=0.65)
        for tx in (-0.032, 0.0, 0.032):
            base = a + Vector((tx, -0.115, -0.060))
            tube("toe_bone." + side,
                 [tuple(base), tuple(base + Vector((tx * 0.25, -0.055,
                                                     -0.004)))],
                 (0.010, 0.007), "Bone", W("toe." + side), sides=6,
                 samples_per_span=2)
    # Round shield on the left forearm, resting at the side in idle and
    # raised across the body in the windup and attack guard.
    shield_w = W("forearm.L")
    center = Vector((0.335, -0.115, 0.985))
    ellipsoid("shield", center, (0.200, 0.045, 0.240), "Iron", shield_w,
              seg=24, rings=16)
    rim = []
    for i in range(25):
        a = 2 * math.pi * i / 24
        rim.append(tuple(center + Vector((math.cos(a) * 0.197, -0.018,
                                          math.sin(a) * 0.237))))
    tube("shield_rim", rim, 0.016, "IronDark", shield_w, sides=7,
         samples_per_span=1)
    ellipsoid("shield_boss", center + Vector((0, -0.052, 0)),
              (0.055, 0.035, 0.055), "IronDark", shield_w, seg=12, rings=9)
    spike("shield_spike", center + Vector((0, -0.075, 0)), (0, -1, 0),
          0.075, 0.018, "Blade", shield_w, sides=8)
    rounded_box("shield_emblem_v", center + Vector((0, -0.046, 0.105)),
                (0.045, 0.014, 0.150), "Emblem", shield_w, bevel=0.005)
    rounded_box("shield_emblem_v2", center + Vector((0, -0.046, -0.105)),
                (0.045, 0.014, 0.150), "Emblem", shield_w, bevel=0.005)
    rounded_box("shield_emblem_h", center + Vector((0, -0.046, 0)),
                (0.240, 0.014, 0.045), "Emblem", shield_w, bevel=0.005)
    for i in range(8):
        a = 2 * math.pi * i / 8 + 0.39
        ellipsoid("shield_rivet",
                  center + Vector((math.cos(a) * 0.162, -0.040,
                                   math.sin(a) * 0.198)),
                  (0.013, 0.010, 0.013), "IronDark", shield_w, seg=8,
                  rings=6)
    # Broad sword in the right fist.
    wrist = v3(j["wrist.R"])
    d = weapon_dir(spec)
    grip_c = wrist + d * 0.045
    tube("sword_grip", [tuple(grip_c - d * 0.070), tuple(grip_c + d * 0.070)],
         0.017, "Leather", W("hand.R"), sides=8, samples_per_span=2)
    ellipsoid("sword_pommel", grip_c - d * 0.085, (0.026, 0.026, 0.026),
               "IronDark", W("hand.R"), seg=10, rings=8)
    guard_c = grip_c + d * 0.080
    rounded_box("sword_guard", guard_c, (0.190, 0.026, 0.032), "Iron",
                W("hand.R"), rot=(0.5, 0, 0.12), bevel=0.007)
    blade("sword_blade", guard_c + d * 0.014, d, 0.640, 0.082, 0.016,
          "Blade", W("hand.R"), side_hint=(1, 0.15, 0))
    tube("sword_fuller", [tuple(guard_c + d * 0.05 + Vector((0, -0.010, 0))),
                          tuple(guard_c + d * 0.62 + Vector((0, -0.010, 0)))],
         0.006, "IronDark", W("hand.R"), sides=6, samples_per_span=2,
         flat=0.4)


# ---------------------------------------------------------------- dark mage


def dark_mage_spec():
    j = make_joints(1.00, 1.12, 1.28, 1.48, 1.56,
                    0.200, 1.440, 0.280, 1.160, 0.310, 0.900,
                    0.100, 0.97, 0.105, 0.540, 0.110, 0.095, toe_len=0.115)
    return {
        "key": "dark-mage", "file": "dark-mage.glb",
        "mesh_name": "DarkMageBody", "rig_name": "DarkMageRig",
        "prefix": "DarkMage", "detail": 0.82,
        "joints": j, "scale": 1.08,
        "jaw_head": (0, 0.020, 1.600), "jaw_tail": (0, -0.075, 1.525),
        "jaw_rest": 0.03, "jaw_idle": 0.02,
        "idle_lean": 0.04, "idle_crouch": 0.008, "idle_head_pitch": 0.14,
        "idle_head_yaw": 0.10, "idle_foot_yaw": 0.07,
        "stride": 0.48, "lift": 0.085, "bob": 0.014, "move_crouch": 0.028,
        "move_lean": 0.08, "move_roll": 0.10, "move_counter": 0.10,
        "arm_swing": 0.10, "attack_frames": 30,
        "idle_hand_L": (0.300, -0.120, 0.980),
        "idle_hand_dir_L": (0.15, -0.45, -0.88),
        "idle_hand_R": (-0.320, -0.045, 0.970),
        "idle_hand_dir_R": (0.02, -0.06, -0.998),
        "gait_hand_L": (0.300, -0.100, 0.970), "gait_swing_L": 0.8,
        "gait_hand_R": (-0.325, -0.035, 0.965), "gait_swing_R": 0.18,
        "death_hand_dir_z": 0.20, "death_hips_bonus": 0.06,
        "extra_clips": ["Stagger"],
        "windup_frames": 23,
        "secondary": ("robe_hem", (0, 0.010, 1.000),
                      (0, 0.010, 0.320), "hips"),
        "secondary_idle_amp": 0.07, "secondary_gait_amp": 0.11,
        "windup": {
            "hips_pos": (0, 0.04, 0.945), "hips_rot": (-0.08, 0, -0.10),
            "chest_rot": (-0.05, 0, -0.24), "head_rot": (0.20, 0, 0.14),
            "hand_R": (-0.370, 0.150, 1.300),
            "hand_dir_R": (0.05, -0.35, -0.94),
            "hand_L": (0.240, -0.340, 1.180),
            "hand_dir_L": (0.10, -0.85, -0.35),
            "palm_back_L": (0.2, 0.3, 0.93), "jaw": 0.22,
            "foot_L": (0.120, -0.16, 0.095), "foot_R": (-0.120, 0.16, 0.145),
            "foot_pitch_R": 0.35, "toe_bend_R": 0.6,
        },
        "attack": {
            "hips_pos": (0, -0.05, 0.965), "hips_rot": (-0.14, 0, 0.12),
            "chest_rot": (-0.10, 0, 0.28), "head_rot": (-0.02, 0, -0.12),
            "hand_R": (-0.180, -0.430, 1.380),
            "hand_dir_R": (0.0, 0.80, 0.55),
            "palm_back_R": (-0.85, 0.15, 0.5),
            "hand_L": (0.340, 0.230, 0.980),
            "hand_dir_L": (0.15, 0.7, -0.65), "jaw": 0.40,
            "foot_L": (0.125, -0.21, 0.095), "foot_R": (-0.125, 0.20, 0.150),
            "foot_pitch_R": 0.5, "toe_bend_R": 0.8,
        },
    }


def build_dark_mage(spec):
    j = spec["joints"]
    make_materials([
        ("Robe", (0.13, 0.10, 0.24), 0.92, 0.0, "cloth", None, 0.0),
        ("RobeDark", (0.07, 0.05, 0.13), 0.95, 0.0, "cloth", None, 0.0),
        ("Trim", (0.48, 0.32, 0.62), 0.55, 0.25, "cloth", None, 0.0),
        ("Skin", (0.72, 0.66, 0.60), 0.58, 0.0, "skin", None, 0.0),
        ("Mask", (0.78, 0.74, 0.68), 0.38, 0.10, "bone", None, 0.0),
        ("Shadow", (0.015, 0.012, 0.03), 0.96, 0.0, None, None, 0.0),
        ("EyeGlow", (0.50, 0.18, 0.95), 0.25, 0.0, None,
         (0.55, 0.20, 1.0), 2.0),
        ("Leather", (0.20, 0.12, 0.08), 0.74, 0.0, "blotch", None, 0.0),
        ("Wood", (0.24, 0.15, 0.10), 0.80, 0.0, "wood", None, 0.0),
        ("Metal", (0.45, 0.40, 0.52), 0.34, 0.88, None, None, 0.0),
        ("Orb", (0.22, 0.05, 0.48), 0.18, 0.0, None,
         (0.42, 0.08, 1.0), 1.4),
    ])
    head_w = W("head")
    cw = cloth_weights(spec)
    # Layered robe: outer skirt with a raised front hem so boots show in
    # motion, an inner layer, then the chest and mantle.
    hem_w = robe_hem_weights(spec)
    lathe("robe_skirt", (0, 0.010, 0),
          [(0.300, 0.300), (0.285, 0.480), (0.245, 0.700),
           (0.205, 0.900), (0.185, 1.050)],
          "Robe", hem_w, sides=24, ellipse=(1.0, 0.82), fold_amp=0.055,
          fold_count=9, torn=0.030, front_lift=0.30)
    lathe("robe_inner", (0, 0.005, 0),
          [(0.245, 0.420), (0.225, 0.620), (0.195, 0.840),
           (0.175, 1.020)],
          "RobeDark", hem_w, sides=22, ellipse=(1.0, 0.80), fold_amp=0.04,
          fold_count=8, torn=0.025, front_lift=0.34)
    lathe("robe_chest", (0, 0, 0),
          [(0.190, 1.000), (0.200, 1.160), (0.215, 1.320),
           (0.205, 1.440), (0.120, 1.520)],
          "Robe", cw, sides=24, ellipse=(1.0, 0.76), fold_amp=0.03,
          fold_count=9)
    lathe("mantle", (0, 0.005, 0),
          [(0.300, 1.300), (0.285, 1.400), (0.230, 1.500),
           (0.130, 1.560)],
          "RobeDark", W("chest"), sides=24, ellipse=(1.05, 0.82),
          fold_amp=0.05, fold_count=9, torn=0.035)
    ring_band("mantle_trim", (0, 0.005, 1.315), 0.302, 0.248, 0.030,
              "Trim", W("chest"), sides=24)
    # Chest panel, amulet and belt with hanging cords.
    ellipsoid("chest_panel", (0, -0.128, 1.300), (0.105, 0.045, 0.165),
              "RobeDark", W("chest"), seg=14, rings=10)
    strap("amulet_chain", [(-0.075, -0.150, 1.470), (0, -0.185, 1.360),
                           (0.075, -0.150, 1.470)], 0.009, "Metal",
          W("chest"))
    ellipsoid("amulet", (0, -0.188, 1.330), (0.030, 0.016, 0.042), "Orb",
              W("chest"), seg=12, rings=9)
    ring_band("belt", (0, 0, 1.060), 0.198, 0.158, 0.060, "Leather",
              W("hips"), sides=22)
    rounded_box("buckle", (0, -0.165, 1.060), (0.070, 0.020, 0.052),
                "Metal", W("hips"), bevel=0.007)
    for dx in (-0.09, 0.10):
        tube("belt_cord", [(dx, -0.145, 1.040), (dx * 1.1, -0.165, 0.900)],
             0.008, "Trim", W("hips"), sides=6, samples_per_span=2)
        ellipsoid("cord_bead", (dx * 1.1, -0.167, 0.885),
                  (0.016, 0.013, 0.020), "Orb", W("hips"), seg=9, rings=7)
    rounded_box("pouch", (0.185, -0.040, 0.985), (0.090, 0.060, 0.115),
                "Leather", W("hips"), rot=(0.05, 0, -0.10), bevel=0.016)
    # Head: shadowed face, pale mask, glowing eyes, deep hood with a peak.
    ellipsoid("face_shadow", (0, -0.030, 1.640), (0.082, 0.078, 0.108),
              "Shadow", head_w, seg=16, rings=12)
    ellipsoid("mask", (0, -0.078, 1.655), (0.066, 0.045, 0.088), "Mask",
              head_w, seg=16, rings=12)
    ellipsoid("mask_chin", (0, -0.070, 1.545), (0.042, 0.036, 0.040),
              "Mask", W("jaw"), seg=12, rings=9)
    for sx in (1, -1):
        ellipsoid("eye_slit", (sx * 0.032, -0.116, 1.682),
                  (0.020, 0.010, 0.009), "Shadow", head_w, seg=10, rings=7)
        ellipsoid("eye_glow", (sx * 0.032, -0.122, 1.682),
                  (0.009, 0.006, 0.006), "EyeGlow", head_w, seg=9, rings=7)
        tube("mask_groove",
             [(sx * 0.048, -0.112, 1.640), (sx * 0.040, -0.118, 1.585)],
             0.004, "Shadow", head_w, sides=5, samples_per_span=2)
    spike("mask_nose", (0, -0.118, 1.655), (0, -0.55, -0.85), 0.055, 0.011,
          "Mask", head_w, sides=7)
    # Hood shell sits back and up so the mask reads inside the opening.
    def hood_deform(p, d):
        if d.y < -0.25 and p.z < 0.02:
            p.y *= 0.72
        if p.z > 0.10:
            p.y += (p.z - 0.10) * 0.55
        return p

    ellipsoid("hood", (0, 0.045, 1.690), (0.148, 0.150, 0.195), "RobeDark",
              head_w, seg=18, rings=13, deform=hood_deform)
    tube("hood_peak", [(0, 0.075, 1.855), (0, 0.150, 1.825),
                       (0, 0.205, 1.720)],
         (0.055, 0.012), "RobeDark", head_w, sides=9, samples_per_span=3)
    rim = []
    for i in range(17):
        a = lerp(-2.45, 2.45, i / 16)
        rim.append((math.sin(a) * 0.118, -0.085 - math.cos(a) * 0.028,
                    1.660 + math.cos(a) * 0.135))
    tube("hood_rim", rim, 0.020, "Robe", head_w, sides=8,
         samples_per_span=2)
    ring_band("circlet", (0, -0.010, 1.760), 0.105, 0.105, 0.028, "Metal",
              head_w, sides=18, tilt=0.10)
    ellipsoid("circlet_gem", (0, -0.118, 1.745), (0.018, 0.012, 0.024),
              "Orb", head_w, seg=10, rings=8)
    for sx in (1, -1):
        spike("circlet_spike", (sx * 0.095, -0.010, 1.765),
              (sx * 0.35, 0, 1), 0.075, 0.010, "Metal", head_w, sides=6)
        # Hood side drapes down to the mantle.
        tube("hood_drape",
             [(sx * 0.125, -0.020, 1.640), (sx * 0.160, -0.010, 1.500),
              (sx * 0.185, 0.010, 1.380)],
             (0.042, 0.030), "RobeDark", blend_w([("head", 0.5),
                                                  ("chest", 0.5)]),
             sides=8, samples_per_span=3, flat=0.55)
    # Arms inside wide flared sleeves, pale hands with long fingers.
    for side, sx in (("L", 1), ("R", -1)):
        shoulder = v3(j["shoulder." + side])
        elbow = v3(j["elbow." + side])
        wrist = v3(j["wrist." + side])
        ellipsoid("shoulder." + side, shoulder + Vector((sx * 0.015, 0, 0.02)),
                  (0.085, 0.075, 0.085), "Robe", W("upper_arm." + side),
                  seg=13, rings=10)
        tube("sleeve_upper." + side,
             [tuple(shoulder), tuple(shoulder.lerp(elbow, 0.55) +
                                     Vector((sx * 0.015, 0.010, 0))),
              tuple(elbow)],
             (0.082, 0.068), "Robe", W("upper_arm." + side), sides=11,
             samples_per_span=3)
        tube("sleeve_fore." + side,
             [tuple(elbow), tuple(elbow.lerp(wrist, 0.5) +
                                  Vector((sx * 0.010, -0.005, 0))),
              tuple(wrist + Vector((sx * 0.010, -0.010, -0.030)))],
             (0.066, 0.098), "RobeDark", W("forearm." + side), sides=11,
             samples_per_span=3,
             radius_fn=lambda t: 1.0 + 0.35 * smooth(clamp((t - 0.65) / 0.35,
                                                           0, 1)))
        ring_band("sleeve_trim." + side, wrist + Vector((sx * 0.008, -0.008,
                                                         -0.045)),
                  0.105, 0.105, 0.026, "Trim", W("forearm." + side),
                  sides=14)
        build_hand(spec, side, "Skin", size=1.02, claw_mat="Shadow",
                   grip=0.92 if side == "R" else 0.30)
    # Legs and boots under the raised front hem.
    for side, sx in (("L", 1), ("R", -1)):
        hip = v3(j["hip." + side])
        knee = v3(j["knee." + side])
        ankle = v3(j["ankle." + side])
        limb("thigh." + side, [tuple(hip), tuple(hip.lerp(knee, 0.55)),
                               tuple(knee)],
             0.082, 0.062, "RobeDark", W("thigh." + side), sides=10,
             bulge=0.10)
        limb("shin." + side, [tuple(knee),
                              tuple(knee.lerp(ankle, 0.5) +
                                    Vector((0, 0.016, 0))), tuple(ankle)],
             0.058, 0.042, "Leather", W("shin." + side), sides=10)
        build_boot(spec, side, "Leather", sole_mat="RobeDark", size=0.98)
        spike("boot_spike." + side, ankle + Vector((0, -0.165, -0.055)),
              (0, -1, 0.15), 0.055, 0.012, "Metal", W("foot." + side),
              sides=7)
    # Staff built along the hand bone axis: butt past the fingers, orb
    # opposite the fingers. Idle hand direction points down, so the staff
    # stands vertical in game; the cast thrust flips it forward.
    staff_w = W("hand.R")
    d = weapon_dir(spec)
    grip = v3(j["wrist.R"]) + d * 0.040
    up = -d
    side_a = d.cross(Vector((1, 0, 0))).normalized()
    side_b = d.cross(side_a).normalized()
    tube("staff_shaft",
         [tuple(grip + d * 0.840), tuple(grip + d * 0.350 + side_a * 0.012),
          tuple(grip + up * 0.300 - side_a * 0.010),
          tuple(grip + up * 0.800)],
         (0.021, 0.026), "Wood", staff_w, sides=9, samples_per_span=3,
         radius_fn=lambda t: 1.0 + 0.16 * math.sin(t * 22.0))
    spike("staff_foot", grip + d * 0.840, d, 0.070, 0.016, "Metal",
          staff_w, sides=8)
    for t in (-0.550, 0.350, 0.680):
        c = grip + up * t
        tube("staff_ring", [tuple(c - d * 0.020), tuple(c + d * 0.020)],
             0.034, "Metal", staff_w, sides=10, samples_per_span=2)
    orb_c = grip + up * 0.920
    ellipsoid("staff_orb", orb_c, (0.072, 0.072, 0.078), "Orb", staff_w,
              seg=16, rings=12)
    ellipsoid("staff_orb_core", orb_c + Vector((0, -0.045, 0.010)),
              (0.034, 0.030, 0.038), "Orb", staff_w, seg=12, rings=9)
    for i in range(4):
        a = math.pi / 4 + i * math.pi / 2
        radial = side_a * math.cos(a) + side_b * math.sin(a)
        tube("staff_claw",
             [tuple(grip + up * 0.760 + radial * 0.045),
              tuple(orb_c + radial * 0.090),
              tuple(grip + up * 1.040 + radial * 0.045)],
             (0.016, 0.005), "Metal", staff_w, sides=7, samples_per_span=2)
    spike("staff_crown", orb_c + up * 0.050 + side_b * 0.030, up, 0.085,
          0.013, "Metal", staff_w, sides=7)


# ---------------------------------------------------------------------- orc


def orc_spec():
    j = make_joints(1.02, 1.14, 1.32, 1.52, 1.58,
                    0.300, 1.470, 0.420, 1.160, 0.460, 0.880,
                    0.140, 0.98, 0.155, 0.550, 0.160, 0.100, toe_len=0.130)
    return {
        "key": "orc", "file": "orc.glb", "mesh_name": "OrcBody",
        "rig_name": "OrcRig", "prefix": "Orc", "detail": 0.70,
        "joints": j, "scale": 1.14,
        "jaw_head": (0, 0.030, 1.630), "jaw_tail": (0, -0.110, 1.535),
        "jaw_rest": 0.05, "jaw_idle": 0.03,
        "idle_lean": 0.09, "idle_crouch": 0.014, "idle_head_pitch": 0.06,
        "idle_head_yaw": 0.12, "idle_foot_yaw": 0.14,
        "stride": 0.56, "lift": 0.09, "bob": 0.024, "move_crouch": 0.040,
        "move_lean": 0.16, "move_roll": 0.22, "move_counter": 0.18,
        "arm_swing": 0.15, "move_frames": 28, "attack_frames": 30,
        "idle_hand_L": (0.470, -0.040, 0.900),
        "idle_hand_R": (-0.475, -0.010, 0.920),
        "gait_hand_R": (-0.480, 0.020, 0.935), "gait_swing_R": 0.40,
        "death_hand_dir_z": 0.48,
        "extra_clips": ["Stagger"],
        "windup_frames": 25,
        "secondary": ("loin", (0, -0.185, 1.010),
                      (0, -0.200, 0.760), "hips"),
        "secondary_idle_amp": 0.10, "secondary_gait_amp": 0.16,
        "windup": {
            "hips_pos": (0, 0.05, 0.940), "hips_rot": (-0.12, 0, -0.18),
            "chest_rot": (-0.08, 0, -0.36), "head_rot": (0.14, 0, 0.22),
            "hand_R": (-0.470, 0.230, 1.660),
            "hand_dir_R": (-0.08, 0.50, 0.86),
            "palm_back_R": (-0.88, 0.30, 0.1),
            "hand_L": (0.420, -0.340, 1.100),
            "hand_dir_L": (0.2, -0.75, -0.55), "jaw": 0.48,
            "foot_L": (0.175, -0.20, 0.100), "foot_R": (-0.175, 0.19, 0.150),
            "foot_pitch_R": 0.4, "toe_bend_R": 0.7,
        },
        "attack": {
            "hips_pos": (0, -0.08, 0.945), "hips_rot": (-0.30, 0, 0.20),
            "chest_rot": (-0.24, 0, 0.40), "head_rot": (0.04, 0, -0.18),
            "hand_R": (-0.160, -0.560, 1.020),
            "hand_dir_R": (0.06, -0.80, -0.60),
            "palm_back_R": (-0.82, 0.28, 0.45),
            "hand_L": (0.520, 0.260, 0.950),
            "hand_dir_L": (0.25, 0.7, -0.65), "jaw": 0.66,
            "foot_L": (0.180, -0.26, 0.100), "foot_R": (-0.180, 0.24, 0.155),
            "foot_pitch_R": 0.55, "toe_bend_R": 0.85,
        },
    }


def build_orc(spec):
    j = spec["joints"]
    make_materials([
        ("Skin", (0.31, 0.40, 0.22), 0.60, 0.0, "skin", None, 0.0),
        ("SkinDark", (0.25, 0.32, 0.18), 0.66, 0.0, "skin", None, 0.0),
        ("Teeth", (0.86, 0.80, 0.62), 0.40, 0.0, None, None, 0.0),
        ("Eye", (0.80, 0.16, 0.05), 0.25, 0.0, None, (0.9, 0.12, 0.03), 1.8),
        ("Dark", (0.04, 0.035, 0.03), 0.95, 0.0, None, None, 0.0),
        ("Leather", (0.32, 0.19, 0.10), 0.74, 0.0, "blotch", None, 0.0),
        ("Cloth", (0.38, 0.16, 0.10), 0.93, 0.0, "cloth", None, 0.0),
        ("Iron", (0.34, 0.33, 0.34), 0.46, 0.86, "blotch", None, 0.0),
        ("IronDark", (0.18, 0.17, 0.18), 0.56, 0.82, "blotch", None, 0.0),
        ("Blade", (0.42, 0.43, 0.45), 0.42, 0.90, None, None, 0.0),
        ("Wood", (0.34, 0.21, 0.11), 0.80, 0.0, "wood", None, 0.0),
    ])
    head_w = W("head")
    cw = cloth_weights(spec)
    # Massive torso: barrel chest, pecs, belly, trapezius shelf.
    ellipsoid("chest", (0, 0.010, 1.330), (0.285, 0.190, 0.240), "Skin",
              cw, seg=18, rings=13)
    ellipsoid("belly", (0, -0.030, 1.120), (0.225, 0.165, 0.170), "Skin",
              cw, seg=16, rings=12)
    ellipsoid("pelvis", (0, 0.010, 0.990), (0.215, 0.150, 0.130), "Skin",
              W("hips"), seg=16, rings=11)
    for sx in (1, -1):
        ellipsoid("pec", (sx * 0.135, -0.150, 1.395),
                  (0.125, 0.065, 0.105), "Skin", W("chest"), seg=14,
                  rings=10, rot=(0.15, sx * -0.25, sx * 0.10))
        ellipsoid("trap", (sx * 0.170, 0.055, 1.520),
                  (0.150, 0.095, 0.085), "Skin", W("chest"), seg=14,
                  rings=10, rot=(0, 0, sx * -0.35))
        ellipsoid("lat", (sx * 0.225, 0.085, 1.280),
                  (0.085, 0.075, 0.160), "SkinDark", W("chest"), seg=12,
                  rings=10)
    tube("neck", [(0, 0.010, 1.470), (0, -0.005, 1.600)],
         (0.105, 0.088), "Skin", W("neck"), sides=12, samples_per_span=2)
    # Harness: crossed chest straps, shoulder strap, big belt and buckle.
    strap("harness_a", [(-0.210, -0.165, 1.500), (-0.02, -0.205, 1.330),
                        (0.185, -0.150, 1.160)], 0.045, "Leather",
          W("chest"))
    strap("harness_b", [(0.210, -0.165, 1.500), (0.02, -0.210, 1.330),
                        (-0.185, -0.150, 1.160)], 0.045, "Leather",
          W("chest"))
    ellipsoid("harness_ring", (0, -0.215, 1.330), (0.055, 0.022, 0.055),
              "Iron", W("chest"), seg=12, rings=9)
    ring_band("belt", (0, 0, 1.045), 0.245, 0.180, 0.095, "Leather",
              W("hips"), sides=22)
    rounded_box("buckle", (0, -0.190, 1.045), (0.115, 0.028, 0.085),
                "Iron", W("hips"), bevel=0.010)
    lathe("skirt", (0, 0.005, 0), [(0.265, 0.790), (0.250, 0.920),
                                   (0.235, 1.020)],
          "Cloth", W("hips"), sides=22, ellipse=(1.0, 0.78), fold_amp=0.05,
          fold_count=8, torn=0.045)
    for i, dx in enumerate((-0.13, -0.045, 0.045, 0.13)):
        tube("loin_strip",
             [(dx, -0.185, 1.000), (dx * 1.08, -0.205, 0.860),
              (dx * 1.12, -0.200, 0.760 - 0.02 * (i % 2))],
             (0.040, 0.028), "Leather", W("loin"), sides=7,
             samples_per_span=2, flat=0.32)
    # Head sunk between the traps: heavy brow, broad nose, tusks, ears.
    def skull_deform(p, d):
        t = clamp((p.z / 0.125) * 0.5 + 0.5, 0.0, 1.0)
        p.x *= lerp(0.88, 1.0, smooth(t))
        if d.y < -0.3 and t > 0.55:
            p.y *= 0.88
        return p

    ellipsoid("skull", (0, 0.010, 1.700), (0.128, 0.118, 0.125), "Skin",
              head_w, seg=18, rings=13, deform=skull_deform)
    ellipsoid("cheeks", (0, -0.055, 1.620), (0.108, 0.082, 0.072), "Skin",
              head_w, seg=15, rings=11)
    brow = []
    for i in range(9):
        a = lerp(-1.1, 1.1, i / 8)
        brow.append((math.sin(a) * 0.105, -0.108 - math.cos(a) * 0.018,
                     1.725 - abs(math.sin(a)) * 0.020))
    tube("brow", brow, 0.024, "SkinDark", head_w, sides=9,
         samples_per_span=2)
    for sx in (1, -1):
        side = "L" if sx > 0 else "R"
        ellipsoid("eye_socket." + side, (sx * 0.052, -0.104, 1.695),
                  (0.030, 0.020, 0.026), "Dark", head_w, seg=11, rings=8)
        ellipsoid("eye." + side, (sx * 0.052, -0.118, 1.692),
                  (0.014, 0.009, 0.012), "Eye", head_w, seg=10, rings=8)
        build_ear(side, (sx * 0.115, 0.015, 1.700),
                  (sx * 0.235, 0.040, 1.800), 0.042, "Skin", "SkinDark",
                  head_w)
        ellipsoid("cheekbone." + side, (sx * 0.092, -0.078, 1.635),
                  (0.036, 0.026, 0.032), "Skin", head_w, seg=11, rings=8)
        # War paint slash under each eye.
        tube("war_paint." + side,
             [(sx * 0.085, -0.108, 1.660), (sx * 0.070, -0.118, 1.600)],
             0.011, "Cloth", head_w, sides=6, samples_per_span=2, flat=0.4)
    ellipsoid("nose", (0, -0.118, 1.665), (0.042, 0.036, 0.042), "Skin",
              head_w, seg=13, rings=10)
    for sx in (1, -1):
        ellipsoid("nostril", (sx * 0.020, -0.148, 1.645),
                  (0.010, 0.008, 0.009), "Dark", head_w, seg=8, rings=6)
    ellipsoid("mouth", (0, -0.108, 1.590), (0.072, 0.034, 0.026), "Dark",
              head_w, seg=13, rings=9)
    for i in range(6):
        a = lerp(-0.9, 0.9, i / 5)
        spike("upper_tooth",
              (math.sin(a) * 0.058, -0.128 - math.cos(a) * 0.010, 1.602),
              (0, -0.12, -1), 0.026, 0.008, "Teeth", head_w, sides=6)
    jaw_w = W("jaw")
    ellipsoid("jaw", (0, -0.055, 1.555), (0.095, 0.075, 0.052), "Skin",
              jaw_w, seg=15, rings=11)
    ellipsoid("chin", (0, -0.110, 1.530), (0.045, 0.030, 0.028), "Skin",
              jaw_w, seg=12, rings=9)
    for sx in (1, -1):
        spike("tusk", (sx * 0.068, -0.118, 1.565), (sx * 0.18, -0.08, 1),
              0.105, 0.015, "Teeth", jaw_w, sides=8,
              bend=(sx * 0.008, -0.012, 0))
        spike("lower_tooth", (sx * 0.028, -0.130, 1.562), (0, -0.1, 1),
              0.032, 0.008, "Teeth", jaw_w, sides=6)
    # Mohawk ridge of dark hair spikes.
    for i in range(5):
        z = 1.800 - i * 0.018
        y = -0.045 + i * 0.045
        spike("mohawk", (0, y, z), (0, 0.45, 1), 0.115 - i * 0.010, 0.020,
              "Dark", head_w, sides=7)
    # Pauldron stack on the left shoulder with spikes.
    for i, (dz, r) in enumerate(((0.075, 0.150), (0.010, 0.165),
                                 (-0.055, 0.155))):
        def shell_deform(p, d):
            if p.z < 0:
                p.z *= 0.38
            return p

        ellipsoid("pauldron", (0.320, 0.0, 1.500 + dz), (r, r * 0.92, 0.075),
                  "Iron" if i == 0 else "IronDark", W("upper_arm.L"),
                  seg=16, rings=11, deform=shell_deform)
    for dx, dy in ((0.40, 0.05), (0.33, -0.08), (0.26, 0.09)):
        spike("pauldron_spike", (dx, dy, 1.575), (0.35, dy, 1), 0.095,
              0.020, "Iron", W("upper_arm.L"), sides=7)
    strap("pauldron_strap", [(0.240, -0.150, 1.480), (0.330, -0.130, 1.360),
                             (0.400, -0.060, 1.280)], 0.032, "Leather",
          W("upper_arm.L"))
    # Huge arms, wrist wraps, big hands.
    for side, sx in (("L", 1), ("R", -1)):
        shoulder = v3(j["shoulder." + side])
        elbow = v3(j["elbow." + side])
        wrist = v3(j["wrist." + side])
        ellipsoid("deltoid." + side, shoulder + Vector((sx * 0.03, 0, 0.02)),
                  (0.125, 0.110, 0.125), "Skin", W("upper_arm." + side),
                  seg=15, rings=11)
        limb("upper_arm." + side,
             [tuple(shoulder), tuple(shoulder.lerp(elbow, 0.45) +
                                     Vector((sx * 0.025, -0.010, 0))),
              tuple(elbow)],
             0.108, 0.078, "Skin", W("upper_arm." + side), sides=12,
             bulge=0.22)
        limb("forearm." + side,
             [tuple(elbow), tuple(elbow.lerp(wrist, 0.40) +
                                  Vector((sx * 0.018, -0.006, 0))),
              tuple(wrist)],
             0.082, 0.058, "Skin", W("forearm." + side), sides=12,
             bulge=0.20)
        tube("wrist_wrap." + side,
             [tuple(elbow.lerp(wrist, 0.72)), tuple(elbow.lerp(wrist, 0.97))],
             (0.070, 0.062), "Leather", W("forearm." + side), sides=11,
             samples_per_span=2)
        build_hand(spec, side, "Skin", size=1.35, claw_mat="Teeth",
                   grip=0.92 if side == "R" else 0.40)
    # Thick legs, knee guards, heavy boots.
    for side, sx in (("L", 1), ("R", -1)):
        hip = v3(j["hip." + side])
        knee = v3(j["knee." + side])
        ankle = v3(j["ankle." + side])
        limb("thigh." + side,
             [tuple(hip + Vector((0, 0, 0.04))),
              tuple(hip.lerp(knee, 0.5) + Vector((sx * 0.015, -0.010, 0))),
              tuple(knee)],
             0.128, 0.088, "Skin", W("thigh." + side), sides=12, bulge=0.16)
        limb("shin." + side,
             [tuple(knee), tuple(knee.lerp(ankle, 0.42) +
                                 Vector((0, 0.028, 0))), tuple(ankle)],
             0.082, 0.056, "Skin", W("shin." + side), sides=11, bulge=0.20)
        ellipsoid("knee_guard." + side, knee + Vector((0, -0.075, 0.010)),
                  (0.075, 0.040, 0.085), "IronDark", W("shin." + side),
                  seg=13, rings=10)
        spike("knee_spike." + side, knee + Vector((0, -0.105, 0.010)),
              (0, -1, 0.1), 0.060, 0.016, "Iron", W("shin." + side),
              sides=7)
        build_boot(spec, side, "Leather", sole_mat="Dark", size=1.12)
    # Heavy axe in the right fist: long haft, broad head, back spike.
    wrist = v3(j["wrist.R"])
    d = weapon_dir(spec)
    grip_c = wrist + d * 0.050
    haft_top = grip_c + d * 0.620
    tube("axe_haft", [tuple(grip_c - d * 0.160), tuple(grip_c + d * 0.300),
                      tuple(haft_top)],
         (0.030, 0.026), "Wood", W("hand.R"), sides=10, samples_per_span=3)
    ellipsoid("axe_pommel", grip_c - d * 0.175, (0.040, 0.040, 0.040),
               "IronDark", W("hand.R"), seg=11, rings=8)
    for t in (0.08, 0.30, 0.58):
        c = grip_c + d * t
        tube("haft_wrap", [tuple(c - d * 0.035), tuple(c + d * 0.035)],
             0.036, "Leather", W("hand.R"), sides=10, samples_per_span=2)
    head_c = grip_c + d * 0.540
    rounded_box("axe_eye", head_c, (0.085, 0.150, 0.170), "IronDark",
                W("hand.R"), rot=(0.45, 0, 0.1), bevel=0.014)
    blade("axe_blade", head_c + Vector((0, -0.030, 0.010)),
          (0.05, -0.92, -0.38), 0.340, 0.330, 0.030, "Blade", W("hand.R"),
          side_hint=(0, -0.38, 0.92), taper=1.12)
    spike("axe_spike", head_c + Vector((0, 0.055, -0.010)), (0, 0.92, 0.30),
          0.190, 0.028, "Iron", W("hand.R"), sides=8)
    spike("axe_top_spike", haft_top, d, 0.110, 0.020, "Iron", W("hand.R"),
          sides=8)


# --------------------------------------------------------------------- main

BUILDERS = {
    "goblin": (goblin_spec, build_goblin),
    "skeleton-enemy": (skeleton_enemy_spec, build_skeleton_enemy),
    "dark-mage": (dark_mage_spec, build_dark_mage),
    "orc": (orc_spec, build_orc),
}


def mesh_stats(obj):
    mesh = obj.data
    mesh.calc_loop_triangles()
    tris = len(mesh.loop_triangles)
    corners = [obj.matrix_world @ Vector(c) for c in obj.bound_box]
    lo = Vector((min(c.x for c in corners), min(c.y for c in corners),
                 min(c.z for c in corners)))
    hi = Vector((max(c.x for c in corners), max(c.y for c in corners),
                 max(c.z for c in corners)))
    return tris, lo, hi


def build_one(key):
    global PREFIX, DETAIL
    spec_fn, build_fn = BUILDERS[key]
    spec = spec_fn()
    PREFIX = spec["prefix"]
    DETAIL = spec["detail"]
    clean_scene()
    PARTS.clear()
    build_fn(spec)
    armature = build_armature(spec)
    body = join_parts(spec["mesh_name"], armature)
    build_clips(spec, armature)
    # Keep pose mode for export. REST makes the glTF exporter sample every
    # action as the frozen bind pose even though the actions contain motion.
    armature.data.pose_position = "POSE"
    armature.animation_data.action = bpy.data.actions["Idle"]
    bpy.context.scene.frame_set(1)
    bpy.context.view_layer.update()
    tris, lo, hi = mesh_stats(body)
    glb_path = os.path.join(OUT_DIR, spec["file"])
    bpy.ops.object.select_all(action="DESELECT")
    for obj in (armature, body):
        obj.select_set(True)
    bpy.context.view_layer.objects.active = armature
    bpy.ops.export_scene.gltf(
        filepath=glb_path,
        export_format="GLB",
        export_yup=True,
        export_apply=False,
        export_animations=True,
        export_animation_mode="ACTIONS",
        export_skins=True,
        export_morph=False,
        export_cameras=False,
        export_lights=False,
        use_selection=True,
    )
    stats = {
        "key": key,
        "glb_path": glb_path,
        "glb_bytes": os.path.getsize(glb_path),
        "tris": tris,
        "verts": len(body.data.vertices),
        "bones": len(bone_list(spec)),
        "materials": [m.name for m in body.data.materials],
        "bbox_min": [round(v, 3) for v in lo],
        "bbox_max": [round(v, 3) for v in hi],
        "height_m": round(hi.z - lo.z, 3),
        "clips": sorted(a.name for a in bpy.data.actions),
    }
    print("REPORT " + json.dumps(stats))
    return stats


def main():
    keys = [k for k in BUILDERS if ONLY is None or k in ONLY]
    results = [build_one(k) for k in keys]
    print("REPORT_ALL " + json.dumps(results))


main()

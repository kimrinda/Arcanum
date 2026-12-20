"""Build the Arcanum skeleton mage as an original Blender asset.

Run headless:
  blender -b --factory-startup --python build_skeleton.py -- --out <dir>

Workflow notes (adapted, original code): gated hero-asset phases with measured
silhouette checks and review renders, specialist rigging and animation passes,
game triangle budgets, GLB export with clean reimport QA. The model, rig, clips
and painted textures here are original Arcanum work. No third party assets.

Conventions: meters, Z up, character faces -Y, left side is +X.
Height is about 1.74 m. Clips: Idle, Walk, Run, StrafeLeft, StrafeRight,
Backpedal, Dash, Cast, Ward, Hurt, Death, JumpStart, JumpAir, Land.
Walk and Run use keyed human gait phases per foot. Walk is a 0.80 s cycle
with 62 percent stance and 0.690 m of ankle travel during stance, which
matches about 2.39 game units per second at the 1.72 wrapper scale. Run is
a 0.53 s cycle with 34 percent stance, a flight gap on each side, and
0.880 m of ankle travel during stance, which matches about 8.35 game units
per second at the same scale before time scaling.
The jump clips are in place: JumpStart covers anticipation crouch through
takeoff extension, JumpAir loops while game code owns the vertical travel,
and Land covers touchdown through absorption back to idle.
Secondary motion: charm, pouch and strap are real bones driven by phase
lagged rotations in every pose, so they trail the hand and hips instead of
moving as rigid attachments. Idle head yaw uses integer loop frequencies
only, so the loop wraps with no snap.
"""
import bpy
import json
import math
import os
import sys
from mathutils import Vector, Matrix, Quaternion, Euler

# ---------------------------------------------------------------- utilities

def parse_args():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    out = os.path.expanduser("~/workspace/your_files/arcanum-blender-experiment")
    for i, a in enumerate(argv):
        if a == "--out" and i + 1 < len(argv):
            out = os.path.expanduser(argv[i + 1])
    return out

OUT_DIR = parse_args()
os.makedirs(OUT_DIR, exist_ok=True)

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

def painted_texture(name, base, dark, light, seed, mode="blotch", size=256):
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
                weave = 0.5 + 0.5 * math.sin(u * size * 1.57) * math.sin(w * size * 1.57)
                n = clamp(n * 0.86 + weave * 0.10, 0.0, 1.0)
            elif mode == "bone":
                crack = _value_noise(u * 22, w * 22, seed + 11)
                if abs(crack - 0.5) < 0.012:
                    n *= 0.55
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

def make_materials():
    def mat(name, base, rough, metallic=0.0, tex=None, emission=None, estr=0.0):
        m = bpy.data.materials.new(name)
        m.use_nodes = True
        bsdf = m.node_tree.nodes["Principled BSDF"]
        bsdf.inputs["Base Color"].default_value = (*base, 1.0)
        bsdf.inputs["Roughness"].default_value = rough
        bsdf.inputs["Metallic"].default_value = metallic
        if tex is not None:
            node = m.node_tree.nodes.new("ShaderNodeTexImage")
            node.image = tex
            node.interpolation = "Linear"
            m.node_tree.links.new(node.outputs["Color"],
                                  bsdf.inputs["Base Color"])
        if emission is not None:
            bsdf.inputs["Emission Color"].default_value = (*emission, 1.0)
            bsdf.inputs["Emission Strength"].default_value = estr
        MATS[name] = m
        return m

    bone_tex = painted_texture("bone_painted", (0.78, 0.70, 0.55),
                               (0.45, 0.38, 0.27), (0.93, 0.88, 0.76),
                               1, "bone")
    cloth_tex = painted_texture("cloth_painted", (0.13, 0.12, 0.18),
                                (0.05, 0.05, 0.09), (0.24, 0.22, 0.32),
                                5, "cloth")
    wood_tex = painted_texture("wood_painted", (0.36, 0.22, 0.12),
                               (0.16, 0.09, 0.05), (0.55, 0.38, 0.22),
                               9, "wood")
    leather_tex = painted_texture("leather_painted", (0.30, 0.18, 0.10),
                                  (0.14, 0.08, 0.05), (0.45, 0.30, 0.18),
                                  13, "blotch")
    mat("Bone", (0.78, 0.70, 0.55), 0.58, tex=bone_tex)
    mat("BoneDark", (0.42, 0.35, 0.25), 0.75, tex=bone_tex)
    mat("Teeth", (0.90, 0.85, 0.72), 0.42)
    mat("Socket", (0.015, 0.012, 0.02), 0.95)
    mat("Cloth", (0.13, 0.12, 0.18), 0.94, tex=cloth_tex)
    mat("Leather", (0.30, 0.18, 0.10), 0.72, tex=leather_tex)
    mat("Wood", (0.36, 0.22, 0.12), 0.80, tex=wood_tex)
    mat("Metal", (0.55, 0.48, 0.38), 0.38, metallic=0.85)
    mat("Crystal", (0.42, 0.20, 0.85), 0.22,
        emission=(0.55, 0.25, 1.0), estr=2.4)

# ------------------------------------------------------------ mesh building
# Each part is its own object with vertex groups, then parts join into three
# skinned meshes: SkeletonBody, Pants, Staff.

PARTS = {"body": [], "pants": [], "staff": []}

def add_part(bucket, name, verts, faces, mat_name, weights, uvs=None,
             smooth_shading=True):
    """weights: list of (group, weight) for all verts, or callable(vert)->list."""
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
    PARTS[bucket].append(obj)
    return obj

def ellipsoid(bucket, name, center, radii, mat_name, weights, seg=18,
              rings=12, deform=None, rot=None):
    seg = max(6, int(seg * 0.45))
    rings = max(4, int(rings * 0.46))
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
    return add_part(bucket, name, verts, faces, mat_name, weights, uvs)

def catmull(points, samples_per_span=6):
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

def tube(bucket, name, points, radius, mat_name, weights, sides=9,
         samples_per_span=6, cap=True, radius_fn=None, flat=1.0):
    """Tube along a curve. radius is a float or (start, end)."""
    sides = max(5, int(sides * 0.52))
    samples_per_span = max(1, round(samples_per_span * 0.40))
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
    return add_part(bucket, name, verts, faces, mat_name, weights, uvs)

def bone_between(bucket, name, a, b, r_shaft, mat_name, weights,
                 knob=1.55, sides=10, bow=None, knobs=True):
    """Long bone: tapered shaft with paired knobs at both ends."""
    a, b = v3(a), v3(b)
    mid = a.lerp(b, 0.5)
    if bow:
        mid = mid + v3(bow)
    def profile(t):
        end = min(t, 1 - t)
        return 0.82 + 0.55 * math.exp(-((end / 0.10) ** 2))
    tube(bucket, name + "_shaft", [a, mid, b], r_shaft, mat_name, weights,
         sides=sides, samples_per_span=8, radius_fn=profile)
    if not knobs:
        return
    axis = (b - a).normalized()
    ref = Vector((0, 0, 1)) if abs(axis.z) < 0.9 else Vector((1, 0, 0))
    side = axis.cross(ref).normalized()
    for end_p, inward in ((a, axis), (b, -axis)):
        for sgn in (-1, 1):
            c = end_p + side * (sgn * r_shaft * 0.85) + inward * r_shaft * 0.4
            ellipsoid(bucket, name + "_knob", c,
                      (r_shaft * knob, r_shaft * knob * 0.92,
                       r_shaft * knob * 1.05),
                      mat_name, weights, seg=11, rings=8)

def rounded_box(bucket, name, center, size, mat_name, weights, rot=None,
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
    PARTS[bucket].append(obj)
    return obj

def lathe(bucket, name, center, profile, mat_name, weights, sides=22,
          ellipse=(1.0, 1.0), fold_amp=0.0, fold_count=7, torn=0.0,
          cap_top=False):
    """Profile is a list of (radius, z) from bottom to top, around center."""
    sides = max(12, int(sides * 0.50))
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
    return add_part(bucket, name, verts, faces, mat_name, weights, uvs)

# ------------------------------------------------------------- rest joints
# Left is +X. Character faces -Y.

J = {
    "hips": (0, 0, 0.98),
    "spine": (0, 0, 1.08),
    "chest": (0, 0, 1.22),
    "neck": (0, 0, 1.40),
    "head": (0, -0.005, 1.50),
}
for side, sx in (("L", 1), ("R", -1)):
    J["clavicle." + side] = (sx * 0.035, -0.015, 1.425)
    J["shoulder." + side] = (sx * 0.20, 0.0, 1.40)
    J["elbow." + side] = (sx * 0.275, 0.015, 1.13)
    J["wrist." + side] = (sx * 0.315, -0.035, 0.885)
    J["handtip." + side] = (sx * 0.335, -0.055, 0.775)
    J["hip." + side] = (sx * 0.095, 0.0, 0.95)
    J["knee." + side] = (sx * 0.10, 0.005, 0.52)
    J["ankle." + side] = (sx * 0.105, 0.01, 0.095)
    J["toebase." + side] = (sx * 0.105, -0.105, 0.045)
    J["toetip." + side] = (sx * 0.105, -0.175, 0.03)

def W(group):
    return [(group, 1.0)]

def blend_w(pairs):
    total = sum(w for _, w in pairs)
    return [(g, w / total) for g, w in pairs if w > 0.001]

# ------------------------------------------------------------------- skull

def tooth(bucket, center, size, weights, yaw=0.0):
    """Tapered box tooth, 12 triangles."""
    cx, cy, cz = center
    sx, sy, sz = size[0] / 2, size[1] / 2, size[2] / 2
    verts, faces, uvs = [], [], []
    for zi, scale in ((-1, 0.72), (1, 1.0)):
        for xi, yi in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
            lx, ly = xi * sx * scale, yi * sy * scale
            rx = lx * math.cos(yaw) - ly * math.sin(yaw)
            ry = lx * math.sin(yaw) + ly * math.cos(yaw)
            verts.append(Vector((cx + rx, cy + ry, cz + zi * sz)))
            uvs.append((0.5 + xi * 0.25, 0.5 + zi * 0.25))
    faces = [(0, 1, 2, 3), (7, 6, 5, 4), (0, 4, 5, 1), (1, 5, 6, 2),
             (2, 6, 7, 3), (3, 7, 4, 0)]
    return add_part(bucket, "tooth", verts, faces, "Teeth", weights, uvs,
                    smooth_shading=False)


def build_skull():
    head_w = W("head")
    # Cranium: elongated, narrower at the base, flattened at the back,
    # with a face plane instead of a round ball.
    def cranium_deform(p, d):
        # p is local, front is -Y
        t = clamp((p.z / 0.115) * 0.5 + 0.5, 0.0, 1.0)  # 0 base, 1 crown
        p.x *= lerp(0.80, 1.0, smooth(t))
        if d.y < -0.35:  # face side: flatten and pull the lower face back
            p.y *= lerp(0.72, 0.94, smooth(t))
        if d.y > 0.55 and t < 0.45:  # occipital flattening
            p.y *= 0.88
        if t < 0.22:  # skull base tuck
            p.x *= 0.86
            p.y *= 0.90
        return p
    ellipsoid("body", "cranium", (0, 0.012, 1.628), (0.082, 0.104, 0.115),
              "Bone", head_w, seg=26, rings=19, deform=cranium_deform)
    # Brow ridge: a heavy arc over the sockets.
    brow = []
    for i in range(9):
        a = lerp(-1.15, 1.15, i / 8)
        brow.append((math.sin(a) * 0.072, -0.088 - math.cos(a) * 0.012,
                     1.645 + math.cos(a * 1.6) * 0.006))
    tube("body", "brow", brow, 0.0135, "Bone", head_w, sides=9,
         samples_per_span=4)
    # Eye sockets: dark recessed spheres inside bone rims.
    for sx in (1, -1):
        c = (sx * 0.034, -0.082, 1.615)
        ellipsoid("body", "socket_dark", (sx * 0.034, -0.070, 1.615),
                  (0.026, 0.020, 0.028), "Socket", head_w, seg=16, rings=12)
        rim = []
        for i in range(13):
            a = 2 * math.pi * i / 12
            rim.append((c[0] + math.cos(a) * 0.0285,
                        c[1] - 0.004 - abs(math.sin(a)) * 0.002,
                        c[2] + math.sin(a) * 0.031))
        tube("body", "socket_rim", rim, 0.0068, "Bone", head_w, sides=7,
             samples_per_span=3)
        # Cheekbone and zygomatic arch running back to the ear.
        ellipsoid("body", "cheek", (sx * 0.058, -0.068, 1.575),
                  (0.026, 0.020, 0.024), "Bone", head_w, seg=14, rings=10,
                  rot=(0.2, sx * -0.35, sx * 0.3))
        tube("body", "zygomatic",
             [(sx * 0.066, -0.062, 1.582), (sx * 0.082, -0.020, 1.592),
              (sx * 0.078, 0.030, 1.600)],
             0.0075, "Bone", head_w, sides=8, samples_per_span=6)
        # Temple wall hint.
        ellipsoid("body", "temple", (sx * 0.072, -0.018, 1.640),
                  (0.016, 0.042, 0.048), "Bone", head_w, seg=14, rings=10)
    # Nasal cavity: dark teardrop with a bone rim.
    ellipsoid("body", "nose_dark", (0, -0.078, 1.578),
              (0.013, 0.016, 0.024), "Socket", head_w, seg=12, rings=10)
    nose_rim = []
    for i in range(11):
        a = 2 * math.pi * i / 10
        nose_rim.append((math.cos(a) * 0.0145, -0.090,
                         1.578 + math.sin(a) * 0.026))
    tube("body", "nose_rim", nose_rim, 0.0042, "Bone", head_w, sides=6,
         samples_per_span=3)
    # Maxilla: tapered upper jaw block carrying the upper teeth.
    def maxilla_deform(p, d):
        t = clamp((p.z / 0.038) * 0.5 + 0.5, 0.0, 1.0)
        p.x *= lerp(0.82, 1.05, t)
        if d.y < 0:
            p.y *= 0.9
        return p
    ellipsoid("body", "maxilla", (0, -0.058, 1.545), (0.046, 0.038, 0.038),
              "Bone", head_w, seg=18, rings=13, deform=maxilla_deform)
    # Upper teeth along an arc.
    for i in range(10):
        a = lerp(-1.05, 1.05, i / 9)
        x = math.sin(a) * 0.040
        y = -0.058 - math.cos(a) * 0.034
        h = 0.020 - abs(a) * 0.004
        tooth("body", (x, y, 1.512 - h * 0.2), (0.0085, 0.009, h),
              head_w, yaw=-a * 0.7)
    # Mandible: separate U shaped jaw with rami rising to the ear joint.
    jaw_w = W("jaw")
    tube("body", "mandible",
         [(-0.062, 0.028, 1.562), (-0.066, -0.010, 1.522),
          (-0.052, -0.062, 1.494), (0.0, -0.082, 1.487),
          (0.052, -0.062, 1.494), (0.066, -0.010, 1.522),
          (0.062, 0.028, 1.562)],
         0.013, "Bone", jaw_w, sides=9, samples_per_span=6)
    for sx in (1, -1):
        ellipsoid("body", "jaw_ramus", (sx * 0.064, 0.012, 1.545),
                  (0.010, 0.026, 0.034), "Bone", jaw_w, seg=12, rings=9)
        ellipsoid("body", "jaw_condyle", (sx * 0.062, 0.030, 1.578),
                  (0.011, 0.011, 0.011), "Bone", jaw_w, seg=10, rings=8)
    ellipsoid("body", "chin", (0, -0.084, 1.486), (0.024, 0.014, 0.016),
              "Bone", jaw_w, seg=14, rings=10)
    for i in range(10):
        a = lerp(-1.0, 1.0, i / 9)
        x = math.sin(a) * 0.036
        y = -0.056 - math.cos(a) * 0.030
        tooth("body", (x, y, 1.492), (0.0078, 0.008, 0.016),
              jaw_w, yaw=-a * 0.7)
    # Cranial suture lines as thin dark seams.
    for pts in (
        [(-0.070, -0.030, 1.700), (-0.035, -0.052, 1.728),
         (0.0, -0.056, 1.734), (0.035, -0.052, 1.728), (0.070, -0.030, 1.700)],
        [(0.0, -0.056, 1.734), (0.0, 0.010, 1.742), (0.0, 0.070, 1.712)],
    ):
        tube("body", "suture", pts, 0.0018, "BoneDark", head_w, sides=5,
             samples_per_span=6)

# ------------------------------------------------------------------- torso

def build_torso():
    # Spine: stacked vertebrae with discs and spinous processes.
    spine_pts = [(0, 0.018, 1.00), (0, 0.026, 1.12), (0, 0.024, 1.24),
                 (0, 0.016, 1.36), (0, 0.008, 1.46)]
    for i in range(11):
        t = i / 10
        p = catmull(spine_pts, 10)[i * 4]
        if p.z < 1.16:
            w = blend_w([("hips", 1 - t * 2), ("spine", t * 2)])
        elif p.z < 1.30:
            w = blend_w([("spine", 1), ("chest", (p.z - 1.16) * 4)])
        else:
            w = blend_w([("chest", 1), ("neck", max(0.0, (p.z - 1.38) * 6))])
        r = lerp(0.034, 0.024, t)
        tube("body", "vertebra", [(p.x, p.y, p.z - 0.016),
                                  (p.x, p.y, p.z + 0.016)],
             r, "Bone", w, sides=12, samples_per_span=2,
             radius_fn=lambda tt: 0.92 + 0.16 * abs(tt - 0.5) * 2)
        tube("body", "spinous", [(p.x, p.y + r * 0.7, p.z),
                                 (p.x, p.y + r + 0.030, p.z - 0.014)],
             0.007, "Bone", w, sides=7, samples_per_span=3)
        for sx in (1, -1):
            tube("body", "transverse",
                 [(p.x + sx * r * 0.6, p.y + 0.008, p.z),
                  (p.x + sx * (r + 0.026), p.y + 0.016, p.z - 0.004)],
                 0.0055, "Bone", w, sides=6, samples_per_span=3)
    # Neck vertebrae, smaller.
    for i, z in enumerate((1.465, 1.495, 1.522)):
        w = blend_w([("neck", 1), ("head", i * 0.35)])
        tube("body", "neck_vert", [(0, 0.006, z - 0.012), (0, 0.004, z + 0.012)],
             0.020, "Bone", w, sides=11, samples_per_span=2)
    # Ribcage: seven pairs of curved ribs sweeping down to the sternum.
    rib_specs = [
        # z at spine, half width, depth, front drop, radius
        (1.405, 0.118, 0.088, 0.030, 0.0095),
        (1.365, 0.145, 0.104, 0.045, 0.0105),
        (1.320, 0.162, 0.114, 0.062, 0.0110),
        (1.272, 0.170, 0.118, 0.080, 0.0110),
        (1.222, 0.168, 0.114, 0.098, 0.0105),
        (1.172, 0.156, 0.104, 0.112, 0.0098),
        (1.124, 0.136, 0.090, 0.118, 0.0088),
    ]
    for idx, (z, hw, depth, drop, r) in enumerate(rib_specs):
        chest_w = clamp(1.15 - idx * 0.16, 0.25, 1.0)
        w = blend_w([("chest", chest_w), ("spine", 1 - chest_w)])
        for sx in (1, -1):
            pts = [
                (sx * 0.030, 0.034, z),
                (sx * hw * 0.78, 0.048, z - drop * 0.18),
                (sx * hw, 0.006, z - drop * 0.48),
                (sx * hw * 0.86, -depth * 0.72, z - drop * 0.82),
                (sx * 0.038, -depth, z - drop),
            ]
            tube("body", "rib", pts, r, "Bone", w, sides=9,
                 samples_per_span=7, flat=0.72)
    # Sternum.
    ellipsoid("body", "sternum", (0, -0.106, 1.315), (0.020, 0.012, 0.082),
              "Bone", W("chest"), seg=14, rings=12, rot=(0.16, 0, 0))
    ellipsoid("body", "manubrium", (0, -0.096, 1.408), (0.040, 0.016, 0.028),
              "Bone", W("chest"), seg=14, rings=10)
    # Clavicles with an S curve, scapulae on the back.
    for side, sx in (("L", 1), ("R", -1)):
        tube("body", "clavicle",
             [(sx * 0.030, -0.082, 1.420), (sx * 0.095, -0.068, 1.432),
              (sx * 0.155, -0.038, 1.426), (sx * 0.198, -0.004, 1.408)],
             0.0095, "Bone", W("clavicle." + side), sides=9,
             samples_per_span=7)
        def scap_deform(p, d):
            p.y *= 0.32
            if p.z < 0:
                p.x *= lerp(0.35, 1.0, clamp(1 + p.z / 0.085, 0, 1))
            return p
        ellipsoid("body", "scapula", (sx * 0.084, 0.086, 1.318),
                  (0.050, 0.024, 0.072), "Bone", W("chest"), seg=16,
                  rings=12, deform=scap_deform, rot=(0.10, sx * 0.22, sx * -0.12))
        tube("body", "scapula_spine",
             [(sx * 0.035, 0.108, 1.372), (sx * 0.110, 0.104, 1.392),
              (sx * 0.185, 0.062, 1.408)],
             0.0075, "Bone", W("chest"), sides=7, samples_per_span=6)
    # Pelvis: ilium wings, sacrum, ischium and pubic arch.
    hips_w = W("hips")
    for sx in (1, -1):
        def ilium_deform(p, d, sx=sx):
            p.x *= 0.42
            if p.z > 0:
                p.y *= lerp(1.0, 0.72, clamp(p.z / 0.075, 0, 1))
            return p
        ellipsoid("body", "ilium", (sx * 0.105, 0.004, 1.005),
                  (0.052, 0.088, 0.078), "Bone", hips_w, seg=18, rings=13,
                  deform=ilium_deform, rot=(0.06, sx * -0.30, sx * 0.16))
        tube("body", "iliac_crest",
             [(sx * 0.045, -0.070, 1.045), (sx * 0.120, -0.058, 1.078),
              (sx * 0.142, 0.010, 1.072), (sx * 0.095, 0.072, 1.045)],
             0.0105, "Bone", hips_w, sides=8, samples_per_span=7)
        ellipsoid("body", "hip_socket", (sx * 0.098, 0.0, 0.945),
                  (0.034, 0.034, 0.036), "Bone", hips_w, seg=14, rings=11)
        tube("body", "ischium",
             [(sx * 0.092, 0.010, 0.930), (sx * 0.078, 0.052, 0.872),
              (sx * 0.038, 0.030, 0.852)],
             0.013, "Bone", hips_w, sides=9, samples_per_span=6)
        tube("body", "pubic_ramus",
             [(sx * 0.088, -0.018, 0.928), (sx * 0.058, -0.068, 0.892),
              (sx * 0.012, -0.078, 0.880)],
             0.0105, "Bone", hips_w, sides=8, samples_per_span=6)
    ellipsoid("body", "sacrum", (0, 0.052, 0.985), (0.052, 0.030, 0.062),
              "Bone", hips_w, seg=16, rings=12, rot=(0.28, 0, 0))

# -------------------------------------------------------------- arms, hands
# Finger layout in hand local space: x across palm (thumb side sign applied),
# y along fingers, z out of the palm back. Rest hand basis is computed from
# the wrist to hand tip direction so geometry and rig agree.

FINGERS = [
    # name, base x, base y, segment lengths, radius
    ("index", 0.030, 0.085, (0.040, 0.028, 0.022), 0.0072),
    ("middle", 0.010, 0.092, (0.044, 0.031, 0.023), 0.0074),
    ("ring", -0.010, 0.088, (0.041, 0.029, 0.022), 0.0070),
    ("pinky", -0.029, 0.076, (0.032, 0.022, 0.018), 0.0062),
]
THUMB = ("thumb", 0.040, 0.028, (0.036, 0.028), 0.0082)

def hand_basis(side):
    wrist = v3(J["wrist." + side])
    tip = v3(J["handtip." + side])
    y = (tip - wrist).normalized()
    sx = 1 if side == "L" else -1
    # Palm faces inward and slightly back at rest.
    palm = Vector((-sx * 0.85, 0.45, 0.1)).normalized()
    x = palm.cross(y).normalized()
    z = x.cross(y).normalized()
    # Rebuild x so the basis is right handed with z as palm back.
    x = y.cross(z).normalized()
    return Matrix(((x.x, y.x, z.x, wrist.x),
                   (x.y, y.y, z.y, wrist.y),
                   (x.z, y.z, z.z, wrist.z),
                   (0, 0, 0, 1)))

def finger_points(side, curl=0.18, basis=None):
    """World points per finger. Returns dict name -> [points]."""
    if basis is None:
        basis = hand_basis(side)
    sx = 1 if side == "L" else -1
    out = {}
    for name, bx, by, segs, _r in FINGERS + [THUMB]:
        pts = []
        if name == "thumb":
            pos = Vector((sx * bx, by, -0.006))
            direction = Vector((sx * 0.55, 0.82, -0.18)).normalized()
            bend_axis = Vector((0, 0, 1))
        else:
            pos = Vector((sx * bx, by, 0.0))
            direction = Vector((sx * bx * 0.55, 1.0, 0.02)).normalized()
            bend_axis = Vector((sx * 1.0, 0, 0))
        pts.append(basis @ pos)
        ang = curl
        for seg_len in segs:
            rot = Matrix.Rotation(ang, 3, bend_axis)
            d = rot @ direction
            pos = pos + d * seg_len
            pts.append(basis @ pos)
            ang += curl * 0.9
        out[name] = pts
    return out

def build_arm(side):
    sx = 1 if side == "L" else -1
    shoulder = J["shoulder." + side]
    elbow = J["elbow." + side]
    wrist = J["wrist." + side]
    ellipsoid("body", "humeral_head", shoulder, (0.030, 0.030, 0.032),
              "Bone", W("upper_arm." + side), seg=14, rings=11)
    bone_between("body", "humerus." + side, shoulder, elbow, 0.0165,
                 "Bone", W("upper_arm." + side), bow=(sx * 0.006, 0.004, 0))
    # Radius and ulna as two slim parallel bones.
    e, w = v3(elbow), v3(wrist)
    side_dir = Vector((sx * 0.016, 0.004, 0))
    bone_between("body", "ulna." + side, tuple(e - side_dir * 0.7),
                 tuple(w - side_dir), 0.0105, "Bone",
                 W("forearm." + side), knob=1.45)
    bone_between("body", "radius." + side, tuple(e + side_dir * 0.7),
                 tuple(w + side_dir * 0.9 + Vector((0, -0.006, 0))), 0.010,
                 "Bone", W("forearm." + side), knob=1.5)
    # Carpals: two rows of small knobs.
    basis = hand_basis(side)
    for row, yy in enumerate((0.012, 0.034)):
        for k in range(4):
            local = Vector((sx * lerp(-0.027, 0.027, k / 3), yy,
                            0.004 if row else -0.002))
            ellipsoid("body", "carpal", tuple(basis @ local),
                      (0.0095, 0.0095, 0.0085), "Bone",
                      W("hand." + side), seg=10, rings=8)
    # Metacarpals and finger phalanges.
    pts_by_finger = finger_points(side)
    for name, bx, by, segs, r in FINGERS:
        base_local = Vector((sx * bx * 0.82, 0.030, 0.0))
        base = basis @ base_local
        first = pts_by_finger[name][0]
        bone_between("body", "metacarpal_" + name + "." + side,
                     tuple(base), tuple(first), 0.0078, "Bone",
                     W("hand." + side), sides=7, knobs=False)
    thumb_base = basis @ Vector((sx * 0.030, 0.018, -0.004))
    bone_between("body", "metacarpal_thumb." + side, tuple(thumb_base),
                 tuple(pts_by_finger["thumb"][0]), 0.009, "Bone",
                 W("hand." + side), sides=7, knobs=False)
    for name, bx, by, segs, r in FINGERS + [THUMB]:
        pts = pts_by_finger[name]
        for i in range(len(segs)):
            if name == "thumb":
                group = "finger_thumb_%d.%s" % (1 if i == 0 else 2, side)
            else:
                group = "finger_%s_%d.%s" % (name, 1 if i < 2 else 2, side)
            bone_between("body", "phalanx_%s.%s" % (name, side),
                         tuple(pts[i]), tuple(pts[i + 1]), r * (1 - i * 0.14),
                         "Bone", W(group), sides=7, knobs=False)

# --------------------------------------------------------------- legs, feet

def build_leg(side):
    sx = 1 if side == "L" else -1
    hip = J["hip." + side]
    knee = J["knee." + side]
    ankle = J["ankle." + side]
    ellipsoid("body", "femoral_head", hip, (0.028, 0.028, 0.030), "Bone",
              W("thigh." + side), seg=14, rings=11)
    bone_between("body", "femur." + side, hip, knee, 0.021, "Bone",
                 W("thigh." + side), bow=(sx * 0.004, -0.012, 0))
    ellipsoid("body", "patella", (sx * 0.10, -0.032, 0.515),
              (0.024, 0.013, 0.028), "Bone", W("shin." + side),
              seg=14, rings=11)
    k, a = v3(knee), v3(ankle)
    bone_between("body", "tibia." + side, tuple(k + Vector((-sx * 0.008, 0, -0.01))),
                 tuple(a + Vector((-sx * 0.010, 0, 0.005))), 0.0175,
                 "Bone", W("shin." + side), bow=(0, 0.006, 0))
    bone_between("body", "fibula." + side,
                 tuple(k + Vector((sx * 0.030, 0.010, -0.045))),
                 tuple(a + Vector((sx * 0.026, 0.006, -0.012))), 0.0095,
                 "Bone", W("shin." + side), knob=1.5)
    # Foot: heel, ankle bones, metatarsals and toes.
    foot_w = W("foot." + side)
    ellipsoid("body", "calcaneus", (sx * 0.105, 0.045, 0.045),
              (0.024, 0.040, 0.028), "Bone", foot_w, seg=14, rings=11)
    ellipsoid("body", "talus", ankle, (0.026, 0.030, 0.024), "Bone",
              foot_w, seg=14, rings=11)
    for i in range(5):
        fx = sx * (0.105 + lerp(-0.036, 0.036, i / 4))
        toe_len = (0.044, 0.050, 0.047, 0.041, 0.033)[i]
        meta_end = (fx, -0.090, 0.038)
        bone_between("body", "metatarsal." + side, (fx, -0.018, 0.055),
                     meta_end, 0.0078, "Bone", foot_w, sides=7, knobs=False)
        mid = (fx, -0.090 - toe_len * 0.55, 0.030)
        tip = (fx, -0.090 - toe_len, 0.024)
        bone_between("body", "toe_prox." + side, meta_end, mid, 0.0068,
                     "Bone", W("toe." + side), sides=7, knobs=False)
        bone_between("body", "toe_dist." + side, mid, tip, 0.0058,
                     "Bone", W("toe." + side), sides=7, knobs=False)

# -------------------------------------------------------------------- pants

def build_pants():
    # Pelvis cloth shell.
    def pelvis_weights(p):
        side = "L" if p.x >= 0 else "R"
        low = clamp((1.00 - p.z) * 4.0, 0.0, 0.55)
        return blend_w([("hips", 1.0), ("thigh." + side, low)])
    lathe("pants", "pants_pelvis", (0, 0.004, 0),
          [(0.130, 0.878), (0.156, 0.918), (0.164, 0.962), (0.158, 1.008),
           (0.150, 1.032)],
          "Cloth", pelvis_weights, sides=26, ellipse=(1.06, 0.80),
          fold_amp=0.018, fold_count=9)
    # Waistband and belt.
    lathe("pants", "waistband", (0, 0.004, 0),
          [(0.156, 1.000), (0.160, 1.034), (0.154, 1.058)],
          "Cloth", W("hips"), sides=26, ellipse=(1.06, 0.80),
          fold_amp=0.012, fold_count=11)
    belt_pts = []
    for i in range(25):
        a = 2 * math.pi * i / 24
        belt_pts.append((math.cos(a) * 0.168, 0.004 + math.sin(a) * 0.130,
                         1.020 + math.sin(a * 2) * 0.003))
    tube("pants", "belt", belt_pts, 0.016, "Leather", W("hips"), sides=8,
         samples_per_span=2, flat=0.55)
    rounded_box("pants", "buckle", (0, -0.136, 1.020), (0.052, 0.014, 0.040),
                "Metal", W("hips"), bevel=0.005)
    rounded_box("pants", "buckle_hole", (0, -0.144, 1.020),
                (0.034, 0.006, 0.022), "Leather", W("hips"), bevel=0.003)
    # Belt loops and a hanging strap end.
    for a_deg in (-55, -25, 25, 55, 130, 230):
        a = math.radians(a_deg)
        x = math.cos(a) * 0.166
        y = 0.004 + math.sin(a) * 0.128
        rounded_box("pants", "belt_loop", (x, y, 1.022), (0.020, 0.012, 0.058),
                    "Leather", W("hips"), rot=(0, 0, a + math.pi / 2),
                    bevel=0.004)
    tube("pants", "belt_strap",
         [(0.030, -0.132, 1.012), (0.052, -0.140, 0.940),
          (0.046, -0.132, 0.868)],
         0.011, "Leather", W("strap"), sides=7, samples_per_span=6, flat=0.45)
    # Drawstring at the front.
    for sx in (1, -1):
        tube("pants", "drawstring",
             [(sx * 0.016, -0.124, 1.045), (sx * 0.030, -0.140, 0.985),
              (sx * 0.024, -0.136, 0.928)],
             0.0045, "Leather", W("strap"), sides=6, samples_per_span=6)
        ellipsoid("pants", "drawstring_knot", (sx * 0.024, -0.136, 0.922),
                  (0.008, 0.008, 0.010), "Leather", W("strap"),
                  seg=10, rings=8)
    # Cropped legs with folds, seams and torn cuffs below the knee.
    for side, sx in (("L", 1), ("R", -1)):
        def leg_weights(p, side=side):
            shin = clamp((0.56 - p.z) * 3.2, 0.0, 0.85)
            return blend_w([("thigh." + side, 1.0), ("shin." + side, shin)])
        lathe("pants", "pants_leg." + side, (sx * 0.098, 0.002, 0),
              [(0.058, 0.385), (0.063, 0.440), (0.071, 0.520),
               (0.082, 0.640), (0.089, 0.780), (0.092, 0.900),
               (0.090, 0.965)],
              "Cloth", leg_weights, sides=24, ellipse=(1.0, 0.92),
              fold_amp=0.045, fold_count=7, torn=0.028)
        # Outer seam stitching line.
        seam = [(sx * 0.196, 0.006, 0.940), (sx * 0.192, 0.004, 0.720),
                (sx * 0.180, 0.002, 0.540), (sx * 0.168, 0.002, 0.415)]
        tube("pants", "seam." + side, seam, 0.0035, "Leather", leg_weights,
             sides=5, samples_per_span=6)
        # Knee patch.
        rounded_box("pants", "knee_patch." + side, (sx * 0.100, -0.066, 0.525),
                    (0.070, 0.012, 0.086), "Leather", leg_weights,
                    rot=(0.06, 0, sx * 0.05), bevel=0.005)
        # Pocket outline on the front thigh.
        pocket = [(sx * 0.055, -0.088, 0.955), (sx * 0.120, -0.080, 0.930),
                  (sx * 0.148, -0.052, 0.862)]
        tube("pants", "pocket." + side, pocket, 0.004, "Leather",
             leg_weights, sides=5, samples_per_span=6)
    # Pouch on the left hip with flap and toggle.
    rounded_box("pants", "pouch", (0.178, -0.020, 0.905),
                (0.052, 0.096, 0.118), "Leather", W("pouch"),
                rot=(0.05, 0.10, -0.08), bevel=0.014)
    rounded_box("pants", "pouch_flap", (0.184, -0.020, 0.968),
                (0.056, 0.102, 0.040), "Leather", W("pouch"),
                rot=(0.05, 0.10, -0.08), bevel=0.012)
    tube("pants", "pouch_strap",
         [(0.150, -0.010, 1.020), (0.182, -0.016, 0.972)],
         0.009, "Leather", W("pouch"), sides=7, samples_per_span=4, flat=0.5)
    ellipsoid("pants", "pouch_toggle", (0.212, -0.020, 0.928),
              (0.010, 0.014, 0.018), "Wood", W("pouch"), seg=10, rings=8)

# -------------------------------------------------------------------- staff
# Held in the right hand. Weighted rigidly to hand.R so casts carry it.

STAFF_POINTS = [
    (-0.270, 0.030, 0.045),
    (-0.292, 0.006, 0.420),
    (-0.318, -0.028, 0.800),
    (-0.330, -0.046, 1.060),
    (-0.352, -0.072, 1.420),
    (-0.378, -0.108, 1.700),
    (-0.398, -0.150, 1.860),
    (-0.402, -0.198, 1.945),
    (-0.372, -0.238, 1.972),
    (-0.330, -0.232, 1.918),
]

STAFF_GRIP_Z = 0.88
STAFF_Z_SCALE = 0.86

def staff_z(z):
    """Shorten the staff around the grip so the crystal stays readable
    without towering over the skeleton in third person view."""
    return STAFF_GRIP_Z + (z - STAFF_GRIP_Z) * STAFF_Z_SCALE

def staff_point(p):
    q = v3(p)
    q.z = staff_z(q.z)
    return q

def staff_point_at_z(z):
    pts = [staff_point(p) for p in STAFF_POINTS]
    target = staff_z(z)
    for a, b in zip(pts, pts[1:]):
        if a.z <= target <= b.z:
            t = (target - a.z) / max(1e-6, b.z - a.z)
            return a.lerp(b, t)
    return pts[-1]

def build_staff():
    w = W("hand.R")
    tube("staff", "staff_shaft", [tuple(staff_point(p)) for p in STAFF_POINTS], (0.0215, 0.0135), "Wood", w,
         sides=11, samples_per_span=7,
         radius_fn=lambda t: 1.0 + 0.10 * math.sin(t * 22.0))
    # Root flare and metal butt cap.
    tube("staff", "staff_butt", [tuple(staff_point((-0.266, 0.036, 0.010))), tuple(staff_point((-0.270, 0.030, 0.085)))],
         (0.013, 0.022), "Metal", w, sides=11, samples_per_span=3)
    # Wood knots.
    for z, ang in ((0.55, 0.8), (1.18, 2.4), (1.58, 4.2)):
        c = staff_point_at_z(z)
        off = Vector((math.cos(ang) * 0.017, math.sin(ang) * 0.017, 0))
        ellipsoid("staff", "staff_knot", tuple(c + off),
                  (0.011, 0.011, 0.016), "Wood", w, seg=10, rings=8)
    # Leather grip wraps.
    for i in range(7):
        z = 0.735 + i * 0.034
        c = staff_point_at_z(z)
        ring = []
        for k in range(13):
            a = 2 * math.pi * k / 12
            ring.append((c.x + math.cos(a) * 0.0215,
                         c.y + math.sin(a) * 0.0215,
                         staff_z(z) + math.sin(a) * 0.004))
        tube("staff", "grip_wrap", ring, 0.0052, "Leather", w, sides=6,
             samples_per_span=2)
    # Binding wraps under the crystal and a rune band.
    for i in range(4):
        z = 1.690 + i * 0.030
        c = staff_point_at_z(z)
        ring = []
        for k in range(13):
            a = 2 * math.pi * k / 12
            ring.append((c.x + math.cos(a) * 0.0185,
                         c.y + math.sin(a) * 0.0185, staff_z(z)))
        tube("staff", "binding_wrap", ring, 0.0046, "Leather", w, sides=6,
             samples_per_span=2)
    c = staff_point_at_z(1.660)
    ring = []
    for k in range(17):
        a = 2 * math.pi * k / 16
        ring.append((c.x + math.cos(a) * 0.0195, c.y + math.sin(a) * 0.0195,
                     staff_z(1.660)))
    tube("staff", "rune_band", ring, 0.0038, "Crystal", w, sides=6,
         samples_per_span=2)
    # Crystal cradled in the crook: elongated octahedron with prongs.
    cc = staff_point((-0.378, -0.196, 1.905))
    verts, faces = [], []
    top = cc + Vector((0.004, -0.010, 0.085))
    bottom = cc + Vector((-0.002, 0.006, -0.070))
    verts += [top, bottom]
    for k in range(6):
        a = 2 * math.pi * k / 6 + 0.4
        verts.append(cc + Vector((math.cos(a) * 0.030,
                                  math.sin(a) * 0.030, 0.004)))
    for k in range(6):
        a = 2 + k
        b = 2 + (k + 1) % 6
        faces.append((0, b, a))
        faces.append((1, a, b))
    uvs = [(0.5, 1.0), (0.5, 0.0)] + [(k / 6, 0.5) for k in range(6)]
    add_part("staff", "crystal", verts, faces, "Crystal", w, uvs,
             smooth_shading=False)
    for ang in (0.6, 2.5, 4.4):
        base = staff_point_at_z(1.815)
        tip = cc + Vector((math.cos(ang) * 0.034, math.sin(ang) * 0.034,
                           -0.018))
        mid = base.lerp(tip, 0.55) + Vector((math.cos(ang) * 0.020,
                                             math.sin(ang) * 0.020, 0.01))
        tube("staff", "crystal_prong", [tuple(base), tuple(mid), tuple(tip)],
             (0.009, 0.0035), "Wood", w, sides=7, samples_per_span=5)
    # Small hanging charm stones on a cord.
    cord_top = staff_point_at_z(1.640)
    tube("staff", "charm_cord",
         [tuple(cord_top), tuple(staff_point((-0.322, -0.118, 1.540))), tuple(staff_point((-0.318, -0.112, 1.462)))],
         0.0028, "Leather", W("charm"), sides=5, samples_per_span=6)
    ellipsoid("staff", "charm_stone", tuple(staff_point((-0.318, -0.112, 1.438))),
              (0.013, 0.010, 0.020), "Crystal", W("charm"), seg=10, rings=8)

# ----------------------------------------------------------------- armature

BONES = []  # (name, head, tail, parent)

def define_bones():
    BONES.clear()
    BONES.append(("root", (0, 0, 0), (0, 0, 0.18), None))
    BONES.append(("hips", J["hips"], (0, 0, 1.10), "root"))
    BONES.append(("spine", J["spine"], (0, 0, 1.24), "hips"))
    BONES.append(("chest", J["chest"], (0, 0, 1.42), "spine"))
    BONES.append(("neck", J["neck"], (0, -0.005, 1.52), "chest"))
    BONES.append(("head", J["head"], (0, -0.01, 1.72), "neck"))
    BONES.append(("jaw", (0, 0.025, 1.555), (0, -0.085, 1.475), "head"))
    for side in ("L", "R"):
        BONES.append(("clavicle." + side, J["clavicle." + side],
                      J["shoulder." + side], "chest"))
        BONES.append(("upper_arm." + side, J["shoulder." + side],
                      J["elbow." + side], "clavicle." + side))
        BONES.append(("forearm." + side, J["elbow." + side],
                      J["wrist." + side], "upper_arm." + side))
        BONES.append(("hand." + side, J["wrist." + side],
                      J["handtip." + side], "forearm." + side))
        pts = finger_points(side)
        for name, _bx, _by, segs, _r in FINGERS + [THUMB]:
            p = pts[name]
            if name == "thumb":
                BONES.append(("finger_thumb_1." + side, tuple(p[0]),
                              tuple(p[1]), "hand." + side))
                BONES.append(("finger_thumb_2." + side, tuple(p[1]),
                              tuple(p[2]), "finger_thumb_1." + side))
            else:
                BONES.append(("finger_%s_1." % name + side, tuple(p[0]),
                              tuple(p[2]), "hand." + side))
                BONES.append(("finger_%s_2." % name + side, tuple(p[2]),
                              tuple(p[3]), "finger_%s_1." % name + side))
        BONES.append(("thigh." + side, J["hip." + side], J["knee." + side],
                      "hips"))
        BONES.append(("shin." + side, J["knee." + side],
                      J["ankle." + side], "thigh." + side))
        BONES.append(("foot." + side, J["ankle." + side],
                      J["toebase." + side], "shin." + side))
        BONES.append(("toe." + side, J["toebase." + side],
                      J["toetip." + side], "foot." + side))
    # Secondary bones. Each head sits at the anchor the part hangs from
    # (cord top, pouch strap top, belt front) and the tail points down
    # the hanging part, so a small local rotation swings the free end.
    # Local X rotation swings the tip forward and back, local Z swings
    # it side to side.
    BONES.append(("charm", tuple(staff_point_at_z(1.640)),
                  tuple(staff_point((-0.318, -0.112, 1.438))), "hand.R"))
    BONES.append(("pouch", (0.150, -0.010, 1.020),
                  (0.178, -0.020, 0.875), "hips"))
    BONES.append(("strap", (0.0, -0.130, 1.035),
                  (0.040, -0.136, 0.865), "hips"))

SECONDARY_BONES = ("charm", "pouch", "strap")

def build_armature():
    define_bones()
    arm_data = bpy.data.armatures.new("SkeletonRig")
    arm = bpy.data.objects.new("SkeletonRig", arm_data)
    bpy.context.collection.objects.link(arm)
    bpy.context.view_layer.objects.active = arm
    arm.select_set(True)
    bpy.ops.object.mode_set(mode="EDIT")
    for name, head, tail, parent in BONES:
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

def join_parts(bucket, name, armature):
    objs = PARTS[bucket]
    bpy.ops.object.select_all(action="DESELECT")
    for obj in objs:
        obj.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]
    bpy.ops.object.join()
    joined = bpy.context.active_object
    joined.name = name
    joined.data.name = name
    # Normalize weights so every vertex sums to one.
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
# into a desired world matrix per bone, using two bone IK for arms and legs.
# This bakes weight shift, counter rotation and foot trajectories into clips.

ARM_L1 = (v3(J["elbow.L"]) - v3(J["shoulder.L"])).length
ARM_L2 = (v3(J["wrist.L"]) - v3(J["elbow.L"])).length
LEG_L1 = (v3(J["knee.L"]) - v3(J["hip.L"])).length
LEG_L2 = (v3(J["ankle.L"]) - v3(J["knee.L"])).length

def base_pose():
    p = {
        "hips_pos": (0, 0, 0.98), "hips_rot": (0, 0, 0),
        "spine_rot": (0, 0, 0), "chest_rot": (0, 0, 0),
        "neck_rot": (0, 0, 0), "head_rot": (0, 0, 0),
        "jaw": 0.03, "shrug": 0.0,
        "curl_L": 0.25, "curl_R": 0.88,
        "charm_rot": (0, 0, 0), "pouch_rot": (0, 0, 0),
        "strap_rot": (0, 0, 0),
    }
    for side, sx in (("L", 1), ("R", -1)):
        p["hand_" + side] = J["wrist." + side]
        tip = v3(J["handtip." + side])
        wrist = v3(J["wrist." + side])
        p["hand_dir_" + side] = tuple((tip - wrist).normalized())
        p["palm_back_" + side] = (sx * 0.21, 0.97, -0.14)
        p["elbow_pole_" + side] = (sx * 0.55, 0.85, -0.25)
        p["foot_" + side] = J["ankle." + side]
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

def solve_pose(p):
    out = {}
    out["root"] = Matrix.Identity(4)
    hips_pos = v3(p["hips_pos"])
    q_hips = Euler(p["hips_rot"]).to_quaternion()
    hips_m = Matrix.Translation(hips_pos) @ q_hips.to_matrix().to_4x4()
    # Torso chain.
    chain = [("hips", hips_pos, q_hips, Vector((0, 0, 0.10))),
             ]
    pos, quat = hips_pos, q_hips
    joints = {"hips": hips_pos}
    quats = {"hips": q_hips}
    for name, offset, rot_key in (
            ("spine", Vector((0, 0, 0.10)), "spine_rot"),
            ("chest", Vector((0, 0, 0.14)), "chest_rot"),
            ("neck", Vector((0, 0, 0.18)), "neck_rot"),
            ("head", Vector((0, -0.005, 0.10)), "head_rot")):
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
    # Jaw.
    head_m = Matrix.Translation(joints["head"]) @ quats["head"].to_matrix().to_4x4()
    jaw_head = head_m @ Vector((0, 0.030, 0.055))
    chin_local = Vector((0, -0.110, -0.080))
    chin_local = Matrix.Rotation(p["jaw"], 3, "X") @ chin_local
    chin = head_m @ (Vector((0, 0.030, 0.055)) + chin_local)
    jaw_z = quats["head"] @ (Matrix.Rotation(p["jaw"], 3, "X")
                             @ Vector((0, 0.59, -0.81)))
    out["jaw"] = basis_matrix(jaw_head, chin - jaw_head, jaw_z)
    chest_m = Matrix.Translation(joints["chest"]) @ quats["chest"].to_matrix().to_4x4()
    for side, sx in (("L", 1), ("R", -1)):
        # Clavicle and arm.
        clav_head = chest_m @ Vector((sx * 0.035, -0.015, 0.205))
        shoulder = chest_m @ Vector((sx * 0.20, 0.0, 0.18 + p["shrug"]))
        out["clavicle." + side] = basis_matrix(
            clav_head, shoulder - clav_head, Vector((0, 0, 1)))
        wrist = v3(p["hand_" + side])
        elbow, wrist = ik_joint(shoulder, wrist, ARM_L1, ARM_L2,
                                p["elbow_pole_" + side])
        pole = p["elbow_pole_" + side]
        # A pose may give a separate basis reference when the IK pole runs
        # nearly parallel to the arm, which would flip the bone basis
        # between keys and whip the hand and staff during interpolation.
        pole_basis = p.get("pole_basis_" + side, pole)
        out["upper_arm." + side] = basis_matrix(
            shoulder, elbow - shoulder, pole_basis)
        out["forearm." + side] = basis_matrix(
            elbow, wrist - elbow, pole_basis)
        hand_m = basis_matrix(wrist, p["hand_dir_" + side],
                              p["palm_back_" + side])
        out["hand." + side] = hand_m
        # Fingers follow the hand basis with a curl amount.
        pts = finger_points(side, curl=p["curl_" + side], basis=hand_m)
        hand_z = hand_m.col[2].xyz
        for name, _bx, _by, segs, _r in FINGERS + [THUMB]:
            fp = pts[name]
            if name == "thumb":
                out["finger_thumb_1." + side] = basis_matrix(
                    fp[0], fp[1] - fp[0], hand_z)
                out["finger_thumb_2." + side] = basis_matrix(
                    fp[1], fp[2] - fp[1], hand_z)
            else:
                out["finger_%s_1." % name + side] = basis_matrix(
                    fp[0], fp[2] - fp[0], hand_z)
                out["finger_%s_2." % name + side] = basis_matrix(
                    fp[2], fp[3] - fp[2], hand_z)
        # Leg.
        hip_joint = hips_m @ Vector((sx * 0.095, 0, -0.03))
        ankle = v3(p["foot_" + side])
        knee, ankle = ik_joint(hip_joint, ankle, LEG_L1, LEG_L2,
                               (sx * 0.06, -1.0, 0.12))
        back = Vector((sx * 0.05, 1.0, -0.08))
        out["thigh." + side] = basis_matrix(hip_joint, knee - hip_joint, back)
        out["shin." + side] = basis_matrix(knee, ankle - knee, back)
        foot_q = (Quaternion((0, 0, 1), p["foot_yaw_" + side])
                  @ Quaternion((1, 0, 0), p["foot_pitch_" + side]))
        toe_base = ankle + foot_q @ Vector((0, -0.115, -0.050))
        toe_q = foot_q @ Quaternion((1, 0, 0), -p["toe_bend_" + side])
        toe_tip = toe_base + toe_q @ Vector((0, -0.070, -0.015))
        out["foot." + side] = basis_matrix(ankle, toe_base - ankle,
                                           foot_q @ Vector((0, 0.35, -1)))
        out["toe." + side] = basis_matrix(toe_base, toe_tip - toe_base,
                                          toe_q @ Vector((0, 0.25, -1)))
    return out

def apply_pose(armature, desired, pose=None):
    rest = {name: armature.data.bones[name].matrix_local
            for name, _h, _t, _p in BONES}
    parents = {name: parent for name, _h, _t, parent in BONES}
    for name, _h, _t, parent in BONES:
        pb = armature.pose.bones[name]
        if name in SECONDARY_BONES:
            # Secondary bones are pure local rotations about their anchor
            # head. The parent bone carries them, the pose rotation is
            # the lag, so no desired world matrix is needed.
            rot = (pose or {}).get(name + "_rot", (0, 0, 0))
            pb.rotation_quaternion = Euler(rot).to_quaternion()
            pb.location = (0, 0, 0)
            continue
        if parent:
            frame = desired[parent] @ rest[parent].inverted() @ rest[name]
        else:
            frame = rest[name]
        pb.matrix_basis = frame.inverted() @ desired[name]

def keyframe_pose(armature, frame, prev_quats):
    for name, _h, _t, _p in BONES:
        pb = armature.pose.bones[name]
        q = pb.rotation_quaternion.copy()
        if name in prev_quats and q.dot(prev_quats[name]) < 0:
            pb.rotation_quaternion = -q
            q = -q
        prev_quats[name] = q
        pb.keyframe_insert("rotation_quaternion", frame=frame)
        pb.keyframe_insert("location", frame=frame)

# -------------------------------------------------------------------- clips

def foot_cycle(s, stride, lift, stance_frac=0.62):
    """Returns (along, ankle_z, pitch, toe_bend). Along is forward offset."""
    s = s % 1.0
    if s < stance_frac:
        u = s / stance_frac
        along = lerp(stride / 2, -stride / 2, u)
        # Heel strike toe up, flat mid stance, heel rise at toe off.
        pitch = lerp(0.38, 0.0, smooth(clamp(u * 3, 0, 1))) \
            + lerp(0.0, -0.62, smooth(clamp((u - 0.62) * 2.6, 0, 1)))
        toe = lerp(0.05, 0.85, smooth(clamp((u - 0.60) * 2.5, 0, 1)))
        z = 0.095 + 0.028 * smooth(clamp((u - 0.62) * 2.6, 0, 1))
        return along, z, pitch, toe
    u = (s - stance_frac) / (1 - stance_frac)
    along = lerp(-stride / 2, stride / 2, smoother(u))
    z = 0.095 + lift * (math.sin(math.pi * u) ** 0.85)
    pitch = lerp(-0.45, 0.34, smooth(u))
    toe = lerp(0.7, 0.08, smooth(u))
    return along, z, pitch, toe

def gait_pose(phase, mode="walk"):
    p = base_pose()
    two_pi = 2 * math.pi
    if mode == "dash":
        stride, lift, stance = 0.74, 0.17, 0.42
    elif mode == "back":
        stride, lift, stance = 0.44, 0.075, 0.66
    elif mode in ("strafeL", "strafeR"):
        stride, lift, stance = 0.50, 0.085, 0.60
    else:
        stride, lift, stance = 0.54, 0.105, 0.62
    bob = 0.020 * math.sin(two_pi * phase * 2 + 0.6)
    if mode in ("strafeL", "strafeR"):
        m = 1 if mode == "strafeL" else -1
        lead = "L" if m > 0 else "R"
        trail = "R" if m > 0 else "L"
        for side, off, center, ystag in ((lead, 0.0, 0.155, -0.035),
                                         (trail, 0.5, -0.155, 0.045)):
            along, z, pitch, toe = foot_cycle(phase + off, stride, lift, stance)
            sx = 1 if side == "L" else -1
            p["foot_" + side] = (m * (center + along * 0.52), ystag, z)
            p["foot_yaw_" + side] = m * 0.58 + sx * 0.05
            p["foot_pitch_" + side] = pitch * 0.55
            p["toe_bend_" + side] = toe * 0.7
        p["hips_pos"] = (m * 0.018 * math.sin(two_pi * phase), 0,
                         0.948 + bob * 0.7)
        p["hips_rot"] = (-0.07, m * 0.13, m * 0.10)
        p["chest_rot"] = (-0.04, m * 0.05, m * 0.20)
        p["head_rot"] = (0.05, 0, -m * 0.16)
        swing = 0.10 * math.cos(two_pi * phase)
        p["hand_L"] = (0.345, -0.02 + swing, 0.905 + bob)
        p["hand_R"] = (-0.330, -0.05 - swing * 0.6, 0.915 + bob)
        p["jaw"] = 0.05
        lag = math.sin(two_pi * phase - 1.1)
        p["charm_rot"] = (0.14 * math.sin(two_pi * phase - 1.0), 0,
                          -m * 0.16 + 0.10 * lag)
        p["pouch_rot"] = (0.08 * math.sin(two_pi * phase * 2 - 1.2), 0,
                          -m * 0.14 + 0.12 * lag)
        p["strap_rot"] = (0.12 * math.sin(two_pi * phase * 2 - 1.4), 0,
                          -m * 0.10 + 0.09 * lag)
        return p
    for side, off in (("L", 0.0), ("R", 0.5)):
        along, z, pitch, toe = foot_cycle(phase + off, stride, lift, stance)
        sx = 1 if side == "L" else -1
        if mode == "back":
            along = -along
            pitch = pitch * 0.5 - 0.42
            toe = toe * 0.6
        p["foot_" + side] = (sx * 0.108, -along, z)
        p["foot_yaw_" + side] = sx * (0.10 if mode == "dash" else 0.06)
        p["foot_pitch_" + side] = pitch
        p["toe_bend_" + side] = toe
    sway = math.sin(two_pi * phase)
    if mode == "dash":
        p["hips_pos"] = (0.012 * sway, -0.02, 0.888 + bob * 0.8)
        p["hips_rot"] = (-0.40, 0.05 * sway, 0.13 * sway)
        p["chest_rot"] = (-0.14, 0, -0.16 * sway)
        p["head_rot"] = (0.34, 0, 0.05 * sway)
        p["hand_L"] = (0.330, 0.30, 0.960 + bob)
        p["hand_R"] = (-0.335, 0.26, 0.940 + bob)
        p["hand_dir_L"] = (0.15, 0.75, -0.62)
        p["curl_L"] = 0.75
        p["jaw"] = 0.14
    elif mode == "back":
        p["hips_pos"] = (0.020 * sway, 0.01, 0.952 + bob * 0.8)
        p["hips_rot"] = (-0.17, 0.055 * sway, 0.10 * sway)
        p["chest_rot"] = (-0.08, 0, -0.13 * sway)
        p["head_rot"] = (0.10, 0, 0.05 * sway)
        arm = 0.17 * math.cos(two_pi * phase)
        p["hand_L"] = (0.325, -0.02 - arm, 0.900 + bob)
        p["hand_R"] = (-0.328, -0.04 + arm * 0.45, 0.910 + bob)
        p["jaw"] = 0.06
    else:
        p["hips_pos"] = (0.022 * sway, 0, 0.940 + bob)
        p["hips_rot"] = (-0.075, 0.060 * sway, 0.20 * sway)
        p["chest_rot"] = (-0.045, -0.02 * sway, -0.17 * sway)
        p["head_rot"] = (0.045, 0.015 * sway, 0.055 * sway)
        p["neck_rot"] = (0, 0, 0.03 * sway)
        arm = 0.165 * math.cos(two_pi * phase)
        p["hand_L"] = (0.325, -0.015 + arm, 0.888 + bob * 0.8)
        p["hand_R"] = (-0.328, -0.040 - arm * 0.38, 0.905 + bob * 0.8)
        p["jaw"] = 0.04 + 0.02 * math.sin(two_pi * phase * 2)
    p["shrug"] = 0.006 * math.sin(two_pi * phase * 2)
    amp = 1.5 if mode == "dash" else 1.0
    p["charm_rot"] = (0.20 * amp * math.sin(two_pi * phase - 1.0), 0,
                      0.12 * amp * math.sin(two_pi * phase - 1.3))
    p["pouch_rot"] = (0.10 * amp * math.sin(two_pi * phase * 2 - 1.2), 0,
                      0.16 * amp * math.sin(two_pi * phase - 1.1))
    p["strap_rot"] = (0.14 * amp * math.sin(two_pi * phase * 2 - 1.4), 0,
                      0.11 * amp * math.sin(two_pi * phase - 1.2))
    return p

# ---------------------------------------------------------- human gait
# Walk and Run are keyed by gait phase instead of a joint sine. For each
# foot, s is the foot cycle: s 0 is initial contact, then foot flat,
# loading or absorption, midstance, heel rise, toe off, early swing heel
# recovery, mid swing passing, late swing knee extension, and a short
# retraction before the next contact. Ankle travel during stance is linear
# so the planted foot holds a constant ground speed in place. Swing travel
# uses Catmull keys so the foot accelerates, clears, extends, then pulls
# back before contact instead of slamming forward.
# Sign notes for this rig: forward is -Y, foot pitch positive is toes down
# (plantarflexion), toe bend positive lifts the toes at the toe joint, and
# torso rotation X positive leans the trunk forward.

def _catmull(p0, p1, p2, p3, u):
    u2 = u * u
    u3 = u2 * u
    return 0.5 * ((2.0 * p1) + (-p0 + p2) * u
                  + (2.0 * p0 - 5.0 * p1 + 4.0 * p2 - p3) * u2
                  + (-p0 + 3.0 * p1 - 3.0 * p2 + p3) * u3)

def periodic_keys(keys, s):
    """Catmull interpolation over (phase, value) keys wrapping at 1."""
    s = s % 1.0
    n = len(keys)
    for i in range(n):
        s1 = keys[i][0]
        s2 = keys[(i + 1) % n][0]
        span = (s2 - s1) % 1.0
        rel = (s - s1) % 1.0
        if rel <= span or i == n - 1:
            u = rel / span if span > 1e-6 else 0.0
            return _catmull(keys[(i - 1) % n][1], keys[i][1],
                            keys[(i + 1) % n][1], keys[(i + 2) % n][1], u)
    return keys[0][1]

def swing_keys(keys, s):
    """Catmull interpolation over non wrapping (phase, value) keys."""
    if s <= keys[0][0]:
        return keys[0][1]
    if s >= keys[-1][0]:
        return keys[-1][1]
    for i in range(len(keys) - 1):
        s1, v1 = keys[i]
        s2, v2 = keys[i + 1]
        if s1 <= s <= s2:
            p0 = keys[i - 1][1] if i > 0 else v1 - (v2 - v1)
            p3 = keys[i + 2][1] if i + 2 < len(keys) else v2 + (v2 - v1)
            return _catmull(p0, v1, v2, p3, (s - s1) / (s2 - s1))
    return keys[-1][1]

# Per foot keys: (s, ankle z, foot pitch, toe bend). Pitch and toe bend in
# radians. Walk contact is a heel strike with the toes held up, the foot
# flattens, the shin rolls over a planted foot, the heel rises, and the
# toes stay down through toe off. Run contact is midfoot, absorption drops
# the ankle, then heel rise and a strong plantarflexed toe off launch the
# heel recovery.
WALK_FOOT_KEYS = [
    (0.00, 0.112, -0.30, 0.04),   # heel strike
    (0.07, 0.096, -0.02, 0.05),   # foot flat
    (0.18, 0.094, 0.04, 0.06),    # loading, knee flexion peak
    (0.31, 0.098, 0.02, 0.08),    # midstance
    (0.42, 0.104, 0.22, 0.32),    # heel rise begins
    (0.52, 0.132, 0.55, 0.62),    # terminal stance
    (0.62, 0.200, 1.05, 0.90),    # toe off
    (0.68, 0.190, 0.75, 0.55),    # early swing, toe clearance
    (0.76, 0.210, 0.10, 0.24),    # mid swing passing
    (0.84, 0.215, -0.12, 0.10),   # late swing, knee extending
    (0.92, 0.170, -0.28, 0.05),   # terminal swing
    (0.97, 0.128, -0.32, 0.04),   # retraction before strike
]
WALK_SWING_ALONG = [
    (0.62, -0.355), (0.68, -0.315), (0.76, -0.140), (0.84, 0.080),
    (0.92, 0.270), (0.97, 0.335), (1.00, 0.335),
]
RUN_FOOT_KEYS = [
    (0.00, 0.130, -0.06, 0.08),   # midfoot contact
    (0.045, 0.104, 0.02, 0.10),   # foot flat
    (0.11, 0.097, 0.06, 0.14),    # absorption
    (0.17, 0.098, 0.10, 0.20),    # midstance
    (0.245, 0.118, 0.38, 0.50),   # heel rise
    (0.30, 0.175, 0.70, 0.72),    # terminal stance
    (0.34, 0.270, 1.05, 0.88),    # toe off
    (0.42, 0.320, 0.60, 0.55),    # early swing heel recovery
    (0.52, 0.400, 0.35, 0.20),    # mid swing passing, knee folded
    (0.64, 0.340, 0.15, 0.10),    # thigh drive, shin still folded
    (0.76, 0.280, -0.02, 0.08),   # knee extension
    (0.89, 0.200, -0.14, 0.07),   # terminal swing
    (0.955, 0.150, -0.10, 0.07),  # retraction
]
RUN_SWING_ALONG = [
    (0.34, -0.520), (0.42, -0.460), (0.52, -0.250), (0.64, 0.120),
    (0.76, 0.320), (0.89, 0.420), (0.955, 0.400), (1.00, 0.360),
]
WALK_HIPS_Z = [
    (0.00, 0.950), (0.08, 0.936), (0.16, 0.948), (0.26, 0.968),
    (0.38, 0.962), (0.50, 0.950), (0.58, 0.936), (0.66, 0.948),
    (0.76, 0.968), (0.88, 0.962),
]
RUN_HIPS_Z = [
    (0.00, 0.920), (0.085, 0.900), (0.17, 0.898), (0.255, 0.915),
    (0.34, 0.945), (0.42, 0.978), (0.50, 0.920), (0.585, 0.900),
    (0.67, 0.898), (0.755, 0.915), (0.84, 0.945), (0.92, 0.978),
]

def human_foot(s, mode):
    """Returns (along, ankle_z, pitch, toe_bend) for one foot cycle."""
    s = s % 1.0
    if mode == "run":
        stance, touch, toeoff = 0.34, 0.360, -0.520
        keys, swing = RUN_FOOT_KEYS, RUN_SWING_ALONG
    else:
        stance, touch, toeoff = 0.62, 0.335, -0.355
        keys, swing = WALK_FOOT_KEYS, WALK_SWING_ALONG
    if s < stance:
        along = lerp(touch, toeoff, s / stance)
    else:
        along = swing_keys(swing, s)
    z = periodic_keys([(k[0], k[1]) for k in keys], s)
    pitch = periodic_keys([(k[0], k[2]) for k in keys], s)
    toe = periodic_keys([(k[0], k[3]) for k in keys], s)
    return along, z, pitch, toe

def _rot_x(vec, ang):
    return tuple(Matrix.Rotation(ang, 3, "X") @ v3(vec))

def _rot_y(vec, ang):
    return tuple(Matrix.Rotation(ang, 3, "Y") @ v3(vec))

def human_gait_pose(phase, mode="walk"):
    p = base_pose()
    run = mode == "run"
    two_pi = 2 * math.pi
    c1 = math.cos(two_pi * phase)          # 1 at left contact
    s1 = math.sin(two_pi * phase)
    c2 = math.cos(two_pi * phase * 2)      # 1 at each contact
    # Feet. Left contact at phase 0, right contact at phase 0.5, so Walk
    # and Run share phase when game code blends between them.
    for side, off in (("L", 0.0), ("R", 0.5)):
        sx = 1 if side == "L" else -1
        s = (phase + off) % 1.0
        along, z, pitch, toe = human_foot(s, mode)
        width = 0.096 if run else 0.106
        p["foot_" + side] = (sx * width, -along, z)
        yaw = 0.045 if run else 0.07 + 0.02 * math.cos(two_pi * (s - 0.1))
        p["foot_yaw_" + side] = sx * yaw
        p["foot_pitch_" + side] = pitch
        p["toe_bend_" + side] = toe
    if run:
        # Vertical travel: absorption low at midstance, launch at toe off,
        # flight peak between toe off and the next contact.
        hips_z = periodic_keys(RUN_HIPS_Z, phase)
        p["hips_pos"] = (0.014 * math.sin(two_pi * (phase - 0.03)), 0, hips_z)
        # Pelvis yaw peaks at contact with the striking side forward, roll
        # drops the swing side, pitch leans the trunk into the run.
        p["hips_rot"] = (0.14 + 0.025 * c2, -0.09 * s1, -0.16 * c1)
        p["spine_rot"] = (0.04, 0.03 * s1,
                          0.07 * math.cos(two_pi * (phase - 0.03)))
        # Shoulders counter rotate against the pelvis with a small lag.
        p["chest_rot"] = (0.07, -0.04 * s1,
                          0.22 * math.cos(two_pi * (phase - 0.04)))
        p["neck_rot"] = (-0.06 - 0.02 * c2, 0.02 * s1, -0.06 * c1)
        p["head_rot"] = (-0.14, 0.03 * s1,
                         -0.05 * math.cos(two_pi * (phase - 0.05)))
        # Arms drive opposite the same side leg, elbows bent, hands rising
        # in front and dropping behind. The staff hand swings less and the
        # staff pitches with a lag so it trails the hand.
        p["hand_L"] = (0.295, -0.02 + 0.27 * math.cos(two_pi * (phase - 0.02)),
                       1.02 - 0.04 * c1 + 0.012 * math.sin(two_pi * phase * 2))
        p["hand_R"] = (-0.305,
                       -0.03 - 0.19 * math.cos(two_pi * (phase - 0.03)),
                       1.01 - 0.03 * c1)
        p["elbow_pole_L"] = (0.70, 1.00 + 0.25 * c1, -0.45)
        p["elbow_pole_R"] = (-0.70, 1.00 - 0.20 * c1, -0.45)
        p["pole_basis_L"] = (1.0, 0.0, 0.15)
        p["pole_basis_R"] = (-1.0, 0.0, 0.15)
        hand_pitch = 0.35 * c1 - 0.10
        p["hand_dir_L"] = _rot_x(p["hand_dir_L"], hand_pitch)
        p["palm_back_L"] = _rot_x(p["palm_back_L"], hand_pitch)
        staff_lag = 0.22 * math.sin(two_pi * (phase - 0.04))
        p["hand_dir_R"] = _rot_x(p["hand_dir_R"], staff_lag)
        p["palm_back_R"] = _rot_x(p["palm_back_R"], staff_lag)
        p["curl_L"] = 0.42 + 0.04 * c1
        p["curl_R"] = 0.90
        p["jaw"] = 0.12 + 0.04 * math.sin(two_pi * phase * 2)
        p["shrug"] = 0.010 * math.sin(two_pi * phase * 2 + 0.6)
        p["charm_rot"] = (0.28 * math.sin(two_pi * phase - 1.0), 0,
                          0.16 * math.sin(two_pi * phase - 1.3))
        p["pouch_rot"] = (0.14 * math.sin(two_pi * phase * 2 - 1.2), 0,
                          0.22 * math.sin(two_pi * phase - 1.1))
        p["strap_rot"] = (0.19 * math.sin(two_pi * phase * 2 - 1.4), 0,
                          0.15 * math.sin(two_pi * phase - 1.2))
    else:
        # Walk vertical travel dips through loading after each heel
        # strike, rises over the stance leg at midstance, and settles
        # again in double support, with weight over the stance foot.
        hips_z = periodic_keys(WALK_HIPS_Z, phase)
        p["hips_pos"] = (0.021 * math.sin(two_pi * (phase - 0.05)), 0, hips_z)
        p["hips_rot"] = (0.07 + 0.015 * c2, -0.05 * s1, -0.095 * c1)
        p["spine_rot"] = (0.02, 0.02 * s1,
                          0.05 * math.cos(two_pi * (phase - 0.03)))
        p["chest_rot"] = (0.045, -0.025 * s1,
                          0.13 * math.cos(two_pi * (phase - 0.04)))
        p["neck_rot"] = (-0.02 - 0.01 * c2, 0.015 * s1, -0.04 * c1)
        p["head_rot"] = (-0.10, 0.02 * s1,
                         -0.035 * math.cos(two_pi * (phase - 0.05)))
        p["hand_L"] = (0.325, -0.01 + 0.155 * math.cos(two_pi * (phase - 0.02)),
                       0.895 - 0.015 * c1 + 0.008 * math.sin(two_pi * phase * 2))
        p["hand_R"] = (-0.322,
                       -0.035 - 0.105 * math.cos(two_pi * (phase - 0.03)),
                       0.905 - 0.010 * c1)
        p["elbow_pole_L"] = (0.55, 0.80 + 0.20 * c1, -0.30)
        p["elbow_pole_R"] = (-0.55, 0.80 - 0.16 * c1, -0.30)
        hand_pitch = 0.35 * c1 - 0.10
        p["hand_dir_L"] = _rot_x(p["hand_dir_L"], hand_pitch)
        p["palm_back_L"] = _rot_x(p["palm_back_L"], hand_pitch)
        staff_lag = 0.16 * math.sin(two_pi * (phase - 0.04))
        p["hand_dir_R"] = _rot_x(p["hand_dir_R"], staff_lag)
        p["palm_back_R"] = _rot_x(p["palm_back_R"], staff_lag)
        p["curl_L"] = 0.35 + 0.10 * c1
        p["curl_R"] = 0.88
        p["jaw"] = 0.05 + 0.015 * math.sin(two_pi * phase * 2)
        p["shrug"] = 0.006 * math.sin(two_pi * phase * 2 + 0.6)
        p["charm_rot"] = (0.19 * math.sin(two_pi * phase - 1.0), 0,
                          0.11 * math.sin(two_pi * phase - 1.3))
        p["pouch_rot"] = (0.09 * math.sin(two_pi * phase * 2 - 1.2), 0,
                          0.15 * math.sin(two_pi * phase - 1.1))
        p["strap_rot"] = (0.13 * math.sin(two_pi * phase * 2 - 1.4), 0,
                          0.10 * math.sin(two_pi * phase - 1.2))
    return p

def idle_pose(phase):
    p = base_pose()
    t = phase * 2 * math.pi
    breath = math.sin(t * 2)
    # Weight shifts slowly over the planted feet while the chest rises
    # and settles on the breath. Every term uses an integer loop
    # frequency, so phase 0 and phase 1 are the same pose and the loop
    # wraps with no snap. Head yaw is a two sine scan for the same
    # reason: a half frequency term pops about 7 degrees at the wrap.
    p["hips_pos"] = (0.024 * math.sin(t), 0.008 * math.sin(t + 0.9),
                     0.970 + 0.009 * breath)
    p["hips_rot"] = (-0.02 + 0.012 * breath, 0.050 * math.sin(t),
                     0.045 * math.sin(t))
    p["spine_rot"] = (-0.010 + 0.014 * breath, 0, -0.022 * math.sin(t))
    p["chest_rot"] = (-0.035 + 0.034 * breath, 0, -0.055 * math.sin(t))
    p["neck_rot"] = (0.025 * math.sin(t * 2 + 1), 0,
                     0.06 * math.sin(t + 0.7))
    p["head_rot"] = (0.05 + 0.05 * math.sin(t * 2 + 0.5), 0,
                     0.13 * math.sin(t + 0.4) + 0.05 * math.sin(t * 2 - 0.7))
    p["hand_L"] = (0.318 + 0.006 * math.sin(t - 0.4),
                   -0.030 + 0.022 * math.sin(t * 2),
                   0.888 + 0.010 * breath)
    p["hand_R"] = (-0.326 + 0.008 * math.sin(t - 0.5),
                   -0.042 + 0.012 * math.sin(t * 2 - 0.6),
                   0.902 + 0.016 * breath)
    # Staff sway: the hand direction pitches and rolls a little behind
    # the breath, so the crystal tip trails instead of standing rigid.
    staff_pitch = 0.045 * math.sin(t * 2 - 0.9)
    staff_roll = 0.035 * math.sin(t - 0.8)
    p["hand_dir_R"] = _rot_y(_rot_x(p["hand_dir_R"], staff_pitch),
                             staff_roll)
    p["palm_back_R"] = _rot_y(_rot_x(p["palm_back_R"], staff_pitch),
                              staff_roll)
    # Hanging parts lag the weight shift by about a quarter cycle.
    p["charm_rot"] = (0.16 * math.sin(t * 2 - 1.1), 0,
                      0.13 * math.sin(t - 0.9))
    p["pouch_rot"] = (0.07 * math.sin(t * 2 - 1.3), 0,
                      0.10 * math.sin(t - 1.2))
    p["strap_rot"] = (0.10 * math.sin(t * 2 - 1.5), 0,
                      0.08 * math.sin(t - 1.4))
    p["jaw"] = 0.035 + 0.025 * max(0.0, math.sin(t * 2 + 2.0))
    p["curl_L"] = 0.28 + 0.09 * math.sin(t * 2)
    p["shrug"] = 0.011 * breath
    return p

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

def cast_pose(phase):
    start = idle_pose(0.12)
    antic = base_pose()
    antic.update({
        "hips_pos": (0, 0.035, 0.915), "hips_rot": (-0.13, 0, -0.07),
        "chest_rot": (-0.08, 0, -0.26), "head_rot": (0.08, 0, 0.16),
        "hand_R": (-0.350, 0.170, 0.835), "hand_dir_R": (0.02, 0.18, -0.98),
        "hand_L": (0.265, -0.310, 1.060), "hand_dir_L": (0.1, -0.85, -0.35),
        "palm_back_L": (0.2, 0.3, 0.93), "curl_L": 0.55, "jaw": 0.10,
        "foot_L": (0.115, -0.16, 0.095), "foot_R": (-0.115, 0.17, 0.100),
        "foot_pitch_R": -0.35, "toe_bend_R": 0.6, "shrug": -0.01,
        "charm_rot": (-0.28, 0, 0.16), "pouch_rot": (-0.11, 0, -0.13),
        "strap_rot": (-0.15, 0, 0.10),
    })
    # Staff lags the cocked hand: tip trails forward as the hand pulls
    # back, then trails back through the thrust and overshoots in hold.
    antic["hand_dir_R"] = _rot_x(antic["hand_dir_R"], 0.09)
    antic["palm_back_R"] = _rot_x(antic["palm_back_R"], 0.09)
    thrust = base_pose()
    thrust.update({
        "hips_pos": (0, -0.040, 0.950), "hips_rot": (-0.16, 0, 0.11),
        "chest_rot": (-0.12, 0, 0.24), "head_rot": (-0.04, 0, -0.13),
        "hand_R": (-0.300, -0.405, 1.225), "hand_dir_R": (0.01, -0.08, -0.99),
        "palm_back_R": (-0.78, 0.58, -0.12),
        "hand_L": (0.345, 0.255, 0.925), "hand_dir_L": (0.15, 0.7, -0.65),
        "curl_L": 0.8, "jaw": 0.58,
        "foot_L": (0.115, -0.21, 0.095), "foot_R": (-0.115, 0.20, 0.105),
        "foot_pitch_R": -0.5, "toe_bend_R": 0.8, "shrug": 0.02,
        "charm_rot": (0.38, 0, -0.22), "pouch_rot": (0.17, 0, 0.15),
        "strap_rot": (0.24, 0, -0.13),
    })
    thrust["hand_dir_R"] = _rot_x(thrust["hand_dir_R"], -0.13)
    thrust["palm_back_R"] = _rot_x(thrust["palm_back_R"], -0.13)
    hold = dict(thrust)
    hold["hips_pos"] = (0, -0.045, 0.945)
    hold["hand_R"] = (-0.305, -0.385, 1.195)
    hold["jaw"] = 0.34
    hold["hand_dir_R"] = _rot_x(hold["hand_dir_R"], 0.17)
    hold["palm_back_R"] = _rot_x(hold["palm_back_R"], 0.17)
    hold["charm_rot"] = (-0.14, 0, 0.09)
    hold["pouch_rot"] = (-0.06, 0, -0.06)
    hold["strap_rot"] = (-0.09, 0, 0.06)
    return interp_keys([(0.0, start), (0.30, antic), (0.54, thrust),
                        (0.74, hold), (1.0, idle_pose(0.30))], phase)

def ward_pose(phase):
    p = base_pose()
    sway = math.sin(phase * 2 * math.pi)
    p.update({
        "hips_pos": (0.012 * sway, 0.02, 0.918),
        "hips_rot": (-0.14, 0.03 * sway, 0.14),
        "chest_rot": (-0.08, 0, 0.26),
        "head_rot": (0.14, 0, -0.12),
        "hand_R": (-0.135, -0.365, 1.025),
        "hand_dir_R": (0.60, 0.34, -0.72),
        "palm_back_R": (-0.55, 0.75, 0.35),
        "hand_L": (0.245, -0.395, 1.285),
        "hand_dir_L": (0.05, -0.25, 0.96),
        "palm_back_L": (0.05, 0.97, 0.25),
        "curl_L": 0.12, "jaw": 0.08,
        "foot_L": (0.145, -0.10, 0.095), "foot_R": (-0.145, 0.13, 0.098),
        "foot_yaw_L": 0.30, "foot_yaw_R": -0.35,
        "foot_pitch_R": -0.25, "toe_bend_R": 0.45,
    })
    lag = math.sin(phase * 2 * math.pi - 1.1)
    p["charm_rot"] = (0.12 * lag, 0, 0.10 * math.sin(
        phase * 2 * math.pi - 1.4))
    p["pouch_rot"] = (0.06 * lag, 0, 0.09 * lag)
    p["strap_rot"] = (0.09 * lag, 0, 0.07 * lag)
    return p

def hurt_pose(phase):
    start = idle_pose(0.2)
    hit = base_pose()
    hit.update({
        "hips_pos": (0.02, 0.075, 0.925), "hips_rot": (0.20, 0.06, -0.14),
        "chest_rot": (0.24, 0, -0.20), "head_rot": (0.38, 0, 0.18),
        "hand_L": (0.420, 0.115, 1.135), "hand_dir_L": (0.55, 0.3, 0.75),
        "hand_R": (-0.415, 0.095, 1.055), "hand_dir_R": (-0.4, 0.55, -0.72),
        "curl_L": 0.15, "jaw": 0.62,
        "foot_L": (0.125, 0.06, 0.095), "foot_R": (-0.120, -0.05, 0.095),
        "shrug": 0.03,
        "charm_rot": (0.48, 0, 0.32), "pouch_rot": (0.32, 0, -0.27),
        "strap_rot": (0.40, 0, 0.22),
    })
    recover = idle_pose(0.45)
    recover["hips_pos"] = (0, 0.03, 0.950)
    recover["jaw"] = 0.18
    return interp_keys([(0.0, start), (0.22, hit), (0.55, hit),
                        (1.0, recover)], phase)

def death_pose(phase):
    start = idle_pose(0.15)
    buckle = base_pose()
    buckle.update({
        "hips_pos": (0.01, 0.05, 0.560), "hips_rot": (0.34, 0.05, -0.10),
        "chest_rot": (0.22, 0, -0.12), "head_rot": (0.42, 0, 0.20),
        "hand_L": (0.405, 0.10, 0.720), "hand_dir_L": (0.4, 0.35, -0.85),
        "hand_R": (-0.395, 0.14, 0.660), "hand_dir_R": (-0.3, 0.5, -0.8),
        "curl_L": 0.12, "curl_R": 0.45, "jaw": 0.55,
        "foot_L": (0.135, -0.06, 0.095), "foot_R": (-0.130, 0.03, 0.095),
        "foot_pitch_L": -0.3, "foot_pitch_R": -0.2,
        "charm_rot": (0.42, 0, 0.28), "pouch_rot": (0.28, 0, -0.22),
        "strap_rot": (0.34, 0, 0.18),
    })
    fallen = base_pose()
    fallen.update({
        "hips_pos": (0.0, 0.30, 0.205), "hips_rot": (1.32, 0.04, -0.06),
        "spine_rot": (0.10, 0, 0), "chest_rot": (0.14, 0, -0.08),
        "neck_rot": (0.18, 0, 0.22), "head_rot": (0.30, 0, 0.48),
        "hand_L": (0.500, 0.16, 0.130), "hand_dir_L": (0.85, 0.25, -0.45),
        "palm_back_L": (0.1, -0.4, 0.9),
        "hand_R": (-0.470, 0.30, 0.120), "hand_dir_R": (-0.8, 0.45, -0.4),
        "palm_back_R": (-0.1, -0.3, 0.94),
        "curl_L": 0.10, "curl_R": 0.30, "jaw": 0.72,
        "foot_L": (0.165, -0.10, 0.100), "foot_R": (-0.155, -0.02, 0.095),
        "foot_yaw_L": 0.45, "foot_yaw_R": -0.30,
        "foot_pitch_L": -0.55, "foot_pitch_R": -0.40,
        "toe_bend_L": 0.3, "toe_bend_R": 0.25,
        "elbow_pole_L": (0.7, 0.4, -0.6), "elbow_pole_R": (-0.7, 0.4, -0.6),
        "charm_rot": (-0.30, 0, 0.45), "pouch_rot": (-0.18, 0, 0.30),
        "strap_rot": (-0.22, 0, 0.26),
    })
    return interp_keys([(0.0, start), (0.34, buckle), (0.68, fallen),
                        (1.0, fallen)], phase)

def jump_start_pose(phase):
    """Anticipation crouch, loaded hold, drive, takeoff extension.

    Feet stay planted through the crouch so the knees and hips visibly load,
    then the whole chain extends: hips rise past idle height, ankles leave
    the ground behind the body with pointed toes, arms and staff swing up.
    """
    ready = base_pose()
    ready.update({
        "hips_pos": (0, 0.01, 0.955), "hips_rot": (-0.06, 0, 0.02),
        "chest_rot": (-0.04, 0, -0.02), "head_rot": (0.06, 0, 0),
        "hand_L": (0.325, 0.02, 0.885), "hand_R": (-0.330, 0.03, 0.895),
        "foot_L": (0.125, -0.03, 0.095), "foot_R": (-0.125, 0.04, 0.095),
        "foot_yaw_L": 0.10, "foot_yaw_R": -0.10, "jaw": 0.05,
    })
    crouch = base_pose()
    crouch.update({
        "hips_pos": (0, 0.085, 0.765), "hips_rot": (-0.42, 0, 0.03),
        "spine_rot": (-0.10, 0, 0), "chest_rot": (-0.12, 0, -0.05),
        "neck_rot": (0.18, 0, 0), "head_rot": (0.34, 0, 0.03),
        "hand_L": (0.360, 0.300, 0.720), "hand_dir_L": (0.20, 0.72, -0.66),
        "hand_R": (-0.365, 0.230, 0.790), "hand_dir_R": (-0.10, 0.40, -0.90),
        "elbow_pole_L": (0.65, 0.55, -0.45),
        "elbow_pole_R": (-0.65, 0.55, -0.45),
        "curl_L": 0.55, "jaw": 0.16, "shrug": -0.012,
        "foot_L": (0.150, -0.045, 0.095), "foot_R": (-0.150, 0.055, 0.098),
        "foot_yaw_L": 0.14, "foot_yaw_R": -0.14,
        "foot_pitch_L": 0.10, "foot_pitch_R": 0.06,
        "toe_bend_L": 0.10, "toe_bend_R": 0.12,
        "charm_rot": (-0.24, 0, 0.10), "pouch_rot": (-0.14, 0, -0.08),
        "strap_rot": (-0.18, 0, 0.07),
    })
    loaded = dict(crouch)
    loaded["hips_pos"] = (0, 0.095, 0.745)
    loaded["hips_rot"] = (-0.46, 0, 0.03)
    loaded["hand_L"] = (0.365, 0.330, 0.700)
    loaded["hand_R"] = (-0.370, 0.260, 0.765)
    loaded["jaw"] = 0.20
    drive = base_pose()
    drive.update({
        "hips_pos": (0, 0.010, 0.960), "hips_rot": (-0.20, 0, 0.01),
        "spine_rot": (-0.04, 0, 0), "chest_rot": (-0.05, 0, -0.02),
        "neck_rot": (0.06, 0, 0), "head_rot": (0.12, 0, 0),
        "hand_L": (0.350, -0.160, 1.180), "hand_dir_L": (0.25, -0.45, 0.85),
        "hand_R": (-0.340, -0.150, 1.160), "hand_dir_R": (-0.05, -0.30, -0.95),
        "curl_L": 0.35, "jaw": 0.30, "shrug": 0.015,
        "foot_L": (0.140, 0.010, 0.125), "foot_R": (-0.140, 0.085, 0.135),
        "foot_yaw_L": 0.12, "foot_yaw_R": -0.12,
        "foot_pitch_L": -0.55, "foot_pitch_R": -0.62,
        "toe_bend_L": 0.80, "toe_bend_R": 0.85,
        "charm_rot": (0.30, 0, -0.12), "pouch_rot": (0.18, 0, 0.10),
        "strap_rot": (0.22, 0, -0.08),
    })
    takeoff = base_pose()
    takeoff.update({
        "hips_pos": (0, -0.035, 1.045), "hips_rot": (-0.10, 0, 0.02),
        "spine_rot": (0.03, 0, 0), "chest_rot": (0.07, 0, -0.03),
        "neck_rot": (-0.04, 0, 0), "head_rot": (-0.06, 0, 0),
        "hand_L": (0.345, -0.300, 1.560), "hand_dir_L": (0.30, -0.35, 0.88),
        "palm_back_L": (0.15, 0.95, 0.25),
        "hand_R": (-0.350, -0.330, 1.240), "hand_dir_R": (-0.02, -0.30, -0.95),
        "elbow_pole_L": (0.70, 0.30, -0.55),
        "elbow_pole_R": (-0.70, 0.30, -0.55),
        "curl_L": 0.30, "jaw": 0.38, "shrug": 0.025,
        "foot_L": (0.135, 0.115, 0.250), "foot_R": (-0.140, 0.175, 0.285),
        "foot_yaw_L": 0.10, "foot_yaw_R": -0.10,
        "foot_pitch_L": -0.95, "foot_pitch_R": -1.02,
        "toe_bend_L": 0.55, "toe_bend_R": 0.55,
        "charm_rot": (0.42, 0, -0.16), "pouch_rot": (0.26, 0, 0.14),
        "strap_rot": (0.32, 0, -0.11),
    })
    return interp_keys([(0.0, ready), (0.40, crouch), (0.55, loaded),
                        (0.80, drive), (1.0, takeoff)], phase)

def jump_air_pose(phase):
    """Looping rise and apex pose: tucked lead leg, trailing leg, arms up.

    The legs stay asymmetric and keep drifting so the loop never reads as a
    stiff statue while game code moves the character upward.
    """
    p = base_pose()
    t = phase * 2 * math.pi
    bob = 0.022 * math.sin(t)
    sway = math.sin(t + 0.6)
    p.update({
        "hips_pos": (0.014 * sway, -0.020, 0.985 + bob),
        "hips_rot": (-0.16 + 0.03 * math.sin(t), 0.03 * sway, 0.05 * sway),
        "spine_rot": (-0.03, 0, 0),
        "chest_rot": (-0.05, 0, -0.06 * sway),
        "neck_rot": (0.05, 0, 0.03 * sway),
        "head_rot": (0.02 + 0.04 * math.sin(t + 1.2), 0, 0.06 * sway),
        "hand_L": (0.380, -0.240 + 0.035 * math.sin(t + 0.4),
                   1.500 + 0.045 * math.sin(t)),
        "hand_dir_L": (0.42, -0.30, 0.85), "palm_back_L": (0.10, 0.95, 0.30),
        "hand_R": (-0.370, -0.300 + 0.030 * math.sin(t + 2.4),
                   1.230 + 0.035 * math.sin(t + 1.1)),
        "hand_dir_R": (-0.04, -0.20, -0.98),
        "elbow_pole_L": (0.75, 0.35, -0.45),
        "elbow_pole_R": (-0.75, 0.35, -0.45),
        "curl_L": 0.32 + 0.07 * math.sin(t), "jaw": 0.30,
        "shrug": 0.018 + 0.006 * math.sin(t),
        # Lead leg tucked up in front, shin folded back under the thigh.
        "foot_L": (0.150, -0.205 + 0.025 * math.sin(t + 0.9),
                   0.520 + 0.035 * math.sin(t + 0.3)),
        "foot_yaw_L": 0.16, "foot_pitch_L": -0.45 + 0.10 * math.sin(t),
        "toe_bend_L": 0.35,
        # Trailing leg reaching down and back, still bent, toes pointed.
        "foot_R": (-0.155, 0.235 + 0.025 * math.sin(t + 2.2),
                   0.405 + 0.040 * math.sin(t + 1.5)),
        "foot_yaw_R": -0.14, "foot_pitch_R": -0.85 + 0.10 * math.sin(t + 1.0),
        "toe_bend_R": 0.45,
        "charm_rot": (0.30 + 0.14 * math.sin(t - 1.0), 0,
                      0.12 * math.sin(t - 1.3)),
        "pouch_rot": (0.20 + 0.09 * math.sin(t - 1.2), 0,
                      0.14 * math.sin(t - 1.1)),
        "strap_rot": (0.26 + 0.11 * math.sin(t - 1.4), 0,
                      0.10 * math.sin(t - 1.2)),
    })
    return p

def land_pose(phase):
    """Touchdown reach, contact, deep absorption crouch, recover to idle."""
    reach = base_pose()
    reach.update({
        "hips_pos": (0, -0.010, 1.005), "hips_rot": (-0.08, 0, 0.02),
        "chest_rot": (-0.04, 0, -0.03), "head_rot": (-0.14, 0, 0),
        "hand_L": (0.395, -0.180, 1.470), "hand_dir_L": (0.45, -0.25, 0.85),
        "palm_back_L": (0.10, 0.95, 0.25),
        "hand_R": (-0.385, -0.300, 1.230), "hand_dir_R": (-0.04, -0.28, -0.96),
        "elbow_pole_L": (0.75, 0.35, -0.45),
        "elbow_pole_R": (-0.75, 0.35, -0.45),
        "curl_L": 0.28, "jaw": 0.34, "shrug": 0.022,
        "foot_L": (0.145, -0.170, 0.265), "foot_R": (-0.150, -0.060, 0.320),
        "foot_yaw_L": 0.14, "foot_yaw_R": -0.14,
        "foot_pitch_L": 0.28, "foot_pitch_R": 0.16,
        "toe_bend_L": 0.15, "toe_bend_R": 0.18,
        "charm_rot": (0.34, 0, -0.14), "pouch_rot": (0.22, 0, 0.12),
        "strap_rot": (0.28, 0, -0.10),
    })
    contact = base_pose()
    contact.update({
        "hips_pos": (0, 0.015, 0.905), "hips_rot": (-0.24, 0, 0.02),
        "spine_rot": (-0.05, 0, 0), "chest_rot": (-0.07, 0, -0.03),
        "neck_rot": (0.08, 0, 0), "head_rot": (0.10, 0, 0),
        "hand_L": (0.385, -0.050, 1.150), "hand_dir_L": (0.40, -0.10, 0.55),
        "hand_R": (-0.375, -0.030, 1.120), "hand_dir_R": (-0.04, -0.15, -0.98),
        "curl_L": 0.40, "jaw": 0.30, "shrug": 0.010,
        "foot_L": (0.155, -0.175, 0.095), "foot_R": (-0.155, 0.045, 0.098),
        "foot_yaw_L": 0.15, "foot_yaw_R": -0.15,
        "foot_pitch_L": 0.06, "foot_pitch_R": -0.08,
        "toe_bend_L": 0.12, "toe_bend_R": 0.20,
        "charm_rot": (0.10, 0, -0.05), "pouch_rot": (0.06, 0, 0.04),
        "strap_rot": (0.08, 0, -0.03),
    })
    absorb = base_pose()
    absorb.update({
        "hips_pos": (0, 0.075, 0.735), "hips_rot": (-0.44, 0, 0.03),
        "spine_rot": (-0.11, 0, 0), "chest_rot": (-0.13, 0, -0.05),
        "neck_rot": (0.20, 0, 0), "head_rot": (0.38, 0, 0.03),
        # Arms sweep down and forward to catch balance, staff planted wide.
        "hand_L": (0.360, -0.270, 0.930), "hand_dir_L": (0.30, -0.75, -0.45),
        "palm_back_L": (0.15, 0.35, 0.92),
        "hand_R": (-0.370, -0.290, 0.740), "hand_dir_R": (-0.08, -0.35, -0.93),
        "elbow_pole_L": (0.70, 0.45, -0.50),
        "elbow_pole_R": (-0.70, 0.45, -0.50),
        "curl_L": 0.60, "jaw": 0.46, "shrug": -0.014,
        "foot_L": (0.165, -0.185, 0.095), "foot_R": (-0.165, 0.055, 0.098),
        "foot_yaw_L": 0.17, "foot_yaw_R": -0.17,
        "foot_pitch_L": 0.12, "foot_pitch_R": 0.04,
        "toe_bend_L": 0.14, "toe_bend_R": 0.16,
        "charm_rot": (-0.44, 0, 0.20), "pouch_rot": (-0.30, 0, -0.18),
        "strap_rot": (-0.36, 0, 0.15),
    })
    settle = base_pose()
    settle.update({
        "hips_pos": (0, 0.030, 0.905), "hips_rot": (-0.16, 0, 0.02),
        "chest_rot": (-0.07, 0, -0.03), "head_rot": (0.14, 0, 0),
        "hand_L": (0.340, -0.120, 0.860), "hand_R": (-0.340, -0.090, 0.870),
        "curl_L": 0.40, "jaw": 0.20,
        "foot_L": (0.145, -0.140, 0.095), "foot_R": (-0.145, 0.045, 0.095),
        "foot_yaw_L": 0.13, "foot_yaw_R": -0.13,
        "charm_rot": (0.16, 0, -0.08), "pouch_rot": (0.10, 0, 0.07),
        "strap_rot": (0.13, 0, -0.06),
    })
    return interp_keys([(0.0, reach), (0.24, contact), (0.48, absorb),
                        (0.62, absorb), (0.82, settle),
                        (1.0, idle_pose(0.30))], phase)

CLIPS = [
    # name, frames at 30 fps, loop, key step, pose function
    ("Idle", 72, True, 2, idle_pose),
    ("Walk", 24, True, 1, lambda ph: human_gait_pose(ph, "walk")),
    ("Run", 16, True, 1, lambda ph: human_gait_pose(ph, "run")),
    ("StrafeLeft", 24, True, 1, lambda ph: gait_pose(ph, "strafeL")),
    ("StrafeRight", 24, True, 1, lambda ph: gait_pose(ph, "strafeR")),
    ("Backpedal", 24, True, 1, lambda ph: gait_pose(ph, "back")),
    ("Dash", 18, True, 1, lambda ph: gait_pose(ph, "dash")),
    ("Cast", 30, False, 1, cast_pose),
    ("Ward", 36, True, 2, ward_pose),
    ("Hurt", 15, False, 1, hurt_pose),
    ("Death", 54, False, 2, death_pose),
    ("JumpStart", 13, False, 1, jump_start_pose),
    ("JumpAir", 24, True, 1, jump_air_pose),
    ("Land", 19, False, 1, land_pose),
]

def build_clips(armature):
    scene = bpy.context.scene
    scene.render.fps = 30
    scene.render.fps_base = 1.0
    armature.animation_data_create()
    for name, frames, loop, step, fn in CLIPS:
        action = bpy.data.actions.new(name)
        action.use_fake_user = True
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
            apply_pose(armature, solve_pose(pose), pose)
            keyframe_pose(armature, frame, prev_quats)
    # Leave the rig in the idle clip for inspection.
    armature.animation_data.action = bpy.data.actions["Idle"]
    scene.frame_set(1)

# ---------------------------------------------------------------------- main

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

def main():
    clean_scene()
    make_materials()
    build_skull()
    build_torso()
    build_arm("L")
    build_arm("R")
    build_leg("L")
    build_leg("R")
    build_pants()
    build_staff()
    armature = build_armature()
    body = join_parts("body", "SkeletonBody", armature)
    pants = join_parts("pants", "Pants", armature)
    staff = join_parts("staff", "Staff", armature)
    build_clips(armature)
    # Keep pose mode for export. Setting REST here makes the glTF exporter
    # sample every action as the frozen bind pose, even though the actions
    # themselves contain motion in the blend file.
    armature.data.pose_position = "POSE"
    armature.animation_data.action = bpy.data.actions["Idle"]
    bpy.context.scene.frame_set(1)
    bpy.context.view_layer.update()
    stats = {}
    total_tris = 0
    lo_all, hi_all = None, None
    for obj in (body, pants, staff):
        tris, lo, hi = mesh_stats(obj)
        total_tris += tris
        stats[obj.name] = {"tris": tris, "verts": len(obj.data.vertices),
                           "materials": [m.name for m in obj.data.materials],
                           "uv_layers": len(obj.data.uv_layers),
                           "groups": len(obj.vertex_groups)}
        lo_all = lo if lo_all is None else Vector(
            (min(lo_all.x, lo.x), min(lo_all.y, lo.y), min(lo_all.z, lo.z)))
        hi_all = hi if hi_all is None else Vector(
            (max(hi_all.x, hi.x), max(hi_all.y, hi.y), max(hi_all.z, hi.z)))
    stats["total_tris"] = total_tris
    stats["bones"] = len(BONES)
    stats["bbox_min"] = [round(v, 3) for v in lo_all]
    stats["bbox_max"] = [round(v, 3) for v in hi_all]
    stats["height_m"] = round(hi_all.z - lo_all.z, 3)
    blend_path = os.path.join(OUT_DIR, "skeleton-blender-v1.blend")
    bpy.ops.wm.save_as_mainfile(filepath=blend_path)
    glb_path = os.path.join(OUT_DIR, "skeleton-blender-v1.glb")
    bpy.ops.object.select_all(action="DESELECT")
    for obj in (armature, body, pants, staff):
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
    stats["glb_bytes"] = os.path.getsize(glb_path)
    stats["glb_path"] = glb_path
    stats["blend_path"] = blend_path
    print("REPORT " + json.dumps(stats))

main()

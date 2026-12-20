"""Build the Arcanum goblin as an original Blender asset.

Run headless from anywhere:
  blender -b --factory-startup --python build_goblin.py

Exports straight to assets/models/goblin.glb in the project tree. No
blend file is written. Conventions: game units treated as meters, Z up,
character faces -Y in Blender (+Z in Three.js after glTF export), left
side is +X, origin on the ground between the feet. Total height is
about 2.15 including hair tufts, head top about 2.10, shoulders about
1.28, hips at 0.62, so the gameplay body center at 1.12 sits at about
52 percent of the model height. The approved silhouette is a big head,
wide ears, a long nose, lower fangs, a tapered folded tunic with a
front panel, belt, diagonal strap, side pouch and a rusty dagger.
Clips: Idle, Move, Windup, Attack, Hurt, Death, Strafe, Flee. The
model, rig, clips and painted textures are original work. No third
party assets.
"""
import bpy
import json
import math
import os
import sys
from mathutils import Vector, Matrix, Quaternion, Euler

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
PROJECT_DIR = os.path.abspath(os.path.join(SCRIPT_DIR, "..", ".."))
GLB_PATH = os.path.join(PROJECT_DIR, "assets", "models", "goblin.glb")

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

def painted_texture(name, base, dark, light, seed, mode="blotch", size=128):
    img = bpy.data.images.new(name, size, size, alpha=False)
    px = [0.0] * (size * size * 4)
    for y in range(size):
        for x in range(size):
            u, w = x / size, y / size
            n = (0.52 * _value_noise(u * 6, w * 6, seed)
                 + 0.31 * _value_noise(u * 15, w * 15, seed + 3)
                 + 0.17 * _value_noise(u * 36, w * 36, seed + 7))
            if mode == "skin":
                # Mottled green with darker warts and pale worn patches.
                wart = _value_noise(u * 26 + 9, w * 26, seed + 21)
                if wart > 0.78:
                    n *= 0.55
                crease = _value_noise(u * 9, w * 30, seed + 31)
                if abs(crease - 0.5) < 0.015:
                    n *= 0.72
            elif mode == "rust":
                spot = _value_noise(u * 20, w * 20, seed + 17)
                if spot > 0.62:
                    n = clamp(n * 0.55 + 0.18, 0.0, 1.0)
            elif mode == "cloth":
                weave = 0.5 + 0.5 * math.sin(u * size * 1.57) * math.sin(w * size * 1.57)
                n = clamp(n * 0.88 + weave * 0.08, 0.0, 1.0)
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

    # Muted moss green skin and olive cloth: natural fantasy tones,
    # deliberately desaturated so the goblin does not glow lime green
    # under bright game lighting.
    skin_tex = painted_texture("goblin_skin_painted", (0.27, 0.35, 0.20),
                               (0.13, 0.19, 0.11), (0.44, 0.51, 0.32),
                               41, "skin")
    leather_tex = painted_texture("goblin_leather_painted", (0.34, 0.23, 0.14),
                                  (0.17, 0.11, 0.07), (0.52, 0.38, 0.24),
                                  53, "blotch")
    cloth_tex = painted_texture("goblin_cloth_painted", (0.33, 0.31, 0.20),
                                (0.18, 0.17, 0.11), (0.50, 0.47, 0.33),
                                67, "cloth")
    rust_tex = painted_texture("goblin_rust_painted", (0.42, 0.40, 0.38),
                               (0.30, 0.16, 0.08), (0.68, 0.66, 0.60),
                               71, "rust")
    mat("Skin", (0.27, 0.35, 0.20), 0.68, tex=skin_tex)
    # Untextured darker skin for brow, lids and warts. The flat color
    # is linear, so it stays well below the textured skin value.
    mat("SkinDark", (0.045, 0.085, 0.035), 0.72)
    # Dusty rose brown inner ear, not bright pink. Linear values.
    mat("InnerEar", (0.19, 0.085, 0.070), 0.58)
    mat("Leather", (0.32, 0.19, 0.10), 0.74, tex=leather_tex)
    mat("LeatherDark", (0.20, 0.12, 0.07), 0.80, tex=leather_tex)
    mat("Cloth", (0.30, 0.24, 0.14), 0.95, tex=cloth_tex)
    mat("Brass", (0.62, 0.45, 0.18), 0.35, metallic=0.85)
    mat("RustySteel", (0.42, 0.40, 0.38), 0.48, metallic=0.72, tex=rust_tex)
    mat("Teeth", (0.52, 0.44, 0.29), 0.45)
    mat("Claw", (0.30, 0.25, 0.16), 0.50)
    mat("Hair", (0.08, 0.07, 0.05), 0.90)
    mat("Socket", (0.02, 0.025, 0.015), 0.95)
    mat("Mouth", (0.09, 0.02, 0.02), 0.90)
    mat("EyeGlow", (1.0, 0.72, 0.10), 0.25,
        emission=(1.0, 0.62, 0.05), estr=3.2)

# ------------------------------------------------------------ mesh building
# Every part is a small object with vertex groups, then all parts join into
# one skinned mesh. Forms are ellipsoids, tapered tubes and lathes so the
# silhouette stays organic instead of boxy.

PARTS = []

def add_part(name, verts, faces, mat_name, weights, uvs=None,
             smooth_shading=True):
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
    seg = max(6, int(seg * 0.44))
    rings = max(3, int(rings * 0.42))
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

def catmull(points, samples_per_span=4):
    pts = [v3(p) for p in points]
    if len(pts) < 3:
        out = []
        n = max(1, samples_per_span * (len(pts) - 1))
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
         samples_per_span=4, cap=True, radius_fn=None, flat=1.0):
    """Tapered tube along a curve. radius is a float or (start, end)."""
    sides = max(5, int(sides * 0.55))
    closed = len(points) > 3 and \
        (v3(points[0]) - v3(points[-1])).length < 1e-6
    if closed:
        # Ring parts (belt, collar, wraps) use their points as the
        # path directly. Subdividing a ring with Catmull-Rom was the
        # single biggest triangle sink in the first candidate.
        path = [v3(p) for p in points[:-1]]
    elif samples_per_span <= 1:
        path = [v3(p) for p in points]
    else:
        samples_per_span = max(1, round(samples_per_span * 0.4))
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
        if closed:
            tangent = (path[(i + 1) % len(path)]
                       - path[(i - 1) % len(path)]).normalized()
        elif i == 0:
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
    row_count = len(path) if closed else len(path) - 1
    for i in range(row_count):
        nxt = (i + 1) % len(path)
        for s in range(sides):
            a = i * sides + s
            bb = i * sides + (s + 1) % sides
            c = nxt * sides + (s + 1) % sides
            d = nxt * sides + s
            faces.append((a, bb, c, d))
    if cap and not closed:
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

def rounded_box(name, center, size, mat_name, weights, rot=None, bevel=0.01):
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
    PARTS.append(obj)
    return obj

def lathe(name, center, profile, mat_name, weights, sides=20,
          ellipse=(1.0, 1.0), fold_amp=0.0, fold_count=7, torn=0.0,
          cap_top=False):
    """Profile is a list of (radius, z) from bottom to top, around center."""
    sides = max(12, int(sides * 0.72))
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
    return add_part(name, verts, faces, mat_name, weights, uvs)

def cone_spike(name, base, tip, radius, mat_name, weights, sides=7):
    # No end caps: the base sits inside flesh and the tip is a point,
    # so caps would only burn triangles on teeth, claws and tufts.
    final_sides = 9 if radius > 0.02 else 7
    return tube(name, [base, tip], (radius, 0.002), mat_name, weights,
                sides=final_sides, samples_per_span=2, cap=False)

# ------------------------------------------------------------- rest joints
# Left is +X. Character faces -Y.

J = {
    "hips": (0, 0, 0.62),
    "spine": (0, 0, 0.82),
    "chest": (0, 0, 1.05),
    "neck": (0, 0, 1.32),
    "head": (0, -0.01, 1.45),
}
for side, sx in (("L", 1), ("R", -1)):
    J["shoulder." + side] = (sx * 0.34, 0.0, 1.28)
    J["elbow." + side] = (sx * 0.47, 0.03, 0.94)
    J["wrist." + side] = (sx * 0.51, -0.05, 0.62)
    J["handtip." + side] = (sx * 0.54, -0.10, 0.44)
    J["hip." + side] = (sx * 0.17, 0.0, 0.62)
    J["knee." + side] = (sx * 0.20, -0.02, 0.34)
    J["ankle." + side] = (sx * 0.21, 0.02, 0.11)
    J["toebase." + side] = (sx * 0.21, -0.19, 0.055)
    J["toetip." + side] = (sx * 0.21, -0.30, 0.04)
    J["earbase." + side] = (sx * 0.18, 0.02, 1.84)
    J["eartip." + side] = (sx * 0.70, -0.03, 2.05)

def W(group):
    return [(group, 1.0)]

def blend_w(pairs):
    total = sum(w for _, w in pairs)
    return [(g, w / total) for g, w in pairs if w > 0.001]

def torso_weights(p):
    """Smooth spine blend by height for the tunic and belly."""
    if p.z < 0.72:
        return blend_w([("hips", 1.0), ("spine", clamp((p.z - 0.52) * 2.5, 0, 0.6))])
    if p.z < 0.95:
        return blend_w([("spine", 1.0), ("chest", (p.z - 0.72) * 2.2)])
    return blend_w([("chest", 1.0), ("neck", clamp((p.z - 1.18) * 2.0, 0, 0.5))])

def limb_weights(z0, z1, g_low, g_high):
    def fn(p):
        t = clamp((p.z - z0) / max(0.001, z1 - z0), 0.0, 1.0)
        return blend_w([(g_low, 1.0 - t * 0.75), (g_high, 0.25 + t * 0.75)])
    return fn

# -------------------------------------------------------------------- head

def build_head():
    head_w = W("head")
    # Cranium: big and narrow, heavy forehead, tucked lower face.
    def cranium_deform(p, d):
        t = clamp((p.z / 0.36) * 0.5 + 0.5, 0.0, 1.0)
        p.x *= lerp(0.78, 1.0, smooth(t))
        if d.y < -0.30:
            # Face plane: flatten the front, keep the brow proud.
            p.y *= lerp(0.80, 0.96, smooth(t))
            if 0.55 < t < 0.78:
                p.y -= 0.018
        if d.y > 0.55 and t < 0.5:
            p.y *= 0.90
        if t < 0.18:
            p.x *= 0.88
            p.y *= 0.92
        return p
    ellipsoid("cranium", (0, 0.01, 1.74), (0.235, 0.26, 0.36),
              "Skin", head_w, seg=18, rings=13, deform=cranium_deform)
    # Cheek masses and jaw hinges.
    for sx in (1, -1):
        ellipsoid("cheek", (sx * 0.145, -0.13, 1.60), (0.085, 0.09, 0.10),
                  "Skin", head_w, seg=12, rings=9, rot=(0.15, sx * -0.3, sx * 0.25))
        ellipsoid("temple", (sx * 0.19, -0.02, 1.86), (0.055, 0.11, 0.13),
                  "Skin", head_w, seg=11, rings=8)
    # Heavy angry brow: one arc plus two slanted brow pads.
    brow = []
    for i in range(5):
        a = lerp(-1.15, 1.15, i / 4)
        brow.append((math.sin(a) * 0.185, -0.225 - math.cos(a) * 0.030,
                     1.885 + math.cos(a * 1.5) * 0.012))
    tube("brow_arc", brow, 0.038, "SkinDark", head_w, sides=8,
         samples_per_span=1)
    for sx in (1, -1):
        ellipsoid("brow_pad", (sx * 0.105, -0.245, 1.855), (0.105, 0.055, 0.048),
                  "SkinDark", head_w, seg=12, rings=8,
                  rot=(0.1, sx * 0.15, sx * -0.42))
    # Dark sockets with glowing yellow eyes and slit pupils.
    for sx in (1, -1):
        ellipsoid("socket", (sx * 0.102, -0.205, 1.795), (0.068, 0.045, 0.058),
                  "Socket", head_w, seg=12, rings=9)
        ellipsoid("eye_glow", (sx * 0.102, -0.232, 1.79), (0.030, 0.020, 0.030),
                  "EyeGlow", head_w, seg=11, rings=8)
        ellipsoid("pupil", (sx * 0.102, -0.250, 1.79), (0.007, 0.009, 0.023),
                  "Socket", head_w, seg=8, rings=6)
        # Lower lid bag.
        ellipsoid("lid_bag", (sx * 0.102, -0.215, 1.725), (0.062, 0.038, 0.028),
                  "SkinDark", head_w, seg=11, rings=7)
    # Long pointed nose with a bulbous tip and nostrils.
    tube("nose", [(0, -0.19, 1.80), (0, -0.33, 1.71), (0, -0.45, 1.62),
                  (0, -0.52, 1.565)],
         (0.075, 0.038), "Skin", head_w, sides=12, samples_per_span=4,
         radius_fn=lambda t: 1.0 + 0.22 * math.exp(-((t - 0.82) / 0.16) ** 2))
    ellipsoid("nose_tip", (0, -0.505, 1.575), (0.052, 0.055, 0.048),
              "Skin", head_w, seg=12, rings=9)
    for sx in (1, -1):
        ellipsoid("nostril", (sx * 0.026, -0.535, 1.545), (0.014, 0.014, 0.012),
                  "Socket", head_w, seg=8, rings=6)
        ellipsoid("nose_wing", (sx * 0.055, -0.46, 1.59), (0.030, 0.038, 0.034),
                  "Skin", head_w, seg=10, rings=7)
    # Huge ears angled out and up, pink inner ear facing forward.
    for side, sx in (("L", 1), ("R", -1)):
        ear_w = W("ear." + side)
        tube("ear_outer." + side,
             [(sx * 0.16, 0.03, 1.82), (sx * 0.38, 0.015, 1.93),
              (sx * 0.58, -0.01, 2.01), (sx * 0.72, -0.03, 2.06)],
             (0.115, 0.012), "Skin", ear_w, sides=12, samples_per_span=4,
             flat=0.42,
             radius_fn=lambda t: 1.0 + 0.35 * math.sin(math.pi * clamp(t * 1.15, 0, 1)))
        tube("ear_inner." + side,
             [(sx * 0.24, -0.062, 1.85), (sx * 0.42, -0.070, 1.94),
              (sx * 0.58, -0.065, 2.005), (sx * 0.68, -0.055, 2.045)],
             (0.075, 0.008), "InnerEar", ear_w, sides=11, samples_per_span=4,
             flat=0.30,
             radius_fn=lambda t: 1.0 + 0.30 * math.sin(math.pi * clamp(t * 1.1, 0, 1)))
        # Ear base lump so the join reads as flesh, not a seam.
        ellipsoid("ear_base." + side, (sx * 0.20, 0.01, 1.84),
                  (0.075, 0.070, 0.095), "Skin", ear_w, seg=11, rings=8)
    # Sparse dark hair tufts swept back from the crown.
    tufts = [(-0.10, -0.02, 2.06, -0.16, 0.10, 2.115),
             (-0.04, -0.06, 2.08, -0.06, 0.08, 2.135),
             (0.03, -0.05, 2.09, 0.05, 0.09, 2.125),
             (0.10, -0.01, 2.06, 0.17, 0.10, 2.105),
             (0.0, 0.02, 2.10, 0.0, 0.14, 2.145)]
    for bx, by, bz, tx, ty, tz in tufts:
        mid = ((bx + tx) / 2, (by + ty) / 2 - 0.01, (bz + tz) / 2 + 0.02)
        tube("hair_tuft", [(bx, by, bz), mid, (tx, ty, tz)],
             (0.030, 0.004), "Hair", head_w, sides=7, samples_per_span=3)
    # Mouth cavity, upper teeth, then the separate jaw with fangs.
    ellipsoid("mouth", (0, -0.205, 1.505), (0.115, 0.055, 0.042),
              "Mouth", head_w, seg=13, rings=9)
    upper = [(-0.105, 0.055), (-0.070, 0.075), (-0.035, 0.048),
             (0.0, 0.068), (0.038, 0.045), (0.072, 0.080), (0.105, 0.052)]
    for x, h in upper:
        y = -0.265 + abs(x) * 0.35
        cone_spike("upper_tooth", (x, y, 1.535), (x, y - 0.008, 1.535 - h),
                   0.016, "Teeth", head_w, sides=6)
    jaw_w = W("jaw")
    ellipsoid("chin", (0, -0.165, 1.415), (0.155, 0.165, 0.105),
              "Skin", jaw_w, seg=15, rings=11)
    for sx in (1, -1):
        tube("jaw_side", [(sx * 0.165, 0.05, 1.54), (sx * 0.175, -0.06, 1.46),
                          (sx * 0.12, -0.20, 1.405)],
             (0.055, 0.045), "Skin", jaw_w, sides=9, samples_per_span=4)
        # Big lower fangs rising outside the upper teeth.
        cone_spike("fang", (sx * 0.115, -0.225, 1.455),
                   (sx * 0.125, -0.245, 1.585), 0.024, "Teeth", jaw_w, sides=7)
    lower = [(-0.075, 0.045), (-0.040, 0.062), (-0.005, 0.040),
             (0.032, 0.058), (0.068, 0.042)]
    for x, h in lower:
        y = -0.245 + abs(x) * 0.30
        cone_spike("lower_tooth", (x, y, 1.455), (x, y - 0.006, 1.455 + h),
                   0.014, "Teeth", jaw_w, sides=6)
    # Chin wart and a scar nick on the left cheek for character.
    ellipsoid("chin_wart", (0.07, -0.27, 1.38), (0.022, 0.020, 0.022),
              "SkinDark", jaw_w, seg=9, rings=7)
    tube("cheek_scar", [(-0.185, -0.16, 1.68), (-0.165, -0.19, 1.62)],
         0.008, "InnerEar", head_w, sides=6, samples_per_span=2)

# ------------------------------------------------------------------- torso

def build_torso():
    # Thick short neck.
    tube("neck", [(0, 0.01, 1.24), (0, -0.005, 1.38), (0, -0.01, 1.50)],
         (0.125, 0.105), "Skin", limb_weights(1.26, 1.46, "chest", "head"),
         sides=12, samples_per_span=3)
    # Tapered cloth tunic, not a barrel: flared torn hem, a real waist
    # pinch at the belt line, chest slightly wider than the waist, then
    # a shoulder slope into the collar. Deep vertical folds grow toward
    # the hem so the skirt breaks up in motion and shows the legs.
    lathe("tunic", (0, 0.01, 0),
          [(0.360, 0.455), (0.368, 0.545), (0.338, 0.655), (0.306, 0.755),
           (0.296, 0.855), (0.300, 0.965), (0.306, 1.075), (0.286, 1.185),
           (0.236, 1.285), (0.176, 1.355)],
          "Cloth", torso_weights, sides=22, ellipse=(1.10, 0.84),
          fold_amp=0.042, fold_count=8, torn=0.050)
    # Belly and chest masses sit inside the taper and only push the
    # front out a little, so the waist pinch survives from the side.
    ellipsoid("belly", (0, -0.115, 0.845), (0.252, 0.172, 0.235),
              "Cloth", torso_weights, seg=16, rings=12)
    ellipsoid("chest_mass", (0, -0.090, 1.130), (0.272, 0.182, 0.182),
              "Cloth", torso_weights, seg=16, rings=12)
    build_front_panel()
    # Collar ring of darker leather.
    collar = []
    for i in range(13):
        a = 2 * math.pi * i / 12
        collar.append((math.cos(a) * 0.205, 0.005 + math.sin(a) * 0.165,
                       1.355 + math.sin(a) * 0.012))
    tube("collar", collar, 0.032, "LeatherDark", W("chest"), sides=8,
         samples_per_span=2, flat=0.7)
    # Belt seated in the waist pinch, with a brass buckle.
    belt = []
    for i in range(17):
        a = 2 * math.pi * i / 16
        belt.append((math.cos(a) * 0.362, 0.01 + math.sin(a) * 0.292,
                     0.715 + math.sin(a * 2) * 0.006))
    tube("belt", belt, 0.046, "LeatherDark", torso_weights, sides=9,
         samples_per_span=2, flat=0.62)
    rounded_box("buckle", (0, -0.312, 0.715), (0.17, 0.045, 0.13),
                "Brass", W("spine"), bevel=0.012)
    rounded_box("buckle_hole", (0, -0.333, 0.715), (0.11, 0.016, 0.075),
                "LeatherDark", W("spine"), bevel=0.008)
    # Diagonal chest strap from left shoulder to right hip.
    tube("chest_strap",
         [(0.22, -0.19, 1.29), (0.09, -0.305, 1.13), (-0.06, -0.33, 0.97),
          (-0.22, -0.275, 0.82), (-0.325, -0.15, 0.74)],
         0.056, "LeatherDark", torso_weights, sides=8, samples_per_span=3,
         flat=0.38)
    ellipsoid("strap_stud", (0.02, -0.345, 1.05), (0.030, 0.018, 0.030),
              "Brass", W("chest"), seg=10, rings=7)
    # Side pouch on the left hip with flap and toggle.
    rounded_box("pouch", (0.385, -0.05, 0.63), (0.13, 0.20, 0.24),
                "Leather", W("hips"), rot=(0.04, 0.08, -0.10), bevel=0.035)
    rounded_box("pouch_flap", (0.40, -0.05, 0.745), (0.14, 0.21, 0.09),
                "LeatherDark", W("hips"), rot=(0.04, 0.08, -0.10), bevel=0.030)
    ellipsoid("pouch_toggle", (0.465, -0.05, 0.68), (0.026, 0.034, 0.042),
              "Brass", W("hips"), seg=10, rings=7)

def build_front_panel():
    """Leather apron panel over the cloth tunic front.

    A tapered strip that follows the belly curve, wraps back at the
    edges, carries two seam cords and ends in a torn hem with a center
    split, so the skirt reads as layered panels instead of one barrel
    shell and the thighs show through the split when stepping.
    """
    # Rows from collar to hem: height, half width, front surface depth.
    rows = [(1.27, 0.150, -0.238), (1.13, 0.186, -0.272),
            (0.99, 0.200, -0.284), (0.85, 0.194, -0.284),
            (0.71, 0.204, -0.274), (0.59, 0.226, -0.286),
            (0.50, 0.242, -0.292)]
    cols = 6
    verts, faces, uvs = [], [], []
    for ri, (z, half_w, front_y) in enumerate(rows):
        for ci in range(cols + 1):
            u = ci / cols * 2.0 - 1.0
            x = u * half_w
            # Edges wrap back around the torso, folds ripple the front.
            y = front_y + (u * u) * 0.085 \
                - 0.010 * math.sin(u * 9.0 + z * 4.0)
            zz = z
            if ri == len(rows) - 1:
                # Torn hem with a raised center split.
                zz = z + 0.085 * math.exp(-((x / 0.065) ** 2)) \
                    + 0.018 * math.sin(ci * 2.4)
            verts.append(Vector((x, y, zz)))
            uvs.append((ci / cols * 1.5, ri / (len(rows) - 1) * 2.0))
    for ri in range(len(rows) - 1):
        for ci in range(cols):
            a = ri * (cols + 1) + ci
            b = a + 1
            c = a + cols + 2
            d = a + cols + 1
            faces.append((a, d, c, b))
    add_part("front_panel", verts, faces, "Leather", torso_weights, uvs)
    # Seam cords inset from both panel edges, plus a hem seam arc.
    for sx in (1, -1):
        seam = []
        for z, half_w, front_y in rows[::2] + [rows[-1]]:
            x = sx * half_w * 0.82
            y = front_y + 0.82 * 0.82 * 0.085 - 0.012
            seam.append((x, y, z))
        tube("panel_seam", seam, 0.0105, "LeatherDark", torso_weights,
             sides=6, samples_per_span=1)
    hem = []
    for ci in range(7):
        u = ci / 6 * 2.0 - 1.0
        hem.append((u * 0.235, -0.292 + u * u * 0.085 - 0.008,
                    0.565 + 0.05 * math.exp(-((u * 0.235 / 0.065) ** 2))))
    tube("hem_seam", hem, 0.009, "LeatherDark", W("hips"), sides=6,
         samples_per_span=1)

# -------------------------------------------------------------------- arms

def build_arm(side):
    sx = 1 if side == "L" else -1
    shoulder = J["shoulder." + side]
    elbow = J["elbow." + side]
    wrist = J["wrist." + side]
    # Shoulder ball and short thick upper arm, slimmer forearm.
    ellipsoid("shoulder_ball." + side, (sx * 0.35, 0.0, 1.27),
              (0.115, 0.105, 0.115), "Skin", W("upper_arm." + side),
              seg=13, rings=10)
    # Leather shoulder cap on the left only, for asymmetry.
    if side == "L":
        ellipsoid("shoulder_cap", (sx * 0.36, 0.0, 1.335),
                  (0.135, 0.125, 0.075), "Leather", W("upper_arm.L"),
                  seg=13, rings=9, rot=(0, sx * 0.25, sx * -0.15))
        tube("cap_strap", [(sx * 0.30, -0.10, 1.24), (sx * 0.44, -0.06, 1.18),
                           (sx * 0.47, 0.02, 1.12)],
             0.028, "LeatherDark", W("upper_arm.L"), sides=7,
             samples_per_span=3, flat=0.5)
    tube("upper_arm." + side,
         [shoulder, (sx * 0.43, 0.02, 1.11), elbow],
         (0.098, 0.072), "Skin",
         limb_weights(0.96, 1.24, "forearm." + side, "upper_arm." + side),
         sides=11, samples_per_span=4,
         radius_fn=lambda t: 1.0 + 0.18 * math.sin(math.pi * t))
    ellipsoid("elbow." + side, elbow, (0.068, 0.064, 0.068), "Skin",
              W("forearm." + side), seg=11, rings=8)
    tube("forearm." + side,
         [elbow, (sx * 0.50, -0.01, 0.78), wrist],
         (0.070, 0.052), "Skin",
         limb_weights(0.64, 0.92, "hand." + side, "forearm." + side),
         sides=11, samples_per_span=4,
         radius_fn=lambda t: 1.0 + 0.14 * math.sin(math.pi * clamp(t * 1.2, 0, 1)))
    # Wrist wrap on both arms.
    wrap = []
    for i in range(9):
        a = 2 * math.pi * i / 8
        wrap.append((wrist[0] + math.cos(a) * 0.058,
                     wrist[1] + math.sin(a) * 0.058, wrist[2] + 0.035))
    tube("wrist_wrap." + side, wrap, 0.020, "LeatherDark",
         W("hand." + side), sides=7, samples_per_span=2, flat=0.7)
    build_hand(side)

def build_hand(side):
    sx = 1 if side == "L" else -1
    hand_w = W("hand." + side)
    wrist = v3(J["wrist." + side])
    palm_c = wrist + Vector((sx * 0.015, -0.035, -0.105))
    ellipsoid("palm." + side, tuple(palm_c), (0.075, 0.045, 0.105),
              "Skin", hand_w, seg=13, rings=10, rot=(0.25, 0, sx * 0.10))
    if side == "R":
        # Fingers curled hard around the dagger grip.
        grip_a = Vector((-0.455, 0.015, 0.665))
        grip_b = Vector((-0.555, -0.155, 0.485))
        axis = (grip_b - grip_a).normalized()
        for i in range(4):
            c = grip_a.lerp(grip_b, 0.18 + i * 0.20)
            pts = []
            for k in range(4):
                a = lerp(-2.4, 1.9, k / 3)
                off = Vector((math.cos(a) * 0.052, math.sin(a) * 0.030,
                              math.sin(a) * 0.042))
                pts.append(tuple(c + off))
            tube("grip_finger.R", pts, (0.026, 0.018), "Skin", hand_w,
                 sides=8, samples_per_span=3)
        # Thumb pressed across the guard side.
        tube("thumb.R", [tuple(palm_c + Vector((0.055, -0.01, 0.03))),
                         (-0.475, -0.13, 0.545), (-0.525, -0.175, 0.50)],
             (0.030, 0.020), "Skin", hand_w, sides=8, samples_per_span=3)
        build_dagger(grip_a, grip_b)
        return
    # Left hand: long dangling fingers with claws.
    for i, (dx, length) in enumerate(((-0.055, 0.20), (-0.020, 0.235),
                                      (0.018, 0.22), (0.052, 0.175))):
        base = palm_c + Vector((sx * dx, -0.025, -0.085))
        mid = base + Vector((sx * dx * 0.35, -0.045, -length * 0.55))
        tip = mid + Vector((sx * dx * 0.2, -0.010, -length * 0.45))
        tube("finger.L", [tuple(base), tuple(mid), tuple(tip)],
             (0.026, 0.016), "Skin", hand_w, sides=8, samples_per_span=3,
             radius_fn=lambda t: 1.0 + 0.16 * math.sin(math.pi * t))
        cone_spike("claw.L", tuple(tip),
                   tuple(tip + Vector((0, -0.028, -0.055))), 0.013,
                   "Claw", hand_w, sides=6)
    thumb_base = palm_c + Vector((-sx * 0.065, -0.03, -0.01))
    thumb_tip = thumb_base + Vector((-sx * 0.045, -0.075, -0.13))
    tube("thumb.L", [tuple(thumb_base),
                     tuple(thumb_base.lerp(thumb_tip, 0.5) + Vector((0, -0.02, 0))),
                     tuple(thumb_tip)],
         (0.030, 0.019), "Skin", hand_w, sides=8, samples_per_span=3)
    cone_spike("thumb_claw.L", tuple(thumb_tip),
               tuple(thumb_tip + Vector((-sx * 0.01, -0.03, -0.05))), 0.013,
               "Claw", hand_w, sides=6)

def build_dagger(grip_a, grip_b):
    hand_w = W("hand.R")
    axis = (grip_b - grip_a).normalized()
    # Grip and a brass pommel. Wrap rings would hide under the fingers.
    tube("dagger_grip", [tuple(grip_a - axis * 0.02), tuple(grip_b)],
         0.034, "LeatherDark", hand_w, sides=10, samples_per_span=3)
    ellipsoid("pommel", tuple(grip_a - axis * 0.045), (0.040, 0.040, 0.040),
              "Brass", hand_w, seg=11, rings=8)
    # Curved guard.
    side_dir = Vector((1, 0, 0.25)).normalized()
    tube("dagger_guard",
         [tuple(grip_b - side_dir * 0.105 + axis * 0.015),
          tuple(grip_b + axis * 0.01),
          tuple(grip_b + side_dir * 0.105 + axis * 0.015)],
         (0.016, 0.016), "Brass", hand_w, sides=8, samples_per_span=3,
         radius_fn=lambda t: 0.75 + 0.5 * math.sin(math.pi * t))
    # Rusty curved blade: flat prism with a center ridge, built by hand.
    blade_dir = Vector((-0.10, -0.82, -0.55)).normalized()
    width_dir = Vector((1, 0.05, -0.18)).normalized()
    thick_dir = blade_dir.cross(width_dir).normalized()
    stations = [(0.0, 0.052), (0.14, 0.058), (0.28, 0.046), (0.40, 0.028),
                (0.50, 0.004)]
    verts, faces, uvs = [], [], []
    for dist, half_w in stations:
        c = grip_b + axis * 0.02 + blade_dir * dist \
            + Vector((0, -0.02 * (dist / 0.5) ** 2, 0.015 * (dist / 0.5) ** 2))
        thick = 0.011 * (half_w / 0.058) + 0.002
        # Cross section: left edge, ridge front, right edge, ridge back.
        ring = [c - width_dir * half_w,
                c + thick_dir * thick,
                c + width_dir * half_w,
                c - thick_dir * thick]
        for p in ring:
            verts.append(p)
            uvs.append((dist * 2.0, 0.5))
    for i in range(len(stations) - 1):
        for s in range(4):
            a = i * 4 + s
            b = i * 4 + (s + 1) % 4
            c = (i + 1) * 4 + (s + 1) % 4
            d = (i + 1) * 4 + s
            faces.append((a, b, c, d))
    add_part("dagger_blade", verts, faces, "RustySteel", hand_w, uvs,
             smooth_shading=False)

# -------------------------------------------------------------------- legs

def build_leg(side):
    sx = 1 if side == "L" else -1
    hip = J["hip." + side]
    knee = J["knee." + side]
    ankle = J["ankle." + side]
    # Short thick thigh, mostly under the tunic hem.
    tube("thigh." + side,
         [hip, (sx * 0.19, -0.01, 0.48), knee],
         (0.115, 0.082), "Skin",
         limb_weights(0.36, 0.60, "shin." + side, "thigh." + side),
         sides=11, samples_per_span=4,
         radius_fn=lambda t: 1.0 + 0.16 * math.sin(math.pi * t))
    ellipsoid("knee." + side, (sx * 0.20, -0.055, 0.34), (0.075, 0.060, 0.075),
              "Skin", W("shin." + side), seg=12, rings=9)
    # Shin with a calf bulge at the back.
    tube("shin." + side,
         [knee, (sx * 0.205, 0.015, 0.22), ankle],
         (0.078, 0.052), "Skin",
         limb_weights(0.13, 0.32, "foot." + side, "shin." + side),
         sides=11, samples_per_span=4,
         radius_fn=lambda t: 1.0 + 0.20 * math.exp(-((t - 0.30) / 0.22) ** 2))
    # Ankle wrap on the right leg only.
    if side == "R":
        wrap = []
        for i in range(9):
            a = 2 * math.pi * i / 8
            wrap.append((ankle[0] + math.cos(a) * 0.062,
                         ankle[1] + math.sin(a) * 0.062, ankle[2] + 0.045))
        tube("ankle_wrap.R", wrap, 0.022, "Cloth", W("foot.R"), sides=7,
             samples_per_span=2, flat=0.7)
    # Bare foot: long sole mass, heel, then toes with claws.
    foot_w = W("foot." + side)
    ellipsoid("foot." + side, (sx * 0.21, -0.085, 0.065), (0.085, 0.155, 0.058),
              "Skin", foot_w, seg=14, rings=10, rot=(0.06, 0, sx * 0.04))
    ellipsoid("heel." + side, (sx * 0.21, 0.055, 0.070), (0.070, 0.065, 0.062),
              "Skin", foot_w, seg=11, rings=8)
    toe_w = W("toe." + side)
    for i, (dx, length) in enumerate(((-0.058, 0.105), (-0.020, 0.125),
                                      (0.020, 0.115), (0.056, 0.090))):
        base = Vector((sx * 0.21 + dx, -0.205, 0.050))
        tip = base + Vector((dx * 0.25, -length, -0.012))
        tube("toe." + side, [tuple(base),
                             tuple(base.lerp(tip, 0.55) + Vector((0, 0, 0.012))),
                             tuple(tip)],
             (0.030, 0.020), "Skin", toe_w, sides=8, samples_per_span=3)
        cone_spike("toenail." + side, tuple(tip + Vector((0, 0.005, 0.012))),
                   tuple(tip + Vector((0, -0.045, -0.008))), 0.014,
                   "Claw", toe_w, sides=6)

# ----------------------------------------------------------------- armature

BONES = []

def define_bones():
    BONES.clear()
    BONES.append(("root", (0, 0, 0), (0, 0, 0.20), None))
    BONES.append(("hips", J["hips"], J["spine"], "root"))
    BONES.append(("spine", J["spine"], J["chest"], "hips"))
    BONES.append(("chest", J["chest"], J["neck"], "spine"))
    BONES.append(("neck", J["neck"], J["head"], "chest"))
    BONES.append(("head", J["head"], (0, -0.02, 1.95), "neck"))
    BONES.append(("jaw", (0, 0.05, 1.52), (0, -0.26, 1.40), "head"))
    for side in ("L", "R"):
        BONES.append(("ear." + side, J["earbase." + side],
                      J["eartip." + side], "head"))
        BONES.append(("upper_arm." + side, J["shoulder." + side],
                      J["elbow." + side], "chest"))
        BONES.append(("forearm." + side, J["elbow." + side],
                      J["wrist." + side], "upper_arm." + side))
        BONES.append(("hand." + side, J["wrist." + side],
                      J["handtip." + side], "forearm." + side))
        BONES.append(("thigh." + side, J["hip." + side], J["knee." + side],
                      "hips"))
        BONES.append(("shin." + side, J["knee." + side], J["ankle." + side],
                      "thigh." + side))
        BONES.append(("foot." + side, J["ankle." + side],
                      J["toebase." + side], "shin." + side))
        BONES.append(("toe." + side, J["toebase." + side],
                      J["toetip." + side], "foot." + side))

def build_armature():
    define_bones()
    arm_data = bpy.data.armatures.new("GoblinRig")
    arm = bpy.data.objects.new("GoblinRig", arm_data)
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
# A pose dict holds joint targets and torso rotations. solve_pose turns it
# into a desired world matrix per bone with two bone IK for arms and legs.

ARM_L1 = (v3(J["elbow.L"]) - v3(J["shoulder.L"])).length
ARM_L2 = (v3(J["wrist.L"]) - v3(J["elbow.L"])).length
LEG_L1 = (v3(J["knee.L"]) - v3(J["hip.L"])).length
LEG_L2 = (v3(J["ankle.L"]) - v3(J["knee.L"])).length

def base_pose():
    p = {
        "hips_pos": (0, 0, 0.62), "hips_rot": (0, 0, 0),
        "spine_rot": (0, 0, 0), "chest_rot": (0, 0, 0),
        "neck_rot": (0, 0, 0), "head_rot": (0, 0, 0),
        "jaw": 0.04, "ear_pitch": 0.0, "ear_flap": 0.0,
    }
    for side, sx in (("L", 1), ("R", -1)):
        p["hand_" + side] = J["wrist." + side]
        tip = v3(J["handtip." + side])
        wrist = v3(J["wrist." + side])
        p["hand_dir_" + side] = tuple((tip - wrist).normalized())
        p["palm_back_" + side] = (sx * 0.25, 0.95, -0.10)
        p["elbow_pole_" + side] = (sx * 0.55, 0.85, -0.20)
        p["foot_" + side] = J["ankle." + side]
        p["foot_yaw_" + side] = sx * 0.05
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
    out = {"root": Matrix.Identity(4)}
    hips_pos = v3(p["hips_pos"])
    q_hips = Euler(p["hips_rot"]).to_quaternion()
    hips_m = Matrix.Translation(hips_pos) @ q_hips.to_matrix().to_4x4()
    pos, quat = hips_pos, q_hips
    joints = {"hips": hips_pos}
    quats = {"hips": q_hips}
    for name, offset, rot_key in (
            ("spine", Vector((0, 0, 0.20)), "spine_rot"),
            ("chest", Vector((0, 0, 0.23)), "chest_rot"),
            ("neck", Vector((0, 0, 0.27)), "neck_rot"),
            ("head", Vector((0, -0.01, 0.13)), "head_rot")):
        pos = pos + quat @ offset
        quat = quat @ Euler(p[rot_key]).to_quaternion()
        joints[name] = pos
        quats[name] = quat
    order = ["hips", "spine", "chest", "neck", "head"]
    for i, name in enumerate(order):
        fwd = quats[name] @ Vector((0, -1, 0))
        if name == "head":
            y_dir = quats[name] @ Vector((0, -0.02, 1))
        else:
            y_dir = joints[order[i + 1]] - joints[name]
        out[name] = basis_matrix(joints[name], y_dir, fwd)
    head_m = Matrix.Translation(joints["head"]) \
        @ quats["head"].to_matrix().to_4x4()
    # Jaw hinge just below the ear line.
    jaw_head = head_m @ Vector((0, 0.06, 0.07))
    chin_local = Matrix.Rotation(p["jaw"], 3, "X") @ Vector((0, -0.31, -0.05))
    chin = head_m @ (Vector((0, 0.06, 0.07)) + chin_local)
    jaw_z = quats["head"] @ (Matrix.Rotation(p["jaw"], 3, "X")
                             @ Vector((0, 0.16, -0.99)))
    out["jaw"] = basis_matrix(jaw_head, chin - jaw_head, jaw_z)
    # Ears lag behind head motion.
    for side, sx in (("L", 1), ("R", -1)):
        ear_q = Euler((p["ear_pitch"], 0, -sx * p["ear_flap"])).to_quaternion()
        base_local = Vector((sx * 0.18, 0.03, 0.39))
        tip_local = base_local + ear_q @ Vector((sx * 0.52, -0.05, 0.21))
        out["ear." + side] = basis_matrix(head_m @ base_local,
                                          head_m @ tip_local - head_m @ base_local,
                                          quats["head"] @ Vector((0, -1, 0)))
    chest_m = Matrix.Translation(joints["chest"]) \
        @ quats["chest"].to_matrix().to_4x4()
    for side, sx in (("L", 1), ("R", -1)):
        shoulder = chest_m @ Vector((sx * 0.34, 0.0, 0.23))
        wrist = v3(p["hand_" + side])
        elbow, wrist = ik_joint(shoulder, wrist, ARM_L1, ARM_L2,
                                p["elbow_pole_" + side])
        pole = p["elbow_pole_" + side]
        out["upper_arm." + side] = basis_matrix(shoulder, elbow - shoulder, pole)
        out["forearm." + side] = basis_matrix(elbow, wrist - elbow, pole)
        out["hand." + side] = basis_matrix(wrist, p["hand_dir_" + side],
                                           p["palm_back_" + side])
        hip_joint = hips_m @ Vector((sx * 0.17, 0, 0))
        ankle = v3(p["foot_" + side])
        knee, ankle = ik_joint(hip_joint, ankle, LEG_L1, LEG_L2,
                               (sx * 0.08, -1.0, 0.10))
        back = Vector((sx * 0.05, 1.0, -0.08))
        out["thigh." + side] = basis_matrix(hip_joint, knee - hip_joint, back)
        out["shin." + side] = basis_matrix(knee, ankle - knee, back)
        foot_q = (Quaternion((0, 0, 1), p["foot_yaw_" + side])
                  @ Quaternion((1, 0, 0), p["foot_pitch_" + side]))
        toe_base = ankle + foot_q @ Vector((0, -0.21, -0.055))
        toe_q = foot_q @ Quaternion((1, 0, 0), -p["toe_bend_" + side])
        toe_tip = toe_base + toe_q @ Vector((0, -0.11, -0.015))
        out["foot." + side] = basis_matrix(ankle, toe_base - ankle,
                                           foot_q @ Vector((0, 0.35, -1)))
        out["toe." + side] = basis_matrix(toe_base, toe_tip - toe_base,
                                          toe_q @ Vector((0, 0.25, -1)))
    return out

def apply_pose(armature, desired):
    rest = {name: armature.data.bones[name].matrix_local
            for name, _h, _t, _p in BONES}
    parents = {name: parent for name, _h, _t, parent in BONES}
    for name, _h, _t, parent in BONES:
        pb = armature.pose.bones[name]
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
        # Verified against every clip: hips is the only bone whose
        # pose location is ever nonzero. The rest are pure rotations
        # about their rest heads, so location keys would be dead data.
        # The root rotation key must stay even though it is constant:
        # the glTF exporter bakes its bone axis conversion into that
        # channel, and without it the reimported goblin lies on its
        # back with height along -Y. Verified by clean reimport.
        if name == "hips":
            pb.keyframe_insert("location", frame=frame)

# -------------------------------------------------------------------- clips

def idle_pose(phase):
    p = base_pose()
    t = phase * 2 * math.pi
    breath = math.sin(t * 2)
    # Hunched idle: chest pitched forward, head scanning, ears twitching.
    p["hips_pos"] = (0.014 * math.sin(t), 0, 0.612 + 0.006 * breath)
    p["hips_rot"] = (-0.10, 0.03 * math.sin(t), 0.04 * math.sin(t))
    p["spine_rot"] = (-0.10, 0, -0.03 * math.sin(t))
    p["chest_rot"] = (-0.12 + 0.025 * breath, 0, -0.05 * math.sin(t))
    p["neck_rot"] = (0.10, 0, 0.04 * math.sin(t + 0.7))
    # Integer loop frequencies only: a half frequency yaw term pops
    # about 11 degrees at the idle loop wrap.
    p["head_rot"] = (0.10 + 0.05 * math.sin(t * 2 + 0.5), 0,
                     0.22 * (0.82 * math.sin(t + 0.4) +
                             0.30 * math.sin(t * 2 - 0.7)))
    p["hand_L"] = (0.515, -0.06 + 0.02 * math.sin(t * 2), 0.60)
    p["hand_R"] = (-0.515, -0.07, 0.61 + 0.012 * breath)
    p["jaw"] = 0.06 + 0.05 * max(0.0, math.sin(t * 2 + 2.0))
    p["ear_pitch"] = 0.06 * math.sin(t * 2 - 0.9)
    p["ear_flap"] = 0.05 * math.sin(t - 0.6)
    return p

def move_pose(phase):
    p = base_pose()
    t = phase * 2 * math.pi
    stride = 0.30
    for side, off in (("L", 0.0), ("R", 0.5)):
        s = (phase + off) % 1.0
        sx = 1 if side == "L" else -1
        if s < 0.58:
            u = s / 0.58
            along = lerp(stride / 2, -stride / 2, u)
            z = 0.11 + 0.02 * smooth(clamp((u - 0.65) * 2.8, 0, 1))
            pitch = lerp(0.30, 0.0, smooth(clamp(u * 3, 0, 1))) \
                - 0.50 * smooth(clamp((u - 0.62) * 2.6, 0, 1))
            toe = lerp(0.05, 0.75, smooth(clamp((u - 0.60) * 2.5, 0, 1)))
        else:
            u = (s - 0.58) / 0.42
            along = lerp(-stride / 2, stride / 2, smoother(u))
            z = 0.11 + 0.11 * (math.sin(math.pi * u) ** 0.85)
            pitch = lerp(-0.38, 0.28, smooth(u))
            toe = lerp(0.6, 0.08, smooth(u))
        p["foot_" + side] = (sx * 0.21, -along, z)
        p["foot_pitch_" + side] = pitch
        p["toe_bend_" + side] = toe
    sway = math.sin(t)
    bob = 0.022 * math.sin(t * 2 + 0.6)
    p["hips_pos"] = (0.024 * sway, 0, 0.588 + bob)
    p["hips_rot"] = (-0.16, 0.07 * sway, 0.16 * sway)
    p["spine_rot"] = (-0.08, 0, -0.08 * sway)
    p["chest_rot"] = (-0.14, -0.03 * sway, -0.18 * sway)
    p["neck_rot"] = (0.12, 0, 0.04 * sway)
    p["head_rot"] = (0.10, 0.02 * sway, 0.08 * sway)
    arm = 0.17 * math.cos(t)
    # Arms counter-swing against the legs; dagger arm swings less.
    p["hand_L"] = (0.52, -0.04 + arm, 0.60 + bob * 0.8)
    p["hand_R"] = (-0.52, -0.06 - arm * 0.55, 0.615 + bob * 0.8)
    p["jaw"] = 0.08 + 0.03 * math.sin(t * 2)
    # Ears lag a quarter cycle behind the bob.
    p["ear_pitch"] = 0.16 * math.sin(t * 2 - 1.4)
    p["ear_flap"] = 0.10 * math.sin(t - 0.9)
    return p

def interp_keys(keys, t):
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

def windup_pose(phase):
    """Dagger anticipation: crouch, twist away, blade cocked high.

    Ends still cocked and trembling so the Attack slash can fire
    straight out of it. The jaw opens and the ears pin back as the
    windup deepens.
    """
    start = idle_pose(0.10)
    cocked = base_pose()
    cocked.update({
        "hips_pos": (0, 0.05, 0.552), "hips_rot": (-0.20, 0, -0.18),
        "spine_rot": (-0.08, 0, -0.14), "chest_rot": (-0.10, 0, -0.48),
        "neck_rot": (0.12, 0, 0.14), "head_rot": (0.06, 0, 0.30),
        "hand_R": (-0.66, 0.26, 1.30), "hand_dir_R": (-0.30, 0.50, 0.82),
        "palm_back_R": (-0.85, -0.35, 0.35),
        "elbow_pole_R": (-0.80, 0.60, -0.40),
        "hand_L": (0.50, -0.38, 0.80), "hand_dir_L": (0.15, -0.80, -0.55),
        "jaw": 0.48, "ear_pitch": -0.30, "ear_flap": 0.18,
        "foot_L": (0.23, -0.22, 0.11), "foot_R": (-0.23, 0.20, 0.115),
        "foot_pitch_R": -0.40, "toe_bend_R": 0.65,
    })
    tremble = dict(cocked)
    tremble.update({
        "hips_pos": (0.008, 0.045, 0.545), "chest_rot": (-0.11, 0, -0.53),
        "hand_R": (-0.685, 0.29, 1.345), "jaw": 0.56,
        "ear_pitch": -0.36, "ear_flap": 0.24,
    })
    ready = dict(cocked)
    ready.update({
        "hips_pos": (0, 0.035, 0.560), "chest_rot": (-0.10, 0, -0.44),
        "hand_R": (-0.625, 0.20, 1.27), "jaw": 0.52,
    })
    p = interp_keys([(0.0, start), (0.55, cocked), (0.80, tremble),
                     (1.0, ready)], phase)
    # Growing tremble through the cocked hold. Windup is 15 frames at
    # 30 fps, a 0.467 second clip against the 0.45 second runtime
    # windup state, so the telegraph plays at near unit time scale.
    env = smooth(clamp((phase - 0.50) / 0.50, 0.0, 1.0))
    env = env * env
    if env > 0.0:
        cycles = 15 / 30.0 * 9.0
        tr = math.sin(phase * 2 * math.pi * cycles)
        tr2 = math.sin(phase * 2 * math.pi * cycles * 1.37 + 1.3)
        hx, hy, hz = p["hips_pos"]
        p["hips_pos"] = (hx + 0.004 * env * tr2, hy,
                         hz + 0.005 * env * tr)
        hx, hy, hz = p["hand_R"]
        p["hand_R"] = (hx + 0.008 * env * tr2, hy + 0.011 * env * tr,
                       hz + 0.009 * env * tr2)
        cx, cy, cz = p["chest_rot"]
        p["chest_rot"] = (cx + 0.014 * env * tr2, cy,
                          cz + 0.020 * env * tr)
        p["jaw"] = p["jaw"] + 0.035 * env * (0.5 + 0.5 * tr)
        p["ear_pitch"] = p["ear_pitch"] + 0.06 * env * tr
        p["ear_flap"] = p["ear_flap"] + 0.05 * env * tr2
    return p

def strafe_pose(phase):
    """Sideways step toward the character left (+X).

    The chest stays turned toward the target in front while the feet
    yaw about 60 degrees toward the travel direction, so the toes
    point where the body is going. Stance feet drag back against the
    travel, swing feet lift and reach out, hips sway over the stance
    leg and the dagger stays up in guard.
    """
    p = base_pose()
    t = phase * 2 * math.pi
    stride = 0.34
    for side, off in (("L", 0.0), ("R", 0.5)):
        s = (phase + off) % 1.0
        sx = 1 if side == "L" else -1
        if s < 0.58:
            u = s / 0.58
            along = lerp(stride / 2, -stride / 2, u)
            z = 0.11 + 0.015 * smooth(clamp((u - 0.7) * 3.0, 0, 1))
            pitch = lerp(0.22, 0.0, smooth(clamp(u * 3, 0, 1))) \
                - 0.42 * smooth(clamp((u - 0.62) * 2.6, 0, 1))
            toe = lerp(0.05, 0.65, smooth(clamp((u - 0.60) * 2.5, 0, 1)))
        else:
            u = (s - 0.58) / 0.42
            along = lerp(-stride / 2, stride / 2, smoother(u))
            z = 0.11 + 0.10 * (math.sin(math.pi * u) ** 0.85)
            pitch = lerp(-0.32, 0.20, smooth(u))
            toe = lerp(0.55, 0.08, smooth(u))
        p["foot_" + side] = (sx * 0.21 + along, 0.01, z)
        p["foot_yaw_" + side] = 1.05 + sx * 0.07
        p["foot_pitch_" + side] = pitch
        p["toe_bend_" + side] = toe
    sway = math.sin(t)
    bob = 0.018 * math.sin(t * 2 + 0.6)
    # Lean into the travel direction, chest counter turned to target.
    p["hips_pos"] = (0.030 * sway, 0, 0.578 + bob)
    p["hips_rot"] = (-0.14, 0.15, 0.14 * sway)
    p["spine_rot"] = (-0.06, 0.05, -0.10 * sway)
    p["chest_rot"] = (-0.12, 0.08, 0.24 - 0.12 * sway)
    p["neck_rot"] = (0.12, 0, -0.10)
    p["head_rot"] = (0.08, 0, -0.20 + 0.05 * sway)
    p["hand_R"] = (-0.46, -0.38, 0.98 + bob)
    p["hand_dir_R"] = (-0.35, -0.80, 0.45)
    p["palm_back_R"] = (-0.55, 0.25, 0.80)
    p["elbow_pole_R"] = (-0.55, 0.75, -0.35)
    p["hand_L"] = (0.54, -0.22 + 0.10 * math.cos(t), 0.82 + bob)
    p["hand_dir_L"] = (0.25, -0.65, -0.70)
    p["jaw"] = 0.30 + 0.06 * math.sin(t * 2)
    p["ear_pitch"] = 0.14 * math.sin(t * 2 - 1.4)
    p["ear_flap"] = 0.12 * math.sin(t - 0.9)
    return p

def flee_pose(phase):
    """Panicked run away from the fight.

    Long bounding strides with high knee lift, a hard forward lean,
    arms pumping wide with the dagger flailing, jaw open and the head
    twisting back over the shoulder to check the pursuer. Ears stream
    back. In place loop, travel is toward -Y like Move.
    """
    p = base_pose()
    t = phase * 2 * math.pi
    stride = 0.48
    for side, off in (("L", 0.0), ("R", 0.5)):
        s = (phase + off) % 1.0
        sx = 1 if side == "L" else -1
        if s < 0.52:
            u = s / 0.52
            along = lerp(stride / 2, -stride / 2, u)
            z = 0.11 + 0.03 * smooth(clamp((u - 0.6) * 2.6, 0, 1))
            pitch = lerp(0.34, 0.0, smooth(clamp(u * 3, 0, 1))) \
                - 0.62 * smooth(clamp((u - 0.55) * 2.4, 0, 1))
            toe = lerp(0.05, 0.85, smooth(clamp((u - 0.55) * 2.4, 0, 1)))
        else:
            u = (s - 0.52) / 0.48
            along = lerp(-stride / 2, stride / 2, smoother(u))
            z = 0.11 + 0.17 * (math.sin(math.pi * u) ** 0.8)
            pitch = lerp(-0.45, 0.32, smooth(u))
            toe = lerp(0.7, 0.08, smooth(u))
        p["foot_" + side] = (sx * 0.20, -along, z)
        p["foot_pitch_" + side] = pitch
        p["toe_bend_" + side] = toe
    sway = math.sin(t)
    bob = 0.034 * math.sin(t * 2 + 0.7)
    p["hips_pos"] = (0.026 * sway, 0, 0.585 + bob)
    p["hips_rot"] = (0.20, 0.08 * sway, 0.20 * sway)
    p["spine_rot"] = (0.14, 0, -0.10 * sway)
    p["chest_rot"] = (0.16, -0.04 * sway, -0.24 * sway)
    p["neck_rot"] = (-0.10, 0, 0.16)
    # Head craned back over the left shoulder, scanning while running.
    p["head_rot"] = (-0.12, 0.06 * sway, 0.52 + 0.30 * math.sin(t))
    pump = 0.30 * math.cos(t)
    p["hand_L"] = (0.56, -0.10 + pump, 0.88 + bob)
    p["hand_dir_L"] = (0.30, -0.55, -0.75)
    p["elbow_pole_L"] = (0.65, 0.80, -0.30)
    p["hand_R"] = (-0.58, -0.12 - pump, 0.92 + bob)
    p["hand_dir_R"] = (-0.35, -0.45, -0.80)
    p["elbow_pole_R"] = (-0.65, 0.80, -0.30)
    p["jaw"] = 0.52 + 0.12 * math.sin(t * 2 + 1.0)
    p["ear_pitch"] = 0.34 + 0.14 * math.sin(t * 2 - 1.2)
    p["ear_flap"] = 0.16 * math.sin(t - 0.8)
    return p

def attack_pose(phase):
    start = idle_pose(0.10)
    antic = base_pose()
    antic.update({
        "hips_pos": (0, 0.04, 0.575), "hips_rot": (-0.18, 0, -0.14),
        "spine_rot": (-0.08, 0, -0.10), "chest_rot": (-0.10, 0, -0.38),
        "neck_rot": (0.12, 0, 0.10), "head_rot": (0.08, 0, 0.24),
        "hand_R": (-0.62, 0.22, 1.18), "hand_dir_R": (-0.25, 0.55, 0.80),
        "palm_back_R": (-0.85, -0.35, 0.35),
        "elbow_pole_R": (-0.75, 0.65, -0.35),
        "hand_L": (0.48, -0.34, 0.82), "hand_dir_L": (0.15, -0.75, -0.60),
        "jaw": 0.42, "ear_pitch": -0.22, "ear_flap": 0.14,
        "foot_L": (0.22, -0.20, 0.11), "foot_R": (-0.22, 0.18, 0.115),
        "foot_pitch_R": -0.35, "toe_bend_R": 0.6,
    })
    slash = base_pose()
    slash.update({
        "hips_pos": (0, -0.05, 0.585), "hips_rot": (-0.24, 0, 0.16),
        "spine_rot": (-0.12, 0, 0.12), "chest_rot": (-0.16, 0, 0.42),
        "neck_rot": (0.14, 0, -0.12), "head_rot": (0.10, 0, -0.26),
        "hand_R": (0.40, -0.55, 1.08), "hand_dir_R": (0.92, -0.18, 0.12),
        "palm_back_R": (-0.20, 0.30, 0.93),
        "elbow_pole_R": (-0.20, 0.85, -0.45),
        "hand_L": (0.58, 0.20, 0.72), "hand_dir_L": (0.30, 0.55, -0.75),
        "jaw": 0.55, "ear_pitch": 0.28, "ear_flap": -0.10,
        "foot_L": (0.22, -0.24, 0.11), "foot_R": (-0.22, 0.22, 0.12),
        "foot_pitch_R": -0.45, "toe_bend_R": 0.75,
    })
    settle = idle_pose(0.35)
    settle["hips_pos"] = (0, -0.01, 0.595)
    settle["jaw"] = 0.18
    return interp_keys([(0.0, start), (0.34, antic), (0.58, slash),
                        (0.74, slash), (1.0, settle)], phase)

def hurt_pose(phase):
    start = idle_pose(0.2)
    hit = base_pose()
    hit.update({
        "hips_pos": (0.02, 0.07, 0.565), "hips_rot": (0.16, 0.06, -0.16),
        "spine_rot": (0.12, 0, -0.08), "chest_rot": (0.20, 0, -0.22),
        "neck_rot": (0.16, 0, 0.08), "head_rot": (0.34, 0, 0.20),
        "hand_L": (0.66, 0.12, 1.02), "hand_dir_L": (0.55, 0.30, 0.75),
        "hand_R": (-0.64, 0.10, 0.95), "hand_dir_R": (-0.45, 0.50, -0.70),
        "jaw": 0.62, "ear_pitch": 0.38, "ear_flap": 0.30,
        "foot_L": (0.23, 0.05, 0.11), "foot_R": (-0.22, -0.04, 0.11),
    })
    recover = idle_pose(0.45)
    recover["hips_pos"] = (0, 0.025, 0.59)
    recover["jaw"] = 0.20
    return interp_keys([(0.0, start), (0.24, hit), (0.55, hit),
                        (1.0, recover)], phase)

def death_pose(phase):
    start = idle_pose(0.15)
    buckle = base_pose()
    buckle.update({
        "hips_pos": (0.01, 0.04, 0.34), "hips_rot": (0.30, 0.05, -0.12),
        "spine_rot": (0.10, 0, -0.06), "chest_rot": (0.18, 0, -0.14),
        "neck_rot": (0.14, 0, 0.10), "head_rot": (0.38, 0, 0.24),
        "hand_L": (0.62, 0.08, 0.48), "hand_dir_L": (0.40, 0.35, -0.85),
        "hand_R": (-0.60, 0.12, 0.42), "hand_dir_R": (-0.30, 0.50, -0.80),
        "jaw": 0.58, "ear_pitch": 0.30, "ear_flap": 0.22,
        "foot_L": (0.24, -0.05, 0.11), "foot_R": (-0.23, 0.03, 0.11),
        "foot_pitch_L": -0.3, "foot_pitch_R": -0.2,
    })
    fallen = base_pose()
    fallen.update({
        "hips_pos": (0.0, 0.26, 0.16), "hips_rot": (1.28, 0.04, -0.08),
        "spine_rot": (0.08, 0, 0), "chest_rot": (0.12, 0, -0.10),
        "neck_rot": (0.14, 0, 0.20), "head_rot": (0.26, 0, 0.52),
        "hand_L": (0.72, 0.10, 0.12), "hand_dir_L": (0.85, 0.25, -0.45),
        "palm_back_L": (0.10, -0.40, 0.90),
        "hand_R": (-0.68, 0.26, 0.11), "hand_dir_R": (-0.80, 0.45, -0.40),
        "palm_back_R": (-0.10, -0.30, 0.94),
        "jaw": 0.72, "ear_pitch": 0.42, "ear_flap": 0.35,
        "foot_L": (0.26, -0.08, 0.12), "foot_R": (-0.24, -0.01, 0.11),
        "foot_yaw_L": 0.45, "foot_yaw_R": -0.30,
        "foot_pitch_L": -0.55, "foot_pitch_R": -0.40,
        "toe_bend_L": 0.3, "toe_bend_R": 0.25,
        "elbow_pole_L": (0.7, 0.4, -0.6), "elbow_pole_R": (-0.7, 0.4, -0.6),
    })
    return interp_keys([(0.0, start), (0.36, buckle), (0.72, fallen),
                        (1.0, fallen)], phase)

CLIPS = [
    # name, frames at 30 fps, loop, key step, pose function
    ("Idle", 60, True, 3, idle_pose),
    ("Move", 24, True, 2, move_pose),
    ("Windup", 15, False, 1, windup_pose),
    ("Attack", 24, False, 1, attack_pose),
    ("Hurt", 15, False, 1, hurt_pose),
    ("Death", 45, False, 3, death_pose),
    ("Strafe", 24, True, 2, strafe_pose),
    ("Flee", 18, True, 2, flee_pose),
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
            apply_pose(armature, solve_pose(fn(phase)))
            keyframe_pose(armature, frame, prev_quats)
    armature.animation_data.action = bpy.data.actions["Idle"]
    scene.frame_set(1)

# ---------------------------------------------------------------------- main

def mesh_stats(obj):
    mesh = obj.data
    mesh.calc_loop_triangles()
    tris = len(mesh.loop_triangles)
    corners = [obj.matrix_world @ v.co for v in mesh.vertices]
    lo = Vector((min(c.x for c in corners), min(c.y for c in corners),
                 min(c.z for c in corners)))
    hi = Vector((max(c.x for c in corners), max(c.y for c in corners),
                 max(c.z for c in corners)))
    unweighted = 0
    for vert in mesh.vertices:
        total = sum(g.weight for g in vert.groups)
        if total < 0.001:
            unweighted += 1
    return tris, lo, hi, unweighted

def main():
    clean_scene()
    make_materials()
    build_head()
    build_torso()
    build_arm("L")
    build_arm("R")
    build_leg("L")
    build_leg("R")
    armature = build_armature()
    body = join_parts("GoblinBody", armature)
    build_clips(armature)
    # Pose position must stay on so the glTF exporter samples real motion.
    armature.data.pose_position = "POSE"
    armature.animation_data.action = bpy.data.actions["Idle"]
    bpy.context.scene.frame_set(1)
    bpy.context.view_layer.update()
    tris, lo, hi, unweighted = mesh_stats(body)
    stats = {
        "tris": tris,
        "verts": len(body.data.vertices),
        "bones": len(BONES),
        "clips": [c[0] for c in CLIPS],
        "materials": [m.name for m in body.data.materials],
        "uv_layers": len(body.data.uv_layers),
        "groups": len(body.vertex_groups),
        "unweighted_verts": unweighted,
        "bbox_min": [round(v, 3) for v in lo],
        "bbox_max": [round(v, 3) for v in hi],
        "height": round(hi.z - lo.z, 3),
        "bbox_center": [round((lo[i] + hi[i]) / 2, 3) for i in range(3)],
    }
    glb_path = GLB_PATH
    os.makedirs(os.path.dirname(glb_path), exist_ok=True)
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
        # Drop constant translation and scale channels the optimizer
        # would otherwise keep for every bone, and start clips at 0.
        export_optimize_animation_keep_anim_armature=False,
        export_anim_slide_to_zero=True,
        export_skins=True,
        export_morph=False,
        export_cameras=False,
        export_lights=False,
        use_selection=True,
    )
    stats["glb_bytes"] = os.path.getsize(glb_path)
    stats["glb_path"] = glb_path
    print("REPORT " + json.dumps(stats))

main()

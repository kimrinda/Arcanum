"""Build an original kingdom lantern post prop and export it as GLB.

Run headless:
  blender -b --factory-startup --python build_lantern.py -- --out <dir>

Spec first prop workflow: measured parts, one editable script, fixed review
render, then export. Stone base, timber post, iron bracket and a hanging
lantern with warm emissive glass. Height is about 2.9 m.
"""
import bpy
import json
import math
import os
import sys
from mathutils import Vector, Euler

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
OUT = os.path.expanduser("~/workspace/your_files/arcanum-blender-experiment")
for i, a in enumerate(argv):
    if a == "--out" and i + 1 < len(argv):
        OUT = os.path.expanduser(argv[i + 1])
os.makedirs(OUT, exist_ok=True)

bpy.ops.object.select_all(action="SELECT")
bpy.ops.object.delete()
for block in (bpy.data.meshes, bpy.data.materials, bpy.data.images):
    for item in list(block):
        block.remove(item)

MATS = {}

def mat(name, color, rough, metallic=0.0, emission=None, estr=0.0):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    bsdf = m.node_tree.nodes["Principled BSDF"]
    bsdf.inputs["Base Color"].default_value = (*color, 1.0)
    bsdf.inputs["Roughness"].default_value = rough
    bsdf.inputs["Metallic"].default_value = metallic
    if emission:
        bsdf.inputs["Emission Color"].default_value = (*emission, 1.0)
        bsdf.inputs["Emission Strength"].default_value = estr
    MATS[name] = m
    return m

mat("Stone", (0.15, 0.15, 0.18), 0.9)
mat("StoneDark", (0.07, 0.07, 0.09), 0.95)
mat("Timber", (0.11, 0.055, 0.022), 0.82)
mat("TimberDark", (0.055, 0.028, 0.013), 0.88)
mat("Iron", (0.16, 0.16, 0.19), 0.45, metallic=0.85)
mat("Brass", (0.55, 0.40, 0.18), 0.35, metallic=0.9)
mat("LanternGlass", (1.0, 0.62, 0.22), 0.3,
    emission=(1.0, 0.55, 0.16), estr=3.2)
mat("RoofTile", (0.15, 0.04, 0.025), 0.85)

PARTS = []

def finish(obj, mat_name, bevel=0.0):
    if bevel:
        mod = obj.modifiers.new("bev", "BEVEL")
        mod.width = bevel
        mod.segments = 2
        bpy.context.view_layer.objects.active = obj
        bpy.ops.object.modifier_apply(modifier=mod.name)
    if mat_name:
        obj.data.materials.append(MATS[mat_name])
    PARTS.append(obj)
    return obj

def box(name, loc, size, mat_name, rot=None, bevel=0.006):
    bpy.ops.mesh.primitive_cube_add(location=loc)
    obj = bpy.context.active_object
    obj.name = name
    obj.dimensions = size
    if rot:
        obj.rotation_euler = Euler(rot)
    bpy.ops.object.transform_apply(location=False, rotation=True, scale=True)
    return finish(obj, mat_name, bevel=min(bevel, min(size) * 0.4))

def cylinder(name, loc, radius, depth, mat_name, vertices=14, rot=None,
             radius2=None):
    bpy.ops.mesh.primitive_cone_add(
        vertices=vertices, radius1=radius,
        radius2=radius if radius2 is None else radius2,
        depth=depth, location=loc)
    obj = bpy.context.active_object
    obj.name = name
    if rot:
        obj.rotation_euler = Euler(rot)
        bpy.ops.object.transform_apply(location=False, rotation=True,
                                       scale=False)
    for poly in obj.data.polygons:
        poly.use_smooth = True
    return finish(obj, mat_name)

def tube(name, points, radius, mat_name, sides=8):
    pts = [Vector(p) for p in points]
    verts, faces = [], []
    up = Vector((0, 0, 1))
    for i, p in enumerate(pts):
        if i == 0:
            tangent = (pts[1] - pts[0]).normalized()
        elif i == len(pts) - 1:
            tangent = (pts[-1] - pts[-2]).normalized()
        else:
            tangent = (pts[i + 1] - pts[i - 1]).normalized()
        ref = up if abs(tangent.z) < 0.92 else Vector((0, 1, 0))
        n = tangent.cross(ref).normalized()
        b = tangent.cross(n).normalized()
        for s in range(sides):
            a = 2 * math.pi * s / sides
            verts.append(p + n * math.cos(a) * radius
                         + b * math.sin(a) * radius)
    for i in range(len(pts) - 1):
        for s in range(sides):
            a = i * sides + s
            bb = i * sides + (s + 1) % sides
            faces.append((a, bb, (i + 1) * sides + (s + 1) % sides,
                          (i + 1) * sides + s))
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata([tuple(v) for v in verts], [], faces)
    mesh.update()
    uv = mesh.uv_layers.new(name="UVMap")
    for loop in mesh.loops:
        uv.data[loop.index].uv = (0.5, 0.5)
    for poly in mesh.polygons:
        poly.use_smooth = True
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    return finish(obj, mat_name)

# Stone base: stepped plinth with a tapered socket.
box("plinth_low", (0, 0, 0.09), (0.62, 0.62, 0.18), "StoneDark", bevel=0.02)
box("plinth_high", (0, 0, 0.26), (0.46, 0.46, 0.18), "Stone", bevel=0.018)
cylinder("socket", (0, 0, 0.46), 0.17, 0.24, "StoneDark", vertices=8,
         radius2=0.135)
for a in (45, 135, 225, 315):
    rad = math.radians(a)
    box("plinth_trim", (math.cos(rad) * 0.27, math.sin(rad) * 0.27, 0.185),
        (0.09, 0.09, 0.05), "Stone", rot=(0, 0, rad), bevel=0.01)

# Timber post with iron bands and a slight taper made of stacked sections.
cylinder("post_low", (0, 0, 0.95), 0.075, 0.85, "Timber", vertices=10,
         radius2=0.068)
cylinder("post_high", (0, 0, 1.95), 0.068, 1.20, "Timber", vertices=10,
         radius2=0.055)
for z in (0.62, 1.38, 2.18):
    cylinder("iron_band", (0, 0, z), 0.082 if z < 1 else 0.072, 0.055,
             "Iron", vertices=12)
# Crossarm toward -Y with a diagonal brace and end cap.
box("crossarm", (0, -0.34, 2.52), (0.085, 0.86, 0.085), "TimberDark",
    bevel=0.012)
box("brace", (0, -0.30, 2.24), (0.055, 0.78, 0.055), "Timber",
    rot=(math.radians(48), 0, 0), bevel=0.01)
cylinder("post_cap", (0, 0, 2.66), 0.085, 0.22, "TimberDark", vertices=10,
         radius2=0.02)
cylinder("finial", (0, 0, 2.83), 0.045, 0.09, "Brass", vertices=10,
         radius2=0.012)
box("arm_cap", (0, -0.79, 2.52), (0.11, 0.05, 0.11), "Iron", bevel=0.01)

# Hanging lantern: chain links, cap, glass body, frame ribs, base tray.
for i in range(4):
    z = 2.44 - i * 0.055
    rot = (math.pi / 2, 0, 0) if i % 2 else (0, math.pi / 2, 0)
    bpy.ops.mesh.primitive_torus_add(major_radius=0.028, minor_radius=0.007,
                                     major_segments=12, minor_segments=6,
                                     location=(0, -0.72, z), rotation=rot)
    finish(bpy.context.active_object, "Iron")
cylinder("lantern_cap", (0, -0.72, 2.16), 0.175, 0.13, "RoofTile",
         vertices=8, radius2=0.045)
cylinder("lantern_collar", (0, -0.72, 2.075), 0.145, 0.045, "Iron",
         vertices=8)
cylinder("lantern_glass", (0, -0.72, 1.90), 0.128, 0.32, "LanternGlass",
         vertices=8, radius2=0.108)
for k in range(8):
    a = 2 * math.pi * k / 8 + math.pi / 8
    x, y = math.cos(a) * 0.133, -0.72 + math.sin(a) * 0.133
    box("lantern_rib", (x, y, 1.90), (0.018, 0.018, 0.35), "Iron",
        rot=(0, 0, a), bevel=0.004)
cylinder("lantern_tray", (0, -0.72, 1.715), 0.145, 0.04, "Iron", vertices=8,
         radius2=0.115)
cylinder("lantern_drop", (0, -0.72, 1.655), 0.012, 0.09, "Brass",
         vertices=8, radius2=0.035)
# Curved iron scroll between post and arm.
scroll = []
for i in range(13):
    t = i / 12
    scroll.append((0, -0.05 - 0.42 * t,
                   2.06 + 0.40 * math.sin(t * math.pi * 0.72)))
tube("scroll", scroll, 0.016, "Iron", sides=7)

# Join into one prop mesh and export.
bpy.ops.object.select_all(action="DESELECT")
for obj in PARTS:
    obj.select_set(True)
bpy.context.view_layer.objects.active = PARTS[0]
bpy.ops.object.join()
prop = bpy.context.active_object
prop.name = "LanternPost"
prop.data.name = "LanternPost"
prop.data.calc_loop_triangles()
stats = {"tris": len(prop.data.loop_triangles),
         "verts": len(prop.data.vertices),
         "materials": [m.name for m in prop.data.materials]}
blend_path = os.path.join(OUT, "lantern-post-v1.blend")
bpy.ops.wm.save_as_mainfile(filepath=blend_path)
glb_path = os.path.join(OUT, "lantern-post-v1.glb")
bpy.ops.export_scene.gltf(filepath=glb_path, export_format="GLB",
                          export_yup=True, export_apply=False,
                          export_animations=False, export_cameras=False,
                          export_lights=False)
stats["glb_bytes"] = os.path.getsize(glb_path)
stats["glb_path"] = glb_path
print("REPORT " + json.dumps(stats))

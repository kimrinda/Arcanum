"""Reimport a GLB into a fresh Blender scene and report what arrived.

Run headless:
  blender -b --factory-startup --python qa_glb.py -- <file.glb>

Prints one QA JSON line: objects, meshes, triangles, bones, clips with
durations, materials, images, bounding box, unweighted vertices and
missing texture references.
"""
import bpy
import json
import os
import sys
from mathutils import Vector

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
if not argv:
    print("QA_ERROR no glb path given")
    sys.exit(1)
path = os.path.expanduser(argv[0])

bpy.ops.object.select_all(action="SELECT")
bpy.ops.object.delete()
bpy.ops.import_scene.gltf(filepath=path)

report = {"file": path, "bytes": os.path.getsize(path)}
objects = list(bpy.context.scene.objects)
report["objects"] = [{"name": o.name, "type": o.type} for o in objects]
# The glTF importer adds an Icosphere bone display helper that is not in
# the GLB itself. Exclude it from mesh metrics.
meshes = [o for o in objects if o.type == "MESH" and o.name != "Icosphere"]
armatures = [o for o in objects if o.type == "ARMATURE"]
total_tris = 0
mesh_rows = []
lo_all = Vector((1e9, 1e9, 1e9))
hi_all = Vector((-1e9, -1e9, -1e9))
for obj in meshes:
    mesh = obj.data
    mesh.calc_loop_triangles()
    tris = len(mesh.loop_triangles)
    total_tris += tris
    unweighted = 0
    max_influences = 0
    for vert in mesh.vertices:
        weights = [g.weight for g in vert.groups if g.weight > 0.001]
        if not weights:
            unweighted += 1
        max_influences = max(max_influences, len(weights))
    corners = [obj.matrix_world @ Vector(c) for c in obj.bound_box]
    for c in corners:
        lo_all = Vector((min(lo_all.x, c.x), min(lo_all.y, c.y),
                         min(lo_all.z, c.z)))
        hi_all = Vector((max(hi_all.x, c.x), max(hi_all.y, c.y),
                         max(hi_all.z, c.z)))
    mesh_rows.append({
        "name": obj.name,
        "tris": tris,
        "verts": len(mesh.vertices),
        "materials": [m.name if m else None for m in mesh.materials],
        "uv_layers": len(mesh.uv_layers),
        "vertex_groups": len(obj.vertex_groups),
        "unweighted_verts": unweighted,
        "max_influences": max_influences,
        "armature_modifiers": [m.object.name if m.object else None
                               for m in obj.modifiers
                               if m.type == "ARMATURE"],
    })
report["meshes"] = mesh_rows
report["total_tris"] = total_tris
report["bbox_min"] = [round(v, 3) for v in lo_all]
report["bbox_max"] = [round(v, 3) for v in hi_all]
report["size_m"] = [round(hi_all[i] - lo_all[i], 3) for i in range(3)]
report["bones"] = []
for arm in armatures:
    report["bones"] = sorted(b.name for b in arm.data.bones)
report["bone_count"] = len(report["bones"])
fps = bpy.context.scene.render.fps / bpy.context.scene.render.fps_base
clips = []
for action in bpy.data.actions:
    start, end = action.frame_range
    clips.append({
        "name": action.name,
        "frames": [round(start, 1), round(end, 1)],
        "duration_s": round((end - start) / fps, 3) if fps else None,
    })
report["clips"] = sorted(clips, key=lambda c: c["name"])
report["materials"] = sorted(m.name for m in bpy.data.materials)
images = []
missing = []
for img in bpy.data.images:
    packed = bool(img.packed_file)
    images.append({"name": img.name, "size": list(img.size),
                   "packed": packed, "filepath": img.filepath})
    if not packed and img.filepath and not os.path.exists(
            bpy.path.abspath(img.filepath)):
        missing.append(img.name)
report["images"] = images
report["missing_textures"] = missing
print("QA " + json.dumps(report))

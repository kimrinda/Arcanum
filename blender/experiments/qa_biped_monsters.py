"""Reimport the four biped monster GLBs and report measured QA metrics.

Run headless:
  blender -b --factory-startup --python qa_biped_monsters.py
  blender -b --factory-startup --python qa_biped_monsters.py -- --out <json>

For each GLB: bytes, triangles, bones, clips with durations, evaluated
bounding box in the Idle pose, unweighted vertices, max influences,
missing textures, a frozen clip check from sampled pose bone positions,
floor penetration per clip and Move foot lift ranges.
"""
import bpy
import json
import math
import os
import sys
from mathutils import Vector

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
PROJECT_DIR = os.path.dirname(os.path.dirname(SCRIPT_DIR))
FILES = ["goblin.glb", "skeleton-enemy.glb", "dark-mage.glb", "orc.glb"]

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
OUT = os.path.expanduser(
    "~/workspace/your_files/arcanum-biped-monsters-metrics.json")
for i, a in enumerate(argv):
    if a == "--out" and i + 1 < len(argv):
        OUT = os.path.expanduser(argv[i + 1])


def clean_scene():
    bpy.ops.object.select_all(action="SELECT")
    bpy.ops.object.delete()
    for block in (bpy.data.meshes, bpy.data.armatures, bpy.data.actions,
                  bpy.data.materials, bpy.data.images):
        for item in list(block):
            block.remove(item)


def evaluated_bounds(mesh_obj):
    dg = bpy.context.evaluated_depsgraph_get()
    ev = mesh_obj.evaluated_get(dg)
    m = ev.to_mesh()
    lo = Vector((1e9, 1e9, 1e9))
    hi = Vector((-1e9, -1e9, -1e9))
    for v in m.vertices:
        w = ev.matrix_world @ v.co
        lo = Vector((min(lo.x, w.x), min(lo.y, w.y), min(lo.z, w.z)))
        hi = Vector((max(hi.x, w.x), max(hi.y, w.y), max(hi.z, w.z)))
    ev.to_mesh_clear()
    return lo, hi


def bone_heads(armature):
    return {pb.name: armature.matrix_world @ pb.head
            for pb in armature.pose.bones}


def qa_one(path):
    clean_scene()
    bpy.ops.import_scene.gltf(filepath=path)
    objects = list(bpy.context.scene.objects)
    # The glTF importer adds an Icosphere bone display helper that is not
    # in the GLB itself. Exclude it from mesh metrics.
    meshes = [o for o in objects if o.type == "MESH" and o.name != "Icosphere"]
    armatures = [o for o in objects if o.type == "ARMATURE"]
    report = {"file": os.path.basename(path), "path": path,
              "bytes": os.path.getsize(path)}
    total_tris = 0
    mesh_rows = []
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
        mesh_rows.append({
            "name": obj.name, "tris": tris, "verts": len(mesh.vertices),
            "materials": [m.name if m else None for m in mesh.materials],
            "uv_layers": len(mesh.uv_layers),
            "vertex_groups": len(obj.vertex_groups),
            "unweighted_verts": unweighted,
            "max_influences": max_influences,
        })
    report["meshes"] = mesh_rows
    report["total_tris"] = total_tris
    report["unweighted_verts"] = sum(r["unweighted_verts"] for r in mesh_rows)
    report["max_influences"] = max(r["max_influences"] for r in mesh_rows)
    armature = armatures[0] if armatures else None
    report["bones"] = sorted(b.name for b in armature.data.bones) \
        if armature else []
    report["bone_count"] = len(report["bones"])
    report["materials"] = sorted(m.name for m in bpy.data.materials)
    images = []
    missing = []
    for img in bpy.data.images:
        packed = bool(img.packed_file)
        images.append({"name": img.name, "size": list(img.size),
                       "packed": packed})
        if not packed and img.filepath and not os.path.exists(
                bpy.path.abspath(img.filepath)):
            missing.append(img.name)
    report["images"] = images
    report["missing_textures"] = missing
    fps = bpy.context.scene.render.fps / bpy.context.scene.render.fps_base
    clips = []
    if armature and meshes:
        armature.animation_data_create()
        for action in sorted(bpy.data.actions, key=lambda a: a.name):
            start, end = action.frame_range
            armature.animation_data.action = action
            samples = []
            min_z = 1e9
            for frac in (0.0, 0.25, 0.5, 0.75, 1.0):
                frame = start + (end - start) * frac
                bpy.context.scene.frame_set(int(round(frame)))
                samples.append(bone_heads(armature))
                lo, _hi = evaluated_bounds(meshes[0])
                min_z = min(min_z, lo.z)
            max_disp = 0.0
            for name in samples[0]:
                for a in samples:
                    for b in samples:
                        max_disp = max(max_disp,
                                       (a[name] - b[name]).length)
            clips.append({
                "name": action.name,
                "frames": [round(start, 1), round(end, 1)],
                "duration_s": round((end - start) / fps, 3) if fps else None,
                "max_bone_displacement_m": round(max_disp, 4),
                "frozen": max_disp < 0.005,
                "min_z_m": round(min_z, 3),
            })
        # Idle bounding box from the evaluated, posed mesh.
        if "Idle" in bpy.data.actions:
            armature.animation_data.action = bpy.data.actions["Idle"]
            bpy.context.scene.frame_set(1)
            lo, hi = evaluated_bounds(meshes[0])
            report["idle_bbox_min"] = [round(v, 3) for v in lo]
            report["idle_bbox_max"] = [round(v, 3) for v in hi]
            report["idle_size_m"] = [round(hi[i] - lo[i], 3)
                                     for i in range(3)]
            report["idle_height_m"] = round(hi.z - lo.z, 3)
        # Move gait: each foot must lift, and the feet must alternate.
        if "Move" in bpy.data.actions:
            armature.animation_data.action = bpy.data.actions["Move"]
            start, end = bpy.data.actions["Move"].frame_range
            foot_z = {"foot.L": [], "foot.R": []}
            for i in range(12):
                frame = start + (end - start) * i / 12.0
                bpy.context.scene.frame_set(int(round(frame)))
                heads = bone_heads(armature)
                for name in foot_z:
                    foot_z[name].append(heads[name].z)
            gait = {}
            for name, zs in foot_z.items():
                gait[name] = {"z_min": round(min(zs), 3),
                              "z_max": round(max(zs), 3),
                              "lift_m": round(max(zs) - min(zs), 3)}
            mean_l = sum(foot_z["foot.L"]) / len(foot_z["foot.L"])
            mean_r = sum(foot_z["foot.R"]) / len(foot_z["foot.R"])
            cov = sum((a - mean_l) * (b - mean_r)
                      for a, b in zip(foot_z["foot.L"], foot_z["foot.R"]))
            gait["foot_z_covariance"] = round(cov, 5)
            gait["alternating"] = cov < 0
            report["move_gait"] = gait
    report["clips"] = clips
    report["any_frozen"] = any(c["frozen"] for c in clips)
    return report


def main():
    results = []
    for filename in FILES:
        path = os.path.join(PROJECT_DIR, "assets", "models", filename)
        row = qa_one(path)
        results.append(row)
        print("QA " + json.dumps({k: row[k] for k in
                                  ("file", "bytes", "total_tris",
                                   "bone_count", "unweighted_verts",
                                   "max_influences", "missing_textures",
                                   "idle_height_m", "any_frozen")}))
        for clip in row["clips"]:
            print("QA_CLIP %s %s dur=%s disp=%s frozen=%s min_z=%s" % (
                row["file"], clip["name"], clip["duration_s"],
                clip["max_bone_displacement_m"], clip["frozen"],
                clip["min_z_m"]))
    payload = {"monsters": results}
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    with open(OUT, "w", encoding="utf-8") as fh:
        json.dump(payload, fh, indent=2)
        fh.write("\n")
    print("QA_WROTE " + OUT)


main()

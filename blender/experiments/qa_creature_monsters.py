"""Reimport the creature GLBs and write measured QA metrics as JSON.

Run headless:
  blender -b --factory-startup --python qa_creature_monsters.py
  blender -b --factory-startup --python qa_creature_monsters.py -- --out <json>

Each GLB is imported into a fresh scene. The frozen check samples evaluated
vertex positions across every clip and reports the largest displacement, so
a clip that exported as a static bind pose is caught here.
"""
import bpy
import json
import os
import sys
from mathutils import Vector

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
HERE = os.path.dirname(os.path.abspath(__file__))
MODELS = os.path.normpath(os.path.join(HERE, "..", "..", "assets", "models"))
OUT = os.path.expanduser(
    "~/workspace/your_files/arcanum-creature-monsters-metrics.json")
for i, a in enumerate(argv):
    if a == "--out" and i + 1 < len(argv):
        OUT = os.path.expanduser(argv[i + 1])
    if a == "--models" and i + 1 < len(argv):
        MODELS = os.path.expanduser(argv[i + 1])

# slug, triangle budget range
CREATURES = [
    ("slime", (2000, 6000)),
    ("bat", (2000, 6000)),
    ("dire-wolf", (5000, 9000)),
    ("giant-spider", (5000, 9000)),
    ("mimic", (3000, 7000)),
    ("stone-golem", (0, 14000)),
]

def clean_scene():
    bpy.ops.object.select_all(action="SELECT")
    bpy.ops.object.delete()
    for block in (bpy.data.meshes, bpy.data.armatures, bpy.data.actions,
                  bpy.data.materials, bpy.data.images, bpy.data.cameras,
                  bpy.data.lights):
        for item in list(block):
            block.remove(item)

def sampled_positions(meshes, cap=2400):
    deps = bpy.context.evaluated_depsgraph_get()
    points = []
    for obj in meshes:
        evaluated = obj.evaluated_get(deps)
        mesh = evaluated.to_mesh()
        verts = mesh.vertices
        stride = max(1, len(verts) // cap)
        for i in range(0, len(verts), stride):
            points.append(evaluated.matrix_world @ verts[i].co)
        evaluated.to_mesh_clear()
    return points

def full_bbox(meshes):
    deps = bpy.context.evaluated_depsgraph_get()
    lo = Vector((1e9, 1e9, 1e9))
    hi = Vector((-1e9, -1e9, -1e9))
    for obj in meshes:
        evaluated = obj.evaluated_get(deps)
        mesh = evaluated.to_mesh()
        for vert in mesh.vertices:
            p = evaluated.matrix_world @ vert.co
            lo = Vector((min(lo.x, p.x), min(lo.y, p.y), min(lo.z, p.z)))
            hi = Vector((max(hi.x, p.x), max(hi.y, p.y), max(hi.z, p.z)))
        evaluated.to_mesh_clear()
    return lo, hi

def qa_creature(slug, budget):
    clean_scene()
    path = os.path.join(MODELS, slug + ".glb")
    bpy.ops.import_scene.gltf(filepath=path)
    scene = bpy.context.scene
    # The glTF importer adds an Icosphere bone display helper that is not
    # part of the GLB. Exclude it from every metric.
    meshes = [o for o in scene.objects
              if o.type == "MESH" and o.name != "Icosphere"]
    armatures = [o for o in scene.objects if o.type == "ARMATURE"]
    armature = armatures[0]
    armature.data.pose_position = "POSE"
    if not armature.animation_data:
        armature.animation_data_create()
    report = {"file": slug + ".glb", "bytes": os.path.getsize(path),
              "triangle_budget": list(budget)}
    mesh_rows = []
    total_tris = 0
    total_unweighted = 0
    overall_max_influences = 0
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
        total_unweighted += unweighted
        overall_max_influences = max(overall_max_influences, max_influences)
        mesh_rows.append({
            "name": obj.name,
            "tris": tris,
            "verts": len(mesh.vertices),
            "materials": [m.name if m else None for m in mesh.materials],
            "uv_layers": len(mesh.uv_layers),
            "vertex_groups": len(obj.vertex_groups),
            "unweighted_verts": unweighted,
            "max_influences": max_influences,
        })
    report["meshes"] = mesh_rows
    report["total_tris"] = total_tris
    report["within_triangle_budget"] = budget[0] <= total_tris <= budget[1]
    report["unweighted_verts"] = total_unweighted
    report["max_influences"] = overall_max_influences
    report["bones"] = sorted(b.name for b in armature.data.bones)
    report["bone_count"] = len(report["bones"])
    fps = scene.render.fps / scene.render.fps_base
    clips = []
    for action in sorted(bpy.data.actions, key=lambda a: a.name):
        start, end = action.frame_range
        armature.animation_data.action = action
        frames = sorted({int(round(start + f * (end - start)))
                         for f in (0.0, 0.25, 0.5, 0.75, 1.0)})
        samples = []
        for frame in frames:
            scene.frame_set(frame)
            bpy.context.view_layer.update()
            samples.append(sampled_positions(meshes))
        max_disp = 0.0
        base = samples[0]
        for sample in samples[1:]:
            for a, b in zip(base, sample):
                max_disp = max(max_disp, (a - b).length)
        clips.append({
            "name": action.name,
            "frames": [round(start, 1), round(end, 1)],
            "duration_s": round((end - start) / fps, 3) if fps else None,
            "max_vertex_displacement_m": round(max_disp, 4),
            "frozen": max_disp < 0.003,
        })
    report["clips"] = clips
    report["any_frozen_clip"] = any(c["frozen"] for c in clips)
    # Bounding box in the Idle pose at the first frame.
    idle = bpy.data.actions.get("Idle")
    if idle:
        armature.animation_data.action = idle
        scene.frame_set(int(round(idle.frame_range[0])))
        bpy.context.view_layer.update()
    lo, hi = full_bbox(meshes)
    report["bbox_idle_min"] = [round(v, 3) for v in lo]
    report["bbox_idle_max"] = [round(v, 3) for v in hi]
    report["size_idle_m"] = [round(hi[i] - lo[i], 3) for i in range(3)]
    materials = []
    for mat in sorted(bpy.data.materials, key=lambda m: m.name):
        row = {"name": mat.name}
        if mat.use_nodes:
            for node in mat.node_tree.nodes:
                if node.type == "BSDF_PRINCIPLED":
                    row["alpha"] = round(
                        node.inputs["Alpha"].default_value, 3)
                    row["roughness"] = round(
                        node.inputs["Roughness"].default_value, 3)
                    row["metallic"] = round(
                        node.inputs["Metallic"].default_value, 3)
                    row["emission_strength"] = round(
                        node.inputs["Emission Strength"].default_value, 3)
                if node.type == "TEX_IMAGE" and node.image:
                    row["texture"] = node.image.name
                    row["texture_size"] = list(node.image.size)
        materials.append(row)
    report["materials"] = materials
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
    print("QA %s tris=%d bones=%d bytes=%d unweighted=%d frozen=%s"
          % (slug, total_tris, report["bone_count"], report["bytes"],
             total_unweighted, report["any_frozen_clip"]))
    return report

metrics = {
    "generated_by": "blender/experiments/qa_creature_monsters.py",
    "source_models": "assets/models/*.glb reimported into fresh scenes",
    "conventions": (
        "Meters. Bounding boxes are reported in Blender Z-up coordinates "
        "after reimport, in the Idle pose. In the GLB files the up axis is "
        "Y and the creatures face +Z. Ground creatures stand on z=0 in "
        "Blender space. The bat origin is at the center of its body so the "
        "game can hover it. The stone golem core is a separate mesh and "
        "material named Core, weighted to the core bone. Its thrown rock "
        "prop is scaled away in every clip except RockThrow."),
    "creatures": {},
}
for slug, budget in CREATURES:
    metrics["creatures"][slug] = qa_creature(slug, budget)
os.makedirs(os.path.dirname(OUT), exist_ok=True)
with open(OUT, "w") as fh:
    json.dump(metrics, fh, indent=2)
    fh.write("\n")
print("WROTE", OUT)

"""Reimport the castle kit GLB and verify its modular structure.

Run headless:
  blender -b --factory-startup --python qa_castle_kit.py -- [file.glb]

Prints one QA JSON line: per piece node presence, triangles and bounding
box measured from the reimported scene, subgroup nodes, materials, images
and missing texture references. Exits nonzero when a required piece node
is absent or a texture is missing.
"""
import bpy
import json
import os
import sys
from mathutils import Vector

REQUIRED = [
    "WallStraight", "WallCorner", "Battlement", "BattlementDamaged",
    "GateArch", "Portcullis", "BannerMount", "CornerTower", "MidTower",
    "RoyalKeep", "HouseA", "HouseB", "GuildHall", "MarketStall",
    "Fountain", "LanternPost", "TorchPost", "Crate", "Barrel", "Sack",
    "SignPost", "Fence", "Cart", "Gravestone", "CrystalCluster",
]

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
path = os.path.expanduser(argv[0]) if argv else os.path.expanduser(
    "~/workspace/projects/arcanum-absolute-cinema/assets/models/"
    "castle-kit.glb")

bpy.ops.object.select_all(action="SELECT")
bpy.ops.object.delete()
bpy.ops.import_scene.gltf(filepath=path)

report = {"file": path, "bytes": os.path.getsize(path)}
by_name = {o.name: o for o in bpy.context.scene.objects}
report["missing_pieces"] = [n for n in REQUIRED if n not in by_name]

def descendants(obj):
    result = [obj]
    for child in obj.children:
        result.extend(descendants(child))
    return result

pieces = {}
total_tris = 0
for name in REQUIRED:
    if name not in by_name:
        continue
    root = by_name[name]
    tris = 0
    mesh_count = 0
    lo = Vector((1e9, 1e9, 1e9))
    hi = Vector((-1e9, -1e9, -1e9))
    subgroups = []
    for obj in descendants(root):
        if obj is not root and obj.type == "EMPTY":
            subgroups.append(obj.name)
        if obj.type != "MESH":
            continue
        mesh_count += 1
        obj.data.calc_loop_triangles()
        tris += len(obj.data.loop_triangles)
        for corner in obj.bound_box:
            p = obj.matrix_world @ Vector(corner)
            lo = Vector((min(lo.x, p.x), min(lo.y, p.y), min(lo.z, p.z)))
            hi = Vector((max(hi.x, p.x), max(hi.y, p.y), max(hi.z, p.z)))
    total_tris += tris
    pieces[name] = {
        "tris": tris,
        "meshes": mesh_count,
        "subgroups": sorted(subgroups),
        "bbox_min": [round(v, 3) for v in lo],
        "bbox_max": [round(v, 3) for v in hi],
        "size_m": [round(hi[i] - lo[i], 3) for i in range(3)],
    }
report["pieces"] = pieces
report["total_tris"] = total_tris
report["materials"] = sorted(m.name for m in bpy.data.materials)
report["window_glow_present"] = "WindowGlow" in bpy.data.materials
report["water_present"] = "Water" in bpy.data.materials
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
print("QA " + json.dumps(report))
if report["missing_pieces"] or missing:
    sys.exit(2)

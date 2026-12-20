"""Reimport QA for the Arcanum magic kit GLB.

Run headless:
  blender -b --factory-startup --python qa_magic_kit.py -- [glb path]

Imports the exported GLB into a clean scene and prints one QA_REPORT
JSON line: piece roots found by their arcanum_piece extra, triangles
per piece counted from the imported meshes, subgroup node names,
materials, images, and any missing texture files. Exits nonzero when
a required piece is missing or a texture cannot be found.
"""
import bpy
import json
import os
import sys

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
PROJECT = os.path.expanduser("~/workspace/projects/arcanum-absolute-cinema")
GLB_PATH = argv[0] if argv else os.path.join(
    PROJECT, "assets/models/magic-kit.glb")

REQUIRED = [
    "BoneShard", "SigilShard", "RunePillar", "MeteorRock",
    "MeteorShard", "LightningSpear", "FireballCore", "SoulShard",
    "IceSpike", "StoneSpike", "Tombstone", "StarShard", "ChainLink",
    "RootSegment", "HexPanel", "ClockRing", "WindBlade", "EmberMote",
    "HollowCore", "EchoSkull", "CycloneDebris",
]
REQUIRED_SUBGROUPS = [
    "BoneShard_Core", "MeteorRock_Cracks", "SpearBlade",
    "SpearCrystal", "SpearArcs", "FireballShell", "ClockHands",
    "RunePillar_Top",
]

bpy.ops.object.select_all(action="SELECT")
bpy.ops.object.delete()
bpy.ops.import_scene.gltf(filepath=GLB_PATH)


def descendants(obj):
    out = []
    for child in obj.children:
        out.append(child)
        out.extend(descendants(child))
    return out


def mesh_tris(obj):
    if obj.type != "MESH":
        return 0
    return sum(len(poly.vertices) - 2 for poly in obj.data.polygons)


pieces = {}
for obj in bpy.context.scene.objects:
    if "arcanum_piece" in obj:
        kids = descendants(obj)
        pieces[obj.name] = {
            "tris": sum(mesh_tris(k) for k in kids),
            "mesh_nodes": sum(1 for k in kids if k.type == "MESH"),
            "subgroups": sorted(k.name for k in kids
                                if "arcanum_subgroup" in k),
        }

missing_pieces = [name for name in REQUIRED if name not in pieces]
all_subgroups = sorted({sub for piece in pieces.values()
                        for sub in piece["subgroups"]})
missing_subgroups = [name for name in REQUIRED_SUBGROUPS
                     if name not in all_subgroups]

images = []
missing_textures = []
for img in bpy.data.images:
    if img.name in ("Render Result", "Viewer Node"):
        continue
    packed = img.packed_file is not None
    path = bpy.path.abspath(img.filepath) if img.filepath else ""
    exists = bool(path) and os.path.exists(path)
    images.append({
        "name": img.name,
        "size": list(img.size),
        "packed": packed,
        "filepath": img.filepath,
    })
    if not packed and not exists:
        missing_textures.append(img.name)

report = {
    "glb": GLB_PATH,
    "bytes": os.path.getsize(GLB_PATH),
    "piece_count": len(pieces),
    "pieces": pieces,
    "total_tris": sum(p["tris"] for p in pieces.values()),
    "missing_pieces": missing_pieces,
    "missing_subgroups": missing_subgroups,
    "materials": sorted({slot.material.name
                         for obj in bpy.context.scene.objects
                         if obj.type == "MESH"
                         for slot in obj.material_slots
                         if slot.material}),
    "images": images,
    "missing_textures": missing_textures,
}
print("QA_REPORT " + json.dumps(report, sort_keys=True))
if missing_pieces or missing_subgroups or missing_textures:
    sys.exit(1)

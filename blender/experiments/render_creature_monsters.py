"""Render Move and Attack review tiles from the exported creature GLBs.

Run headless:
  blender -b --factory-startup --python render_creature_monsters.py
  blender -b --factory-startup --python render_creature_monsters.py -- --out <dir>

Tiles land in /tmp/arcanum-creature-tiles by default. Compose them with
compose_creature_contact.py. Renders are real Cycles renders of the GLB
files in assets/models, posed by their own exported clips.
"""
import bpy
import math
import os
import sys
from mathutils import Vector

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
HERE = os.path.dirname(os.path.abspath(__file__))
MODELS = os.path.normpath(os.path.join(HERE, "..", "..", "assets", "models"))
OUT = "/tmp/arcanum-creature-tiles"
ONLY = None
for i, a in enumerate(argv):
    if a == "--out" and i + 1 < len(argv):
        OUT = os.path.expanduser(argv[i + 1])
    if a == "--models" and i + 1 < len(argv):
        MODELS = os.path.expanduser(argv[i + 1])
    if a == "--only" and i + 1 < len(argv):
        ONLY = set(argv[i + 1].split(","))
os.makedirs(OUT, exist_ok=True)

# slug, label, hover height, move phase, attack phase
CREATURES = [
    ("slime", "Slime", 0.0, 0.42, 0.48),
    ("bat", "Bat", 0.88, 0.60, 0.38),
    ("dire-wolf", "Dire Wolf", 0.0, 0.30, 0.44),
    ("giant-spider", "Giant Spider", 0.0, 0.30, 0.52),
    ("mimic", "Mimic", 0.0, 0.30, 0.52),
    ("stone-golem", "Stone Golem", 0.0, 0.30, 0.50),
]

def clean_scene():
    bpy.ops.object.select_all(action="SELECT")
    bpy.ops.object.delete()
    for block in (bpy.data.meshes, bpy.data.armatures, bpy.data.actions,
                  bpy.data.materials, bpy.data.images, bpy.data.cameras,
                  bpy.data.lights):
        for item in list(block):
            block.remove(item)

def evaluated_bbox(meshes):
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

def add_light(name, loc, target, energy, color, size):
    data = bpy.data.lights.new(name, "AREA")
    data.energy = energy
    data.color = color
    data.shape = "DISK"
    data.size = size
    obj = bpy.data.objects.new(name, data)
    bpy.context.collection.objects.link(obj)
    obj.location = loc
    direction = Vector(target) - Vector(loc)
    obj.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()
    return obj

def render_creature(slug, label, hover, move_phase, attack_phase):
    clean_scene()
    path = os.path.join(MODELS, slug + ".glb")
    bpy.ops.import_scene.gltf(filepath=path)
    scene = bpy.context.scene
    meshes = [o for o in scene.objects
              if o.type == "MESH" and o.name != "Icosphere"]
    armatures = [o for o in scene.objects if o.type == "ARMATURE"]
    armature = armatures[0]
    armature.data.pose_position = "POSE"
    if hover:
        armature.location.z += hover
    # Studio ground and world.
    bpy.ops.mesh.primitive_circle_add(vertices=48, radius=6.0,
                                      fill_type="NGON", location=(0, 0, 0))
    ground = bpy.context.active_object
    ground.name = "ReviewGround"
    gmat = bpy.data.materials.new("ReviewGroundMat")
    gmat.use_nodes = True
    bsdf = gmat.node_tree.nodes["Principled BSDF"]
    bsdf.inputs["Base Color"].default_value = (0.045, 0.05, 0.07, 1)
    bsdf.inputs["Roughness"].default_value = 0.92
    ground.data.materials.append(gmat)
    world = bpy.data.worlds.new("ReviewWorld")
    scene.world = world
    world.use_nodes = True
    bg = world.node_tree.nodes["Background"]
    bg.inputs[0].default_value = (0.030, 0.038, 0.060, 1)
    bg.inputs[1].default_value = 0.35
    cam_data = bpy.data.cameras.new("ReviewCam")
    cam_data.lens = 50
    cam = bpy.data.objects.new("ReviewCam", cam_data)
    bpy.context.collection.objects.link(cam)
    scene.camera = cam
    scene.render.engine = "CYCLES"
    scene.cycles.samples = 10
    scene.cycles.use_denoising = True
    scene.cycles.device = "CPU"
    scene.cycles.max_bounces = 5
    scene.cycles.diffuse_bounces = 2
    scene.cycles.glossy_bounces = 2
    scene.cycles.transparent_max_bounces = 4
    scene.render.resolution_x = 560
    scene.render.resolution_y = 440
    scene.render.resolution_percentage = 100
    scene.view_settings.view_transform = "AgX"
    scene.view_settings.look = "AgX - Medium High Contrast"
    if not armature.animation_data:
        armature.animation_data_create()
    for clip_name, phase in (("Move", move_phase),
                             ("Attack", attack_phase)):
        action = bpy.data.actions[clip_name]
        armature.animation_data.action = action
        start, end = action.frame_range
        frame = int(round(start + phase * (end - start)))
        scene.frame_set(frame)
        bpy.context.view_layer.update()
        lo, hi = evaluated_bbox(meshes)
        center = (lo + hi) / 2
        size = hi - lo
        span = max(size.x, size.y, size.z)
        dist = 1.28 * max(size.x * 1.12, size.y * 1.12, size.z * 1.72)
        # Fresh lights scaled to the subject for every tile.
        for obj in list(scene.objects):
            if obj.type == "LIGHT":
                bpy.data.objects.remove(obj, do_unlink=True)
        key_loc = center + Vector((-dist * 0.75, -dist * 0.95, dist * 0.85))
        fill_loc = center + Vector((dist * 0.9, -dist * 0.7, dist * 0.4))
        rim_loc = center + Vector((dist * 0.45, dist * 0.95, dist * 0.8))
        add_light("Key", key_loc, center, 42 * dist * dist,
                  (1.0, 0.88, 0.74), dist * 0.7)
        add_light("Fill", fill_loc, center, 12 * dist * dist,
                  (0.72, 0.82, 1.0), dist * 0.8)
        add_light("Rim", rim_loc, center, 30 * dist * dist,
                  (0.72, 0.55, 1.0), dist * 0.6)
        ground.scale = (span * 0.20, span * 0.20, 1.0)
        cam.location = center + Vector((-dist * 0.52, -dist * 0.86,
                                        dist * 0.27))
        target = Vector((center.x, center.y, center.z - size.z * 0.04))
        direction = target - cam.location
        cam.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()
        scene.render.filepath = os.path.join(
            OUT, "%s_%s.png" % (slug, clip_name.lower()))
        bpy.ops.render.render(write_still=True)
        print("RENDERED", slug, clip_name, "frame", frame,
              "size", [round(v, 2) for v in size])

for entry in CREATURES:
    if ONLY and entry[0] not in ONLY:
        continue
    render_creature(*entry)
print("TILES", OUT)
